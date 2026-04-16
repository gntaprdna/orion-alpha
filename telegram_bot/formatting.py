"""telegram_bot.formatting — Message formatters

Format pesan untuk Telegram pakai MarkdownV2 (aman untuk semua karakter).
Style: ramah pemula + bisa opt-in ke detail mode.
"""
import re


# ═══════════════════════════════════════════════════════════════════════════════
# MARKDOWN ESCAPING
# ═══════════════════════════════════════════════════════════════════════════════
# Telegram MarkdownV2 requires escaping: _*[]()~`>#+-=|{}.!
_MD_ESCAPE_RE = re.compile(r'([_*\[\]()~`>#+\-=|{}.!\\])')


def esc(text) -> str:
    """Escape text untuk MarkdownV2."""
    if text is None:
        return ""
    return _MD_ESCAPE_RE.sub(r'\\\1', str(text))


def fmt_rupiah(n, decimals=0) -> str:
    """Format angka sebagai Rupiah (escaped). '1234567' → '1\\.234\\.567'."""
    if n is None or (isinstance(n, float) and n != n):  # handle NaN
        return "\\-"
    try:
        s = f"{n:,.{decimals}f}".replace(",", ".")
        return esc(s)
    except (ValueError, TypeError):
        return "\\-"


def fmt_pct(n, decimals=2, with_sign=True) -> str:
    """Format persentase (escaped). 1.23 → '+1\\.23%' atau '1\\.23%'."""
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
    """Get emoji untuk signal label."""
    if not signal:
        return "⚪"
    s = signal.upper()
    if "STRONG BUY" in s: return "🟢"
    if "BUY" in s:        return "🟩"
    if "STRONG SELL" in s: return "🔴"
    if "SELL" in s:       return "🟥"
    return "🟡"  # NETRAL / HOLD


def clean_signal(signal: str) -> str:
    """Strip emoji from signal label. '🟢 STRONG BUY' → 'STRONG BUY'."""
    if not signal:
        return "NETRAL"
    # Remove non-ASCII characters (emojis)
    return re.sub(r'[^\x00-\x7F]+', '', signal).strip()


