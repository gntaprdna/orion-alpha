"""telegram_bot.formatting — Message formatters

Format pesan untuk Telegram pakai MarkdownV2 (aman untuk semua karakter).
Style: bersih, terstruktur, ramah pemula.
"""
import re


# ═══════════════════════════════════════════════════════════════════════════════
# MARKDOWN ESCAPING
# ═══════════════════════════════════════════════════════════════════════════════
_MD_ESCAPE_RE = re.compile(r'([_*\[\]()~`>#+\-=|{}.!\\])')


def esc(text) -> str:
    """Escape text untuk MarkdownV2."""
    if text is None:
        return ""
    return _MD_ESCAPE_RE.sub(r'\\\1', str(text))


def fmt_rupiah(n, decimals=0) -> str:
    """Format angka sebagai Rupiah (escaped). '1234567' → '1\\.234\\.567'."""
    if n is None or (isinstance(n, float) and n != n):
        return "\\-"
    try:
        s = f"{n:,.{decimals}f}".replace(",", ".")
        return esc(s)
    except (ValueError, TypeError):
        return "\\-"


def fmt_pct(n, decimals=2, with_sign=True) -> str:
    """Format persentase (escaped). 1.23 → '+1\\.23%'."""
    if n is None or (isinstance(n, float) and n != n):
        return "\\-"
    try:
        sign = "+" if (with_sign and n > 0) else ""
        s = f"{sign}{n:.{decimals}f}%"
        return esc(s)
    except (ValueError, TypeError):
        return "\\-"


def fmt_num(n, decimals=2) -> str:
    """Format angka biasa (escaped)."""
    if n is None or (isinstance(n, float) and n != n):
        return "\\-"
    try:
        s = f"{n:,.{decimals}f}".replace(",", ".")
        return esc(s)
    except (ValueError, TypeError):
        return "\\-"


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL EMOJIS & LABELS
# ═══════════════════════════════════════════════════════════════════════════════
def signal_emoji(signal: str) -> str:
    if not signal:
        return "⚪"
    s = signal.upper()
    if "STRONG BUY" in s:  return "🟢"
    if "BUY" in s:         return "🟩"
    if "STRONG SELL" in s: return "🔴"
    if "SELL" in s:        return "🟥"
    return "🟡"


def clean_signal(signal: str) -> str:
    if not signal:
        return "NETRAL"
    return re.sub(r'[^\x00-\x7F]+', '', signal).strip()


def trend_arrow(pct: float) -> str:
    if pct is None:
        return ""
    if pct > 0.5:  return "📈"
    if pct < -0.5: return "📉"
    return "➡️"


def _score_bar(score: int, length: int = 8) -> str:
    """Visual bar untuk score. score=75 → '██████░░'"""
    filled = round(score / 100 * length)
    bar = "█" * filled + "░" * (length - filled)
    return esc(bar)


