"""telegram_bot.handlers.basic — /start, /help, /ping, /upgrade, /status

Command dasar untuk onboarding user.
"""
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from core import saas
from telegram_bot.config import (
    BOT_NAME, BOT_VERSION, PAYMENT_REKENING, PAYMENT_QRIS, ADMIN_CONTACT_USERNAME,
)
from telegram_bot.formatting import esc
from telegram_bot.keyboards import help_keyboard, upgrade_keyboard, upgrade_back_keyboard, start_keyboard, quick_help_keyboard


# ═══════════════════════════════════════════════════════════════════════════════
# /start
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message + auto-register user."""
    user = update.effective_user
    name = user.first_name if user else "Trader"
    if user:
        saas.ensure_user(user.id, user.username or user.first_name or "")

    msg = (
        f"👋 Halo, <b>{name}</b>!\n\n"
        f"<b>Orion</b> — Analisis saham IDX untuk trader Indonesia.\n\n"
        f"🎓 <b>Baru pertama kali?</b> Ketik /tutorial untuk walkthrough 5 step.\n\n"
        f"<b>Coba gratis sekarang:</b>\n"
        f"  /signal BBCA  —  sinyal + entry/SL/TP\n"
        f"  /ihsg         —  kondisi pasar & makro\n"
        f"  /scan         —  screener 60+ saham\n"
        f"  /edu rsi      —  30 topik edukasi\n\n"
        f"<b>Starter</b> <i>Rp 49.000/bln</i> — unlock chart, swing,\n"
        f"FA, sizing, kalkulator + unlimited signal\n\n"
        f"<b>Pro</b> <i>Rp 99.000/bln</i> — backtest + auto alert\n\n"
        f"<i>Data delay ~15 menit · Bukan rekomendasi investasi</i>"
    )
    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.HTML,
        reply_markup=start_keyboard(),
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

HELP_PREMIUM = (
    "💎 <b>Paket Langganan Orion</b>\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "🆓 <b>FREE</b> · Gratis\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "• 3× /signal per hari\n"
    "• /scan per sektor\n"
    "• /price · /ihsg · /regime\n"
    "• /news · /edu\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "⭐ <b>STARTER</b> · Rp 49.000/bulan\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "Semua Free plus:\n"
    "✓ /signal unlimited\n"
    "✓ /chart · /swing\n"
    "✓ /fa · /fascan · /fascreen\n"
    "✓ /sizing · /kalkulator\n"
    "✓ /scan semua sektor\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "💎 <b>PRO</b> · Rp 99.000/bulan\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "Semua Starter plus:\n"
    "✓ /backtest historis\n"
    "✓ /alert · /watchlist pribadi\n"
    "✓ 🔔 Auto swing alert\n"
    "✓ 🎨 /share PNG card\n"
    "\n"
    "<i>Ketik /upgrade untuk berlangganan</i>\n"
    "<i>Ketik /status untuk cek paket aktif</i>"
)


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
    # HELP_PREMIUM pakai HTML, sisanya MarkdownV2
    mode = ParseMode.HTML if category == "premium" else ParseMode.MARKDOWN_V2

    await query.edit_message_text(
        content,
        parse_mode=mode,
        reply_markup=help_keyboard(),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /upgrade — info cara berlangganan
# ═══════════════════════════════════════════════════════════════════════════════
_UPGRADE_HOME = (
    "💎 <b>Paket Langganan Orion</b>\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "🆓 <b>FREE</b> · Gratis\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "• 3× /signal per hari\n"
    "• /scan per sektor\n"
    "• /price · /ihsg · /regime\n"
    "• /news · /edu\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "⭐ <b>STARTER</b> · <b>Rp 49.000/bulan</b>\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "Semua Free plus:\n"
    "✓ /signal unlimited\n"
    "✓ /chart · /swing\n"
    "✓ /fa · /fascan · /fascreen\n"
    "✓ /sizing · /kalkulator\n"
    "✓ /scan semua sektor\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "💎 <b>PRO</b> · <b>Rp 99.000/bulan</b>\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "Semua Starter plus:\n"
    "✓ /backtest historis\n"
    "✓ /alert · /watchlist pribadi\n"
    "✓ 🔔 Auto swing alert 15 menit\n"
    "✓ 🎨 /share PNG card\n"
    "\n"
    "<i>Pilih paket di bawah untuk cara bayar ↓</i>"
)


def _payment_msg(plan: str, user_id: int) -> str:
    rekening = PAYMENT_REKENING or "—  (hubungi admin)"
    qris_line = f"\n    atau via QRIS (minta ke admin)" if PAYMENT_QRIS else ""
    label  = "Starter — Rp 49.000/bulan" if plan == "starter" else "Pro — Rp 99.000/bulan"
    harga  = "49.000" if plan == "starter" else "99.000"
    icon   = "⭐" if plan == "starter" else "💎"

    if ADMIN_CONTACT_USERNAME:
        admin_line = (
            f'    👤 Admin: <a href="https://t.me/{ADMIN_CONTACT_USERNAME}">'
            f"@{ADMIN_CONTACT_USERNAME}</a>  <i>(tap untuk DM)</i>"
        )
    else:
        admin_line = "    👤 Admin: <i>(hubungi admin — username belum diset)</i>"

    return (
        f"{icon}  <b>{label}</b>\n\n"
        f"<b>Cara berlangganan:</b>\n\n"
        f"1.  Transfer  <b>Rp {harga}</b>  ke:\n"
        f"    <code>{rekening}</code>{qris_line}\n\n"
        f"2.  DM admin dengan bukti transfer + info:\n"
        f"{admin_line}\n"
        f"    • Telegram ID: <code>{user_id}</code>\n"
        f"    • Paket: {icon} {label}\n\n"
        f"3.  Akses aktif dalam &lt;1 jam\n\n"
        f"<i>Simpan Telegram ID kamu: <code>{user_id}</code></i>"
    )


def _payment_keyboard(plan: str) -> InlineKeyboardMarkup:
    """Keyboard halaman pembayaran — DM admin + back."""
    rows = []
    if ADMIN_CONTACT_USERNAME:
        rows.append([
            InlineKeyboardButton(
                f"💬 DM Admin @{ADMIN_CONTACT_USERNAME}",
                url=f"https://t.me/{ADMIN_CONTACT_USERNAME}",
            ),
        ])
    rows.append([
        InlineKeyboardButton("← Kembali", callback_data="upgrade:home"),
    ])
    return InlineKeyboardMarkup(rows)


async def cmd_upgrade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan info paket & cara bayar."""
    user = update.effective_user
    if user:
        saas.ensure_user(user.id, user.username or user.first_name or "")

    await update.message.reply_text(
        _UPGRADE_HOME,
        parse_mode=ParseMode.HTML,
        reply_markup=upgrade_keyboard(),
    )


