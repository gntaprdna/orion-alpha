"""telegram_bot.handlers.basic — /start, /help, /ping, /upgrade, /status

Command dasar untuk onboarding user.
"""
import html
import logging
from datetime import datetime
from pathlib import Path

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from telegram import InlineKeyboardButton, InlineKeyboardMarkup

from core import saas
from core.config import WIB
from core.tier_config import (
    TIERS, all_tiers, get_tier, format_price_label, format_price_short,
)
from telegram_bot.config import (
    BOT_NAME, BOT_VERSION, ADMIN_CONTACT_USERNAME, OWNER_TELEGRAM_ID,
)
from telegram_bot.formatting import esc
from telegram_bot.keyboards import help_keyboard, upgrade_keyboard, upgrade_back_keyboard, start_keyboard, quick_help_keyboard, admin_upgrade_duration_keyboard


logger = logging.getLogger(__name__)

QRIS_PATH = Path(__file__).resolve().parent.parent / "assets" / "qris.png"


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
        f"👋 Halo, <b>{html.escape(name)}</b>!\n\n"
        f"<b>Orion Alpha</b> — swing analysis engine untuk saham IDX.\n"
        f"15 setup aktif · 12 indikator · Semua saham BEI\n\n"
        f"<b>🌅 Mulai dari sini:</b>\n"
        f"  /today         →  top 5 setup paling menarik hari ini ⭐\n"
        f"  /signal BBCA   →  sinyal BUY/SELL + entry, SL, TP\n"
        f"  /ihsg          →  kondisi IHSG + market regime\n"
        f"  /scan          →  screener saham per sektor\n\n"
        f"<b>⭐ Starter</b> <i>Rp 49.000/bln</i>\n"
        f"Chart · swing · FA · sizing · /alert · /watchlist · auto broadcast 15-min\n\n"
        f"<b>💎 Pro</b> <i>Rp 99.000/bln</i>\n"
        f"Backtest historis · walk-forward · /share PNG card\n\n"
        f"🎓 Baru pertama kali? /tutorial untuk walkthrough 5 step\n\n"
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

*🌅 Mulai Cepat*
/today \\- Top 5 setup paling menarik hari ini ⭐ NEW
/signal `KODE` \\- Analisis teknikal lengkap
/ihsg \\- Kondisi IHSG \\+ market regime
/scan `sektor` \\- Scan saham per sektor

*🎯 Analisis Saham*
/chart `KODE` \\- Chart candlestick ⭐
/price `KODE` \\- Harga terkini
/fa `KODE` \\- Analisis fundamental ⭐
/swing `KODE` \\- Swing screener 15 setup aktif ⭐
/sizing `KODE` \\- Position sizing & lot ⭐
/backtest `KODE` \\- Backtest historis 💎
/wfbt `KODE` \\- Walk\\-Forward Backtest 💎

*🌏 Pasar*
/regime \\- Market regime \\(Bull/Bear/Sideways\\)
/fascan \\- Scan fundamental undervalue ⭐
/fascreen \\- Custom FA filter \\(pe<15 roe>15\\) ⭐
/news \\- Berita pasar

*🛠 Personal* ⭐ Starter\\+
/alert `KODE >harga` \\- Set alert harga personal
/watchlist `add KODE` \\- Watchlist pribadi \\(max 50\\)
/kalkulator \\- Avg Down/Up \\+ Position Sizing
🔔 Auto swing alert 15 menit otomatis

*📚 Edukasi*
/edu `topik` \\- Materi trading \\(30 topik\\)
/tutorial \\- Walkthrough 5 step

*👤 Akun*
/status \\- Cek paket aktif
/upgrade \\- Info berlangganan

_🆓 Free \\| ⭐ Starter \\| 💎 Pro_
_Ketik kategori di bawah untuk detail_
"""

HELP_TEKNIKAL = """📊 *Analisis Teknikal*

*/today* \\- Top 5 setup hari ini:
• Scan watchlist \\(default \\+ personal\\)
• Filter quality ≥60 \\+ bullish
• Sorted by quality \\| top hit dapat tombol drill\\-down
• Beginner\\-friendly entry point
_Free \\& Starter\\+ \\| Personal di Starter\\+_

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
• Deteksi 15 setup aktif \\(Pullback, EMA200\\-Bounce, VCP, Wyckoff\\-Spring, dll\\)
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

*/wfbt `KODE` \\[period\\]* 💎 \\- Walk\\-Forward Backtest:
• Rolling train/test windows \\(no data leakage\\)
• Auto\\-optimasi threshold per window
• OOS equity curve \\+ drawdown chart
• Robustness score \\(% window profit\\)
• Period: 1y, 2y, 3y
_Tersedia: Pro only_