def _regime_emoji(regime: str) -> str:
    r = regime.upper() if regime else ""
    if "STRONG BULL" in r: return "🚀"
    if "BULL" in r:        return "🟢"
    if "BEAR" in r:        return "🔴"
    if "KOREKSI" in r:     return "🟠"
    return "🟡"


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL MESSAGE FORMATTERS
# ═══════════════════════════════════════════════════════════════════════════════
def format_signal_simple(r: dict) -> str:
    """Format signal — ringkas, terstruktur, ramah pemula."""
    if not r:
        return "❌ Data tidak tersedia\\."

    code     = r.get("code", "?")
    signal   = clean_signal(r.get("signal", ""))
    emoji    = signal_emoji(r.get("signal", ""))
    price    = r.get("price", 0)
    chg_pct  = r.get("price_chg_pct", 0)
    score    = r.get("score", 0)
    conf     = r.get("confluence", 0)
    rsi      = r.get("rsi", 50)
    arrow    = trend_arrow(chg_pct)

    # Score label
    if score >= 75:    score_label = "Sangat Kuat"
    elif score >= 60:  score_label = "Kuat"
    elif score >= 45:  score_label = "Sedang"
    else:              score_label = "Lemah"

    # RSI label
    rsi_fmt = fmt_num(rsi, 1)
    if rsi >= 70:   rsi_info = f"{rsi_fmt} ⚠️ overbought"
    elif rsi <= 30: rsi_info = f"{rsi_fmt} 💡 oversold"
    else:           rsi_info = rsi_fmt

    # Trend status
    above_200 = r.get("price", 0) > r.get("ema200", 0)
    above_50  = r.get("price", 0) > r.get("ema50", 0)
    st_bull   = r.get("st_bull", False)

    trend_icon = "🟢" if (above_200 and above_50 and st_bull) else \
                 "🟡" if (above_50) else "🔴"

    trend_parts = []
    trend_parts.append(("✅" if above_200 else "❌") + f" EMA200 \\(Rp {fmt_rupiah(r.get('ema200'))}\\)")
    trend_parts.append(("✅" if above_50  else "❌") + f" EMA50  \\(Rp {fmt_rupiah(r.get('ema50'))}\\)")
    trend_parts.append(("✅" if st_bull   else "❌") + f" Supertrend {'Bullish' if st_bull else 'Bearish'}")

    lines = [
        f"{emoji} *{esc(code)}* — *{esc(signal)}*",
        f"💰 Rp {fmt_rupiah(price)}  {arrow} {fmt_pct(chg_pct)}",
        "",
        f"📊 *Skor: {esc(score)}/100* — {esc(score_label)}",
        f"   {_score_bar(score)} {esc(conf)}/12 indikator",
        "",
        f"{trend_icon} *Trend:*",
    ]
    for p in trend_parts:
        lines.append(f"   {p}")

    lines.append("")
    lines.append(f"📉 *Momentum:* RSI {rsi_info}")

    # Level Entry / SL / TP
    sl  = r.get("sl")
    tp1 = r.get("tp1")
    tp2 = r.get("tp2")
    rr  = r.get("rr")
    best_entry    = r.get("best_entry")
    best_entry_hi = r.get("best_entry_hi")

    if sl and tp1 and price:
        sl_pct  = (sl  - price) / price * 100
        tp1_pct = (tp1 - price) / price * 100
        tp2_pct = (tp2 - price) / price * 100 if tp2 else None

        lines.append("")
        lines.append("*🎯 Level Penting:*")

        if best_entry and best_entry_hi:
            if best_entry != best_entry_hi:
                entry_str = f"Rp {fmt_rupiah(best_entry)} – {fmt_rupiah(best_entry_hi)}"
            else:
                entry_str = f"Rp {fmt_rupiah(best_entry)}"
            lines.append(f"   🔵 Entry: {entry_str}")

        lines.append(f"   ✅ TP1:   Rp {fmt_rupiah(tp1)} \\({fmt_pct(tp1_pct)}\\)")
        if tp2:
            lines.append(f"   ✅ TP2:   Rp {fmt_rupiah(tp2)} \\({fmt_pct(tp2_pct)}\\)")
        lines.append(f"   🛑 SL:    Rp {fmt_rupiah(sl)} \\({fmt_pct(sl_pct)}\\)")
        if rr:
            lines.append(f"   ⚖️ R:R   1:{esc(rr)}")

    # Swing Setup — ringkas
    sw = r.get("swing_setup")
    if sw and isinstance(sw, dict):
        setup_name = sw.get("setup_name") or sw.get("setup_type") or "?"
        quality    = sw.get("quality", 0)
        direction  = sw.get("direction", "bullish")
        hold       = sw.get("holding_days")
        dir_emoji  = "🟢" if direction == "bullish" else "🔴"

        if quality >= 75:   q_label = "Tinggi"
        elif quality >= 55: q_label = "Sedang"
        else:               q_label = "Rendah"

        lines.append("")
        lines.append(f"*⚡ Swing Setup:* {dir_emoji} {esc(setup_name)}")
        lines.append(f"   Kualitas: *{esc(quality)}/100* \\({esc(q_label)}\\)")
        if hold and isinstance(hold, (tuple, list)) and len(hold) >= 2:
            lines.append(f"   Estimasi hold: {esc(hold[0])}–{esc(hold[1])} hari")

    # Warnings
    warnings = r.get("warnings", [])
    if warnings:
        lines.append("")
        lines.append("*⚠️ Perhatian:*")
        for w in warnings[:2]:
            lines.append(f"   • {esc(w)}")

    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")

    return "\n".join(lines)


