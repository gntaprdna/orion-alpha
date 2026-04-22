"""core.watchlist — Personal watchlist per user.

Each user punya watchlist pribadi yang bergabung dengan WATCHLIST default
saat scan/broadcast. Jadi user bisa tambah saham diluar 62 default.

DB: data/watchlist.db (terpisah dari alerts/portfolio biar clean scope).
"""
import sqlite3
from datetime import datetime
from typing import Iterable

from core.config import WIB, WATCHLIST_FLAT
from core.migrations import run_migrations
from core.paths import db_path

DB_PATH = db_path("watchlist.db")

MAX_CODES_PER_USER = 50  # batas sanity supaya ga abuse


def _v1_initial(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS user_watchlist (
            user_id   INTEGER NOT NULL,
            code      TEXT NOT NULL,
            note      TEXT DEFAULT '',
            added_at  TEXT NOT NULL,
            PRIMARY KEY (user_id, code)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_wl_user ON user_watchlist(user_id)")


run_migrations(DB_PATH, [(1, "initial_watchlist", _v1_initial)])


def _conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ── CRUD ──────────────────────────────────────────────────────────────────────

def add_codes(user_id: int, codes: Iterable[str], note: str = "") -> dict[str, str]:
    """Tambah satu atau lebih kode ke watchlist user.
    Return dict {code: 'added'/'exists'/'limit'}."""
    added_at = datetime.now(WIB).strftime("%Y-%m-%d %H:%M")
    result: dict[str, str] = {}
    with _conn() as conn:
        # Count current
        cur_count = conn.execute(
            "SELECT COUNT(*) AS n FROM user_watchlist WHERE user_id=?", (user_id,)
        ).fetchone()["n"]

        for raw in codes:
            code = raw.upper().strip()
            if not code or not code.isalnum():
                result[raw] = "invalid"
                continue
            if cur_count >= MAX_CODES_PER_USER:
                result[code] = "limit"
                continue
            try:
                conn.execute(
                    """INSERT INTO user_watchlist (user_id, code, note, added_at)
                       VALUES (?, ?, ?, ?)""",
                    (user_id, code, note, added_at)
                )
                result[code] = "added"
                cur_count += 1
            except sqlite3.IntegrityError:
                result[code] = "exists"
    return result


def remove_code(user_id: int, code: str) -> bool:
    with _conn() as conn:
        cur = conn.execute(
            "DELETE FROM user_watchlist WHERE user_id=? AND code=?",
            (user_id, code.upper().strip())
        )
        return cur.rowcount > 0


def list_codes(user_id: int) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            """SELECT code, note, added_at FROM user_watchlist
               WHERE user_id=? ORDER BY code""",
            (user_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def clear_user(user_id: int) -> int:
    with _conn() as conn:
        cur = conn.execute("DELETE FROM user_watchlist WHERE user_id=?", (user_id,))
        return cur.rowcount


def count_codes(user_id: int) -> int:
    with _conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM user_watchlist WHERE user_id=?", (user_id,)
        ).fetchone()
    return row["n"] if row else 0


# ── Effective codes (default ∪ personal) ──────────────────────────────────────

def get_personal_codes(user_id: int) -> set[str]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT code FROM user_watchlist WHERE user_id=?", (user_id,)
        ).fetchall()
    return {r["code"] for r in rows}


def get_effective_codes(user_id: int) -> list[str]:
    """Gabungan WATCHLIST default + personal — dipakai saat scan untuk user ini."""
    codes = set(WATCHLIST_FLAT) | get_personal_codes(user_id)
    return sorted(codes)


def get_all_active_codes() -> set[str]:
    """Union dari WATCHLIST default + semua kode personal dari semua user.
    Dipakai broadcast supaya cukup scan sekali buat semua user."""
    codes = set(WATCHLIST_FLAT)
    with _conn() as conn:
        rows = conn.execute("SELECT DISTINCT code FROM user_watchlist").fetchall()
    codes.update(r["code"] for r in rows)
    return codes


def get_users_watching(code: str) -> set[int]:
    """Return set of user_id yang punya `code` di personal watchlist mereka.
    Return set kosong kalau ga ada — jangan bingung: default WATCHLIST sudah
    dipantau semua Pro user, ini spesifik ke yg DI LUAR default."""
    with _conn() as conn:
        rows = conn.execute(
            "SELECT user_id FROM user_watchlist WHERE code=?", (code.upper(),)
        ).fetchall()
    return {r["user_id"] for r in rows}
