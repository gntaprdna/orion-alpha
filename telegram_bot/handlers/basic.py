"""telegram_bot.handlers.basic — /start, /help, /ping, /upgrade, /status

Command dasar untuk onboarding user.
"""
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import saas
from telegram_bot.config import BOT_NAME, BOT_VERSION, PAYMENT_REKENING, PAYMENT_QRIS
from telegram_bot.formatting import esc
from telegram_bot.keyboards import help_keyboard


# ═══════════════════════════════════════════════════════════════════════════════
# /start
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message + auto-register user."""
    user = update.effective_user
    name = user.first_name if user else "Trader"
    # Auto-register ke DB
    if user:
        saas.ensure_user(user.id, user.username or user.first_name or "")

    msg = f"""👋 Halo *{esc(name)}*\\!

Selamat datang di *{esc(BOT_NAME)}* 📊
Bot analisis saham Indonesia \\(IDX/BEI\\) untuk trader pemula hingga berpengalaman\\.

*🚀 Mulai dari sini:*
• /signal BBCA \\- Analisis saham favorit
• /ihsg \\- Lihat kondisi pasar
• /scan \\- Scan saham per sektor
• /help \\- Semua perintah

*📚 Yang bisa saya bantu:*
• Analisis teknikal lengkap \\(RSI, MACD, EMA, dll\\)
• Analisis fundamental \\(PE, PB, ROE, Graham\\)
• Scan saham berdasar sinyal
• Berita pasar terkini
• Chart candlestick
• Backtest strategi

_⚠️ Bot ini untuk edukasi, bukan rekomendasi investasi resmi\\._
_Data delay \~15 menit\\. Always DYOR\\._

Ketik /help untuk daftar lengkap perintah\\.
"""
    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /help
# ═══════════════════════════════════════════════════════════════════════════════
HELP_HOME = """📖 *Daftar Perintah*

*🎯 Analisis Saham*
/signal `KODE` \\- Analisis teknikal lengkap
/chart `KODE` \\- Chart candlestick
/price `KODE` \\- Harga terkini
/fa `KODE` \\- Analisis fundamental

*🌏 Pasar*
/ihsg \\- Kondisi IHSG
/regime \\- Market regime \\(Bull/Bear/Sideways\\)
/scan `sektor` \\- Scan saham per sektor
/news \\- Berita pasar

*ℹ️ Lainnya*
/help \\- Bantuan ini
/start \\- Mulai ulang

*📌 Contoh:*
`/signal BBCA`
`/chart ADRO`
`/scan perbankan`
`/fa TLKM`

_Ketik kategori di bawah untuk penjelasan lebih detail_
"""

HELP_TEKNIKAL = """📊 *Analisis Teknikal*

*/signal `KODE`* \\- Analisis lengkap:
• Signal BUY/SELL/NETRAL
• Score 0\\-100 \\+ confluence 12 indikator
• Level Entry / Stop Loss / Take Profit
• Risk:Reward ratio
• Zona entry ideal

*/chart `KODE`* \\- Chart candlestick dengan:
• EMA 20/50/100/200
• Bollinger Bands
• Volume
• RSI \\+ MACD

*/price `KODE`* \\- Harga dan perubahan hari ini

*Contoh:*
`/signal BBCA` \\- analisis BCA
`/signal ADRO` \\- analisis Adaro
"""

HELP_FUNDAMENTAL = """💰 *Analisis Fundamental*

*/fa `KODE`* \\- Scoring fundamental 0\\-100:
• Valuasi \\(P/E, P/B, PEG\\)
• Profitabilitas \\(ROE, ROA, Net Margin\\)
• Kesehatan \\(D/E, Current Ratio\\)
• Growth \\(EPS, Revenue\\)
• Dividen \\(Yield, Payout\\)
• Graham Number \\(nilai wajar\\)

*Contoh:*
`/fa BBCA` \\- fundamental BCA
`/fa TLKM` \\- fundamental Telkom
"""

HELP_SCREENER = """🔍 *Screener Saham*

*/scan* \\- Scan 60\\+ saham watchlist
Pilih sektor atau scan semua:
• perbankan, energi, industri, telko
• consumer, emas, properti
• all \\(semua\\)

*/regime* \\- Kondisi market IHSG:
• 🟢 BULL \\- trend naik
• 🟡 SIDEWAYS \\- konsolidasi
• 🟠 KOREKSI \\- turun dari uptrend
• 🔴 BEAR \\- trend turun

*Contoh:*
`/scan perbankan`
`/scan`
"""

HELP_NEWS = """📰 *Berita Pasar*

*/news* \\- Berita terbaru:
• Global: Reuters, Investing\\.com
• Indonesia: CNBC ID, Bisnis\\.com, Kontan

Filter sumber via tombol inline\\.
"""

HELP_PREMIUM = """💎 *Paket Langganan*

