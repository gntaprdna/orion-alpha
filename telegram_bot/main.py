"""telegram_bot.main — Entry point untuk Telegram bot.

Jalankan: python -m telegram_bot.main

Register semua handlers dan mulai polling.
"""
import logging
import sys
from pathlib import Path

# Tambahkan root ke path supaya core/ bisa di-import
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    filters, ContextTypes,
)

from telegram_bot.config import TELEGRAM_TOKEN, BOT_NAME, BOT_VERSION
from telegram_bot.handlers import basic, signal, market, fundamental, admin


# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
)
# Kurangin noise dari httpx (setiap getUpdates)
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# ── Global error handler ─────────────────────────────────────────────────────
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Log errors and optionally notify user."""
    logger.error("Exception while handling update:", exc_info=context.error)

    # Try to notify user
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Terjadi error. Coba lagi atau ketik /help."
            )
        except Exception:
            pass


def main():
    """Build & run the bot."""
    app = Application.builder().token(TELEGRAM_TOKEN).build()

    # ── Command handlers ─────────────────────────────────────────────────
    # Basic
    app.add_handler(CommandHandler("start",   basic.cmd_start))
    app.add_handler(CommandHandler("help",    basic.cmd_help))
    app.add_handler(CommandHandler("ping",    basic.cmd_ping))
    app.add_handler(CommandHandler("upgrade", basic.cmd_upgrade))
    app.add_handler(CommandHandler("status",  basic.cmd_status))

    # Admin (hanya ADMIN_IDS yang bisa pakai)
    app.add_handler(CommandHandler("addpremium",    admin.cmd_addpremium))
    app.add_handler(CommandHandler("removepremium", admin.cmd_removepremium))
    app.add_handler(CommandHandler("checkuser",     admin.cmd_checkuser))
    app.add_handler(CommandHandler("listusers",     admin.cmd_listusers))
    app.add_handler(CommandHandler("adminstats",    admin.cmd_adminstats))

    # Signal / Chart / Price / IHSG
    app.add_handler(CommandHandler("signal", signal.cmd_signal))
    app.add_handler(CommandHandler("chart", signal.cmd_chart))
    app.add_handler(CommandHandler("price", signal.cmd_price))
    app.add_handler(CommandHandler("ihsg", signal.cmd_ihsg))

    # Market
    app.add_handler(CommandHandler("regime", market.cmd_regime))
    app.add_handler(CommandHandler("scan", market.cmd_scan))

    # Fundamental & News
    app.add_handler(CommandHandler("fa", fundamental.cmd_fa))
    app.add_handler(CommandHandler("news", fundamental.cmd_news))

    # ── Callback query handlers (inline keyboard buttons) ────────────────
    # Pattern: "action:param[:param2]"
    app.add_handler(CallbackQueryHandler(basic.callback_help,         pattern=r"^help:"))
    app.add_handler(CallbackQueryHandler(signal.callback_signal,      pattern=r"^signal:"))
    app.add_handler(CallbackQueryHandler(signal.callback_chart,       pattern=r"^chart:"))
    app.add_handler(CallbackQueryHandler(signal.callback_detail,      pattern=r"^detail:"))
    app.add_handler(CallbackQueryHandler(signal.callback_sr,          pattern=r"^sr:"))
    app.add_handler(CallbackQueryHandler(market.callback_scan,        pattern=r"^scan:"))
    app.add_handler(CallbackQueryHandler(fundamental.callback_fa,     pattern=r"^fa:"))
    app.add_handler(CallbackQueryHandler(fundamental.callback_news,   pattern=r"^news:"))

    # ── Unknown command fallback ─────────────────────────────────────────
    app.add_handler(MessageHandler(filters.COMMAND, basic.cmd_unknown))

    # ── Error handler ────────────────────────────────────────────────────
    app.add_error_handler(error_handler)

    # ── Start polling ────────────────────────────────────────────────────
    print(f"🤖 {BOT_NAME} v{BOT_VERSION} — starting...")
    print(f"   Handlers: {sum(len(h) for h in app.handlers.values())}")
    print(f"   Mode: long polling")
    print(f"   Tekan Ctrl+C untuk stop")

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
