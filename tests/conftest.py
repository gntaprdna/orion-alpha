"""Pytest config — isolate test DB from production data."""
import os
import sys
import tempfile
from pathlib import Path

# ── CRITICAL: set data dir BEFORE importing any core.* module ─────────────────
# Bikin fresh temp dir per session supaya ga pollute prod DB (`data/*.db`).
# Modul-modul di bawah ini baca env var saat first import.
_TEST_DATA_DIR = Path(tempfile.gettempdir()) / "signalbot_test_data"
_TEST_DATA_DIR.mkdir(parents=True, exist_ok=True)
os.environ["SIGNALBOT_DATA_DIR"] = str(_TEST_DATA_DIR)

# Add project root to sys.path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
