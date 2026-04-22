"""core.prefs — Simple key-value store per user.

Buat default chart period, default risk%, dll. Key-value string, dengan
helper cast ke int/float/bool.
"""
import sqlite3
from typing import Any

from core.migrations import run_migrations
from core.paths import db_path

DB_PATH = db_path("prefs.db")


def _v1(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_prefs (
            user_id INTEGER NOT NULL,
            key     TEXT NOT NULL,
            value   TEXT NOT NULL,
            PRIMARY KEY (user_id, key)
        )
    """)


run_migrations(DB_PATH, [(1, "initial_prefs", _v1)])


# ── Defaults — fallback kalau user belum set ──────────────────────────────────
DEFAULTS: dict[str, Any] = {
    "chart_period":   "3mo",      # /chart default
    "risk_pct":       2.0,        # /sizing default risk
    "modal":          10_000_000, # /sizing default modal
    "scan_filter":    "semua",    # /scan default
    "backtest_period":"2y",       # /backtest default
    "buy_fee":        0.15,       # % fee beli (broker commission + levy)
    "sell_fee":       0.15,       # % fee jual (broker commission + levy + pajak)
}


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_pref(user_id: int, key: str, default: Any = None) -> Any:
    """Return raw string value, or default jika ga ada."""
    if default is None and key in DEFAULTS:
        default = DEFAULTS[key]
    with _conn() as conn:
        row = conn.execute(
            "SELECT value FROM user_prefs WHERE user_id=? AND key=?",
            (user_id, key)
        ).fetchone()
    if row is None:
        return default
    raw = row["value"]
    # Smart cast berdasarkan type default
    if isinstance(default, bool):
        return raw.lower() in ("1", "true", "yes", "on")
    if isinstance(default, int):
        try: return int(float(raw))
        except ValueError: return default
    if isinstance(default, float):
        try: return float(raw)
        except ValueError: return default
    return raw


def set_pref(user_id: int, key: str, value: Any):
    with _conn() as conn:
        conn.execute(
            """INSERT INTO user_prefs (user_id, key, value) VALUES (?, ?, ?)
               ON CONFLICT(user_id, key) DO UPDATE SET value=excluded.value""",
            (user_id, key, str(value))
        )


def all_prefs(user_id: int) -> dict[str, Any]:
    """Return merged dict: defaults + user overrides."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT key, value FROM user_prefs WHERE user_id=?",
            (user_id,)
        ).fetchall()
    result = dict(DEFAULTS)
    for r in rows:
        k = r["key"]
        if k in DEFAULTS:
            result[k] = get_pref(user_id, k)  # with cast
        else:
            result[k] = r["value"]
    return result


def delete_pref(user_id: int, key: str) -> bool:
    with _conn() as conn:
        cur = conn.execute(
            "DELETE FROM user_prefs WHERE user_id=? AND key=?",
            (user_id, key)
        )
        return cur.rowcount > 0


def reset_prefs(user_id: int) -> int:
    with _conn() as conn:
        cur = conn.execute("DELETE FROM user_prefs WHERE user_id=?", (user_id,))
        return cur.rowcount
