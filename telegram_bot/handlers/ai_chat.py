"""telegram_bot.handlers.ai_chat — Handler AI pribadi (owner only).

Mode switching:
  - Default  : Orion Alpha AI (analisis saham, market, konten)
  - Portfolio : Portfolio Agent (track posisi, P&L, SL/TP)

Switch mode via /ai (Orion Alpha) atau /portfolio (Portfolio).
"""
import asyncio
import logging
import re
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from telegram_bot.config import OWNER_TELEGRAM_ID

logger = logging.getLogger(__name__)

# Mode per user: "orion" | "portfolio"
_modes: dict[int, str] = {}


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return (
        user is not None
        and OWNER_TELEGRAM_ID > 0
        and user.id == OWNER_TELEGRAM_ID
    )


def get_mode(uid: int) -> str:
    return _modes.get(uid, "orion")


def set_mode(uid: int, mode: str):
    _modes[uid] = mode


async def _send(update: Update, response: str):
    try:
        await update.message.reply_text(response, parse_mode=ParseMode.HTML)
    except Exception:
        plain = re.sub(r"<[^>]+>", "", response)
        await update.message.reply_text(plain[:4000])


async def handle_ai_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Route free-text ke agent yang sesuai mode."""
    # Kalkulator input punya prioritas — cek dulu sebelum diroute ke AI
    from telegram_bot.handlers.calculator import handle_calc_input
    if await handle_calc_input(update, context):
        return

    if not _is_owner(update):
        return

    message = update.message.text or ""
    if not message.strip():
        return

    uid  = update.effective_user.id
    mode = get_mode(uid)
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        if mode == "portfolio":
            from ai.portfolio_agent import chat
        elif mode == "content":
            from ai.content_agent import chat
        elif mode == "trading":
            from telegram_bot.handlers.trading_chat import handle_trading_message
            await handle_trading_message(update, context)
            return
        elif mode == "research":
            from telegram_bot.handlers.research_chat import handle_research_message
            await handle_research_message(update, context)
            return
        else:
            from ai.agent import chat

        response = await loop.run_in_executor(None, chat, uid, message)
    except Exception as e:
        logger.error(f"AI handler error: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    await _send(update, response)


async def cmd_ai_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/aireset — Reset history Orion Alpha AI."""
    if not _is_owner(update):
        return
    uid = update.effective_user.id
    from ai.agent import clear_history
    clear_history(uid)
    await update.message.reply_text("🔄 Orion Alpha AI direset.")


async def cmd_ai_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/ai — Switch ke mode Orion Alpha AI."""
    if not _is_owner(update):
        return
    uid = update.effective_user.id
    set_mode(uid, "orion")
    msg = (
        "🤖 <b>Mode: Orion Alpha AI</b>\n\n"
        "Ketik pertanyaan dalam bahasa natural:\n\n"
        "• <code>BBCA gimana sekarang?</code>\n"
        "• <code>Scan saham BUY perbankan</code>\n"
        "• <code>Market bullish apa bearish?</code>\n"
        "• <code>Buatin konten signal BBCA</code>\n\n"
        "Ketik /portfolio untuk switch ke mode Portfolio\n"
        "Ketik /aireset untuk reset percakapan\n\n"
        "<i>Powered by AI</i>"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)