def format_signal_detail(r: dict) -> str:
    """Format signal versi detail/teknikal."""
    if not r:
        return "❌ Data tidak tersedia\\."

    code   = r.get("code", "?")
    signal = clean_signal(r.get("signal", ""))
    emoji  = signal_emoji(r.get("signal", ""))

    lines = [
        f"{emoji} *{esc(code)} — {esc(signal)}* \\(Detail\\)",
        "",
        "*📊 Indikator:*",
        f"  `RSI       ` {esc(r.get('rsi'))}",
        f"  `MACD Hist ` {fmt_num(r.get('macd_hist'), 2)}",
        f"  `ADX       ` {fmt_num(r.get('adx'), 1)}  \\+DI:{fmt_num(r.get('pdi'),1)}  \\-DI:{fmt_num(r.get('ndi'),1)}",
        f"  `EMA 20    ` Rp {fmt_rupiah(r.get('ema20'))}",
        f"  `EMA 50    ` Rp {fmt_rupiah(r.get('ema50'))}",
        f"  `EMA 200   ` Rp {fmt_rupiah(r.get('ema200'))}",
        f"  `BB Upper  ` Rp {fmt_rupiah(r.get('bb_upper'))}",
        f"  `BB Lower  ` Rp {fmt_rupiah(r.get('bb_lower'))}",
        f"  `Supertrend` {'🟢 BULL' if r.get('st_bull') else '🔴 BEAR'} @ Rp {fmt_rupiah(r.get('st_line'))}",
        f"  `PSAR      ` Rp {fmt_rupiah(r.get('psar'))} \\({'bull' if r.get('psar_bull') else 'bear'}\\)",
        f"  `MFI       ` {fmt_num(r.get('mfi'), 1)}",
        f"  `CMF       ` {fmt_num(r.get('cmf'), 3)}",
        f"  `ATR       ` Rp {fmt_rupiah(r.get('atr'))}",
        f"  `Vol Ratio ` {fmt_num(r.get('vol_ratio'), 2)}x",
    ]

    # Confluence breakdown
    cb = r.get("confluence_breakdown", [])
    if cb:
        lines.append("")
        lines.append("*✅ Confluence:*")
        for item in cb:
            if isinstance(item, dict):
                passed = item.get("passed")
                label  = item.get("label", "")
            else:
                label  = item[0] if len(item) > 0 else ""
                passed = item[1] if len(item) > 1 else False
            icon = "✅" if passed else "❌"
            lines.append(f"  {icon} {esc(label)}")

    # Swing setup
    sw = r.get("swing_setup")
    if sw:
        lines.append("")
        lines.append("*⚡ Swing Setup:*")
        lines.append(f"  {esc(sw.get('setup_name', '?'))} — Q:{esc(sw.get('quality', 0))}/100")

    risk_level = r.get("risk_level")
    risk_score = r.get("risk_score")
    if risk_level:
        lines.append("")
        lines.append(f"*⚠️ Risk:* {esc(risk_level)} \\({esc(risk_score)}/100\\)")

    return "\n".join(lines)


def format_price(r: dict) -> str:
    """Format pesan /price."""
    if not r:
        return "❌ Data tidak tersedia\\."

    code   = r.get("code", "?").upper()
    price  = r.get("price", 0)
    chg    = r.get("change", 0)
    pct    = r.get("pct", 0)
    volume = r.get("volume", 0)
    arrow  = trend_arrow(pct)

    chg_str = f"\\+{fmt_rupiah(chg)}" if chg and chg > 0 else fmt_rupiah(chg)

    lines = [
        f"*{esc(code)}*",
        f"💰 Rp *{fmt_rupiah(price)}*  {arrow} {fmt_pct(pct)} \\({chg_str}\\)",
    ]
    if volume:
        vol_m = volume / 1_000_000
        if vol_m >= 1_000:
            lines.append(f"📊 Volume: {fmt_num(vol_m / 1_000, 2)}M lot")
        else:
            lines.append(f"📊 Volume: {fmt_num(vol_m, 1)}jt lot")

    lines.append("")
    lines.append("_Ketik /signal untuk analisis lengkap_")
    return "\n".join(lines)