*Contoh:*
`/fa BBCA` \\- fundamental BCA
`/fascan` \\- scan semua undervalue
`/backtest ADRO 2y` \\- backtest 2 tahun
`/wfbt BBRI 2y` \\- walk\\-forward backtest BBRI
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

*🔔 Auto Broadcast* ⭐ \\- Auto swing alert:
• Setup deteksi otomatis setiap 15 menit
• Dikirim ke chat saat jam bursa \\(09:00\\-16:00 WIB\\)
• Dedup: 1 alert per saham per hari \\(\\+ upgrade exception\\)
_Tersedia: Starter\\+_

*Contoh:*
`/scan perbankan`
`/fascan`
"""

HELP_PERSONAL = """🛠 *Tools Pribadi* — Starter\\+

*/alert `KODE >harga` \\[note\\]* ⭐ \\- Set price alert:
• Trigger saat harga melewati level \\(`>` atau `<`\\)
• Notifikasi langsung saat kena \\| 1 alert per trigger
• `/alert` \\- list alert aktif
• `/alert del 5` \\- hapus alert id 5
_Tersedia: Starter\\+_

*/watchlist add `KODE \\[KODE2\\]`* ⭐ \\- Watchlist pribadi:
• Max 50 saham per user
• Auto\\-broadcast scan personal \\+ default 64 saham
• `/watchlist` \\- list \\| `/watchlist scan` \\- scan setup
• `/watchlist del KODE` \\- hapus \\| `/watchlist clear`
_Tersedia: Starter\\+_

*/kalkulator* ⭐ \\- Tools hitungan:
• Avg Down \\(turunkan rata\\-rata harga beli\\)
• Avg Up \\(piramida posisi profit\\)
• Position Sizing \\(% risk \\+ stop\\-loss → lot\\)
• Avg Porto \\(blended cost basis multi\\-trade\\)
_Tersedia: Starter\\+_

*🔔 Auto Swing Alert* ⭐ \\- Push otomatis:
• Scan 64 saham bandar/momentum tiap 15 menit
• Setup quality ≥65 langsung kirim DM
• Dedup: 1 alert per saham per hari
• Plus saham di /watchlist personal kamu
_Tersedia: Starter\\+_

*Contoh kombinasi power user:*
`/watchlist add VKTR BNBR KOTA`
`/alert VKTR >1000`
`/kalkulator` \\- pilih tools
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
    "💎 <b>Paket Langganan Orion Alpha</b>\n"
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
    "✓ /alert · /watchlist pribadi\n"
    "✓ 🔔 Auto swing alert 15 menit\n"
    "\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "💎 <b>PRO</b> · Rp 99.000/bulan\n"
    "━━━━━━━━━━━━━━━━━━━━\n"
    "Semua Starter plus:\n"
    "✓ /backtest + /wfbt historis\n"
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
        "personal":     HELP_PERSONAL,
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
def _build_upgrade_home() -> str:
    """Generate /upgrade home text dari core.tier_config.TIERS — single
    source of truth untuk pricing + features. Kalau tier berubah, edit di
    core/tier_config.py, di sini ikut update otomatis."""
    parts = ["💎 <b>Paket Langganan Orion Alpha</b>\n\n"]
    sep = "━━━━━━━━━━━━━━━━━━━━"
    for name, tier in all_tiers():
        bullets = "\n".join(f"• {f}" for f in tier["features"])
        # Header — Free pakai "Gratis", paid bold "Rp X/bulan"
        if tier["price_idr"] == 0:
            header = f"{tier['emoji']} <b>{tier['label'].upper()}</b> · {tier['price_label']}"
        else:
            header = f"{tier['emoji']} <b>{tier['label'].upper()}</b> · <b>{tier['price_label']}</b>"
        # Body prefix: Free = no prefix, Paid = "Semua <prev_tier> plus:"
        prefix = ""
        if name == "starter":
            prefix = "Semua Free plus:\n"
        elif name == "pro":
            prefix = "Semua Starter plus:\n"
        parts.append(f"{sep}\n{header}\n{sep}\n{prefix}{bullets}\n\n")
    parts.append("<i>Pilih paket di bawah untuk bayar via QRIS ↓</i>")
    return "".join(parts)


_UPGRADE_HOME = _build_upgrade_home()