def trend_arrow(pct: float) -> str:
    """Arrow untuk persentase perubahan."""
    if pct is None:
        return ""
    if pct > 0.5: return "📈"
    if pct < -0.5: return "📉"
    return "➡️"


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL MESSAGE FORMATTERS
# ═══════════════════════════════════════════════════════════════════════════════
def format_signal_simple(r: dict) -> str:
    """Format signal untuk pemula — ringkas dan mudah dipahami.

    Args:
        r: dict dari generate_signal(code)

    Returns:
        MarkdownV2 string
    """
    if not r:
        return "❌ Data tidak tersedia\\."

    code = r.get("code", "?")
    signal = clean_signal(r.get("signal", ""))
    emoji = signal_emoji(r.get("signal", ""))
    price = r.get("price", 0)
    chg_pct = r.get("price_chg_pct", 0)
    chg = r.get("price_chg", 0)
    score = r.get("score", 0)
    conf = r.get("confluence", 0)
    arrow = trend_arrow(chg_pct)

    # Buat label score yang mudah dimengerti
    if score >= 70:    score_label = "Sangat Bagus"
    elif score >= 60:  score_label = "Bagus"
    elif score >= 50:  score_label = "Cukup"
    elif score >= 40:  score_label = "Lemah"
    else:              score_label = "Sangat Lemah"

    # Interpretasi RSI untuk pemula
    rsi = r.get("rsi", 50)
    if rsi >= 70:   rsi_label = f"{esc(rsi)} \\(overbought\\)"
    elif rsi <= 30: rsi_label = f"{esc(rsi)} \\(oversold\\)"
    else:           rsi_label = esc(rsi)

    # Trend status (simple)
    above_200 = r.get("price", 0) > r.get("ema200", 0)
    above_50 = r.get("price", 0) > r.get("ema50", 0)
    st_bull = r.get("st_bull", False)

    trend_parts = []
    if above_200: trend_parts.append("✅ di atas EMA200")
    else:         trend_parts.append("❌ di bawah EMA200")
    if above_50:  trend_parts.append("✅ di atas EMA50")
    else:         trend_parts.append("❌ di bawah EMA50")
    if st_bull:   trend_parts.append("✅ Supertrend bullish")
    else:         trend_parts.append("❌ Supertrend bearish")

    lines = [
        f"{emoji} *{esc(code)} — {esc(signal)}*",
        "",
        f"💰 Harga: Rp {fmt_rupiah(price)} \\({fmt_pct(chg_pct)}\\)",
        f"📊 Skor: {esc(score)}/100 \\({esc(score_label)}\\)",
        f"✅ Confluence: {esc(conf)}/12 indikator setuju",
        "",
        "*📈 Trend:*",
    ]
    for p in trend_parts:
        lines.append(f"  {p}")

    lines.append("")
    lines.append(f"*🔍 Momentum:* RSI {rsi_label}")

    # Level penting
    sl = r.get("sl")
    tp1 = r.get("tp1")
    tp2 = r.get("tp2")
    rr = r.get("rr")

    if sl and tp1 and price:
        sl_pct = (sl - price) / price * 100
        tp1_pct = (tp1 - price) / price * 100
        tp2_pct = (tp2 - price) / price * 100 if tp2 else None

        lines.append("")
        lines.append("*🎯 Level Penting:*")
        lines.append(f"  🎯 Target 1: Rp {fmt_rupiah(tp1)} \\({fmt_pct(tp1_pct)}\\)")
        if tp2:
            lines.append(f"  🎯 Target 2: Rp {fmt_rupiah(tp2)} \\({fmt_pct(tp2_pct)}\\)")
        lines.append(f"  🛑 Stop Loss: Rp {fmt_rupiah(sl)} \\({fmt_pct(sl_pct)}\\)")
        if rr:
            lines.append(f"  ⚖️ R:R \\= 1:{esc(rr)}")

    # Entry suggestion (kalau ada)
    best_entry = r.get("best_entry")
    best_entry_hi = r.get("best_entry_hi")
    if best_entry and best_entry_hi:
        if best_entry != best_entry_hi:
            entry_str = f"Rp {fmt_rupiah(best_entry)} – Rp {fmt_rupiah(best_entry_hi)}"
        else:
            entry_str = f"Rp {fmt_rupiah(best_entry)}"
        lines.append("")
        lines.append(f"*💡 Zona Entry Ideal:* {entry_str}")
        reason = r.get("best_entry_reason")
        if reason:
            lines.append(f"_{esc(reason)}_")

    # Swing Setup
    sw = r.get("swing_setup")
    if sw and isinstance(sw, dict):
        setup_name = sw.get("setup_name") or sw.get("setup_type") or "Unknown"
        quality = sw.get("quality", 0)
        direction = sw.get("direction", "bullish")
        hold = sw.get("holding_days")

        # Quality label
        if quality >= 90:   q_label = "Sangat Tinggi"
        elif quality >= 75: q_label = "Tinggi"
        elif quality >= 60: q_label = "Sedang"
        else:               q_label = "Rendah"

        dir_emoji = "🟢" if direction == "bullish" else "🔴"

        lines.append("")
        lines.append(f"*🎯 Swing Setup Terdeteksi:*")
        lines.append(f"  {dir_emoji} *{esc(setup_name)}*")
        lines.append(f"  Kualitas: {esc(quality)}/100 \\({esc(q_label)}\\)")

        # Holding period estimate
        if hold and isinstance(hold, (tuple, list)) and len(hold) >= 2:
            lines.append(f"  Durasi ideal: {esc(hold[0])}\\-{esc(hold[1])} hari")

        # Checklist (show top 3 passed + 2 failed)
        checklist = sw.get("checklist", [])
        if checklist:
            passed = [c for c in checklist if (c[1] if isinstance(c, (tuple, list)) and len(c) > 1 else False)]
            failed = [c for c in checklist if not (c[1] if isinstance(c, (tuple, list)) and len(c) > 1 else True)]

            if passed:
                lines.append(f"  _Checklist lolos_ \\({len(passed)}/{len(checklist)}\\):")
                for c in passed[:3]:
                    label = c[0] if isinstance(c, (tuple, list)) else str(c)
                    lines.append(f"    ✅ {esc(label)}")

    # Warnings
    warnings = r.get("warnings", [])
    if warnings:
        lines.append("")
        lines.append("*⚠️ Perhatian:*")
        for w in warnings[:3]:
            lines.append(f"  • {esc(w)}")

    return "\n".join(lines)


