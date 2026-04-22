"""telegram_bot.handlers.market — /regime, /scan

Handler market-wide dan screener.
"""
import asyncio
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.market import get_market_regime
from core.signal_engine import generate_signal
from core.config import WATCHLIST, WATCHLIST_FLAT
from core.cache import cached_signal, cached_regime
from core import saas

from telegram_bot.formatting import (
    format_regime, format_scan_results, esc,
)
from telegram_bot.keyboards import scan_sektor_keyboard, upgrade_keyboard


# ═══════════════════════════════════════════════════════════════════════════════
# /regime
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_regime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send market regime info."""
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        r = await loop.run_in_executor(None, cached_regime)
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if r is None:
        await update.message.reply_text(
            "❌ Data regime tidak tersedia\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    msg = format_regime(r)

    # Add EIDO flags kalau ada
    eido_flags = r.get("eido_flags", [])
    if eido_flags:
        msg += "\n\n*🌅 EIDO Overnight:*"
        for flag in eido_flags:
            msg += f"\n  • {esc(flag)}"

    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=scan_sektor_keyboard(),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /scan [sektor]
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Scan watchlist — jika tanpa arg, tampilkan tombol pilih sektor."""
    args = context.args
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not args:
        await update.message.reply_text(
            "*🔍 Scan Saham*\n\nPilih sektor untuk scan:",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=scan_sektor_keyboard(),
        )
        return

    sektor_input = " ".join(args).lower().strip()

    # Block scan semua untuk Free user
    if sektor_input in ("all", "semua") and not saas.can_scan_all(uid):
        await update.message.reply_text(
            "🔒 *Scan semua sektor* tersedia mulai paket *Starter*\\.\n\n"
            "Paket Free bisa scan *per sektor* \\(contoh: `/scan perbankan`\\)\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    await _do_scan(update.message, sektor_input)


async def callback_scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle scan sektor button click."""
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0
    saas.ensure_user(uid, getattr(query.from_user, "username", "") or "")

    parts  = query.data.split(":", 1)
    sektor = parts[1] if len(parts) > 1 else "all"

    # Block "semua/all" untuk Free user
    if sektor.lower() in ("all", "semua") and not saas.can_scan_all(uid):
        await query.answer("🔒 Scan semua sektor untuk Starter+. Ketik /upgrade", show_alert=True)
        return

    await query.answer("Scanning...")
    await _do_scan(query.message, sektor, is_callback=True)


async def _do_scan(message, sektor_input: str, is_callback: bool = False):
    """Execute scan — logic inti."""
    # Map input ke sector codes
    sektor_input_lower = sektor_input.lower().strip()
    if sektor_input_lower in ("all", "semua", ""):
        codes = WATCHLIST_FLAT
        label = "Semua Saham"
    else:
        # Cari sektor yang match
        codes = None
        label = None
        for sektor_name, sektor_codes in WATCHLIST.items():
            if sektor_input_lower in sektor_name.lower():
                codes = sektor_codes
                label = sektor_name
                break

        if codes is None:
            await message.reply_text(
                f"❓ Sektor *{esc(sektor_input)}* tidak ditemukan\\.\n\nPilih dari daftar di bawah:",
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=scan_sektor_keyboard(),
            )
            return

    await message.chat.send_action("typing")
    info_msg = await message.reply_text(
        f"🔄 Scanning *{esc(label)}* \\({len(codes)} saham\\)\\.\\.\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    loop = asyncio.get_event_loop()

    # Run signals in parallel
    async def analyze_one(code):
        try:
            return await loop.run_in_executor(None, cached_signal, code)
        except Exception:
            return None

    tasks = [analyze_one(code) for code in codes]
    results = await asyncio.gather(*tasks)
    results = [r for r in results if r is not None]

    if not results:
        await info_msg.edit_text(
            f"❌ Tidak ada data untuk sektor *{esc(label)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    msg = format_scan_results(results, sektor=label)
    await info_msg.edit_text(msg, parse_mode=ParseMode.MARKDOWN_V2, reply_markup=scan_sektor_keyboard())
