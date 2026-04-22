"""telegram_bot.broadcast — Auto Swing Broadcast untuk user Pro

Scan 60 saham watchlist setiap 15 menit saat jam bursa (09:00–16:00 WIB Mon-Fri).
Kalau ada swing setup terdeteksi (quality ≥ 65), kirim ke semua user Pro.

Dijalankan sebagai APScheduler job dari main.py.
"""
import logging
import asyncio
from datetime import datetime

import pytz
from telegram import Bot, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from core.config import WATCHLIST_FLAT, WIB
from core.signal_engine import generate_signal
from core import saas
from core import alerts as alerts_db
from core import watchlist as wl
from telegram_bot.formatting import esc, fmt_rupiah, fmt_pct

logger = logging.getLogger(__name__)

# Minimum quality untuk broadcast — jangan terlalu noise
BROADCAST_MIN_QUALITY = 65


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


def _explain_keyboard(code: str) -> InlineKeyboardMarkup:
    """Tombol 'Jelasin kenapa' untuk trigger narrated explanation via Qwen 3B."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🤔 Jelasin kenapa", callback_data=f"swex:{code}"),
        InlineKeyboardButton("📊 Swing",          callback_data=f"swing:{code}"),
    ]])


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

    # Cleanup log broadcast yg udah lewat 3 hari
    try:
        alerts_db.broadcast_cleanup_old(keep_days=3)
    except Exception as e:
        logger.warning(f"[BROADCAST] cleanup_old gagal: {e}")

    today = datetime.now(WIB).strftime("%Y-%m-%d")

    try:
        pro_users = saas.get_pro_users()
    except Exception as e:
        logger.error(f"[BROADCAST] Error fetching Pro users: {e}")
        return
    if not pro_users:
        return  # Tidak ada user Pro — skip scan

    bot  = context.bot
    loop = asyncio.get_event_loop()

    # Scan union: WATCHLIST default + semua saham personal dari semua Pro user
    all_codes = sorted(wl.get_all_active_codes())
    default_codes = set(WATCHLIST_FLAT)

    # Precompute effective codes per user (default ∪ personal)
    user_effective: dict[int, set[str]] = {}
    for u in pro_users:
        u_id = u.get("user_id")
        if u_id:
            user_effective[u_id] = set(default_codes) | wl.get_personal_codes(u_id)

    logger.info(
        f"[BROADCAST] Scan {len(all_codes)} saham "
        f"(default {len(default_codes)} + personal {len(all_codes) - len(default_codes)}) "
        f"untuk {len(pro_users)} user Pro..."
    )

    alerts_sent = 0

    for code in all_codes:
        try:
            r = await loop.run_in_executor(None, generate_signal, code)
        except Exception:
            continue

        if r is None:
            continue

        msg = _format_broadcast(code, r)
        if msg is None:
            continue

        # Skip kalau setup ini udah di-broadcast hari ini (persisten di DB)
        setup_type = (r.get("swing_setup") or {}).get("setup_type", "")
        if alerts_db.broadcast_already_sent(today, code, setup_type):
            continue

        # Mark sent SEBELUM kirim — kalau bot crash di tengah loop, restart
        # ga akan double-broadcast saham ini
        alerts_db.broadcast_mark_sent(today, code, setup_type)

        for user in pro_users:
            u_id = user.get("user_id")
            if not u_id:
                continue
            # Filter: cuma kirim kalau code masuk di effective watchlist user ini
            if code not in user_effective.get(u_id, default_codes):
                continue
            try:
                await bot.send_message(
                    chat_id=u_id,
                    text=msg,
                    parse_mode=ParseMode.MARKDOWN_V2,
                    reply_markup=_explain_keyboard(code),
                )
                alerts_sent += 1
                await asyncio.sleep(0.05)  # Rate limit Telegram: 30 msg/detik
            except TelegramError as e:
                logger.warning(f"[BROADCAST] Gagal kirim ke {u_id}: {e}")
            except Exception as e:
                logger.error(f"[BROADCAST] Error kirim ke {u_id}: {e}")

    if alerts_sent > 0:
        logger.info(f"[BROADCAST] Selesai — {alerts_sent} alert terkirim")


async def callback_swex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Callback `swex:CODE` — narated explanation swing setup via Qwen 3B lokal."""
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0

    if not saas.can_use_swing(uid):
        await query.answer("🔒 Fitur ini untuk Starter+", show_alert=True)
        return

    await query.answer("Mikir dulu…")

    try:
        code = query.data.split(":", 1)[1].strip().upper()
    except Exception:
        return

    try:
        await query.message.chat.send_action("typing")
    except Exception:
        pass

    loop = asyncio.get_event_loop()
    try:
        r = await loop.run_in_executor(None, generate_signal, code)
    except Exception as e:
        logger.error(f"[SWEX] generate_signal({code}) gagal: {e}")
        await query.message.reply_text(
            f"❌ Gagal ambil data {code}. Coba lagi.",
            parse_mode=ParseMode.HTML,
        )
        return

    if r is None:
        await query.message.reply_text(
            f"❌ Data {code} tidak tersedia.",
            parse_mode=ParseMode.HTML,
        )
        return

    setup = r.get("swing_setup") or {}

    from ai.swing_explainer import explain_swing_setup
    try:
        text = await loop.run_in_executor(None, explain_swing_setup, code, setup, r)
    except Exception as e:
        logger.error(f"[SWEX] explainer gagal: {e}")
        text = f"❌ Error generate narasi: {str(e)[:150]}"

    try:
        await query.message.reply_text(text, parse_mode=ParseMode.HTML)
    except Exception:
        # Kalau HTML gagal parse, kirim plain
        import re as _re
        plain = _re.sub(r"<[^>]+>", "", text)
        await query.message.reply_text(plain[:4000])
