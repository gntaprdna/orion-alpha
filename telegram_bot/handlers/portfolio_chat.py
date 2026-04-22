"""telegram_bot.handlers.portfolio_chat — Portfolio AI handler (owner only)."""
import asyncio
import logging
import re
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from telegram_bot.config import OWNER_TELEGRAM_ID

logger = logging.getLogger(__name__)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return user is not None and user.id == OWNER_TELEGRAM_ID


def _portfolio_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard utama mode portfolio."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 Portofolio", callback_data="pf:summary"),
            InlineKeyboardButton("📋 Riwayat",    callback_data="pf:history"),
        ],
        [
            InlineKeyboardButton("➕ Cara Beli",  callback_data="pf:help_beli"),
            InlineKeyboardButton("✖️ Cara Tutup", callback_data="pf:help_tutup"),
        ],
        [
            InlineKeyboardButton("📤 Export XLSX", callback_data="pf:export"),
            InlineKeyboardButton("🔄 Reset chat",  callback_data="pf:reset"),
        ],
    ])


def _result_keyboard() -> InlineKeyboardMarkup:
    """Tombol ringkas buat refresh / balik ke menu setelah lihat hasil."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔄 Refresh", callback_data="pf:summary"),
        InlineKeyboardButton("📋 Riwayat", callback_data="pf:history"),
        InlineKeyboardButton("← Menu",     callback_data="pf:menu"),
    ]])


_WELCOME_MSG = (
    "📊 <b>Mode: Portfolio Agent</b>\n\n"
    "Pakai tombol di bawah, atau ketik langsung:\n\n"
    "• <code>beli BBCA 10 lot 9400</code>\n"
    "• <code>tutup BBCA di 9700</code>\n"
    "• <code>portofolio</code> / <code>riwayat</code>\n\n"
    "<i>Data tersimpan lokal di SQLite. Owner only.</i>"
)


async def cmd_portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/portfolio — Switch ke mode Portfolio AI."""
    if not _is_owner(update):
        return

    uid = update.effective_user.id
    from telegram_bot.handlers.ai_chat import set_mode
    set_mode(uid, "portfolio")

    await update.message.reply_text(
        _WELCOME_MSG,
        parse_mode=ParseMode.HTML,
        reply_markup=_portfolio_keyboard(),
    )


# ─── Callback handler ─────────────────────────────────────────────────────────

_HELP_BELI = (
    "➕ <b>Cara Catat Posisi Beli</b>\n\n"
    "Format dasar:\n"
    "<code>beli KODE JUMLAH lot HARGA</code>\n\n"
    "Dengan SL/TP:\n"
    "<code>beli BBCA 10 lot 9400 sl 9200 tp1 9700</code>\n\n"
    "Trade lampau (tambah tanggal):\n"
    "<code>beli BBCA 10 lot 9400 tgl 15 april 2026</code>\n"
    "<code>beli TLKM 5 lot 3200 tgl 2026-04-10</code>\n\n"
    "Dengan catatan:\n"
    "<code>beli GOTO 50 lot 120 catatan pullback entry</code>"
)

_HELP_TUTUP = (
    "✖️ <b>Cara Tutup Posisi</b>\n\n"
    "Format dasar:\n"
    "<code>tutup KODE di HARGA</code>\n\n"
    "Pakai ID (kalau ada beberapa posisi sama kode):\n"
    "<code>tutup #3 di 9700</code>\n\n"
    "Dengan tanggal keluar:\n"
    "<code>tutup BBCA di 9700 tgl 20 april 2026</code>\n\n"
    "<b>Tips:</b> ketik <code>posisi BBCA</code> dulu untuk lihat ID posisi-posisi BBCA."
)


