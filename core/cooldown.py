"""core.cooldown — Per-user command cooldown.

Mencegah single user spam expensive commands dan saturate shared resources
(yfinance rate limit, mplfinance render queue, backtest CPU).

Per-(uid, cmd) cooldown via in-memory dict — survive sampai bot restart.
Untuk persistent rate-limit kalau perlu nanti, swap dict ke SQLite.

Usage:
    from core.cooldown import check_cooldown, mark_used, cooldown_msg

    remaining = check_cooldown(uid, "signal")
    if remaining > 0:
        await update.message.reply_text(cooldown_msg(remaining, "signal"))
        return
    mark_used(uid, "signal")
    # ... handler logic ...

Owner exempt: handler bisa skip check kalau uid == OWNER_TELEGRAM_ID.
"""
import threading
import time

# (uid, cmd) → last call timestamp (epoch seconds)
_last_call: dict[tuple[int, str], float] = {}
_lock = threading.Lock()

# Per-command cooldown in seconds. Tunes balance between abuse prevention
# dan retry yang sah. Numbers based on rough cost:
#   - quick fetch (signal/fa): 3-5s
#   - heavier per-stock work (chart/swing/share): 5-10s
#   - multi-stock scan (fascan/fascreen): 10-15s
#   - heavy backtest replay: 30-60s
COOLDOWNS = {
    "signal":   3,
    "swing":    5,
    "chart":    8,
    "fa":       5,
    "fascan":   10,
    "fascreen": 15,
    "backtest": 30,
    "wfbt":     60,
    "share":    8,
    "mtf":      5,
    "scan":     10,
}

# Periodic cleanup threshold — drop entries older than 1 hour kalau dict
# tumbuh > THRESHOLD entries.
_CLEANUP_THRESHOLD = 1000
_CLEANUP_AGE_SEC   = 3600


def check_cooldown(uid: int, cmd: str) -> int:
    """Return seconds remaining sebelum user bisa re-run command.

    0 = OK to proceed. > 0 = block, beri info ke user via cooldown_msg().
    """
    cd = COOLDOWNS.get(cmd, 0)
    if cd == 0:
        return 0
    with _lock:
        last = _last_call.get((uid, cmd), 0)
    elapsed = time.time() - last
    if elapsed >= cd:
        return 0
    return int(cd - elapsed) + 1


def mark_used(uid: int, cmd: str) -> None:
    """Record that user just ran this command. Panggil setelah pre-check
    cooldown lulus, sebelum eksekusi (anti TOCTOU race) atau sesudah —
    tergantung apakah mau count attempts atau completions."""
    with _lock:
        _last_call[(uid, cmd)] = time.time()
        if len(_last_call) > _CLEANUP_THRESHOLD:
            now = time.time()
            stale = [k for k, t in _last_call.items() if now - t > _CLEANUP_AGE_SEC]
            for k in stale:
                _last_call.pop(k, None)


def cooldown_msg(remaining: int, cmd: str) -> str:
    """Friendly Indonesian message untuk cooldown wait. Plain text — caller
    bisa pasang parse_mode bebas atau biarin auto."""
    return (
        f"⏳ Tunggu {remaining} detik lagi untuk pakai /{cmd}.\n"
        f"Cooldown anti-spam — protect shared resources untuk semua user."
    )


def cooldown_stats() -> dict:
    """Snapshot untuk monitoring — total entries, top users."""
    with _lock:
        total = len(_last_call)
        per_user: dict[int, int] = {}
        for (uid, _), _ in _last_call.items():
            per_user[uid] = per_user.get(uid, 0) + 1
    top = sorted(per_user.items(), key=lambda kv: -kv[1])[:5]
    return {"total_entries": total, "top_users": top}
