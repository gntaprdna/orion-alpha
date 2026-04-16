"""telegram_bot.handlers.basic — /start, /help, /ping

Command dasar untuk onboarding user.
"""
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from telegram_bot.config import BOT_NAME, BOT_VERSION
from telegram_bot.formatting import esc
from telegram_bot.keyboards import help_keyboard


# ═══════════════════════════════════════════════════════════════════════════════
# /start
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message."""
    user = update.effective_user
    name = user.first_name if user else "Trader"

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
    }
    content = content_map.get(category, HELP_HOME)

    await query.edit_message_text(
        content,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=help_keyboard(),
        disable_web_page_preview=True,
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