async def callback_upgrade(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle tombol pilih paket di /upgrade."""
    query = update.callback_query
    await query.answer()
    action  = query.data.split(":", 1)[1]
    user_id = query.from_user.id if query.from_user else 0

    if action == "home":
        await query.edit_message_text(
            _UPGRADE_HOME,
            parse_mode=ParseMode.HTML,
            reply_markup=upgrade_keyboard(),
        )
        return

    if action == "compare":
        text = (
            "📊  <b>Perbandingan Paket</b>\n\n"
            "<pre>"
            f"{'Fitur':<22} {'Free':^6} {'Starter':^8} {'Pro':^5}\n"
            f"{'─'*45}\n"
            f"{'/signal':<22} {'3×/hr':^6} {'∞':^8} {'∞':^5}\n"
            f"{'/chart':<22} {'✗':^6} {'✓':^8} {'✓':^5}\n"
            f"{'/swing':<22} {'✗':^6} {'✓':^8} {'✓':^5}\n"
            f"{'/fa + /fascan':<22} {'✗':^6} {'✓':^8} {'✓':^5}\n"
            f"{'/sizing + /kalkulator':<22} {'✗':^6} {'✓':^8} {'✓':^5}\n"
            f"{'/scan semua sektor':<22} {'✗':^6} {'✓':^8} {'✓':^5}\n"
            f"{'/backtest':<22} {'✗':^6} {'✗':^8} {'✓':^5}\n"
            f"{'Auto swing alert':<22} {'✗':^6} {'✗':^8} {'✓':^5}\n"
            f"{'─'*45}\n"
            f"{'Harga/bulan':<22} {'0':^6} {'49rb':^8} {'99rb':^5}"
            "</pre>"
        )
        await query.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=upgrade_back_keyboard(),
        )
        return

    if action in ("starter", "pro"):
        await query.edit_message_text(
            _payment_msg(action, user_id),
            parse_mode=ParseMode.HTML,
            reply_markup=_payment_keyboard(action),
            disable_web_page_preview=True,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# /status — cek plan aktif
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan status plan user."""
    user = update.effective_user
    if not user:
        await update.message.reply_text("❌ Tidak dapat mendeteksi user.")
        return

    saas.ensure_user(user.id, user.username or user.first_name or "")
    plan       = saas.get_effective_plan(user.id)
    plan_label = saas.PLAN_LABELS.get(plan, plan)
    emoji      = saas.PLAN_EMOJI.get(plan, "🆓")
    db_user    = saas.get_user(user.id)
    expire     = db_user.get("expire_date") if db_user else None

    _, used, daily_limit = saas.check_signal_quota(user.id)
    quota_str = "unlimited" if not daily_limit else f"{used}/{daily_limit} hari ini"

    lines = [
        "👤  <b>Status Akun</b>\n",
        f"🆔  Telegram ID  <code>{user.id}</code>",
        f"{emoji}  Paket  <b>{plan_label}</b>",
    ]
    if expire:
        lines.append(f"📅  Berlaku sampai  <code>{expire}</code>")
    lines.append(f"📊  /signal  {quota_str}")

    await update.message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.HTML,
        reply_markup=upgrade_keyboard() if plan == "free" else None,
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
        "❓ Perintah tidak dikenal\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=quick_help_keyboard(),
    )