def format_signal_detail(r: dict) -> str:
    """Format signal versi detail/technical.

    Untuk user yang sudah paham istilah teknikal.
    """
    if not r:
        return "❌ Data tidak tersedia\\."

    code = r.get("code", "?")
    signal = clean_signal(r.get("signal", ""))
    emoji = signal_emoji(r.get("signal", ""))

    lines = [
        f"{emoji} *{esc(code)} — {esc(signal)}* \\(Detail\\)",
        "",
        "*📊 Indikator Teknikal:*",
        f"`RSI        `: {esc(r.get('rsi'))}",
        f"`MACD Hist  `: {fmt_num(r.get('macd_hist'), 2)}",
        f"`ADX        `: {fmt_num(r.get('adx'), 1)} \\+DI:{fmt_num(r.get('pdi'), 1)} \\-DI:{fmt_num(r.get('ndi'), 1)}",
        f"`EMA20      `: Rp {fmt_rupiah(r.get('ema20'))}",
        f"`EMA50      `: Rp {fmt_rupiah(r.get('ema50'))}",
        f"`EMA200     `: Rp {fmt_rupiah(r.get('ema200'))}",
        f"`BB Upper   `: Rp {fmt_rupiah(r.get('bb_upper'))}",
        f"`BB Lower   `: Rp {fmt_rupiah(r.get('bb_lower'))}",
        f"`Supertrend `: {'BULL' if r.get('st_bull') else 'BEAR'} @ Rp {fmt_rupiah(r.get('st_line'))}",
        f"`PSAR       `: Rp {fmt_rupiah(r.get('psar'))} \\({'bull' if r.get('psar_bull') else 'bear'}\\)",
        f"`MFI        `: {fmt_num(r.get('mfi'), 1)}",
        f"`CMF        `: {fmt_num(r.get('cmf'), 3)}",
        f"`ATR        `: Rp {fmt_rupiah(r.get('atr'))}",
        f"`Vol Ratio  `: {fmt_num(r.get('vol_ratio'), 2)}x",
    ]

    # Confluence breakdown
    cb = r.get("confluence_breakdown", [])
    if cb:
        lines.append("")
        lines.append("*✅ Confluence Checklist:*")
        for item in cb:
            if isinstance(item, dict):
                passed = item.get("passed")
                label = item.get("label", "")
            else:
                # tuple format
                label = item[0] if len(item) > 0 else ""
                passed = item[1] if len(item) > 1 else False
            icon = "✅" if passed else "❌"
            lines.append(f"  {icon} {esc(label)}")

    # Swing setup
    sw = r.get("swing_setup")
    if sw:
        lines.append("")
        lines.append("*🎯 Swing Setup:*")
        lines.append(f"  {esc(sw.get('setup_name', '?'))} \\(Q\\={esc(sw.get('quality', 0))}\\)")

    # Risk
    risk_level = r.get("risk_level")
    risk_score = r.get("risk_score")
    if risk_level:
        lines.append("")
        lines.append(f"*⚠️ Risk:* {esc(risk_level)} \\({esc(risk_score)}/100\\)")

    return "\n".join(lines)