async def callback_portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback tombol mode portfolio."""
    query = update.callback_query
    if not _is_owner(update):
        await query.answer("🔒 Owner only.", show_alert=True)
        return

    await query.answer()
    action = query.data.split(":", 1)[1]

    # ── Menu utama ──
    if action == "menu":
        await query.edit_message_text(
            _WELCOME_MSG,
            parse_mode=ParseMode.HTML,
            reply_markup=_portfolio_keyboard(),
        )
        return

    # ── Portofolio summary ──
    if action == "summary":
        loop = asyncio.get_event_loop()
        from ai.portfolio_agent import get_portfolio_summary
        try:
            result = await loop.run_in_executor(None, get_portfolio_summary)
        except Exception as e:
            result = f"❌ Error: {str(e)[:200]}"
        await _safe_edit(query, result, _result_keyboard())
        return

    # ── Riwayat trade ──
    if action == "history":
        loop = asyncio.get_event_loop()
        from ai.portfolio_agent import get_trade_history
        try:
            result = await loop.run_in_executor(None, get_trade_history)
        except Exception as e:
            result = f"❌ Error: {str(e)[:200]}"
        await _safe_edit(query, result, _result_keyboard())
        return

    # ── Cara Beli ──
    if action == "help_beli":
        await query.edit_message_text(
            _HELP_BELI,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="pf:menu"),
            ]]),
        )
        return

    # ── Cara Tutup ──
    if action == "help_tutup":
        await query.edit_message_text(
            _HELP_TUTUP,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="pf:menu"),
            ]]),
        )
        return

    # ── Export (trigger /export handler) ──
    if action == "export":
        from telegram_bot.handlers.export import cmd_export
        # Telegram callback ga punya update.message — kirim sebagai pesan baru ke chat
        class _FakeUpdate:
            effective_user = query.from_user
            message = query.message
        await cmd_export(_FakeUpdate(), context)
        return

    # ── Reset portfolio chat ──
    if action == "reset":
        from ai.portfolio_agent import clear_history
        clear_history(query.from_user.id)
        await query.edit_message_text(
            "🔄 <b>Portfolio chat direset.</b>\n\nHistory kosong, siap percakapan baru.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="pf:menu"),
            ]]),
        )
        return


async def _safe_edit(query, text: str, keyboard: InlineKeyboardMarkup):
    """Edit message; fallback kirim pesan baru kalau edit fail (text panjang, dsb)."""
    try:
        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML, reply_markup=keyboard,
        )
    except Exception as e:
        logger.warning(f"[portfolio] edit gagal: {e}, kirim pesan baru")
        try:
            await query.message.reply_text(
                text, parse_mode=ParseMode.HTML, reply_markup=keyboard,
            )
        except Exception:
            # Last resort: plain text
            plain = re.sub(r"<[^>]+>", "", text)
            await query.message.reply_text(plain[:4000])


async def cmd_po_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/poreset — Reset portfolio chat history."""
    if not _is_owner(update):
        return
    from ai.portfolio_agent import clear_history
    clear_history(update.effective_user.id)
    await update.message.reply_text("🔄 Portfolio chat direset.")


async def handle_portfolio_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pesan portfolio dari owner."""
    if not _is_owner(update):
        return

    message = update.message.text or ""
    if not message.strip():
        return

    uid = update.effective_user.id
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        from ai.portfolio_agent import chat
        response = await loop.run_in_executor(None, chat, uid, message)
    except Exception as e:
        logger.error(f"Portfolio chat error: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    try:
        await update.message.reply_text(response, parse_mode=ParseMode.HTML)
    except Exception:
        plain = re.sub(r"<[^>]+>", "", response)
        await update.message.reply_text(plain[:4000])


async def portfolio_alert_job(context: ContextTypes.DEFAULT_TYPE):
    """Job queue — cek SL/TP proximity setiap 15 menit saat jam bursa."""
    if not OWNER_TELEGRAM_ID or OWNER_TELEGRAM_ID <= 0:
        return

    from core.portfolio import check_sl_tp_alerts
    from datetime import datetime
    from core.config import WIB

    now = datetime.now(WIB)
    if now.weekday() >= 5:
        return
    if not (9 <= now.hour < 16):
        return

    try:
        alerts = await asyncio.get_event_loop().run_in_executor(None, check_sl_tp_alerts)
        if not alerts:
            return

        for alert in alerts:
            msg = (
                f"{alert['warning']}\n\n"
                f"<b>{alert['code']}</b> — Posisi ID #{alert['id']}\n"
                f"Entry: <code>Rp {alert['entry']:,.0f}</code>\n"
                f"Harga kini: <code>Rp {alert['current']:,.0f}</code> "
                f"(<b>{'+' if alert['pct_pnl'] >= 0 else ''}{alert['pct_pnl']:.1f}%</b>)\n"
            )
            if alert.get("sl"):
                msg += f"SL: <code>Rp {alert['sl']:,.0f}</code>\n"
            if alert.get("tp1"):
                msg += f"TP1: <code>Rp {alert['tp1']:,.0f}</code>\n"

            await context.bot.send_message(
                chat_id=OWNER_TELEGRAM_ID,
                text=msg,
                parse_mode=ParseMode.HTML,
            )
    except Exception as e:
        logger.error(f"Portfolio alert job error: {e}")
