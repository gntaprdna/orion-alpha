"""core.migrations — Lightweight DB versioning.

Setiap SQLite file punya tabel schema_version (user_version PRAGMA).
Saat startup, register_migrations(db_path, migrations) dijalankan;
tiap migration adalah closure yang dipanggil sekali jika versi DB < version_id.

Tidak sekompleks Alembic, tapi cukup untuk multi-environment + incremental
ALTER TABLE tanpa manual intervention.
"""
import logging
import sqlite3
from collections.abc import Callable
from pathlib import Path
from typing import Union

logger = logging.getLogger(__name__)

# Migration = (version_id: int, name: str, fn: Callable[[sqlite3.Connection], None])
Migration = tuple[int, str, Callable[[sqlite3.Connection], None]]


def _get_version(conn: sqlite3.Connection) -> int:
    """Baca PRAGMA user_version — built-in SQLite, ga perlu tabel tambahan."""
    cur = conn.execute("PRAGMA user_version")
    row = cur.fetchone()
    return int(row[0]) if row else 0


def _set_version(conn: sqlite3.Connection, version: int):
    conn.execute(f"PRAGMA user_version = {int(version)}")


def run_migrations(db_path: Union[str, Path], migrations: list[Migration]):
    """Apply semua migration yg version_id > current.

    Args:
        db_path: path ke SQLite file
        migrations: list of (version_id, name, fn) — harus strict increasing
    """
    p = Path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # Lazy import to avoid circular dep (paths -> sqlite3 stdlib only).
    from core.paths import open_db
    with open_db(p, row_factory=None) as conn:
        current = _get_version(conn)
        applied = 0
        for version_id, name, fn in sorted(migrations, key=lambda m: m[0]):
            if version_id <= current:
                continue
            try:
                logger.info(f"[migrate {p.name}] apply v{version_id}: {name}")
                fn(conn)
                _set_version(conn, version_id)
                conn.commit()
                applied += 1
            except Exception as e:
                logger.error(f"[migrate {p.name}] v{version_id} ({name}) gagal: {e}")
                raise
        if applied == 0:
            logger.debug(f"[migrate {p.name}] up-to-date (v{current})")
        else:
            logger.info(f"[migrate {p.name}] applied {applied} migrations → v{_get_version(conn)}")


def get_version(db_path: Union[str, Path]) -> int:
    """Helper untuk cek versi dari luar."""
    p = Path(db_path)
    if not p.exists():
        return 0
    from core.paths import open_db
    with open_db(p, row_factory=None) as conn:
        return _get_version(conn)
