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

from telegram import Update, BotCommand, BotCommandScopeAllPrivateChats, MessageEntity
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    InlineQueryHandler, filters, ContextTypes,
)


# Bot commands menu — muncul di "/" hamburger Telegram chat input.
# Discoverable buat pemula tanpa harus baca /help. Maksimal 100 commands,
# Telegram tampilkan ~10-15 di mobile UI; pilih yang paling sering dipakai.
BOT_COMMANDS = [
    BotCommand("today",   "🌅 Top 5 setup hari ini"),
    BotCommand("signal",  "Analisis BUY/SELL + entry/SL/TP"),
    BotCommand("scan",    "Screener saham per sektor"),
    BotCommand("ihsg",    "Kondisi IHSG + market regime"),
    BotCommand("regime",  "Market regime (Bull/Bear/Sideways)"),
    BotCommand("chart",   "Chart candlestick + indikator"),
    BotCommand("swing",   "Swing setup detector (15 setup aktif)"),
    BotCommand("fa",      "Analisis fundamental"),
    BotCommand("watchlist","Watchlist pribadi (Starter+)"),
    BotCommand("alert",   "Price alert pribadi (Starter+)"),
    BotCommand("kalkulator","Avg Down/Up + Position Sizing"),
    BotCommand("backtest","Backtest historis (Pro)"),
    BotCommand("help",    "Daftar perintah lengkap"),
    BotCommand("upgrade", "Info paket berlangganan"),
    BotCommand("status",  "Cek paket aktif"),
    BotCommand("tutorial","Walkthrough 5 step pemula"),
]


async def _set_bot_commands(app: Application) -> None:
    """Telegram bot menu setup (post-init hook)."""
    try:
        await app.bot.set_my_commands(
            BOT_COMMANDS,
            scope=BotCommandScopeAllPrivateChats(),
        )
    except Exception as e:
        logger.warning(f"set_my_commands failed: {e}")
from telegram.request import HTTPXRequest
from telegram_bot.config import TELEGRAM_TOKEN, BOT_NAME, BOT_VERSION
from telegram_bot.handlers import basic, signal, market, fundamental, admin, group
from telegram_bot.handlers import analysis, edu, ai_chat, portfolio_chat, content_chat, trading_chat, calculator
from telegram_bot.handlers import research_chat
from telegram_bot.handlers import group_ai
from telegram_bot.handlers import alerts as alerts_handler, debrief, tutorial, export
from telegram_bot.handlers import prefs as prefs_handler, screener
from telegram_bot.handlers import watchlist as watchlist_handler
from telegram_bot.handlers import today as today_handler
from telegram_bot.handlers import closing_digest as closing_digest_handler
from telegram_bot.handlers import channel_post as channel_handler
from telegram_bot.handlers import inline as inline_handler
from telegram_bot.handlers import threads as threads_handler
from telegram_bot.handlers import share as share_handler
from telegram_bot.broadcast import run_swing_broadcast, callback_swex, cmd_broadcast_test


# ── Logging ──────────────────────────────────────────────────────────────────
# Console + rotating file (data/logs/bot.log, daily, keep 7 hari).
# core.log_setup juga suppress noise dari httpx/apscheduler/telegram.ext.
from core.log_setup import setup_logging
setup_logging(level=logging.INFO)

logger = logging.getLogger(__name__)


