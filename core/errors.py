"""core.errors — In-memory error counter per command.

Tracks exception counts per command per recent window (default 1 jam).
Tujuannya: visibility ke crash trends tanpa parse log file. Backed by
deque dengan TTL drop, no DB.

Dipakai dari telegram_bot.main.error_handler:
    from core.errors import record_error
    record_error(cmd_name, exception)

Owner inspect via /errstats handler.
"""
import threading
import time
from collections import defaultdict, deque

# Per-command deque of (timestamp, exception_class_name, message[:100])
_errors: dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))
_lock = threading.Lock()


def record_error(cmd: str, exc: BaseException) -> None:
    """Record one error event for a command."""
    cmd = cmd or "unknown"
    msg = str(exc)[:100] if exc else ""
    with _lock:
        _errors[cmd].append((time.time(), type(exc).__name__, msg))


def error_stats(hours: int = 1) -> dict:
    """Return dict of {cmd: {total, by_class, last_msg, last_ts}}.

    Hanya error dalam `hours` terakhir yang dihitung. Empty dict kalau
    tidak ada error.
    """
    cutoff = time.time() - hours * 3600
    result: dict = {}
    with _lock:
        for cmd, entries in _errors.items():
            recent = [e for e in entries if e[0] >= cutoff]
            if not recent:
                continue
            by_class: dict[str, int] = {}
            for _ts, cls, _msg in recent:
                by_class[cls] = by_class.get(cls, 0) + 1
            result[cmd] = {
                "total":    len(recent),
                "by_class": by_class,
                "last_msg": recent[-1][2],
                "last_ts":  recent[-1][0],
            }
    return result


def clear_errors() -> None:
    """Wipe all recorded errors. Untuk testing atau force reset."""
    with _lock:
        _errors.clear()


def total_recent(hours: int = 1) -> int:
    """Quick total error count across all commands in window."""
    cutoff = time.time() - hours * 3600
    n = 0
    with _lock:
        for entries in _errors.values():
            n += sum(1 for e in entries if e[0] >= cutoff)
    return n