*🆓 Free \\(gratis\\)*
• /price, /ihsg, /regime, /news — unlimited
• /signal — max 3x per hari
• /scan — per sektor \\(bukan semua\\)
• /chart, /fa — tidak tersedia

*⭐ Starter — Rp 39\\.000/bulan*
• Semua fitur Free \\+
• /signal — unlimited
• /chart — unlock
• /scan — semua sektor
• /fa — unlock

*💎 Pro — Rp 99\\.000/bulan*
• Semua fitur Starter \\+
• /backtest — unlock \\(Phase 2\\)

Ketik /upgrade untuk info cara berlangganan\\.
Ketik /status untuk cek paket aktif kamu\\.
"""


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show help menu with category buttons."""
    await update.message.reply_text(
        HELP_HOME,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=help_keyboard(),
        disable_web_page_preview=True,
    )


async def callback_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle help category button clicks."""
    query = update.callback_query
    await query.answer()

    category = query.data.split(":", 1)[1] if ":" in query.data else "home"
    content_map = {
        "home":         HELP_HOME,
        "teknikal":     HELP_TEKNIKAL,
        "fundamental":  HELP_FUNDAMENTAL,
        "screener":     HELP_SCREENER,
        "news":         HELP_NEWS,
        "premium":      HELP_PREMIUM,
    }
    content = content_map.get(category, HELP_HOME)

    await query.edit_message_text(
        content,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=help_keyboard(),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /upgrade — info cara berlangganan
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_upgrade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan info paket & cara bayar."""
    user = update.effective_user
    if user:
        saas.ensure_user(user.id, user.username or user.first_name or "")

    rekening = PAYMENT_REKENING or "Hubungi admin"
    qris_note = "\n📱 *QRIS:* tersedia \\(kirim /upgrade ke admin\\)" if PAYMENT_QRIS else ""

    msg = (
        "💎 *Paket Langganan SignalBot IDX*\n\n"
        "🆓 *Free* — Gratis\n"
        "• /signal max 3x/hari\n"
        "• /scan per sektor\n"
        "• /price, /ihsg, /regime, /news unlimited\n\n"
        "⭐ *Starter — Rp 39\\.000/bulan*\n"
        "• /signal unlimited\n"
        "• /chart unlock\n"
        "• /scan semua sektor\n"
        "• /fa unlock\n\n"
        "💎 *Pro — Rp 99\\.000/bulan*\n"
        "• Semua fitur Starter \\+\n"
        "• /backtest \\(coming soon\\)\n\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💳 *Cara Berlangganan:*\n\n"
        f"1\\. Transfer ke: `{esc(rekening)}`"
        f"{qris_note}\n"
        "2\\. Kirim bukti transfer \\+ Telegram ID kamu ke admin\n"
        "3\\. Akun aktif dalam \\<1 jam\n\n"
        "_Cara dapat Telegram ID: ketik /status_"
    )

    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN_V2)


# ═══════════════════════════════════════════════════════════════════════════════
# /status — cek plan aktif
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan status plan user."""
    user = update.effective_user
    if not user:
        await update.message.reply_text("❌ Tidak dapat mendeteksi user\\.", parse_mode=ParseMode.MARKDOWN_V2)
        return

    saas.ensure_user(user.id, user.username or user.first_name or "")
    plan       = saas.get_effective_plan(user.id)
    plan_label = saas.PLAN_LABELS.get(plan, plan)
    emoji      = saas.PLAN_EMOJI.get(plan, "🆓")
    db_user    = saas.get_user(user.id)
    expire     = db_user.get("expire_date") if db_user else None

    can_use, used, daily_limit = saas.check_signal_quota(user.id)
    quota_str = f"{used}/{daily_limit}" if daily_limit else "unlimited"

    lines = [
        f"👤 *Status Akun*\n",
        f"🆔 Telegram ID: `{user.id}`",
        f"{emoji} Plan: *{esc(plan_label)}*",
    ]
    if expire:
        lines.append(f"📅 Berlaku sampai: `{esc(expire)}`")
    lines.append(f"📊 /signal hari ini: {esc(quota_str)}")

    if plan == "free":
        lines.append("")
        lines.append("_Ketik /upgrade untuk upgrade paket_")

    await update.message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.MARKDOWN_V2,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /ping
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Latency check."""
    import time
    t0 = time.time()
    msg = await update.message.reply_text("🏓 Pong...")
    dt = round((time.time() - t0) * 1000)
    await msg.edit_text(f"🏓 Pong\\! Latency: *{dt}ms*", parse_mode=ParseMode.MARKDOWN_V2)


# ═══════════════════════════════════════════════════════════════════════════════
# Unknown command handler
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle unknown commands."""
    await update.message.reply_text(
        "❓ Perintah tidak dikenal\\. Ketik /help untuk daftar perintah\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )
