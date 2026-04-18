"""telegram_bot.broadcast — Auto Swing Broadcast untuk user Pro

Scan 60 saham watchlist setiap 15 menit saat jam bursa (09:00–16:00 WIB Mon-Fri).
Kalau ada swing setup terdeteksi (quality ≥ 65), kirim ke semua user Pro.

Dijalankan sebagai APScheduler job dari main.py.
"""
import logging
import asyncio
from datetime import datetime

import pytz
from telegram import Bot
from telegram.constants import ParseMode
from telegram.error import TelegramError

from core.config import WATCHLIST_FLAT, WIB
from core.signal_engine import generate_signal
from core import saas
from telegram_bot.formatting import esc, fmt_rupiah, fmt_pct

logger = logging.getLogger(__name__)

# Minimum quality untuk broadcast — jangan terlalu noise
BROADCAST_MIN_QUALITY = 65

# Tracking setup yang sudah di-broadcast hari ini (supaya tidak kirim ulang)
_broadcast_sent_today: dict[str, str] = {}   # {code: setup_type}
_last_reset_date: str = ""


def _reset_if_new_day():
    global _broadcast_sent_today, _last_reset_date
    today = datetime.now(WIB).strftime("%Y-%m-%d")
    if today != _last_reset_date:
        _broadcast_sent_today = {}
        _last_reset_date = today


def _is_market_hours() -> bool:
    """True jika sekarang jam bursa IDX (09:00–16:00 WIB, Senin–Jumat)."""
    now = datetime.now(WIB)
    if now.weekday() >= 5:  # Sabtu/Minggu
        return False
    return 9 <= now.hour < 16


def _format_broadcast(code: str, r: dict) -> str | None:
    """Format pesan broadcast swing setup. Return None jika tidak ada setup."""
    setup       = r.get("swing_setup")
    swing_build = r.get("swing_build")

    if not setup:
        return None

    quality = setup.get("quality", 0)
    if quality < BROADCAST_MIN_QUALITY:
        return None

    setup_name = setup.get("setup_type", "").replace("_", " ").title()
    direction  = setup.get("direction", "")
    _holding   = setup.get("holding_days", "?")
    holding_str = f"{_holding[0]}–{_holding[1]}" if isinstance(_holding, tuple) else str(_holding)
    dir_emoji  = "🟢" if direction == "bullish" else "🔴"

    sltp  = swing_build.get("sltp", {}) if swing_build else {}
    entry = sltp.get("entry") or setup.get("entry", 0)
    sl    = sltp.get("sl", 0)
    tp1   = sltp.get("tp1", 0)
    rr    = sltp.get("rr", "?")
    price = r.get("price", 0)

    now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

    lines = [
        f"🔔 *Swing Alert — {esc(code)}*",
        f"_{esc(now_str)}_",
        "",
        f"{dir_emoji} *{esc(setup_name)}* \\| Quality: {quality}/100",
        f"💰 Harga: Rp {fmt_rupiah(price)}",
        "",
    ]

    if entry:
        lines.append(f"🎯 Entry: Rp {fmt_rupiah(entry)}")
    if sl:
        sl_pct = (entry - sl) / entry * 100 if entry else 0
        lines.append(f"🛑 SL: Rp {fmt_rupiah(sl)} \\({fmt_pct(-sl_pct)}\\)")
    if tp1:
        tp1_pct = (tp1 - entry) / entry * 100 if entry else 0
        lines.append(f"✅ TP1: Rp {fmt_rupiah(tp1)} \\(\\+{esc(f'{tp1_pct:.1f}')}%\\)")
    if rr:
        lines.append(f"⚖️ R:R 1:{esc(str(rr))}")

    lines.append(f"⏱ Holding: {esc(holding_str)} hari")
    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")
    lines.append("_Gunakan /swing untuk analisis lengkap\\._")

    return "\n".join(lines)


async def run_swing_broadcast(context):
    """
    Job utama broadcast. Dipanggil oleh PTB JobQueue setiap 15 menit.
    1. Cek jam bursa
    2. Ambil user Pro aktif
    3. Scan watchlist — cari swing setup quality ≥ 65
    4. Kirim ke semua user Pro (skip yang sudah dikirim hari ini)
    """
    if not _is_market_hours():
        return

    _reset_if_new_day()

    pro_users = saas.get_pro_users()
    if not pro_users:
        return  # Tidak ada user Pro — skip scan

    bot  = context.bot
    loop = asyncio.get_event_loop()
    logger.info(f"[BROADCAST] Scanning {len(WATCHLIST_FLAT)} saham untuk {len(pro_users)} user Pro...")

    alerts_sent = 0

    for code in WATCHLIST_FLAT:
        # Skip kalau sudah broadcast setup yang sama hari ini
        if code in _broadcast_sent_today:
            continue

        try:
            r = await loop.run_in_executor(None, generate_signal, code)
        except Exception:
            continue

        if r is None:
            continue

        msg = _format_broadcast(code, r)
        if msg is None:
            continue

        # Setup lolos — kirim ke semua user Pro
        setup_type = (r.get("swing_setup") or {}).get("setup_type", "")
        _broadcast_sent_today[code] = setup_type

        for user in pro_users:
            uid = user.get("user_id")
            if not uid:
                continue
            try:
                await bot.send_message(
                    chat_id=uid,
                    text=msg,
                    parse_mode=ParseMode.MARKDOWN_V2,
                )
                alerts_sent += 1
                await asyncio.sleep(0.05)  # Rate limit Telegram: 30 msg/detik
            except TelegramError as e:
                logger.warning(f"[BROADCAST] Gagal kirim ke {uid}: {e}")
            except Exception as e:
                logger.error(f"[BROADCAST] Error kirim ke {uid}: {e}")

    if alerts_sent > 0:
        logger.info(f"[BROADCAST] Selesai — {alerts_sent} alert terkirim")
