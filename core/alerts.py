"""core.alerts — Personal price alerts (SQLite).

Tabel: price_alerts
Store user-defined price triggers ("BBCA di atas 9500", "TLKM di bawah 3000").
Checker dijalankan per 15 menit via background job.
"""
import sqlite3
from datetime import datetime, timedelta

from core.config import WIB
from core.migrations import run_migrations
from core.paths import db_path, open_db

DB_PATH = db_path("alerts.db")


# ── Migrations ────────────────────────────────────────────────────────────────
def _v1_initial(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS price_alerts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL,
            code         TEXT NOT NULL,
            operator     TEXT NOT NULL,
            threshold    REAL NOT NULL,
            note         TEXT DEFAULT '',
            status       TEXT DEFAULT 'active',
            created_at   TEXT NOT NULL,
            triggered_at TEXT,
            trigger_price REAL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_alerts_user ON price_alerts(user_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_alerts_status ON price_alerts(status)")


def _v2_broadcast_log(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            sent_date   TEXT NOT NULL,
            code        TEXT NOT NULL,
            setup_type  TEXT NOT NULL,
            sent_at     TEXT NOT NULL,
            UNIQUE(sent_date, code, setup_type)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bcast_date ON broadcast_log(sent_date)")


def _v3_broadcast_log_quality(conn: sqlite3.Connection):
    """Tambah kolom quality untuk dukung 1-per-stock/day dedup + upgrade
    exception. Schema UNIQUE tetap (sent_date, code, setup_type) — multiple
    setup_type masih bisa di-log untuk audit upgrade trail. Logic dedup
    pindah ke app via broadcast_get_existing()."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(broadcast_log)")}
    if "quality" not in cols:
        conn.execute("ALTER TABLE broadcast_log ADD COLUMN quality INTEGER DEFAULT 0")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_bcast_date_code ON broadcast_log(sent_date, code)"
    )


def _v4_broadcast_log_per_user(conn: sqlite3.Connection):
    """Per-user dedup. Pre-v4 dedup was global (date, code, setup_type) →
    first user receiving alert blocked re-broadcast for everyone else. New
    subscribers joining mid-day silently missed earlier-fired alerts.

    Post-v4: PRIMARY KEY (sent_date, user_id, code, setup_type) → each user
    has independent dedup state. New subscriber at 10:30 will receive
    10:45-tick alert for codes Alice already saw at 09:15. Upgrade-gap
    detection still works because broadcast_get_existing filters by
    user_id and returns max-quality row for that user.

    Legacy rows (pre-v4) are migrated as user_id=0 to keep them queryable
    via the (date, code, setup_type) tests but isolated from per-user
    queries (which always filter by a real user_id > 0).

    SQLite can't ALTER PRIMARY KEY / UNIQUE in place — rebuild the table.
    """
    cols = {r[1] for r in conn.execute("PRAGMA table_info(broadcast_log)")}
    if "user_id" in cols:
        return  # already migrated (defensive: should never re-fire)

    conn.execute("ALTER TABLE broadcast_log RENAME TO broadcast_log_v3")
    conn.execute("""
        CREATE TABLE broadcast_log (
            sent_date   TEXT NOT NULL,
            user_id     INTEGER NOT NULL DEFAULT 0,
            code        TEXT NOT NULL,
            setup_type  TEXT NOT NULL,
            quality     INTEGER NOT NULL DEFAULT 0,
            sent_at     TEXT NOT NULL,
            PRIMARY KEY (sent_date, user_id, code, setup_type)
        )
    """)
    conn.execute("""
        INSERT INTO broadcast_log (sent_date, user_id, code, setup_type, quality, sent_at)
        SELECT sent_date, 0, code, setup_type,
               COALESCE(quality, 0), sent_at
        FROM broadcast_log_v3
    """)
    conn.execute("DROP TABLE broadcast_log_v3")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bcast_date_code ON broadcast_log(sent_date, code)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bcast_date_user ON broadcast_log(sent_date, user_id)")


def _v5_broadcast_signals(conn: sqlite3.Connection):
    """Tabel terpisah untuk WR tracking — 1 row per unique setup broadcast
    (sent_date, code, setup_type) DENGAN level entry/SL/TP. Beda dari
    broadcast_log yang per-user + di-prune 3 hari (buat dedup). Tabel ini
    di-retain panjang biar outcome (fill 5d + holding s/d 90d) bisa resolve.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_signals (
            sent_date     TEXT NOT NULL,
            code          TEXT NOT NULL,
            setup_type    TEXT NOT NULL,
            quality       INTEGER NOT NULL DEFAULT 0,
            entry_lo      REAL,
            entry_hi      REAL,
            sl            REAL,
            tp1           REAL,
            tp2           REAL,
            holding_days  INTEGER,
            sent_at       TEXT NOT NULL,
            PRIMARY KEY (sent_date, code, setup_type)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_bsig_date ON broadcast_signals(sent_date)")


_MIGRATIONS = [
    (1, "initial_price_alerts",      _v1_initial),
    (2, "broadcast_log",              _v2_broadcast_log),
    (3, "broadcast_log_quality",      _v3_broadcast_log_quality),
    (4, "broadcast_log_per_user",     _v4_broadcast_log_per_user),
    (5, "broadcast_signals",          _v5_broadcast_signals),
]

run_migrations(DB_PATH, _MIGRATIONS)


def _conn():
    return open_db(DB_PATH)


# ── CRUD ──────────────────────────────────────────────────────────────────────

def add_alert(user_id: int, code: str, operator: str, threshold: float, note: str = "") -> int:
    if operator not in (">", "<"):
        raise ValueError("operator harus '>' atau '<'")
    if threshold <= 0:
        raise ValueError("threshold harus > 0")
    code = code.upper().strip()
    created_at = datetime.now(WIB).strftime("%Y-%m-%d %H:%M")
    with _conn() as conn:
        cur = conn.execute(
            """INSERT INTO price_alerts
               (user_id, code, operator, threshold, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, code, operator, threshold, note, created_at)
        )
        return cur.lastrowid


def list_alerts(user_id: int, status: str = "active") -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            """SELECT * FROM price_alerts
               WHERE user_id = ? AND status = ?
               ORDER BY created_at DESC""",
            (user_id, status)
        ).fetchall()
    return [dict(r) for r in rows]


def count_active_alerts(user_id: int) -> int:
    with _conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM price_alerts WHERE user_id=? AND status='active'",
            (user_id,)
        ).fetchone()
    return row["n"] if row else 0


def delete_alert(user_id: int, alert_id: int) -> bool:
    """Hapus alert — hanya kalau milik user ini."""
    with _conn() as conn:
        cur = conn.execute(
            "DELETE FROM price_alerts WHERE id=? AND user_id=?",
            (alert_id, user_id)
        )
        return cur.rowcount > 0


def clear_user_alerts(user_id: int) -> int:
    with _conn() as conn:
        cur = conn.execute(
            "DELETE FROM price_alerts WHERE user_id=? AND status='active'",
            (user_id,)
        )
        return cur.rowcount


def get_all_active() -> list[dict]:
    """Buat background checker — ambil semua alert aktif dari seluruh user."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM price_alerts WHERE status='active' ORDER BY code"
        ).fetchall()
    return [dict(r) for r in rows]


def mark_triggered(alert_id: int, trigger_price: float):
    triggered_at = datetime.now(WIB).strftime("%Y-%m-%d %H:%M")
    with _conn() as conn:
        conn.execute(
            """UPDATE price_alerts
               SET status='triggered', triggered_at=?, trigger_price=?
               WHERE id=?""",
            (triggered_at, trigger_price, alert_id)
        )


def get_distinct_codes_active() -> list[str]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT code FROM price_alerts WHERE status='active'"
        ).fetchall()
    return [r["code"] for r in rows]


# ── Broadcast log (persistent state untuk swing broadcast) ────────────────────

def broadcast_already_sent(date: str, code: str, setup_type: str) -> bool:
    """LEGACY: cek apakah row (date, code, setup_type) sudah ada untuk
    ANY user (termasuk user_id=0 legacy rows). Untuk per-user dedup
    post-v4, gunakan broadcast_get_existing(date, code, user_id)."""
    with _conn() as conn:
        row = conn.execute(
            """SELECT 1 FROM broadcast_log
               WHERE sent_date=? AND code=? AND setup_type=?
               LIMIT 1""",
            (date, code, setup_type)
        ).fetchone()
    return row is not None


def broadcast_get_existing(date: str, code: str, user_id: int = 0) -> dict | None:
    """Return entry dengan quality tertinggi untuk (date, code, user_id).

    Per-user dedup (post-v4):
    - user_id > 0 → cari row khusus untuk user ini → independent dedup
      state per user. Subscriber baru di mid-day tetap dapat alert hari
      itu walau Alice sudah dapat duluan.
    - user_id = 0 (default) → query legacy rows pre-v4 (atau test rows).

    Migration-day fallback: kalau user_id > 0 tapi nggak ada row khusus,
    fall back ke legacy row (user_id=0) untuk (date, code) yang sama.
    Tujuannya: kalau bot restart mid-day setelah migration v3→v4, user
    lama yang udah received alert pre-migration tidak dapat duplikat
    dari row legacy yang baru saja dimigrasi. Fallback hanya berlaku
    sehari (date filter) — setelah `cleanup_old` purge legacy rows
    (default keep_days=3), per-user dedup fully active.

    Caller broadcast.py pakai u_id user. Caller tests legacy pakai
    default 0.
    """
    uid_int = int(user_id)
    with _conn() as conn:
        # 1. Per-user row (post-v4 normal path)
        row = conn.execute(
            """SELECT setup_type, quality, sent_at FROM broadcast_log
               WHERE sent_date=? AND code=? AND user_id=?
               ORDER BY quality DESC, sent_at DESC
               LIMIT 1""",
            (date, code, uid_int)
        ).fetchone()
        if row:
            return dict(row)

        # 2. Migration-day fallback: legacy user_id=0 row dianggap "udah
        # pernah dikirim ke user ini" supaya nggak duplikat. Cuma untuk
        # real users (uid > 0); query langsung untuk uid=0 udah ditangani
        # di step 1.
        if uid_int != 0:
            row = conn.execute(
                """SELECT setup_type, quality, sent_at FROM broadcast_log
                   WHERE sent_date=? AND code=? AND user_id=0
                   ORDER BY quality DESC, sent_at DESC
                   LIMIT 1""",
                (date, code)
            ).fetchone()
            if row:
                return dict(row)

    return None


def broadcast_mark_sent(date: str, code: str, setup_type: str,
                        quality: int = 0, user_id: int = 0):
    """Insert atau upgrade-update log entry untuk
    (date, user_id, code, setup_type).

    UPSERT semantics: kalau row sudah ada (PK collision), update
    `quality = MAX(old, new)` dan refresh `sent_at`. Ini penting untuk
    dedup — kalau setup yang sama re-fire dengan quality lebih tinggi
    (legitimate upgrade), `broadcast_get_existing` next call harus return
    Q-baru, bukan Q-lama.

    Per-user (post-v4): user_id default 0 supaya backward-compat dengan
    legacy callers/tests yang nggak pass user_id. Production broadcast.py
    selalu pass u_id user yg menerima alert.
    """
    sent_at = datetime.now(WIB).strftime("%Y-%m-%d %H:%M")
    with _conn() as conn:
        conn.execute(
            """INSERT INTO broadcast_log
               (sent_date, user_id, code, setup_type, sent_at, quality)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(sent_date, user_id, code, setup_type) DO UPDATE SET
                   quality = MAX(broadcast_log.quality, excluded.quality),
                   sent_at = excluded.sent_at""",
            (date, int(user_id), code, setup_type, sent_at, int(quality))
        )


def _f(v):
    """Coerce ke float atau None (buat kolom level nullable)."""
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def broadcast_record_signal(date: str, code: str, setup_type: str, quality: int,
                            entry_lo=None, entry_hi=None, sl=None, tp1=None, tp2=None,
                            holding_days=None):
    """Catat 1 row per unique setup broadcast (date, code, setup_type) buat WR
    tracking. Dipanggil tiap tick broadcast (bukan per-user), TAPI level
    di-FREEZE di broadcast pertama — cuma quality yang di-update (MAX). Penting:
    kalau level di-overwrite tiap tick, TP/SL di Excel bakal drift jauh dari
    alert yang user terima pertama kali (bug VKTR 745→1090)."""
    sent_at = datetime.now(WIB).strftime("%Y-%m-%d %H:%M")
    hd = None
    try:
        hd = int(holding_days) if holding_days else None
    except (TypeError, ValueError):
        hd = None
    with _conn() as conn:
        conn.execute(
            """INSERT INTO broadcast_signals
                  (sent_date, code, setup_type, quality, entry_lo, entry_hi,
                   sl, tp1, tp2, holding_days, sent_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(sent_date, code, setup_type) DO UPDATE SET
                   quality = MAX(broadcast_signals.quality, excluded.quality)""",
            (date, code, setup_type, int(quality or 0), _f(entry_lo), _f(entry_hi),
             _f(sl), _f(tp1), _f(tp2), hd, sent_at)
        )


def broadcast_signals_all(since_date: str | None = None) -> list[dict]:
    """Semua unique setup broadcast (buat WR eval). Optional filter sent_date >= since."""
    with _conn() as conn:
        if since_date:
            rows = conn.execute(
                "SELECT * FROM broadcast_signals WHERE sent_date >= ? ORDER BY sent_date",
                (since_date,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM broadcast_signals ORDER BY sent_date"
            ).fetchall()
        return [dict(r) for r in rows]


def broadcast_signal_get(date: str, code: str) -> dict | None:
    """Ambil record broadcast signal ter-record untuk (sent_date, code) jika ada."""
    with _conn() as conn:
        row = conn.execute(
            """SELECT * FROM broadcast_signals
               WHERE sent_date = ? AND code = ?
               ORDER BY quality DESC LIMIT 1""",
            (date, code.upper())
        ).fetchone()
        return dict(row) if row else None


def broadcast_cleanup_old(keep_days: int = 3):
    """Hapus log broadcast lama — jaga DB tetap ringan.

    Cutoff dihitung di Python pakai WIB supaya konsisten dengan
    `sent_date` (WIB-localized "%Y-%m-%d"). SQLite `date('now')` return
    UTC date → off-by-1 selama 00:00-07:00 WIB (saat UTC masih kemarin).
    """
    cutoff = (datetime.now(WIB) - timedelta(days=keep_days)).strftime("%Y-%m-%d")
    with _conn() as conn:
        conn.execute(
            "DELETE FROM broadcast_log WHERE sent_date < ?",
            (cutoff,)
        )


# ── Checker logic ─────────────────────────────────────────────────────────────

def check_price_trigger(alert: dict, current_price: float) -> bool:
    """Pure function — true kalau kondisi alert tercapai."""
    op, thr = alert["operator"], alert["threshold"]
    if op == ">":
        return current_price > thr
    if op == "<":
        return current_price < thr
    return False
