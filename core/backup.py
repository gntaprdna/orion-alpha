"""core.backup — Auto-backup DB files.

Dipanggil di bot startup supaya snapshot DB harian tersimpan di
`data/backups/`. Retensi default 7 hari. Kalau user/test code accidentally
wipe DB, masih ada backup kemarin.
"""
import logging
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from core.config import WIB
from core.paths import data_dir

logger = logging.getLogger(__name__)

KEEP_DAYS = 7

# Database yang di-backup (harus ada di data_dir())
_DB_FILES = ["portfolio.db", "alerts.db", "prefs.db", "signals.db", "watchlist.db"]


def _backup_dir() -> Path:
    d = data_dir() / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def backup_all() -> dict[str, str]:
    """Copy semua DB aktif → backups/<db>.<YYYY-MM-DD>. Overwrite kalau sama hari.

    Return dict {filename: status} — 'ok' / 'skipped' / 'error:...'.
    """
    root   = data_dir()
    bdir   = _backup_dir()
    today  = datetime.now(WIB).strftime("%Y-%m-%d")
    result: dict[str, str] = {}

    for name in _DB_FILES:
        src = root / name
        if not src.exists() or src.stat().st_size == 0:
            result[name] = "skipped"
            continue
        dst = bdir / f"{name}.{today}"
        try:
            shutil.copy2(src, dst)
            result[name] = "ok"
        except Exception as e:
            logger.error(f"[backup] {name} gagal: {e}")
            result[name] = f"error:{e}"

    _rotate_old()

    ok = sum(1 for v in result.values() if v == "ok")
    logger.info(f"[backup] {ok}/{len(_DB_FILES)} DB backed up di {bdir}")
    return result


def _rotate_old():
    """Hapus backup yg lebih tua dari KEEP_DAYS hari."""
    cutoff = datetime.now(WIB).replace(tzinfo=None) - timedelta(days=KEEP_DAYS)
    for f in _backup_dir().glob("*.db.*"):
        try:
            # Parse tanggal dari suffix
            date_str = f.name.rsplit(".", 1)[-1]
            d = datetime.strptime(date_str, "%Y-%m-%d")
            if d < cutoff:
                f.unlink()
                logger.debug(f"[backup] rotated out {f.name}")
        except (ValueError, IndexError):
            continue
        except Exception as e:
            logger.warning(f"[backup] rotate {f.name} gagal: {e}")


def list_backups() -> list[tuple[str, int, str]]:
    """Return list of (filename, size_bytes, mtime) untuk visibility/debug."""
    out = []
    for f in sorted(_backup_dir().glob("*.db.*")):
        stat = f.stat()
        mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        out.append((f.name, stat.st_size, mtime))
    return out
