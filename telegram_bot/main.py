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
from telegram.request import HTTPXRequest
from telegram_bot.config import TELEGRAM_TOKEN, BOT_NAME, BOT_VERSION
from telegram_bot.handlers import basic, signal, market, fundamental, admin, group
from telegram_bot.handlers import analysis, edu, ai_chat, portfolio_chat, content_chat, trading_chat, calculator
from telegram_bot.handlers import alerts as alerts_handler, debrief, tutorial, export
from telegram_bot.handlers import prefs as prefs_handler, screener
from telegram_bot.handlers import watchlist as watchlist_handler
from telegram_bot.handlers import threads as threads_handler
from telegram_bot.handlers import share as share_handler
from telegram_bot.broadcast import run_swing_broadcast, callback_swex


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
    # ── Auto-backup DB sebelum apapun ───────────────────────────────────
    try:
        from core.backup import backup_all
        result = backup_all()
        ok_count = sum(1 for v in result.values() if v == "ok")
        logger.info(f"[startup] {ok_count}/{len(result)} DB backed up")
    except Exception as e:
        logger.warning(f"[startup] backup gagal (non-fatal): {e}")

    request = HTTPXRequest(
        connection_pool_size=8,
        read_timeout=60,
        write_timeout=60,
        connect_timeout=30,
        pool_timeout=30,
    )
    app = Application.builder().token(TELEGRAM_TOKEN).request(request).build()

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
    app.add_handler(CommandHandler("cachestats",    admin.cmd_cachestats,    filters=_private))
    app.add_handler(CommandHandler("clearcache",    admin.cmd_clearcache,    filters=_private))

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
    app.add_handler(CallbackQueryHandler(basic.callback_upgrade,    pattern=r"^upgrade:"))
    app.add_handler(CallbackQueryHandler(signal.callback_signal,    pattern=r"^signal:"))
    app.add_handler(CallbackQueryHandler(signal.callback_chart,     pattern=r"^chart:"))
    app.add_handler(CallbackQueryHandler(signal.callback_detail,    pattern=r"^detail:"))
    app.add_handler(CallbackQueryHandler(signal.callback_swing,     pattern=r"^swing:"))
    app.add_handler(CallbackQueryHandler(callback_swex,             pattern=r"^swex:"))
    app.add_handler(CallbackQueryHandler(signal.callback_sr,        pattern=r"^sr:"))
    app.add_handler(CallbackQueryHandler(market.callback_scan,      pattern=r"^scan:"))
    app.add_handler(CallbackQueryHandler(fundamental.callback_fa,   pattern=r"^fa:"))
    app.add_handler(CallbackQueryHandler(fundamental.callback_news, pattern=r"^news:"))
    app.add_handler(CallbackQueryHandler(edu.callback_edu,          pattern=r"^edu:"))

    # ── Orion AI — owner only, free-text chat ────────────────────────────
    app.add_handler(CommandHandler("ai",        ai_chat.cmd_ai_help,   filters=_private))
    app.add_handler(CommandHandler("aireset",   ai_chat.cmd_ai_reset,  filters=_private))

    # ── Portfolio AI — owner only ─────────────────────────────────────────
    app.add_handler(CommandHandler("portfolio", portfolio_chat.cmd_portfolio, filters=_private))
    app.add_handler(CommandHandler("poreset",   portfolio_chat.cmd_po_reset,  filters=_private))
    app.add_handler(CallbackQueryHandler(portfolio_chat.callback_portfolio, pattern=r"^pf:"))

    # ── Content Writer AI — owner only ───────────────────────────────────────
    app.add_handler(CommandHandler("content", content_chat.cmd_content,       filters=_private))
    app.add_handler(CommandHandler("creset",  content_chat.cmd_content_reset, filters=_private))

    # ── Trading Analysis Framework — owner only ───────────────────────────────
    app.add_handler(CommandHandler("trading", trading_chat.cmd_trading, filters=_private))

    # ── Kalkulator (semua user) ──────────────────────────────────────────────
    app.add_handler(CommandHandler("kalkulator", calculator.cmd_kalkulator, filters=_private))
    app.add_handler(CallbackQueryHandler(calculator.callback_calc, pattern=r"^calc:"))

    # ── Price Alerts (Starter+) ──────────────────────────────────────────────
    app.add_handler(CommandHandler("alert", alerts_handler.cmd_alert, filters=_private))
    app.add_handler(CallbackQueryHandler(alerts_handler.callback_alert, pattern=r"^alert:"))

    # ── Debrief (owner only) ─────────────────────────────────────────────────
    app.add_handler(CommandHandler("debrief", debrief.cmd_debrief, filters=_private))

    # ── Tutorial walkthrough ──────────────────────────────────────────────────
    app.add_handler(CommandHandler("tutorial", tutorial.cmd_tutorial, filters=_private))
    app.add_handler(CallbackQueryHandler(tutorial.callback_tutorial, pattern=r"^tut:"))

    # ── Portfolio CSV Export (owner only) ─────────────────────────────────────
    app.add_handler(CommandHandler("export", export.cmd_export, filters=_private))

    # ── User Preferences ──────────────────────────────────────────────────────
    app.add_handler(CommandHandler("prefs", prefs_handler.cmd_prefs, filters=_private))

    # ── Custom FA Screener ────────────────────────────────────────────────────
    app.add_handler(CommandHandler("fascreen", screener.cmd_fascreen, filters=_private))

    # ── Personal Watchlist (Starter+) ─────────────────────────────────────────
    app.add_handler(CommandHandler("watchlist", watchlist_handler.cmd_watchlist, filters=_private))
    app.add_handler(CallbackQueryHandler(watchlist_handler.callback_watchlist, pattern=r"^wl:"))

    # ── Threads Writer (owner only, Qwen 3B lokal) ────────────────────────────
    app.add_handler(CommandHandler("threads", threads_handler.cmd_threads, filters=_private))
    app.add_handler(CallbackQueryHandler(threads_handler.callback_threads, pattern=r"^th:"))

    # ── /share — PNG card buat share ke social ────────────────────────────────
    app.add_handler(CommandHandler("share", share_handler.cmd_share, filters=_private))

    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND & _private,
        ai_chat.handle_ai_message,
    ))

    # ── Unknown command fallback (private only) ──────────────────────────
    app.add_handler(MessageHandler(filters.COMMAND & _private, basic.cmd_unknown))

    # ── Group handler — proses command & kirim hasil ke DM user ─────────
    _group = filters.ChatType.GROUPS
    app.add_handler(MessageHandler(filters.COMMAND & _group, group.cmd_group_handler))

    # ── Error handler ────────────────────────────────────────────────────
    app.add_error_handler(error_handler)

    # ── JobQueue: Auto Swing Broadcast setiap 15 menit (Pro users) ──────
    app.job_queue.run_repeating(
        run_swing_broadcast,
        interval=900,
        first=60,
    )

    # ── JobQueue: Portfolio SL/TP Alert setiap 15 menit (jam bursa) ─────
    app.job_queue.run_repeating(
        portfolio_chat.portfolio_alert_job,
        interval=900,
        first=120,
    )

    # ── JobQueue: Price Alert checker setiap 15 menit (jam bursa) ───────
    app.job_queue.run_repeating(
        alerts_handler.check_alerts_job,
        interval=900,
        first=180,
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
