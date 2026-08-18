"""core.paths — Single source of truth for data paths.

Semua module DB pakai `data_dir()` supaya bisa di-override via env var
`SIGNALBOT_DATA_DIR` (dipakai di test untuk isolasi).

Contoh:
    # Production (default): data/portfolio.db
    # Test (conftest.py): /tmp/signalbot_test_data/portfolio.db
"""
import os
import sqlite3
from pathlib import Path

_DEFAULT = Path(__file__).parent.parent / "data"


def data_dir() -> Path:
    """Return root data directory. Respect SIGNALBOT_DATA_DIR env var."""
    raw = os.getenv("SIGNALBOT_DATA_DIR", "").strip()
    if raw:
        p = Path(raw)
    else:
        p = _DEFAULT
    p.mkdir(parents=True, exist_ok=True)
    return p


def db_path(filename: str) -> Path:
    """Return path ke file DB dalam data_dir."""
    return data_dir() / filename


def open_db(path, row_factory=sqlite3.Row, timeout: float = 10.0) -> sqlite3.Connection:
    """Open SQLite connection dengan WAL + busy_timeout untuk konkurensi.

    JobQueue alerts checker, portfolio_alert_job, dan swing broadcast semuanya
    menulis ke beberapa DB barengan tiap 15 menit. Default mode (DELETE journal,
    5s timeout) gampang trigger "database is locked". WAL ngijinin reader paralel
    sama writer; busy_timeout kasih kesempatan retry sebelum nge-error.
    """
    conn = sqlite3.connect(str(path), timeout=timeout)
    if row_factory is not None:
        conn.row_factory = row_factory
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA synchronous=NORMAL")
    except sqlite3.OperationalError:
        # Read-only filesystem atau driver lama — abaikan, koneksi tetap dipakai.
        pass
    return conn
