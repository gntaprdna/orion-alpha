"""telegram_bot.handlers.trading_chat — Trading Analysis Framework handler (owner only)."""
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


def _parse_modal(text: str) -> float | None:
    """Ekstrak modal dari teks, contoh: 'modal 50jt' → 50000000."""
    m = re.search(r'modal\s+([\d.,]+)\s*(jt|juta|rb|ribu|k)?', text.lower())
    if not m:
        return None
    val = float(m.group(1).replace(",", "."))
    unit = m.group(2) or ""
    if unit in ("jt", "juta"):
        val *= 1_000_000
    elif unit in ("rb", "ribu", "k"):
        val *= 1_000
    return val


def _extract_code(text: str) -> str | None:
    """Ekstrak kode saham dari teks."""
    skip = {"DAN", "APA", "INI", "ITU", "YANG", "UNTUK", "DARI", "ATAU",
            "ANALISIS", "ANALISA", "CEK", "SWING", "TRADING", "MODAL",
            "SAHAM", "IDX", "BUY", "SELL", "WAIT", "SKIP", "GO"}
    words = re.findall(r'\b[A-Z]{2,5}\b', text.upper())
    for w in words:
        if w not in skip:
            return w
    return None


async def cmd_trading(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/trading — Switch ke mode Trading Analysis Framework."""
    if not _is_owner(update):
        return

    from telegram_bot.handlers.ai_chat import set_mode
    set_mode(update.effective_user.id, "trading")

    msg = (
        "📊 <b>Mode: Trading Analysis</b>\n\n"
        "Analisis swing trading dengan 3 agent:\n"
        "• Technical Agent — sinyal, swing setup, S/R\n"
        "• Market Agent — regime, IHSG, makro\n"
        "• Risk Agent — position sizing, capital at risk\n\n"
        "<b>Cara pakai:</b>\n"
        "• <code>BBCA</code>\n"
        "• <code>analisis TLKM</code>\n"
        "• <code>BMRI modal 20jt</code>\n"
        "• <code>cek swing BBRI modal 50juta</code>\n\n"
        "Modal default dari <code>TRADING_MODAL</code> di .env\n\n"
        "Ketik /ai untuk kembali ke Orion Alpha AI\n\n"
        "<i>Verdict: GO / WAIT / SKIP — powered by AI + rule-based fallback</i>"
    )
    await update.message.reply_text(msg, parse_mode=ParseMode.HTML)


async def handle_trading_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pesan trading analysis dari owner."""
    if not _is_owner(update):
        return

    message = update.message.text or ""
    if not message.strip():
        return

    code  = _extract_code(message)
    modal = _parse_modal(message)

    if not code:
        await update.message.reply_text(
            "Ketik kode saham, contoh: <code>BBCA</code> atau <code>TLKM modal 20jt</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        from ai.trading_agents import analyze, DEFAULT_MODAL
        kwargs = {"code": code}
        if modal:
            kwargs["modal"] = modal
        response = await loop.run_in_executor(None, lambda: analyze(**kwargs))
    except Exception as e:
        logger.error(f"Trading analysis error: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    try:
        await update.message.reply_text(response, parse_mode=ParseMode.HTML)
    except Exception:
        plain = re.sub(r"<[^>]+>", "", response)
        await update.message.reply_text(plain[:4000])
