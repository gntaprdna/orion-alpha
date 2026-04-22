"""core.alerts — Personal price alerts (SQLite).

Tabel: price_alerts
Store user-defined price triggers ("BBCA di atas 9500", "TLKM di bawah 3000").
Checker dijalankan per 15 menit via background job.
"""
import sqlite3
from datetime import datetime

from core.config import WIB
from core.migrations import run_migrations
from core.paths import db_path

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


_MIGRATIONS = [
    (1, "initial_price_alerts", _v1_initial),
    (2, "broadcast_log",        _v2_broadcast_log),
]

run_migrations(DB_PATH, _MIGRATIONS)


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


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
    with _conn() as conn:
        row = conn.execute(
            """SELECT 1 FROM broadcast_log
               WHERE sent_date=? AND code=? AND setup_type=?""",
            (date, code, setup_type)
        ).fetchone()
    return row is not None


def broadcast_mark_sent(date: str, code: str, setup_type: str):
    sent_at = datetime.now(WIB).strftime("%Y-%m-%d %H:%M")
    with _conn() as conn:
        try:
            conn.execute(
                """INSERT INTO broadcast_log (sent_date, code, setup_type, sent_at)
                   VALUES (?, ?, ?, ?)""",
                (date, code, setup_type, sent_at)
            )
        except sqlite3.IntegrityError:
            pass  # already exists


def broadcast_cleanup_old(keep_days: int = 3):
    """Hapus log broadcast lama — jaga DB tetap ringan."""
    with _conn() as conn:
        conn.execute(
            "DELETE FROM broadcast_log WHERE sent_date < date('now', ?)",
            (f"-{keep_days} days",)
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
