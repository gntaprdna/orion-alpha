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
from telegram_bot.handlers import analysis, edu
from telegram_bot.broadcast import run_swing_broadcast


# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
)
# Kurangin noise dari httpx (setiap getUpdates)
logging.getLogger("httpx").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


# ── Group command handler — redirect ke private chat ─────────────────────────
async def cmd_group_redirect(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kalau command dipakai di grup, balas dengan link ke private chat."""
    bot_username = context.bot.username
    await update.message.reply_text(
        f"👋 Halo! Saya hanya melayani pesan personal.\n\n"
        f"Chat langsung dengan saya di sini 👉 @{bot_username}"
    )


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

    # Hanya terima pesan dari private chat (bukan grup)
    _private = filters.ChatType.PRIVATE

    # ── Command handlers ─────────────────────────────────────────────────
    # Basic
    app.add_handler(CommandHandler("start",   basic.cmd_start,   filters=_private))
    app.add_handler(CommandHandler("help",    basic.cmd_help,    filters=_private))
    app.add_handler(CommandHandler("ping",    basic.cmd_ping,    filters=_private))
    app.add_handler(CommandHandler("upgrade", basic.cmd_upgrade, filters=_private))
    app.add_handler(CommandHandler("status",  basic.cmd_status,  filters=_private))

    # Admin (hanya ADMIN_IDS yang bisa pakai)
    app.add_handler(CommandHandler("addpremium",    admin.cmd_addpremium,    filters=_private))
    app.add_handler(CommandHandler("removepremium", admin.cmd_removepremium, filters=_private))
    app.add_handler(CommandHandler("checkuser",     admin.cmd_checkuser,     filters=_private))
    app.add_handler(CommandHandler("listusers",     admin.cmd_listusers,     filters=_private))
    app.add_handler(CommandHandler("adminstats",    admin.cmd_adminstats,    filters=_private))

    # Signal / Chart / Price / IHSG
    app.add_handler(CommandHandler("signal", signal.cmd_signal, filters=_private))
    app.add_handler(CommandHandler("chart",  signal.cmd_chart,  filters=_private))
    app.add_handler(CommandHandler("price",  signal.cmd_price,  filters=_private))
    app.add_handler(CommandHandler("ihsg",   signal.cmd_ihsg,   filters=_private))

    # Market
    app.add_handler(CommandHandler("regime", market.cmd_regime, filters=_private))
    app.add_handler(CommandHandler("scan",   market.cmd_scan,   filters=_private))

    # Fundamental & News
    app.add_handler(CommandHandler("fa",   fundamental.cmd_fa,   filters=_private))
    app.add_handler(CommandHandler("news", fundamental.cmd_news, filters=_private))

    # Analysis Phase 2 (Starter+ / Pro)
    app.add_handler(CommandHandler("swing",    analysis.cmd_swing,    filters=_private))
    app.add_handler(CommandHandler("sizing",   analysis.cmd_sizing,   filters=_private))
    app.add_handler(CommandHandler("fascan",   analysis.cmd_fascan,   filters=_private))
    app.add_handler(CommandHandler("backtest", analysis.cmd_backtest, filters=_private))

    # Edu (semua tier)
    app.add_handler(CommandHandler("edu", edu.cmd_edu, filters=_private))

    # ── Callback query handlers (inline keyboard buttons) ────────────────
    # Pattern: "action:param[:param2]"
    app.add_handler(CallbackQueryHandler(basic.callback_help,       pattern=r"^help:"))
    app.add_handler(CallbackQueryHandler(signal.callback_signal,    pattern=r"^signal:"))
    app.add_handler(CallbackQueryHandler(signal.callback_chart,     pattern=r"^chart:"))
    app.add_handler(CallbackQueryHandler(signal.callback_detail,    pattern=r"^detail:"))
    app.add_handler(CallbackQueryHandler(signal.callback_swing,     pattern=r"^swing:"))
    app.add_handler(CallbackQueryHandler(signal.callback_sr,        pattern=r"^sr:"))
    app.add_handler(CallbackQueryHandler(market.callback_scan,      pattern=r"^scan:"))
    app.add_handler(CallbackQueryHandler(fundamental.callback_fa,   pattern=r"^fa:"))
    app.add_handler(CallbackQueryHandler(fundamental.callback_news, pattern=r"^news:"))
    app.add_handler(CallbackQueryHandler(edu.callback_edu,          pattern=r"^edu:"))

    # ── Unknown command fallback (private only) ──────────────────────────
    app.add_handler(MessageHandler(filters.COMMAND & _private, basic.cmd_unknown))

    # ── Group redirect — balas command di grup dengan link ke DM ─────────
    _group = filters.ChatType.GROUPS
    app.add_handler(MessageHandler(filters.COMMAND & _group, cmd_group_redirect))

    # ── Error handler ────────────────────────────────────────────────────
    app.add_error_handler(error_handler)

    # ── JobQueue: Auto Swing Broadcast setiap 15 menit (Pro users) ──────
    app.job_queue.run_repeating(
        run_swing_broadcast,
        interval=900,   # 15 menit dalam detik
        first=60,       # mulai 60 detik setelah bot start
    )

    # ── Start polling ────────────────────────────────────────────────────
    print(f"🤖 {BOT_NAME} v{BOT_VERSION} — starting...")
    print(f"   Handlers: {sum(len(h) for h in app.handlers.values())}")
    print(f"   Mode: long polling")
    print(f"   Broadcast: swing alert setiap 15 menit (Pro users, jam bursa)")
    print(f"   Tekan Ctrl+C untuk stop")

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
