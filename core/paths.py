"""core.paths — Single source of truth for data paths.

Semua module DB pakai `data_dir()` supaya bisa di-override via env var
`SIGNALBOT_DATA_DIR` (dipakai di test untuk isolasi).

Contoh:
    # Production (default): data/portfolio.db
    # Test (conftest.py): /tmp/signalbot_test_data/portfolio.db
"""
import os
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