def format_regime(d: dict) -> str:
    """Format market regime — lebih informatif."""
    if not d:
        return "❌ Data regime tidak tersedia\\."

    regime  = d.get("regime", "UNKNOWN")
    desc    = d.get("desc", "")
    ihsg    = d.get("ihsg", 0)
    ema50   = d.get("ema50", 0)
    ema200  = d.get("ema200", 0)
    adx     = d.get("adx", 0)
    r_emoji = _regime_emoji(regime)

    # Regime-specific guidance
    guidance = {
        "STRONG BULL": "✅ Waktu terbaik untuk swing trading bullish\\. Prioritaskan setup breakout \\& pullback uptrend\\.",
        "BULL":        "✅ Kondisi pasar mendukung\\. Fokus setup bullish, hindari counter\\-trend\\.",
        "SIDEWAYS":    "🟡 Pasar konsolidasi\\. Tunggu breakout konfirmasi atau trade range dengan SL ketat\\.",
        "KOREKSI":     "🟠 Pasar sedang koreksi\\. Tunggu konfirmasi reversal sebelum masuk posisi baru\\.",
        "BEAR":        "🔴 Hati\\-hati\\. Kurangi eksposur, perkecil ukuran posisi, prioritaskan cash\\.",
    }.get(regime.upper(), "Pantau kondisi pasar sebelum mengambil posisi\\.")

    above_50  = ihsg > ema50  if ema50  else False
    above_200 = ihsg > ema200 if ema200 else False

    lines = [
        f"*🌏 Market Regime IHSG*",
        "",
        f"{r_emoji} *Kondisi: {esc(regime)}*",
        f"_{esc(desc)}_",
        "",
        f"*📊 IHSG:* {fmt_rupiah(ihsg)}",
        f"   {'✅' if above_50  else '❌'} vs EMA50:  Rp {fmt_rupiah(ema50)}",
        f"   {'✅' if above_200 else '❌'} vs EMA200: Rp {fmt_rupiah(ema200)}",
        f"   📐 ADX: {fmt_num(adx, 1)} \\({'Trending' if adx >= 20 else 'Sideways'}\\)",
        "",
        f"*💡 Strategi:*",
        f"   {guidance}",
    ]
    return "\n".join(lines)


def format_scan_results(results: list, sektor: str = None) -> str:
    """Format hasil scan — ringkas dan actionable."""
    if not results:
        return f"❌ Tidak ada data untuk _{esc(sektor or 'all')}_\\."

    sorted_r = sorted(results, key=lambda x: x.get("score", 0), reverse=True)

    strong_buy  = [r for r in sorted_r if "STRONG BUY"  in r.get("signal", "").upper()]
    buy         = [r for r in sorted_r if "BUY"         in r.get("signal", "").upper() and "STRONG" not in r.get("signal", "").upper()]
    netral      = [r for r in sorted_r if "NETRAL"      in r.get("signal", "").upper()]
    sell        = [r for r in sorted_r if "SELL"        in r.get("signal", "").upper() and "STRONG" not in r.get("signal", "").upper()]
    strong_sell = [r for r in sorted_r if "STRONG SELL" in r.get("signal", "").upper()]

    total = len(results)
    bullish_pct = round((len(strong_buy) + len(buy)) / total * 100) if total else 0

    lines = [
        f"*🔍 Scan: {esc(sektor or 'Semua Saham')}*",
        f"_{esc(total)} saham  ·  {esc(bullish_pct)}% bullish_",
        "",
    ]

    def add_group(label, emoji, group, max_show=6):
        if not group:
            return
        lines.append(f"{emoji} *{esc(label)}* \\({esc(len(group))}\\)")
        for r in group[:max_show]:
            code  = r.get("code", "?")
            price = r.get("price", 0)
            pct   = r.get("price_chg_pct", 0)
            score = r.get("score", 0)
            arrow = "▲" if pct > 0 else ("▼" if pct < 0 else "─")
            lines.append(
                f"  *{esc(code)}*  Rp {fmt_rupiah(price)} {esc(arrow)}{fmt_pct(abs(pct), with_sign=False)}  _{esc(score)}pt_"
            )
        lines.append("")

    add_group("STRONG BUY",  "🟢", strong_buy)
    add_group("BUY",         "🟩", buy)
    add_group("SELL",        "🟥", sell)
    add_group("STRONG SELL", "🔴", strong_sell)

    if not (strong_buy or buy or sell or strong_sell):
        lines.append("🟡 Semua saham dalam kondisi NETRAL")

    lines.append("_Ketik /signal KODE untuk analisis lengkap_")
    return "\n".join(lines)


