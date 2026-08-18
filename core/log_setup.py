"""core.log_setup — Console + rotating file logger.

File: data/logs/bot.log, daily rotation, keep 7 hari.
Respects SIGNALBOT_DATA_DIR env var via core.paths.data_dir().

Replace `logging.basicConfig(...)` di main.py dengan call ke setup_logging().
"""
import logging
import logging.handlers

from core.paths import data_dir


_LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logger: console + daily-rotating file.

    Idempotent — safe to call multiple times (clears existing handlers).
    Suppress noisy 3rd-party loggers (httpx, apscheduler, telegram.ext).
    """
    log_dir = data_dir() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(_LOG_FORMAT)
    root = logging.getLogger()
    root.setLevel(level)

    # Clear leftovers (basicConfig dari module imports lain, dll)
    for h in list(root.handlers):
        root.removeHandler(h)

    # Console — Railway captures stdout
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console.setLevel(level)
    root.addHandler(console)

    # Rotating file — 1 file/hari, retain 7 hari
    file_h = logging.handlers.TimedRotatingFileHandler(
        filename=str(log_dir / "bot.log"),
        when="midnight",
        interval=1,
        backupCount=7,
        encoding="utf-8",
    )
    file_h.setFormatter(fmt)
    file_h.setLevel(level)
    root.addHandler(file_h)

    # Suppress chatty 3rd-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.getLogger("telegram.ext").setLevel(logging.WARNING)
