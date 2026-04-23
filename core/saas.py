"""core.saas — User management & subscription gating

Menyimpan data user (plan, expiry, quota) di SQLite.
Dipanggil oleh telegram_bot/ handlers untuk cek akses.

Tabel: users (user_id, username, plan, expire_date, signal_count, signal_reset_date)
Plan: free | starter | pro
"""
import sqlite3
from pathlib import Path
from datetime import datetime, date, timedelta

DB_PATH = Path("data/signals.db")

# ── Plan feature matrix ───────────────────────────────────────────────────────
PLAN_FEATURES = {
    "free": {
        "signal_daily": 3,   # max /signal per hari
        "chart":        False,
        "scan_all":     False,  # bisa scan 1 sektor, tapi tidak bisa "semua"
        "fa":           False,
        "swing":        False,
        "sizing":       False,
        "fascan":       False,
        "backtest":     False,
        "broadcast":    False,
        "kalkulator":   False,
        "alert":        False,
        "watchlist":    False,
        "edu":          True,   # gratis — hook untuk convert
    },
    "starter": {
        "signal_daily": None,  # unlimited
        "chart":        True,
        "scan_all":     True,
        "fa":           True,
        "swing":        True,
        "sizing":       True,
        "fascan":       True,
        "backtest":     False,
        "broadcast":    False,
        "kalkulator":   True,
        "alert":        False,  # Pro only
        "watchlist":    False,  # Pro only
        "edu":          True,
    },
    "pro": {
        "signal_daily": None,
        "chart":        True,
        "scan_all":     True,
        "fa":           True,
        "swing":        True,
        "sizing":       True,
        "fascan":       True,
        "backtest":     True,
        "broadcast":    True,
        "kalkulator":   True,
        "alert":        True,
        "watchlist":    True,
        "edu":          True,
    },
}

PLAN_LABELS = {
    "free":    "Free",
    "starter": "Starter — Rp 49.000/bulan",
    "pro":     "Pro — Rp 99.000/bulan",
}

PLAN_EMOJI = {
    "free":    "🆓",
    "starter": "⭐",
    "pro":     "💎",
}


# ── DB helpers ────────────────────────────────────────────────────────────────
def _get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Buat tabel users jika belum ada."""
    with _get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id           INTEGER PRIMARY KEY,
                username          TEXT    DEFAULT '',
                plan              TEXT    DEFAULT 'free',
                expire_date       TEXT,
                signal_count      INTEGER DEFAULT 0,
                signal_reset_date TEXT,
                created_at        TEXT,
                updated_at        TEXT
            )
        """)
        conn.commit()


def _today() -> str:
    return date.today().isoformat()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ── User CRUD ─────────────────────────────────────────────────────────────────
def ensure_user(user_id: int, username: str = "") -> dict:
    """Buat record user jika belum ada. Return dict user."""
    init_db()
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO users (user_id, username, plan, created_at, updated_at) "
                "VALUES (?, ?, 'free', ?, ?)",
                (user_id, username or "", _now(), _now()),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
        return dict(row)


def get_user(user_id: int) -> dict | None:
    """Return user dict atau None jika belum terdaftar."""
    init_db()
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def get_effective_plan(user_id: int) -> str:
    """Return plan aktif — otomatis downgrade ke free jika expired.
    Admin (ADMIN_IDS) selalu dapat plan Pro tanpa perlu bayar.
    """
    # Import di sini untuk hindari circular import
    from telegram_bot.config import ADMIN_IDS
    if user_id in ADMIN_IDS:
        return "pro"

    user = get_user(user_id)
    if user is None:
        return "free"
    plan = user.get("plan", "free")
    if plan == "free":
        return "free"
    expire_date = user.get("expire_date")
    if expire_date and expire_date < _today():
        _expire_user(user_id)
        return "free"
    return plan


def _expire_user(user_id: int):
    with _get_conn() as conn:
        conn.execute(
            "UPDATE users SET plan='free', expire_date=NULL, updated_at=? WHERE user_id=?",
            (_now(), user_id),
        )
        conn.commit()


def upgrade_user(user_id: int, username: str, plan: str, months: int) -> dict:
    """Upgrade / perpanjang langganan user.

    Jika masih aktif di plan yang sama, expire diperpanjang dari tanggal expiry saat ini.
    Jika plan berbeda atau sudah expired, dihitung mulai hari ini.
    Return updated user dict.
    """
    if plan not in PLAN_FEATURES:
        raise ValueError(f"Plan tidak valid: {plan}. Pilihan: free, starter, pro")

    ensure_user(user_id, username)
    current = get_user(user_id)
    current_expire = current.get("expire_date")
    current_plan   = current.get("plan", "free")

    if current_plan == plan and current_expire and current_expire >= _today():
        base = date.fromisoformat(current_expire)
    else:
        base = date.today()

    new_expire = (base + timedelta(days=30 * months)).isoformat()

    with _get_conn() as conn:
        conn.execute(
            "UPDATE users SET plan=?, expire_date=?, updated_at=? WHERE user_id=?",
            (plan, new_expire, _now(), user_id),
        )
        conn.commit()
    return get_user(user_id)