def format_price(r: dict) -> str:
    """Format pesan /price — info harga ringkas."""
    if not r:
        return "❌ Data tidak tersedia\\."

    code = r.get("code", "?").upper()
    price = r.get("price", 0)
    chg = r.get("change", 0)
    pct = r.get("pct", 0)
    volume = r.get("volume", 0)
    arrow = trend_arrow(pct)

    lines = [
        f"*{esc(code)}* {arrow}",
        f"💰 Rp {fmt_rupiah(price)}",
        f"{fmt_pct(pct)} \\(Rp {fmt_rupiah(chg) if chg else '0'}\\)",
    ]
    if volume:
        vol_m = volume / 1_000_000
        lines.append(f"📊 Volume: {fmt_num(vol_m, 1)}M")
    return "\n".join(lines)


def format_regime(d: dict) -> str:
    """Format market regime info."""
    if not d:
        return "❌ Data regime tidak tersedia\\."

    regime = d.get("regime", "UNKNOWN")
    desc = d.get("desc", "")
    ihsg = d.get("ihsg", 0)
    ema50 = d.get("ema50", 0)
    ema200 = d.get("ema200", 0)
    adx = d.get("adx", 0)

    lines = [
        f"*📊 Market Regime: {esc(regime)}*",
        "",
        f"_{esc(desc)}_",
        "",
        f"*IHSG:* Rp {fmt_rupiah(ihsg)}",
        f"*EMA 50:* Rp {fmt_rupiah(ema50)}",
        f"*EMA 200:* Rp {fmt_rupiah(ema200)}",
        f"*ADX:* {fmt_num(adx, 1)}",
    ]
    return "\n".join(lines)


def format_ihsg(d: dict) -> str:
    """Format IHSG info — gabungan regime + macro."""
    if not d:
        return "❌ Data IHSG tidak tersedia\\."

    price = d.get("price", 0)
    pct = d.get("pct", 0)
    chg = d.get("change", 0)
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

    add_item("IHSG", "IHSG", "", 0)
    add_item("USD/IDR", "USDIDR", "", 0)
    add_item("Gold", "GOLD", "$", 2)
    add_item("Oil Brent", "OIL", "$", 2)

    return "\n".join(lines)


def format_scan_results(results: list, sektor: str = None) -> str:
    """Format hasil scan — top signals."""
    if not results:
        return f"❌ Tidak ada data untuk sektor _{esc(sektor or 'all')}_\\."

    # Sort by score descending
    sorted_r = sorted(results, key=lambda x: x.get("score", 0), reverse=True)

    header = f"*🔍 Scan Sektor: {esc(sektor or 'Semua')}*\n{esc(len(results))} saham dianalisis\n"

    # Group by signal
    strong_buy = [r for r in sorted_r if "STRONG BUY" in (r.get("signal", "")).upper()]
    buy = [r for r in sorted_r if "BUY" in (r.get("signal", "")).upper() and "STRONG" not in (r.get("signal", "")).upper()]
    sell = [r for r in sorted_r if "SELL" in (r.get("signal", "")).upper() and "STRONG" not in (r.get("signal", "")).upper()]
    strong_sell = [r for r in sorted_r if "STRONG SELL" in (r.get("signal", "")).upper()]

    lines = [header]

    def add_group(label, emoji, group):
        if not group:
            return
        lines.append(f"\n{emoji} *{esc(label)}* \\({esc(len(group))}\\):")
        for r in group[:8]:  # max 8 per group
            code = r.get("code", "?")
            price = r.get("price", 0)
            pct = r.get("price_chg_pct", 0)
            score = r.get("score", 0)
            lines.append(
                f"  • *{esc(code)}* — Rp {fmt_rupiah(price)} "
                f"\\({fmt_pct(pct)}\\) · skor {esc(score)}"
            )

    add_group("STRONG BUY", "🟢", strong_buy)
    add_group("BUY", "🟩", buy)
    add_group("SELL", "🟥", sell)
    add_group("STRONG SELL", "🔴", strong_sell)

    if not (strong_buy or buy or sell or strong_sell):
        lines.append("\n🟡 Semua saham dalam kondisi NETRAL")

    return "\n".join(lines)