def _payment_caption(plan: str, user_id: int) -> str:
    """Caption untuk QRIS photo. Hard-limit Telegram = 1024 chars; keep tight.

    Pricing + label dari core.tier_config — single source of truth.
    """
    tier = get_tier(plan)
    label = f"{tier['label']} — {tier['price_label']}"
    # Format raw IDR with thousand separator (49.000 / 99.000) — Indonesian dot style
    harga = f"{tier['price_idr']:,}".replace(",", ".")
    icon = tier["emoji"]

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
        f"1.  Scan QRIS di atas, bayar  <b>Rp {harga}</b>\n"
        f"     <i>(semua app: GoPay, OVO, DANA, ShopeePay, BCA Mobile, dll)</i>\n\n"
        f"2.  DM admin dengan screenshot bukti bayar:\n"
        f"{admin_line}\n"
        f"    • Telegram ID:  <code>{user_id}</code>\n"
        f"    • Paket:  {icon} {label}\n\n"
        f"3.  Akses aktif dalam &lt;1 jam\n\n"
        f"<i>Simpan Telegram ID kamu:  <code>{user_id}</code></i>"
    )


def _payment_keyboard(plan: str) -> InlineKeyboardMarkup:
    """Keyboard halaman pembayaran QRIS — claim + DM admin + back.

    "Saya Sudah Bayar" auto-DMs owner dengan structured claim
    (user info + prefilled /addpremium) supaya reconciliation cepat.
    """
    rows = [[
        InlineKeyboardButton(
            "✅ Saya Sudah Bayar",
            callback_data=f"upgrade:claim_{plan}",
        ),
    ]]
    if ADMIN_CONTACT_USERNAME:
        rows.append([
            InlineKeyboardButton(
                f"💬 Kirim Bukti ke @{ADMIN_CONTACT_USERNAME}",
                url=f"https://t.me/{ADMIN_CONTACT_USERNAME}",
            ),
        ])
    rows.append([
        InlineKeyboardButton("← Kembali", callback_data="upgrade:home"),
    ])
    return InlineKeyboardMarkup(rows)


def _post_claim_keyboard() -> InlineKeyboardMarkup:
    """Keyboard setelah claim sukses — claim button removed, DM admin tetap."""
    rows = []
    if ADMIN_CONTACT_USERNAME:
        rows.append([
            InlineKeyboardButton(
                f"💬 Kirim Bukti ke @{ADMIN_CONTACT_USERNAME}",
                url=f"https://t.me/{ADMIN_CONTACT_USERNAME}",
            ),
        ])
    rows.append([
        InlineKeyboardButton("← Kembali", callback_data="upgrade:home"),
    ])
    return InlineKeyboardMarkup(rows)


async def _notify_owner_claim(context, user, plan: str) -> bool:
    """DM owner tentang klaim bayar. Return True kalau berhasil terkirim."""
    if not OWNER_TELEGRAM_ID:
        logger.info("Skip owner-claim DM: OWNER_TELEGRAM_ID belum diset")
        return False

    uid = user.id
    uname = f"@{user.username}" if user.username else "(no @username)"
    name  = user.first_name or "—"
    if user.last_name:
        name = f"{name} {user.last_name}"
    plan_label = ("⭐ Starter (Rp 49.000)" if plan == "starter"
                  else "💎 Pro (Rp 99.000)")
    now_wib = datetime.now(WIB).strftime("%Y-%m-%d %H:%M WIB")

    msg = (
        f"🔔 <b>Klaim Bayar — {plan_label}</b>\n\n"
        f"<b>User</b>:  {html.escape(name)}  {html.escape(uname)}\n"
        f"<b>Telegram ID</b>:  <code>{uid}</code>\n"
        f"<b>Klaim time</b>:  {now_wib}\n\n"
        f"✅ <b>Verifikasi bukti bayar dulu</b>, lalu tap durasi untuk aktivasi:"
    )

    try:
        await context.bot.send_message(
            chat_id=OWNER_TELEGRAM_ID,
            text=msg,
            parse_mode=ParseMode.HTML,
            reply_markup=admin_upgrade_duration_keyboard(uid, plan),
        )
        return True
    except Exception as e:
        logger.warning(f"Gagal DM owner tentang klaim uid={uid}: {e}")
        return False