def downgrade_user(user_id: int) -> dict | None:
    """Force downgrade ke free."""
    if get_user(user_id) is None:
        return None
    with _get_conn() as conn:
        conn.execute(
            "UPDATE users SET plan='free', expire_date=NULL, updated_at=? WHERE user_id=?",
            (_now(), user_id),
        )
        conn.commit()
    return get_user(user_id)


# ── Quota helpers ─────────────────────────────────────────────────────────────
def check_signal_quota(user_id: int) -> tuple[bool, int, int | None]:
    """Cek apakah user bisa pakai /signal hari ini.

    Returns: (can_use, used_today, daily_limit_or_None_if_unlimited)
    """
    plan = get_effective_plan(user_id)
    daily_limit = PLAN_FEATURES[plan]["signal_daily"]

    if daily_limit is None:
        return True, 0, None  # unlimited

    user = ensure_user(user_id)
    today = _today()

    if user.get("signal_reset_date") != today:
        # Reset counter hari baru
        with _get_conn() as conn:
            conn.execute(
                "UPDATE users SET signal_count=0, signal_reset_date=? WHERE user_id=?",
                (today, user_id),
            )
            conn.commit()
        return True, 0, daily_limit

    used = user.get("signal_count", 0)
    return used < daily_limit, used, daily_limit


def use_signal_quota(user_id: int):
    """Tambah 1 ke signal counter hari ini."""
    ensure_user(user_id)
    today = _today()
    user = get_user(user_id)

    if user.get("signal_reset_date") != today:
        with _get_conn() as conn:
            conn.execute(
                "UPDATE users SET signal_count=1, signal_reset_date=?, updated_at=? WHERE user_id=?",
                (today, _now(), user_id),
            )
            conn.commit()
    else:
        with _get_conn() as conn:
            conn.execute(
                "UPDATE users SET signal_count=signal_count+1, updated_at=? WHERE user_id=?",
                (_now(), user_id),
            )
            conn.commit()


# ── Feature gates ─────────────────────────────────────────────────────────────
def can_use_chart(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["chart"]


def can_use_fa(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["fa"]


def can_scan_all(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["scan_all"]


def can_use_backtest(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["backtest"]


def can_use_swing(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["swing"]


def can_use_sizing(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["sizing"]


def can_use_fascan(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["fascan"]


def can_use_kalkulator(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["kalkulator"]


def can_use_alert(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["alert"]


def can_use_watchlist(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["watchlist"]


def can_receive_broadcast(user_id: int) -> bool:
    return PLAN_FEATURES[get_effective_plan(user_id)]["broadcast"]


def get_pro_users() -> list[dict]:
    """Return semua user Pro aktif — untuk auto broadcast.

    Gabungan: (a) user DB dengan plan='pro' aktif + (b) admin yang
    effective-pro via ADMIN_IDS (walau DB plan=free). Tanpa (b), admin ga
    pernah dapat broadcast otomatis walau ADMIN_IDS include ID mereka.
    """
    init_db()
    today = date.today().isoformat()
    by_uid: dict[int, dict] = {}

    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM users WHERE plan='pro' AND (expire_date IS NULL OR expire_date >= ?)",
            (today,)
        ).fetchall()
        for r in rows:
            d = dict(r)
            by_uid[d["user_id"]] = d

    # Admin punya effective plan pro via get_effective_plan — harus include di sini
    try:
        from telegram_bot.config import ADMIN_IDS
        for admin_id in ADMIN_IDS:
            if admin_id in by_uid:
                continue
            u = get_user(admin_id)
            if u:
                u["plan"] = "pro"  # virtual pro buat konsistensi
                by_uid[admin_id] = u
            else:
                by_uid[admin_id] = {
                    "user_id":      admin_id,
                    "username":     "",
                    "plan":         "pro",
                    "expire_date":  None,
                    "signal_count": 0,
                }
    except Exception:
        pass  # kalau ADMIN_IDS ga bisa diload (mis. test env), skip

    return list(by_uid.values())


# ── Admin helpers ─────────────────────────────────────────────────────────────
def get_all_users() -> list[dict]:
    """Return semua user — untuk admin /listusers."""
    init_db()
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM users ORDER BY plan DESC, created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_stats() -> dict:
    """Return statistik subscriber."""
    init_db()
    with _get_conn() as conn:
        total   = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        free_n  = conn.execute("SELECT COUNT(*) FROM users WHERE plan='free'").fetchone()[0]
        starter = conn.execute("SELECT COUNT(*) FROM users WHERE plan='starter'").fetchone()[0]
        pro     = conn.execute("SELECT COUNT(*) FROM users WHERE plan='pro'").fetchone()[0]
    return {"total": total, "free": free_n, "starter": starter, "pro": pro}