def format_fundamental(r: dict, fa: dict) -> str:
    """Format FA untuk /fa."""
    if not r or not fa:
        return "❌ Data fundamental tidak tersedia\\."

    code = r.get("code", "?").upper()
    score = fa.get("score", 0)
    verdict_raw = fa.get("verdict", "")
    # Clean verdict from markdown (source uses **)
    verdict = verdict_raw.replace("**", "")

    if score >= 70:   grade = "A"
    elif score >= 55: grade = "B"
    elif score >= 40: grade = "C"
    elif score >= 25: grade = "D"
    else:             grade = "E"

    lines = [
        f"*📊 Fundamental: {esc(code)}*",
        "",
        f"*Score:* {esc(score)}/100 \\(Grade {esc(grade)}\\)",
        f"_{esc(verdict)}_",
        "",
        "*💰 Valuasi:*",
    ]

    def row(label, val, decimals=2, prefix="", suffix=""):
        if val is None:
            return f"  {esc(label)}: \\-"
        return f"  {esc(label)}: {esc(prefix)}{fmt_num(val, decimals)}{esc(suffix)}"

    def row_pct(label, val):
        if val is None:
            return f"  {esc(label)}: \\-"
        return f"  {esc(label)}: {fmt_pct(val * 100, with_sign=False)}"

    lines.append(row("P/E", r.get("pe"), 1))
    lines.append(row("P/B", r.get("pb"), 2))
    if r.get("peg"):
        lines.append(row("PEG", r.get("peg"), 2))
    if r.get("ev_ebitda"):
        lines.append(row("EV/EBITDA", r.get("ev_ebitda"), 1))

    lines.append("")
    lines.append("*🏆 Profitabilitas:*")
    lines.append(row_pct("ROE", r.get("roe")))
    lines.append(row_pct("ROA", r.get("roa")))
    lines.append(row_pct("Net Margin", r.get("net_margin")))

    lines.append("")
    lines.append("*🛡️ Kesehatan:*")
    if r.get("de_ratio"):
        lines.append(row("D/E Ratio", r.get("de_ratio"), 2))
    if r.get("current_ratio"):
        lines.append(row("Current Ratio", r.get("current_ratio"), 2))

    if r.get("div_yield"):
        lines.append("")
        lines.append("*💸 Dividen:*")
        lines.append(row_pct("Dividend Yield", r.get("div_yield")))
        if r.get("payout_ratio"):
            lines.append(row_pct("Payout Ratio", r.get("payout_ratio")))

    graham = r.get("graham")
    if graham:
        lines.append("")
        lines.append("*🧮 Graham Number:*")
        lines.append(f"  Nilai wajar: Rp {fmt_rupiah(graham)}")
        price = r.get("price", 0)
        if price and graham:
            mos = (graham - price) / graham * 100
            status = "UNDERVALUE ✅" if price < graham else "OVERVALUE ❌"
            lines.append(f"  MoS: {fmt_pct(mos)} \\({esc(status)}\\)")

    return "\n".join(lines)


def format_news(news_list: list, source: str = "all") -> str:
    """Format daftar berita."""
    if not news_list:
        return "❌ Tidak ada berita tersedia\\."

    source_label = {"global": "Global", "id": "Indonesia", "all": "Semua"}.get(source, source)
    lines = [f"*📰 Berita {esc(source_label)}*", ""]

    for i, n in enumerate(news_list[:10], 1):
        title = n.get("title", "")
        publisher = n.get("publisher", "")
        link = n.get("link", "")
        # Truncate title
        if len(title) > 100:
            title = title[:97] + "..."
        if link:
            lines.append(f"{i}\\. [{esc(title)}]({link})")
        else:
            lines.append(f"{i}\\. {esc(title)}")
        if publisher:
            lines.append(f"   _{esc(publisher)}_")
        lines.append("")

    return "\n".join(lines)
