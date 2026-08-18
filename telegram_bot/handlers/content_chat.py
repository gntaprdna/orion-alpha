"""telegram_bot.handlers.content_chat — Content Writer AI handler (owner only)."""
import asyncio
import logging
import re
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from telegram_bot.config import OWNER_TELEGRAM_ID

logger = logging.getLogger(__name__)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return (
        user is not None
        and OWNER_TELEGRAM_ID > 0
        and user.id == OWNER_TELEGRAM_ID
    )


async def cmd_content(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/content — Switch ke mode Content Writer."""
    if not _is_owner(update):
        return

    uid = update.effective_user.id
    from telegram_bot.handlers.ai_chat import set_mode
    set_mode(uid, "content")

    msg = (
        "✍️ <b>Mode: Content Writer</b>\n\n"
        "Generate konten trading siap posting:\n\n"
        "<b>📸 Instagram</b>\n"
        "• <code>konten instagram BBCA</code>\n"
        "• <code>bikin post ig signal TLKM</code>\n\n"
        "<b>🐦 Twitter/X</b>\n"
        "• <code>thread twitter market update hari ini</code>\n"
        "• <code>tweet BBCA breakout</code>\n\n"
        "<b>📢 Telegram Channel</b>\n"
        "• <code>konten channel BBCA</code>\n"
        "• <code>signal post BMRI untuk channel</code>\n\n"
        "<b>Lainnya</b>\n"
        "• <code>scan perbankan untuk konten</code>\n"
        "• <code>konten edukasi RSI untuk instagram</code>\n\n"
        "Ketik /ai untuk kembali ke Orion Alpha AI\n"
        "Ketik /creset untuk reset percakapan\n\n"
        "<i>Output dalam code block — langsung bisa di-copy.</i>"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)


async def cmd_content_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/creset — Reset content chat history."""
    if not _is_owner(update):
        return
    from ai.content_agent import clear_history
    clear_history(update.effective_user.id)
    await update.message.reply_text("🔄 Content chat direset.")


async def handle_content_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pesan content writer dari owner."""
    if not _is_owner(update):
        return

    message = update.message.text or ""
    if not message.strip():
        return

    uid = update.effective_user.id
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        from ai.content_agent import chat
        response = await loop.run_in_executor(None, chat, uid, message)
    except Exception as e:
        logger.error(f"Content chat error: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    try:
        await update.message.reply_text(response, parse_mode=ParseMode.HTML)
    except Exception:
        plain = re.sub(r"<[^>]+>", "", response)
        await update.message.reply_text(plain[:4000])
