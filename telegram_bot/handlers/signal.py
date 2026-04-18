"""telegram_bot.handlers.signal — /signal, /chart, /price, /ihsg

Handler analisis teknikal yang panggil core/ modules.
"""
import asyncio
import io
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.signal_engine import generate_signal
from core.charts import generate_chart, generate_full_chart
from core.data import get_price, get_macro
from core.cache import cached_signal, cached_macro
from core import saas

from telegram_bot.formatting import (
    format_signal_simple, format_signal_detail, format_price,
    format_ihsg, esc, fmt_rupiah, fmt_pct, fmt_num, trend_arrow,
)
from telegram_bot.keyboards import signal_keyboard, chart_period_keyboard


# ═══════════════════════════════════════════════════════════════════════════════
# /signal KODE
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send full signal analysis."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/signal KODE`\nContoh: `/signal BBCA`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    # ── Quota check ──────────────────────────────────────────────────────────
    can_use, used, daily_limit = saas.check_signal_quota(uid)
    if not can_use:
        await update.message.reply_text(
            f"⚠️ *Kuota /signal habis\\!*\n\n"
            f"Kamu sudah pakai /signal *{used}x* hari ini \\(max {daily_limit}x untuk Free\\)\\.\n\n"
            "Upgrade ke *Starter* untuk /signal unlimited:\n"
            "👉 Ketik /upgrade",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    code = args[0].upper().strip()
    await update.message.chat.send_action("typing")

    # Run signal analysis in thread (it's CPU/IO heavy)
    loop = asyncio.get_event_loop()
    try:
        r = await loop.run_in_executor(None, cached_signal, code)
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error menganalisis *{esc(code)}*: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if r is None:
        await update.message.reply_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\. Cek kode saham\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    # Catat pemakaian quota
    saas.use_signal_quota(uid)

    msg = format_signal_simple(r)
    # Tampilkan sisa quota untuk Free user
    plan = saas.get_effective_plan(uid)
    if plan == "free":
        _, used_now, limit = saas.check_signal_quota(uid)
        sisa = limit - used_now if limit else 0
        msg += f"\n\n_💡 Sisa kuota signal hari ini: {sisa}x \\| /upgrade untuk unlimited_"

    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /chart KODE [period]
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_chart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send full chart PNG (3 panel + Entry/SL/TP levels + patterns)."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/chart KODE [period]`\nContoh: `/chart BBCA 3mo`\n"
            "Period: 3mo, 6mo, 1y, 3y",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    # ── Plan check ───────────────────────────────────────────────────────────
    if not saas.can_use_chart(uid):
        await update.message.reply_text(
            "🔒 */chart* tersedia mulai paket *Starter*\\.\n\n"
            "Upgrade sekarang dan dapatkan:\n"
            "• /chart candlestick \\+ Entry/SL/TP\n"
            "• /signal unlimited\n"
            "• /fa fundamental analysis\n\n"
            "👉 Ketik /upgrade \\(Rp 49\\.000/bulan\\)",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    code = args[0].upper().strip()
    period = args[1] if len(args) > 1 else "3mo"
    valid_periods = ["3mo", "6mo", "1y", "3y", "5y"]
    if period not in valid_periods:
        period = "3mo"

    await update.message.chat.send_action("upload_photo")

    loop = asyncio.get_event_loop()
    try:
        # generate_full_chart returns (buf, patterns, levels)
        result = await loop.run_in_executor(None, generate_full_chart, code, period)
        buf, patterns, levels = result if result else (None, [], {})
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error generate chart *{esc(code)}*: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if buf is None:
        await update.message.reply_text(
            f"❌ Data chart tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    # Caption with key levels
    caption_parts = [f"📈 *{esc(code)}* \\- Chart {esc(period.upper())}"]
    if levels:
        entry = levels.get("entry")
        sl = levels.get("sl")
        tp1 = levels.get("tp1")
        tp2 = levels.get("tp2")
        rr = levels.get("rr")
        if entry and sl and tp1:
            caption_parts.append("")
            caption_parts.append(f"🎯 Entry: Rp {esc(f'{entry:,.0f}')}")
            caption_parts.append(f"🛑 SL: Rp {esc(f'{sl:,.0f}')}")
            caption_parts.append(f"✅ TP1: Rp {esc(f'{tp1:,.0f}')}" + (f" · TP2: Rp {esc(f'{tp2:,.0f}')}" if tp2 else ""))
            if rr:
                caption_parts.append(f"⚖️ R:R 1:{esc(rr)}")

    if patterns:
        pattern_names = [p.get("name", "?") for p in patterns[:3] if isinstance(p, dict)]
        if pattern_names:
            caption_parts.append("")
            caption_parts.append(f"🔍 Pattern: {esc(', '.join(pattern_names))}")

    caption = "\n".join(caption_parts)
    # Telegram caption max 1024 chars
    if len(caption) > 1000:
        caption = caption[:1000] + "\\.\\.\\."

    buf.seek(0)
    await update.message.reply_photo(
        photo=buf,
        caption=caption,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=chart_period_keyboard(code, active_period=period),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /price KODE
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send current price."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/price KODE`\nContoh: `/price BBCA`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    code = args[0].upper().strip()
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, get_price, code)

    if r is None:
        await update.message.reply_text(
            f"❌ Data harga tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    # get_price return dict with different keys; normalize
    msg = format_price({
        "code": code,
        "price": r.get("price"),
        "change": r.get("change"),
        "pct": r.get("pct"),
        "volume": r.get("volume"),
    })
    await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN_V2)


# ═══════════════════════════════════════════════════════════════════════════════
# /ihsg
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_ihsg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send IHSG info + macro data."""
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    # Use get_macro — gives IHSG + USDIDR + Gold + Oil
    try:
        m = await loop.run_in_executor(None, cached_macro)
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error ambil data: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if not m:
        await update.message.reply_text(
            "❌ Data pasar tidak tersedia\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    # Build IHSG-focused message + other macro
    lines = ["*📊 IHSG & Pasar Global*", ""]
    ihsg = m.get("IHSG")
    if ihsg:
        arrow = trend_arrow(ihsg.get("pct", 0))
        lines.append(f"{arrow} *IHSG:* {fmt_rupiah(ihsg.get('price'))}")
        lines.append(f"   {fmt_pct(ihsg.get('pct'))} \\({fmt_rupiah(ihsg.get('change'))}\\)")
        lines.append("")

    usd = m.get("USDIDR")
    if usd:
        arrow = trend_arrow(usd.get("pct", 0))
        lines.append(f"{arrow} *USD/IDR:* {fmt_rupiah(usd.get('price'))} \\({fmt_pct(usd.get('pct'))}\\)")

    gold = m.get("GOLD")
    if gold:
        arrow = trend_arrow(gold.get("pct", 0))
        lines.append(f"{arrow} *Gold:* \\${fmt_rupiah(gold.get('price'), 2)} \\({fmt_pct(gold.get('pct'))}\\)")

    oil = m.get("OIL")
    if oil:
        arrow = trend_arrow(oil.get("pct", 0))
        lines.append(f"{arrow} *Oil Brent:* \\${fmt_rupiah(oil.get('price'), 2)} \\({fmt_pct(oil.get('pct'))}\\)")

    lines.append("")
    lines.append("_Ketik /regime untuk analisis kondisi pasar lebih lengkap_")

    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)


# ═══════════════════════════════════════════════════════════════════════════════
# CALLBACK HANDLERS — tombol inline
# ═══════════════════════════════════════════════════════════════════════════════
async def callback_signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'signal:CODE' callback (dari tombol Back to Signal)."""
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    code = parts[1].upper() if len(parts) > 1 else ""

    await query.message.chat.send_action("typing")
    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, cached_signal, code)

    if r is None:
        await query.edit_message_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    msg = format_signal_simple(r)
    try:
        await query.edit_message_text(
            msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=signal_keyboard(code),
        )
    except Exception:
        # If edit fails (e.g. message was a photo), send new message
        await query.message.reply_text(
            msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=signal_keyboard(code),
        )


async def callback_chart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'chart:CODE:PERIOD' callback."""
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0
    saas.ensure_user(uid, getattr(query.from_user, "username", "") or "")

    if not saas.can_use_chart(uid):
        await query.answer("🔒 /chart untuk Starter+. Ketik /upgrade", show_alert=True)
        return

    await query.answer("Memuat chart...")
    parts = query.data.split(":")
    code = parts[1].upper() if len(parts) > 1 else ""
    period = parts[2] if len(parts) > 2 else "3mo"

    await query.message.chat.send_action("upload_photo")
    loop = asyncio.get_event_loop()
    try:
        result = await loop.run_in_executor(None, generate_full_chart, code, period)
        buf, patterns, levels = result if result else (None, [], {})
    except Exception as e:
        await query.message.reply_text(
            f"❌ Error generate chart *{esc(code)}*: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if buf is None:
        await query.message.reply_text(
            f"❌ Chart tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    caption_parts = [f"📈 *{esc(code)}* \\- Chart {esc(period.upper())}"]
    if levels:
        entry = levels.get("entry")
        sl = levels.get("sl")
        tp1 = levels.get("tp1")
        tp2 = levels.get("tp2")
        rr = levels.get("rr")
        if entry and sl and tp1:
            caption_parts.append("")
            caption_parts.append(f"🎯 Entry: Rp {esc(f'{entry:,.0f}')}")
            caption_parts.append(f"🛑 SL: Rp {esc(f'{sl:,.0f}')}")
            caption_parts.append(f"✅ TP1: Rp {esc(f'{tp1:,.0f}')}" + (f" · TP2: Rp {esc(f'{tp2:,.0f}')}" if tp2 else ""))
            if rr:
                caption_parts.append(f"⚖️ R:R 1:{esc(rr)}")

    if patterns:
        pattern_names = [p.get("name", "?") for p in patterns[:3] if isinstance(p, dict)]
        if pattern_names:
            caption_parts.append("")
            caption_parts.append(f"🔍 Pattern: {esc(', '.join(pattern_names))}")

    caption = "\n".join(caption_parts)
    if len(caption) > 1000:
        caption = caption[:1000] + "\\.\\.\\."

    buf.seek(0)
    await query.message.reply_photo(
        photo=buf,
        caption=caption,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=chart_period_keyboard(code, active_period=period),
    )


async def callback_detail(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'detail:CODE' callback — show detail teknikal."""
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    code = parts[1].upper() if len(parts) > 1 else ""

    await query.message.chat.send_action("typing")
    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, cached_signal, code)

    if r is None:
        await query.message.reply_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    msg = format_signal_detail(r)
    await query.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


async def callback_swing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'swing:CODE' callback — show swing setup from signal keyboard."""
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0
    saas.ensure_user(uid, getattr(query.from_user, "username", "") or "")

    if not saas.can_use_swing(uid):
        await query.answer("🔒 /swing untuk Starter+. Ketik /upgrade", show_alert=True)
        return

    await query.answer("Menganalisis swing setup...")
    parts = query.data.split(":")
    code = parts[1].upper() if len(parts) > 1 else ""

    await query.message.chat.send_action("typing")
    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, cached_signal, code)

    if r is None:
        await query.message.reply_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    setup       = r.get("swing_setup")
    swing_build = r.get("swing_build")
    price       = r.get("price", 0)

    lines = [f"*⚡ Swing Setup — {esc(code)}*", ""]
    lines.append(f"💰 Harga: Rp {fmt_rupiah(price)}")
    lines.append("")

    if setup:
        setup_name = setup.get("setup_type", "").replace("_", " ").title()
        quality    = setup.get("quality", 0)
        direction  = setup.get("direction", "")
        _holding   = setup.get("holding_days", "?")
        holding_str = f"{_holding[0]}–{_holding[1]}" if isinstance(_holding, tuple) else str(_holding)
        dir_emoji  = "🟢" if direction == "bullish" else "🔴"

        if quality >= 75:   q_label = "Tinggi"
        elif quality >= 55: q_label = "Sedang"
        else:               q_label = "Rendah"

        sltp  = swing_build.get("sltp", {}) if swing_build else {}
        entry = sltp.get("entry") or setup.get("entry", 0)
        sl    = sltp.get("sl", 0)
        tp1   = sltp.get("tp1", 0)
        tp2   = sltp.get("tp2", 0)
        rr    = sltp.get("rr", "?")

        lines.append(f"*{dir_emoji} {esc(setup_name)}*")
        lines.append(f"📊 Kualitas: *{quality}/100* \\({esc(q_label)}\\)")
        lines.append(f"⏱ Estimasi hold: {esc(holding_str)} hari")

        if entry and sl and tp1:
            lines.append("")
            lines.append("*🎯 Level Trading:*")
            lines.append(f"  🔵 Entry:  Rp {fmt_rupiah(entry)}")
            tp1_pct = (tp1 - entry) / entry * 100 if entry else 0
            lines.append(f"  ✅ TP1:   Rp {fmt_rupiah(tp1)} \\(\\+{fmt_num(tp1_pct, 1)}%\\)")
            if tp2:
                tp2_pct = (tp2 - entry) / entry * 100 if entry else 0
                lines.append(f"  ✅ TP2:   Rp {fmt_rupiah(tp2)} \\(\\+{fmt_num(tp2_pct, 1)}%\\)")
            sl_pct = (entry - sl) / entry * 100 if entry else 0
            lines.append(f"  🛑 SL:    Rp {fmt_rupiah(sl)} \\(\\-{fmt_num(sl_pct, 1)}%\\)")
            if rr:
                lines.append(f"  ⚖️ R:R   1:{esc(str(rr))}")

        checklist = setup.get("checklist", [])
        if checklist:
            lines.append("")
            lines.append("*✅ Konfirmasi:*")
            for item in checklist[:5]:
                lines.append(f"  • {esc(str(item))}")
    else:
        lines.append("_Tidak ada swing setup terdeteksi saat ini\\._")
        lines.append("_Coba saat ada momentum atau volume spike\\._")

    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")

    await query.message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


async def callback_sr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'sr:CODE' callback — show support/resistance."""
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    code = parts[1].upper() if len(parts) > 1 else ""

    await query.message.chat.send_action("typing")
    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, cached_signal, code)

    if r is None:
        await query.message.reply_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    price = r.get("price", 0)
    resist = r.get("resist", [])[:4]
    support = r.get("support", [])[:4]

    lines = [
        f"*🎯 Support & Resistance \\- {esc(code)}*",
        "",
        f"💰 Harga sekarang: Rp {fmt_rupiah(price)}",
        "",
    ]

    if resist:
        lines.append("*🔴 Resistance \\(level jual\\):*")
        for r_lvl in resist:
            dist = (r_lvl - price) / price * 100 if price else 0
            lines.append(f"  • Rp {fmt_rupiah(r_lvl)} \\({fmt_pct(dist)}\\)")
        lines.append("")

    if support:
        lines.append("*🟢 Support \\(level beli\\):*")
        for s_lvl in support:
            dist = (s_lvl - price) / price * 100 if price else 0
            lines.append(f"  • Rp {fmt_rupiah(s_lvl)} \\({fmt_pct(dist)}\\)")

    lines.append("")
    lines.append("_💡 Resistance \\= batas atas, harga sering koreksi dari sini_")
    lines.append("_💡 Support \\= batas bawah, harga sering rebound dari sini_")

    await query.message.reply_text(
        "\n".join(lines),
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )
