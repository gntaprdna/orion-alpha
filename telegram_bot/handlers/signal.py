"""telegram_bot.handlers.signal — /signal, /chart, /price, /ihsg

Handler analisis teknikal yang panggil core/ modules.
"""
import asyncio
import io
import logging

logger = logging.getLogger(__name__)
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
    format_ihsg, format_swing, esc, fmt_rupiah, fmt_pct, fmt_num, trend_arrow,
)
from telegram_bot.keyboards import signal_keyboard, chart_period_keyboard, upgrade_keyboard
from telegram_bot.ticker_resolve import fuzzy_match, is_valid_ticker_format
from telegram_bot.cooldown_gate import cooldown_gate
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def _suggestion_keyboard(suggestions: list[str], action: str) -> InlineKeyboardMarkup:
    """Inline keyboard saat ticker mismatch — tap untuk re-jalankan command
    dengan ticker yg disarankan. callback: signal:CODE / chart:CODE:3mo / dst.
    """
    rows = []
    row = []
    for c in suggestions[:4]:
        cb = f"chart:{c}:3mo" if action == "chart" else f"{action}:{c}"
        row.append(InlineKeyboardButton(c, callback_data=cb))
        if len(row) == 4:
            rows.append(row); row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows)


# ═══════════════════════════════════════════════════════════════════════════════
# /signal KODE
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("signal")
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
            "Upgrade ke *Starter* untuk /signal unlimited:",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    code = args[0].upper().strip()

    # Hybrid ticker resolution:
    #   1. Exact whitelist match → proceed (162 tracked stocks)
    #   2. Fuzzy suggest (kemungkinan typo) → show top-N suggestions
    #   3. No fuzzy match TAPI format valid (3-5 char IDX-style) → pass
    #      through ke cached_signal. yfinance jadi ultimate validator.
    #      Memungkinkan ~640+ saham IDX di luar whitelist tetap query-able.
    #   4. Format invalid → error langsung (mis. "abc123!", "X")
    matches = fuzzy_match(code, limit=4)
    is_exact = matches and matches[0] == code

    if not is_exact:
        if matches:
            # Typo kemungkinan — show suggestions
            await update.message.reply_text(
                f"❓ Kode *{esc(code)}* tidak ditemukan\\. Maksudnya:",
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=_suggestion_keyboard(matches, "signal"),
            )
            return
        elif not is_valid_ticker_format(code):
            # Format truly invalid (non-alphanumeric, too long, etc.)
            await update.message.reply_text(
                f"❌ Format *{esc(code)}* tidak valid\\. Pakai 3\\-5 huruf "
                f"\\(mis\\. BBCA, GOTO\\)\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return
        # Else: format valid, no whitelist match → pass through ke yfinance
        # (cached_signal akan return None kalau ticker invalid IDX)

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

    # Pass SL/TP1 ke keyboard supaya quick-action button bisa muncul.
    # SELL signal punya SL>entry, TP<entry — skip karena nggak fit "alert SL low".
    _direction = (r.get("swing_setup") or {}).get("direction", "bullish")
    _sl = r.get("sl") if _direction == "bullish" else None
    _tp1 = r.get("tp1") if _direction == "bullish" else None

    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code, sl=_sl, tp1=_tp1),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /chart KODE [period]
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("chart")
async def cmd_chart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send full chart PNG (3 panel + Entry/SL/TP levels + patterns)."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/chart KODE [period]`\nContoh: `/chart BBCA 3mo`\n"
            "Period: 3mo, 6mo, 1y, 3y · Timeframe: 1wk, 1mo",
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
            "Upgrade dan dapatkan:\n"
            "• Chart candlestick \\+ Entry/SL/TP\n"
            "• /signal unlimited\n"
            "• /fa, /swing, /sizing, /kalkulator",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    code = args[0].upper().strip()
    period = args[1] if len(args) > 1 else "3mo"
    target_date = args[2] if len(args) > 2 else None
    
    import re
    if re.match(r'\d{4}-\d{2}-\d{2}', period):
        target_date = period
        period = "3mo"

    valid_periods = ["1m", "3mo", "6mo", "1y", "3y", "5y", "1wk", "1mo", "1d"]
    if period not in valid_periods:
        period = "3mo"

    await update.message.chat.send_action("upload_photo")

    loop = asyncio.get_event_loop()

    # Index (IHSG) ga punya Entry/SL/TP — skip rendering levels.
    # SELL signal juga skip — level dari signal_engine selalu struktur bullish,
    # menampilkan di SELL = misleading buat user pemula.
    # NETRAL juga skip — sama-sama "no actionable entry direction"; nampilin
    # levels suggest "ini cara entry" yang kontradiksi sama label NETRAL.
    is_index = code in ("IHSG", "^JKSE")
    is_nondaily = period in ("1wk", "1mo", "1d")  # weekly/monthly/intraday = level harian ga relevan
    is_bearish = False
    is_netral  = False
    if not is_index and not is_nondaily:
        try:
            _sig_pre = await loop.run_in_executor(None, cached_signal, code, target_date)
            sig_label  = ((_sig_pre or {}).get("signal", "")).upper()
            is_bearish = "SELL" in sig_label
            is_netral  = "NETRAL" in sig_label
        except Exception:
            pass
    _skip_levels = is_index or is_bearish or is_netral or is_nondaily

    async def _try_generate():
        try:
            result = await loop.run_in_executor(
                None, generate_full_chart, code, period, _skip_levels, target_date
            )
            return result if result else (None, [], {})
        except Exception as e:
            logger.error(f"[cmd_chart] {code} exception: {e}", exc_info=True)
            return (None, [], {"error": "exception", "msg": str(e)[:100]})

    # First attempt
    buf, patterns, levels = await _try_generate()

    # C: auto-retry sekali kalau transient (yfinance_no_data) — mungkin cuma hiccup
    if buf is None and levels.get("error") == "yfinance_no_data":
        await asyncio.sleep(2.5)
        buf, patterns, levels = await _try_generate()

    if buf is None:
        # A: differentiated error message based on failure reason
        err = (levels or {}).get("error", "unknown")
        if err == "yfinance_no_data":
            # Masih transient setelah retry — cek apakah kode memang valid via get_price
            from core.data import get_price
            try:
                _p = await loop.run_in_executor(None, get_price, code)
            except Exception:
                _p = None
            if _p and _p.get("price"):
                msg = (
                    f"❌ *{esc(code)}* \\- Data yfinance ga merespons "
                    f"\\(retry gagal\\)\\.\n"
                    f"Kemungkinan *rate limit sesaat*\\. Coba lagi dalam 1 menit\\."
                )
            else:
                msg = (
                    f"❌ *{esc(code)}* \\- Kode tidak valid atau saham delisted\\.\n"
                    f"Cek ejaan\\. Contoh valid: BBCA, TLKM, BBRI\\."
                )
        elif err == "insufficient_history":
            rows = (levels or {}).get("rows", 0)
            msg = (
                f"❌ *{esc(code)}* \\- History data cuma {rows} hari\\.\n"
                f"Saham baru IPO atau period terlalu panjang\\. Coba period lebih pendek\\."
            )
        elif err == "signal_failed":
            msg = (
                f"❌ *{esc(code)}* \\- Gagal generate sinyal teknikal\\.\n"
                f"Data harga valid tapi ada masalah kalkulasi\\. Coba lagi atau coba saham lain\\."
            )
        elif err == "exception":
            _emsg = (levels or {}).get("msg", "unknown")
            msg = f"❌ Error render chart *{esc(code)}*: {esc(_emsg)}"
        else:
            msg = (
                f"❌ Data chart tidak tersedia untuk *{esc(code)}*\\.\n"
                f"Coba lagi dalam beberapa saat\\."
            )
        await update.message.reply_text(msg, parse_mode=ParseMode.MARKDOWN_V2)
        return

    # Caption — clean layout match /signal style
    caption_parts = [f"📈 *{esc(code)}*  ·  Chart {esc(period.upper())}"]
    # Index (IHSG) + SELL signal — skip caption levels section (bullish levels misleading)
    if levels and not _skip_levels:
        entry    = levels.get("entry")
        entry_lo = levels.get("entry_lo") or entry
        entry_hi = levels.get("entry_hi") or entry
        sl       = levels.get("sl")
        tp1      = levels.get("tp1")
        tp2      = levels.get("tp2")
        rr       = levels.get("rr")
        chart_price = levels.get("price") or entry

        if entry and sl and tp1:
            caption_parts.append("")
            # Entry: range kalau beda, single kalau sama
            if entry_lo and entry_hi and entry_lo != entry_hi:
                caption_parts.append(
                    f"🔵 Entry  Rp {esc(f'{entry_lo:,.0f}')} – {esc(f'{entry_hi:,.0f}')}"
                )
            else:
                caption_parts.append(f"🔵 Entry  Rp {esc(f'{entry:,.0f}')}")

            _base_price = entry if (entry and entry > 0) else chart_price

            # SL with pct
            sl_pct = (sl - _base_price) / _base_price * 100 if _base_price else 0
            caption_parts.append(
                f"🛑 SL     Rp {esc(f'{sl:,.0f}')} "
                f"\\({esc(f'{sl_pct:+.1f}')}%\\)"
            )

            # TP1 with pct
            tp1_pct = (tp1 - _base_price) / _base_price * 100 if _base_price else 0
            caption_parts.append(
                f"✅ TP1    Rp {esc(f'{tp1:,.0f}')} "
                f"\\({esc(f'{tp1_pct:+.1f}')}%\\)"
            )

            # TP2 (opsional)
            if tp2:
                tp2_pct = (tp2 - _base_price) / _base_price * 100 if _base_price else 0
                caption_parts.append(
                    f"✅ TP2    Rp {esc(f'{tp2:,.0f}')} "
                    f"\\({esc(f'{tp2_pct:+.1f}')}%\\)"
                )

            if rr:
                caption_parts.append(f"⚖️ R:R    1:{esc(rr)}")

    if patterns:
        pattern_names = [p.get("pattern", "?") for p in patterns[:3] if isinstance(p, dict)]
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
        reply_markup=chart_period_keyboard(code, active_period=period, show_back=not is_index),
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
    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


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
    is_index = code in ("IHSG", "^JKSE")
    is_nondaily = period in ("1wk", "1mo", "1d")  # weekly/monthly/intraday = level harian ga relevan
    is_bearish = False
    is_netral  = False
    if not is_index and not is_nondaily:
        try:
            _sig_pre = await loop.run_in_executor(None, cached_signal, code)
            sig_label  = ((_sig_pre or {}).get("signal", "")).upper()
            is_bearish = "SELL" in sig_label
            is_netral  = "NETRAL" in sig_label
        except Exception:
            pass
    _skip_levels = is_index or is_bearish or is_netral or is_nondaily
    try:
        result = await loop.run_in_executor(
            None, generate_full_chart, code, period, _skip_levels,
        )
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
    if levels and not _skip_levels:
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
        pattern_names = [p.get("pattern", "?") for p in patterns[:3] if isinstance(p, dict)]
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
        reply_markup=chart_period_keyboard(code, active_period=period, show_back=not is_index),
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

    msg = format_swing(r)
    await query.message.reply_text(
        msg,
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