# ── Global error handler ─────────────────────────────────────────────────────
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    """Log errors, record per-command counter, optionally notify user."""
    # Extract command name (best-effort) untuk error counter
    cmd = "unknown"
    if isinstance(update, Update) and update.message and update.message.text:
        text = update.message.text.strip()
        if text.startswith("/"):
            cmd = text.split()[0].lstrip("/").split("@")[0].lower()
    elif isinstance(update, Update) and update.callback_query:
        cmd = "callback:" + (update.callback_query.data or "?").split(":", 1)[0]

    try:
        from core.errors import record_error
        record_error(cmd, context.error)
    except Exception:
        pass

    logger.error("Exception while handling update (cmd=%s):", cmd,
                 exc_info=context.error)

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

    # ── Hydrate users dari Supabase (recover subscribers across host migrasi) ──
    try:
        from core import user_sync
        h = user_sync.hydrate_from_cloud()
        logger.info(f"[startup] user hydrate: {h}")
    except Exception as e:
        logger.warning(f"[startup] user hydrate gagal (non-fatal): {e}")

    request = HTTPXRequest(
        connection_pool_size=8,
        read_timeout=60,
        write_timeout=60,
        connect_timeout=30,
        pool_timeout=30,
    )
    app = (
        Application.builder()
        .token(TELEGRAM_TOKEN)
        .request(request)
        .post_init(_set_bot_commands)
        .build()
    )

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
    app.add_handler(CommandHandler("broadcastwr",   admin.cmd_broadcastwr,   filters=_private))
    app.add_handler(CommandHandler("cachestats",    admin.cmd_cachestats,    filters=_private))
    app.add_handler(CommandHandler("clearcache",    admin.cmd_clearcache,    filters=_private))
    app.add_handler(CommandHandler("errstats",      admin.cmd_errstats,      filters=_private))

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
    app.add_handler(CommandHandler("wfbt",     analysis.cmd_wfbt,     filters=_private))

    # Edu (semua tier)
    app.add_handler(CommandHandler("edu", edu.cmd_edu, filters=_private))

    # ── Callback query handlers (inline keyboard buttons) ────────────────
    # Pattern: "action:param[:param2]"
    app.add_handler(CallbackQueryHandler(basic.callback_help,       pattern=r"^help:"))
    app.add_handler(CallbackQueryHandler(basic.callback_upgrade,    pattern=r"^upgrade:"))
    app.add_handler(CallbackQueryHandler(admin.callback_admin_upgrade, pattern=r"^aup:"))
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

    # ── Orion Alpha AI — owner only, free-text chat ────────────────────────────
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

    # Research AI — owner-only equity research + news analyst
    app.add_handler(CommandHandler("research", research_chat.cmd_research,       filters=_private))
    app.add_handler(CommandHandler("rreset",   research_chat.cmd_research_reset, filters=_private))

    # ── Kalkulator (semua user) ──────────────────────────────────────────────
    app.add_handler(CommandHandler("kalkulator", calculator.cmd_kalkulator, filters=_private))
    app.add_handler(CallbackQueryHandler(calculator.callback_calc, pattern=r"^calc:"))

    # ── Price Alerts (Starter+) ──────────────────────────────────────────────
    app.add_handler(CommandHandler("alert", alerts_handler.cmd_alert, filters=_private))
    app.add_handler(CallbackQueryHandler(alerts_handler.callback_alert, pattern=r"^alert:"))
    # One-tap "Alert SL" / "Alert TP1" dari signal card
    app.add_handler(CallbackQueryHandler(alerts_handler.callback_qalert, pattern=r"^qalert:"))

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
    # One-tap "+Watchlist" dari signal card
    app.add_handler(CallbackQueryHandler(watchlist_handler.callback_qwl, pattern=r"^qwl:"))

    # ── Today digest — top setup hari ini (Free, semua tier) ────────────────
    app.add_handler(CommandHandler("today", today_handler.cmd_today, filters=_private))

    # ── Inline mode — @bot KODE di chat manapun ───────────────────────────────
    # Preview card (price + signal + score, NO Entry/SL/TP) yang shareable.
    # Tap "Analisis Lengkap" → DM bot dengan deep-link ?start=signal_<CODE>.
    # No quota deduct di preview (high-frequency typing OK; cached_signal
    # 5-min TTL); quota deducted hanya saat full /signal di DM.
    # Setup BotFather one-time: /setinline → bot → set placeholder text.
    app.add_handler(InlineQueryHandler(inline_handler.handle_inline_query))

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

    # ── Group AI invocation (owner-only) — 3 cara invoke active AI mode di grup
    # /g + reply: paling reliable (no inline mode conflict). Mention sebagai
    # fallback (works di desktop). Owner check di dalam handler masing-masing.
    _group = filters.ChatType.GROUPS

    # 1. /g <pertanyaan> — slash command (register dulu sebelum group catchall)
    app.add_handler(CommandHandler("g", group_ai.cmd_g, filters=_group))

    # 1b. /whoami — debug helper untuk owner ambil chat_id (setup TRUSTED_GROUP_IDS)
    app.add_handler(CommandHandler("whoami", group_ai.cmd_whoami, filters=_group))

    # 2. Reply to bot message — natural conversation flow
    app.add_handler(MessageHandler(
        _group & filters.REPLY & filters.TEXT & ~filters.COMMAND,
        group_ai.handle_reply_to_bot,
    ))

    # 3. @bot mention — fallback (bentrok inline mode di mobile, OK di desktop)
    app.add_handler(MessageHandler(
        _group & filters.TEXT & filters.Entity(MessageEntity.MENTION),
        group_ai.handle_group_mention,
    ))

    # ── Group handler — proses command (signal/price/ihsg/dll) & kirim hasil ke DM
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

    # ── JobQueue: Closing Digest 16:15 WIB harian (Mon-Fri) ──────────────
    # Top 5 setup brief ke SEMUA user. Free dapat preview + upgrade CTA;
    # Starter+/Pro dapat full Entry/SL/TP. Jam 16:15 dipilih supaya post-
    # market settle 15 menit (close 16:00) — daily candle confirmed.
    import pytz
    from datetime import time as _dt_time
    _wib = pytz.timezone("Asia/Jakarta")
    app.job_queue.run_daily(
        closing_digest_handler.closing_digest_job,
        time=_dt_time(hour=16, minute=15, tzinfo=_wib),
        days=(0, 1, 2, 3, 4),  # Mon-Fri only
    )

    # /closingtest command (owner-only) untuk manual trigger digest job
    app.add_handler(CommandHandler(
        "closingtest", closing_digest_handler.cmd_closing_test, filters=_private,
    ))

    # /broadcasttest (owner-only) — manual trigger swing broadcast + diagnostic
    # snapshot user count / scan universe. Bypass jam-bursa gate.
    app.add_handler(CommandHandler(
        "broadcasttest", cmd_broadcast_test, filters=_private,
    ))

    # ── JobQueue: Channel Auto-Post (TELEGRAM_CHANNEL_ID) ────────────────
    # Marketing top-of-funnel. Skip otomatis kalau TELEGRAM_CHANNEL_ID kosong
    # di .env (job tetap fire tapi _post_to_channel no-op).
    #   08:30 WIB — Morning brief (IHSG regime + 3 saham watch hari ini)
    #   16:30 WIB — Closing recap (IHSG tutup + 3 setup confirmed daily close)
    app.job_queue.run_daily(
        channel_handler.morning_brief_job,
        time=_dt_time(hour=8, minute=30, tzinfo=_wib),
        days=(0, 1, 2, 3, 4),  # Mon-Fri
    )
    app.job_queue.run_daily(
        channel_handler.closing_recap_job,
        time=_dt_time(hour=16, minute=30, tzinfo=_wib),
        days=(0, 1, 2, 3, 4),  # Mon-Fri
    )

    # Owner-only test commands (manual trigger preview + post)
    app.add_handler(CommandHandler(
        "channeltest_morning", channel_handler.cmd_test_morning, filters=_private,
    ))
    app.add_handler(CommandHandler(
        "channeltest_closing", channel_handler.cmd_test_closing, filters=_private,
    ))

    # ── Start polling ────────────────────────────────────────────────────
    print(f"🤖 {BOT_NAME} v{BOT_VERSION} — starting...")
    print(f"   Handlers: {sum(len(h) for h in app.handlers.values())}")
    print(f"   Mode: long polling")
    print(f"   Broadcast: swing alert setiap 15 menit (Starter+/Pro users, jam bursa)")
    print(f"   Tekan Ctrl+C untuk stop")

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
