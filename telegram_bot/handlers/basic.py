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
Bot analisis saham IDX untuk trader Indonesia — dari pemula sampai yang sudah berpengalaman\\.

*🆓 Coba gratis sekarang:*
• /signal BBCA \\- Sinyal BUY/SELL \\+ Entry/SL/TP
• /ihsg \\- Kondisi pasar & makro
• /scan \\- Scan saham per sektor
• /edu rsi \\- Belajar analisis teknikal

*⭐ Starter \\(Rp 49\\.000/bln\\):*
• /signal unlimited \\+ /chart candlestick
• /swing \\- Screener 20 swing setup
• /sizing \\- Kalkulasi lot & risiko
• /fa \\+ /fascan \\- Analisis fundamental
• /scan semua sektor

*💎 Pro \\(Rp 99\\.000/bln\\):*
• /backtest \\- Backtest historis 1y/2y/3y
• 🔔 Auto swing alert setiap 15 menit jam bursa

_⚠️ Untuk edukasi, bukan rekomendasi investasi\\._
_Data delay \~15 menit\\. Always DYOR\\._

/help \\- semua perintah \\| /upgrade \\- info berlangganan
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
/chart `KODE` \\- Chart candlestick ⭐
/price `KODE` \\- Harga terkini
/fa `KODE` \\- Analisis fundamental ⭐
/swing `KODE` \\- Swing screener 20 setup ⭐
/sizing `KODE` \\- Position sizing & lot ⭐
/backtest `KODE` \\- Backtest historis 💎

*🌏 Pasar*
/ihsg \\- Kondisi IHSG
/regime \\- Market regime \\(Bull/Bear/Sideways\\)
/scan `sektor` \\- Scan saham per sektor
/fascan \\- Scan fundamental undervalue ⭐
/news \\- Berita pasar

*📚 Edukasi*
/edu `topik` \\- Materi trading \\(30 topik\\)

*👤 Akun*
/status \\- Cek paket aktif
/upgrade \\- Info berlangganan

_🆓 Free \\| ⭐ Starter \\| 💎 Pro_
_Ketik kategori di bawah untuk detail_
"""

HELP_TEKNIKAL = """📊 *Analisis Teknikal*

*/signal `KODE`* \\- Analisis lengkap:
• Signal BUY/SELL/NETRAL
• Score 0\\-100 \\+ confluence 12 indikator
• Level Entry / Stop Loss / Take Profit
• Risk:Reward ratio
_Free: max 3x/hari \\| Starter: unlimited_

*/chart `KODE`* ⭐ \\- Chart candlestick:
• Candlestick \\+ Entry/SL/TP levels
• EMA 20/50/100/200 \\+ Bollinger Bands
• RSI \\+ MACD \\+ Volume
_Tersedia: Starter\\+_

*/swing `KODE`* ⭐ \\- Swing screener:
• Deteksi 20 setup \\(VCP, Breakout, Pullback, dll\\)
• Entry/SL/TP otomatis \\+ estimasi holding
• Checklist konfirmasi setup
_Tersedia: Starter\\+_

*/sizing `KODE` \\[modal\\]* ⭐ \\- Position sizing:
• 3 skenario \\(konservatif/normal/agresif\\)
• Kalkulasi lot & nominal optimal
• Max rugi \\+ potensi profit
_Tersedia: Starter\\+_

*/price `KODE`* \\- Harga dan perubahan hari ini

*Contoh:*
`/signal BBCA` \\- analisis BCA
`/swing ADRO` \\- swing setup Adaro
`/sizing BBCA 10000000` \\- sizing modal 10jt
"""

HELP_FUNDAMENTAL = """💰 *Analisis Fundamental*

*/fa `KODE`* ⭐ \\- Scoring fundamental 0\\-100:
• Valuasi \\(P/E, P/B, PEG\\)
• Profitabilitas \\(ROE, ROA, Net Margin\\)
• Kesehatan \\(D/E, Current Ratio\\)
• Growth \\(EPS, Revenue\\)
• Graham Number \\(nilai wajar\\)
_Tersedia: Starter\\+_