def format_fundamental(r: dict, fa: dict) -> str:
    """Format FA untuk /fa."""
    if not r or not fa:
        return "❌ Data fundamental tidak tersedia\\."

    code    = r.get("code", "?").upper()
    score   = fa.get("score", 0)
    verdict = fa.get("verdict", "").replace("**", "")

    if score >= 75:    grade, g_emoji = "A", "🟢"
    elif score >= 60:  grade, g_emoji = "B", "🟩"
    elif score >= 45:  grade, g_emoji = "C", "🟡"
    elif score >= 30:  grade, g_emoji = "D", "🟠"
    else:              grade, g_emoji = "E", "🔴"

    lines = [
        f"*📊 Fundamental: {esc(code)}*",
        "",
        f"{g_emoji} *Score: {esc(score)}/100 \\(Grade {esc(grade)}\\)*",
        f"_{esc(verdict)}_",
        "",
    ]

    def row(label, val, decimals=2, suffix=""):
        if val is None:
            return f"  {esc(label):16} \\-"
        return f"  {esc(label):16} {fmt_num(val, decimals)}{esc(suffix)}"

    def row_pct(label, val):
        if val is None:
            return f"  {esc(label):16} \\-"
        return f"  {esc(label):16} {fmt_pct(val * 100, with_sign=False)}"

    lines.append("*💰 Valuasi:*")
    lines.append(row("P/E",       r.get("pe"),       1, "x"))
    lines.append(row("P/B",       r.get("pb"),       2, "x"))
    if r.get("peg"):
        lines.append(row("PEG",   r.get("peg"),      2, "x"))
    if r.get("ev_ebitda"):
        lines.append(row("EV/EBITDA", r.get("ev_ebitda"), 1, "x"))

    lines.append("")
    lines.append("*🏆 Profitabilitas:*")
    lines.append(row_pct("ROE",        r.get("roe")))
    lines.append(row_pct("ROA",        r.get("roa")))
    lines.append(row_pct("Net Margin", r.get("net_margin")))

    lines.append("")
    lines.append("*🛡 Kesehatan:*")
    if r.get("de_ratio"):
        lines.append(row("D/E Ratio",     r.get("de_ratio"),     2, "x"))
    if r.get("current_ratio"):
        lines.append(row("Current Ratio", r.get("current_ratio"), 2, "x"))

    if r.get("div_yield"):
        lines.append("")
        lines.append("*💸 Dividen:*")
        lines.append(row_pct("Yield",        r.get("div_yield")))
        if r.get("payout_ratio"):
            lines.append(row_pct("Payout Ratio", r.get("payout_ratio")))

    graham = r.get("graham")
    if graham:
        price = r.get("price", 0)
        lines.append("")
        lines.append("*🧮 Graham Number:*")
        lines.append(f"  Nilai wajar: Rp {fmt_rupiah(graham)}")
        if price and graham:
            mos = (graham - price) / graham * 100
            status = "UNDERVALUE ✅" if price < graham else "OVERVALUE ❌"
            lines.append(f"  Margin of Safety: {fmt_pct(mos)} — {esc(status)}")

    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")
    return "\n".join(lines)


