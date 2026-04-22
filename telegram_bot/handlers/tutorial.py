"""telegram_bot.handlers.tutorial — /tutorial interactive walkthrough.

5 step tutorial buat first-time user:
  1. Sinyal saham (/signal)
  2. Screener (/scan)
  3. Kondisi market (/regime)
  4. Fundamental (/fa)
  5. Alert pribadi (/alert)

Callback pattern: tut:step:<n>
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes


_STEPS: list[dict] = [
    {
        "title":  "1/5 · Sinyal Saham",
        "body": (
            "📈 <b>/signal KODE</b> adalah command paling sering dipakai.\n\n"
            "Bot akan hitung <b>12+ indikator</b> (RSI, MACD, trend, volume, "
            "Bollinger, dll) lalu kasih verdict: STRONG BUY / BUY / NETRAL / "
            "SELL / STRONG SELL — dengan entry, stop loss, dan target price.\n\n"
            "<b>Coba:</b> <code>/signal BBCA</code>"
        ),
    },
    {
        "title":  "2/5 · Screener Cepat",
        "body": (
            "🔍 <b>/scan</b> — scan 60+ saham di watchlist sekaligus.\n\n"
            "Hasil dibatasi saham yg lolos filter BUY/STRONG BUY. Bisa filter "
            "per sektor (Perbankan, Energi, Teknologi, dll).\n\n"
            "<b>Coba:</b> <code>/scan</code> atau <code>/scan Perbankan</code>"
        ),
    },
    {
        "title":  "3/5 · Kondisi Market",
        "body": (
            "🌍 <b>/regime</b> kasih tau kondisi market IDX sekarang: "
            "Bull / Bear / Sideways, plus data makro (IHSG, USD/IDR, Gold, Oil).\n\n"
            "Penting buat sizing & strategi — bull trend lebih aggressive, "
            "bear trend lebih hati-hati.\n\n"
            "<b>Coba:</b> <code>/regime</code>"
        ),
    },
    {
        "title":  "4/5 · Analisis Fundamental",
        "body": (
            "💰 <b>/fa KODE</b> — cek kesehatan fundamental perusahaan.\n\n"
            "Nilai 0-100 berdasarkan: Valuasi (P/E, P/B), Profitabilitas (ROE, "
            "margin), Kesehatan (D/E, Current Ratio), dan Growth. "
            "Termasuk Graham Number buat cek margin of safety.\n\n"
            "<b>Coba:</b> <code>/fa BBCA</code>"
        ),
    },
    {
        "title":  "5/5 · Alert Personal",
        "body": (
            "🔔 <b>/alert</b> — set alert kalau harga tembus level tertentu.\n\n"
            "Bot akan DM kamu otomatis saat kondisi terpenuhi (cek tiap 15 menit "
            "saat jam bursa).\n\n"
            "<b>Contoh:</b>\n"
            "<code>/alert BBCA &gt;9500</code>\n"
            "<code>/alert TLKM &lt;3000 cut loss plan</code>\n\n"
            "<i>Selamat — tutorial selesai!</i>\n"
            "Ketik /help untuk list command lengkap."
        ),
    },
]


def _nav_kb(step: int) -> InlineKeyboardMarkup:
    total = len(_STEPS)
    buttons = []
    row = []
    if step > 0:
        row.append(InlineKeyboardButton("← Mundur", callback_data=f"tut:step:{step-1}"))
    if step < total - 1:
        row.append(InlineKeyboardButton("Lanjut →", callback_data=f"tut:step:{step+1}"))
    if row:
        buttons.append(row)
    if step == total - 1:
        buttons.append([
            InlineKeyboardButton("✅ Selesai", callback_data="tut:done"),
            InlineKeyboardButton("📖 /help",   callback_data="help:home"),
        ])
    else:
        buttons.append([InlineKeyboardButton("⏭ Skip tutorial", callback_data="tut:done")])
    return InlineKeyboardMarkup(buttons)


def _render(step: int) -> tuple[str, InlineKeyboardMarkup]:
    s = _STEPS[max(0, min(step, len(_STEPS) - 1))]
    text = f"🎓 <b>{s['title']}</b>\n\n{s['body']}"
    return text, _nav_kb(step)


async def cmd_tutorial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text, kb = _render(0)
    await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)


async def callback_tutorial(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    action = query.data.split(":", 1)[1]

    if action == "done":
        await query.edit_message_text(
            "✅ <b>Tutorial selesai.</b>\n\n"
            "Coba /signal BBCA buat sinyal pertama, atau /help buat list lengkap.",
            parse_mode=ParseMode.HTML,
        )
        return

    if action.startswith("step:"):
        step = int(action.split(":", 1)[1])
        text, kb = _render(step)
        await query.edit_message_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