*/fascan* ⭐ \\- Scan fundamental semua watchlist:
• Top 10 saham undervalue \\(skor ≥ 55\\)
• Sorted by score \\+ Graham margin of safety
_Tersedia: Starter\\+_

*/backtest `KODE` \\[period\\]* 💎 \\- Backtest historis:
• Win rate, net return, max drawdown
• Profit factor \\+ avg R:R
• Top setup berdasar performa
• Period: 1y, 2y, 3y
_Tersedia: Pro only_

*Contoh:*
`/fa BBCA` \\- fundamental BCA
`/fascan` \\- scan semua undervalue
`/backtest ADRO 2y` \\- backtest 2 tahun
"""

HELP_SCREENER = """🔍 *Screener Saham*

*/scan* \\- Scan 60\\+ saham watchlist:
• Pilih sektor: perbankan, energi, industri, telko, consumer, emas, properti
• Scan semua sektor ⭐ \\(Starter\\+\\)
_Free: per sektor \\| Starter: semua sektor_

*/fascan* ⭐ \\- Scan fundamental undervalue
_Tersedia: Starter\\+_

*/regime* \\- Kondisi market IHSG:
• 🟢 BULL \\- trend naik
• 🟡 SIDEWAYS \\- konsolidasi
• 🟠 KOREKSI \\- turun dari uptrend
• 🔴 BEAR \\- trend turun

*🔔 Auto Broadcast* 💎 \\- Khusus Pro:
• Swing alert otomatis setiap 15 menit
• Dikirim langsung ke chat saat jam bursa
_Tersedia: Pro only_

*Contoh:*
`/scan perbankan`
`/fascan`
"""

HELP_NEWS = """📰 *Berita & Edukasi*

*/news* \\- Berita terbaru:
• Global: Reuters, Investing\\.com
• Indonesia: CNBC ID, Bisnis\\.com, Kontan
• Per emiten: `/news BBCA`

*/edu `topik`* 🆓 \\- Materi edukasi trading:
• 30\\+ topik: RSI, MACD, EMA, Candlestick, dll
• Strategi: swing, breakout, position sizing
• Fundamental: PE ratio, Graham, ROE
• Makro: suku bunga, inflasi, dll
_Gratis untuk semua user_

*Contoh:*
`/news` \\- berita terkini
`/news BBCA` \\- berita BCA
`/edu rsi` \\- pelajari RSI
`/edu` \\- daftar semua topik
"""

HELP_PREMIUM = """💎 *Paket Langganan*

*🆓 Free — Gratis*
• /signal — max 3x/hari
• /scan — per sektor saja
• /price, /ihsg, /regime, /news, /edu — unlimited
• /chart, /fa, /swing, /sizing tidak tersedia

*⭐ Starter — Rp 49\\.000/bulan*
• Semua fitur Free \\+
• /signal — unlimited
• /chart — candlestick \\+ indikator
• /scan — semua sektor
• /fa — analisis fundamental
• /swing — screener 20 swing setup
• /sizing — position sizing & lot
• /fascan — scan fundamental watchlist

*💎 Pro — Rp 99\\.000/bulan*
• Semua fitur Starter \\+
• /backtest — backtest historis 1y/2y/3y
• 🔔 Auto swing alert setiap 15 menit saat jam bursa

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
        "💎 *Paket Langganan Orion*\n\n"
        "🆓 *Free — Gratis*\n"
        "• /signal max 3x/hari\n"
        "• /scan per sektor saja\n"
        "• /price, /ihsg, /regime, /news, /edu unlimited\n\n"
        "⭐ *Starter — Rp 49\\.000/bulan*\n"
        "• /signal unlimited\n"
        "• /chart — candlestick \\+ indikator\n"
        "• /scan — semua sektor\n"
        "• /fa — analisis fundamental\n"
        "• /swing — screener 20 swing setup\n"
        "• /sizing — position sizing & lot\n"
        "• /fascan — scan fundamental watchlist\n\n"
        "💎 *Pro — Rp 99\\.000/bulan*\n"
        "• Semua fitur Starter \\+\n"
        "• /backtest — backtest historis 1y/2y/3y\n"
        "• 🔔 Auto swing alert 15 menit saat jam bursa\n\n"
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