def format_swing(r: dict) -> str:
    """Format swing setup message — dipakai di /swing dan tombol ⚡ Swing."""
    if not r:
        return "❌ Data tidak tersedia\\."

    code        = r.get("code", "?").upper()
    price       = r.get("price", 0)
    setup       = r.get("swing_setup")
    swing_build = r.get("swing_build")

    lines = [f"*⚡ Swing Setup — {esc(code)}*", ""]
    lines.append(f"💰 Harga: Rp {fmt_rupiah(price)}")
    lines.append("")

    if not setup:
        lines.append("_Tidak ada swing setup terdeteksi saat ini\\._")
        lines.append("_Coba saat ada momentum atau volume spike\\._")
        lines.append("")
        lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")
        return "\n".join(lines)

    setup_name  = setup.get("setup_type", "").replace("_", " ").title()
    quality     = setup.get("quality", 0)
    direction   = setup.get("direction", "")
    _holding    = setup.get("holding_days", "?")
    holding_str = f"{_holding[0]}–{_holding[1]}" if isinstance(_holding, (tuple, list)) else str(_holding)
    dir_emoji   = "🟢" if direction == "bullish" else "🔴"

    if quality >= 75:   q_label = "Tinggi"
    elif quality >= 55: q_label = "Sedang"
    else:               q_label = "Rendah"

    sltp         = swing_build.get("sltp", {}) if swing_build else {}
    entry        = sltp.get("entry") or setup.get("entry", 0)
    sl           = sltp.get("sl", 0)
    tp1          = sltp.get("tp1", 0)
    tp2          = sltp.get("tp2", 0)
    rr           = sltp.get("rr", "?")
    entry_zone_lo = setup.get("entry_zone_lo")
    entry_zone_hi = setup.get("entry_zone_hi")

    # Cap TP2: tidak lebih dari 3x jarak entry→TP1 (hindari target tidak realistis)
    if tp2 and tp1 and entry:
        max_tp2 = entry + (tp1 - entry) * 3
        if tp2 > max_tp2:
            tp2 = None

    lines.append(f"*{dir_emoji} {esc(setup_name)}*")
    lines.append(f"📊 Kualitas: *{quality}/100* \\({esc(q_label)}\\)")
    lines.append(f"⏱ Estimasi hold: {esc(holding_str)} hari")

    if entry and sl and tp1:
        lines.append("")
        lines.append("*🎯 Level Trading:*")

        # Zona entry — lebih informatif dari satu titik harga
        if entry_zone_lo and entry_zone_hi and entry_zone_lo != entry_zone_hi:
            # Pastikan lo < hi (bearish setup bisa terbalik)
            ez_lo = min(entry_zone_lo, entry_zone_hi)
            ez_hi = max(entry_zone_lo, entry_zone_hi)
            if ez_lo == ez_hi or ez_hi >= entry * 1.05:
                # Zone terlalu lebar atau sama dengan harga — tampilkan entry biasa
                lines.append(f"  🔵 Entry:  Rp {fmt_rupiah(entry)}")
            else:
                lines.append(f"  🔵 Entry:  Rp {fmt_rupiah(ez_lo)} – {fmt_rupiah(ez_hi)}")
        else:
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

    # Checklist — unpack tuple (label, passed, note)
    checklist = setup.get("checklist", [])
    if checklist:
        lines.append("")
        lines.append("*✅ Konfirmasi:*")
        for item in checklist[:6]:
            if isinstance(item, (tuple, list)) and len(item) >= 2:
                label  = str(item[0])
                passed = bool(item[1])
                icon   = "✅" if passed else "❌"
            elif isinstance(item, dict):
                label  = item.get("label", str(item))
                passed = item.get("passed", True)
                icon   = "✅" if passed else "❌"
            else:
                icon  = "•"
                label = str(item)
            lines.append(f"  {icon} {esc(label)}")

    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")
    return "\n".join(lines)


def format_news(news_list: list, source: str = "all") -> str:
    """Format daftar berita."""
    if not news_list:
        return "❌ Tidak ada berita tersedia\\."

    source_label = {"global": "Global", "id": "Indonesia", "all": "Semua"}.get(source, source)
    lines = [f"*📰 Berita {esc(source_label)}*", ""]

    for i, n in enumerate(news_list[:8], 1):
        title     = n.get("title", "")
        publisher = n.get("publisher", "")
        link      = n.get("link", "")
        if len(title) > 90:
            title = title[:87] + "..."
        if link:
            lines.append(f"{i}\\. [{esc(title)}]({link})")
        else:
            lines.append(f"{i}\\. {esc(title)}")
        if publisher:
            lines.append(f"   _{esc(publisher)}_")
        lines.append("")

    return "\n".join(lines)


def format_ihsg(d: dict) -> str:
    """Format IHSG info ringkas."""
    if not d:
        return "❌ Data IHSG tidak tersedia\\."
    price = d.get("price", 0)
    pct   = d.get("pct", 0)
    chg   = d.get("change", 0)
    arrow = trend_arrow(pct)
    lines = [
        f"*📊 IHSG* {arrow}",
        f"💰 {fmt_rupiah(price)}",
        f"{fmt_pct(pct)} \\({fmt_rupiah(chg) if chg else '0'}\\)",
    ]
    return "\n".join(lines)


def format_macro(m: dict) -> str:
    """Format macro data — IHSG, USDIDR, Gold, Oil."""
    if not m:
        return "❌ Data makro tidak tersedia\\."
    lines = ["*🌏 Pasar Global & Makro*", ""]

    def add_item(label, key, prefix="", decimals=0):
        d = m.get(key)
        if not d:
            return
        arrow = trend_arrow(d.get("pct", 0))
        lines.append(
            f"{arrow} *{esc(label)}:* {esc(prefix)}{fmt_rupiah(d.get('price'), decimals)} "
            f"\\({fmt_pct(d.get('pct'))}\\)"
        )

    add_item("IHSG",      "IHSG",   "",  0)
    add_item("USD/IDR",   "USDIDR", "",  0)
    add_item("Gold",      "GOLD",   "$", 2)
    add_item("Oil Brent", "OIL",    "$", 2)
    return "\n".join(lines)