async def _notify_owner_trial(context, user) -> bool:
    """DM owner permintaan trial gratis + keyboard grant (tap 1 bln = Starter). """
    if not OWNER_TELEGRAM_ID:
        logger.info("Skip owner-trial DM: OWNER_TELEGRAM_ID belum diset")
        return False

    uid = user.id
    uname = f"@{user.username}" if user.username else "(no @username)"
    name = user.first_name or "—"
    if user.last_name:
        name = f"{name} {user.last_name}"
    now_wib = datetime.now(WIB).strftime("%Y-%m-%d %H:%M WIB")

    msg = (
        f"🎁 <b>Permintaan Trial Gratis</b>\n\n"
        f"<b>User</b>:  {html.escape(name)}  {html.escape(uname)}\n"
        f"<b>Telegram ID</b>:  <code>{uid}</code>\n"
        f"<b>Waktu</b>:  {now_wib}\n\n"
        f"Approve = tap <b>1 bln</b> (kasih Starter). Abaikan / ✖️ Tutup = tolak."
    )
    try:
        await context.bot.send_message(
            chat_id=OWNER_TELEGRAM_ID,
            text=msg,
            parse_mode=ParseMode.HTML,
            reply_markup=admin_upgrade_duration_keyboard(uid, "starter"),
        )
        return True
    except Exception as e:
        logger.warning(f"Gagal DM owner tentang trial uid={uid}: {e}")
        return False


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

    # Detect message type: photo (caption) vs text-only. Telegram tidak
    # support edit_message_text() di message yang punya photo, jadi kita
    # delete+send untuk transisi photo↔text.
    msg = query.message
    is_photo = bool(msg and msg.photo)

    if action == "home":
        if is_photo:
            try:
                await msg.delete()
            except Exception:
                pass
            await msg.chat.send_message(
                _UPGRADE_HOME,
                parse_mode=ParseMode.HTML,
                reply_markup=upgrade_keyboard(),
            )
        else:
            await query.edit_message_text(
                _UPGRADE_HOME,
                parse_mode=ParseMode.HTML,
                reply_markup=upgrade_keyboard(),
            )
        return

    if action == "compare":
        # Harga row pulls from core.tier_config — auto-update kalau pricing
        # berubah. Feature row hardcoded karena per-command labels (vs broad
        # categories di tier features).
        free_p    = format_price_short("free")
        starter_p = format_price_short("starter")
        pro_p     = format_price_short("pro")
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
            f"{'/backtest + /wfbt':<22} {'✗':^6} {'✗':^8} {'✓':^5}\n"
            f"{'Auto swing alert':<22} {'✗':^6} {'✓':^8} {'✓':^5}\n"
            f"{'─'*45}\n"
            f"{'Harga/bulan':<22} {free_p:^6} {starter_p:^8} {pro_p:^5}"
            "</pre>"
        )
        await query.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=upgrade_back_keyboard(),
        )
        return

    if action == "trial":
        user = query.from_user
        # Sudah premium → ga perlu trial
        if saas.get_effective_plan(user_id) != "free":
            await query.answer("Kamu udah premium 😎 — ga perlu trial.", show_alert=True)
            return
        sent = await _notify_owner_trial(context, user) if user else False
        if sent:
            await query.answer(
                "🎁 Permintaan trial terkirim! Admin akan approve & aktivasi sebentar.",
                show_alert=True,
            )
        else:
            await query.answer(
                "⚠ Belum bisa proses trial otomatis. Hubungi admin langsung ya.",
                show_alert=True,
            )
        return

    if action in ("starter", "pro"):
        caption = _payment_caption(action, user_id)
        kb      = _payment_keyboard(action)

        if not QRIS_PATH.exists():
            # Fallback: kalau file QRIS hilang, kirim text-only (no crash).
            await query.edit_message_text(
                caption + "\n\n<i>⚠ QRIS image tidak tersedia — minta admin upload ulang</i>",
                parse_mode=ParseMode.HTML,
                reply_markup=kb,
            )
            return

        # Transisi text → photo: delete + send_photo.
        try:
            await msg.delete()
        except Exception:
            pass
        with QRIS_PATH.open("rb") as f:
            await msg.chat.send_photo(
                photo=f,
                caption=caption,
                parse_mode=ParseMode.HTML,
                reply_markup=kb,
            )
        return

    if action in ("claim_starter", "claim_pro"):
        plan = action.split("_", 1)[1]   # "starter" | "pro"
        user = query.from_user
        if not user:
            await query.answer("❌ User tidak terdeteksi", show_alert=True)
            return

        sent = await _notify_owner_claim(context, user, plan)

        if sent:
            await query.answer(
                "✅ Klaim terkirim. Admin akan verifikasi & aktivasi <1 jam.",
                show_alert=False,
            )
            banner = (
                "✅ <b>Klaim terkirim</b>  ·  "
                "<i>tunggu verifikasi admin (&lt;1 jam)</i>\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
            )
        else:
            await query.answer(
                "⚠ Auto-notif belum aktif. Kirim screenshot langsung ke admin.",
                show_alert=True,
            )
            banner = (
                "⚠ <b>Auto-notif gagal</b>  ·  "
                "<i>kirim screenshot langsung ke admin</i>\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
            )

        # Edit photo caption: prefix banner + remove claim button (anti-spam).
        # Telegram caption hard limit 1024 — banner ~80 chars + base ~480 = aman.
        if msg and msg.photo:
            try:
                new_caption = banner + _payment_caption(plan, user.id)
                await query.edit_message_caption(
                    caption=new_caption,
                    parse_mode=ParseMode.HTML,
                    reply_markup=_post_claim_keyboard(),
                )
            except Exception as e:
                logger.warning(f"edit_message_caption gagal: {e}")
        return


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
