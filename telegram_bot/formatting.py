"""telegram_bot.formatting — Message formatters

Format pesan untuk Telegram pakai MarkdownV2 (aman untuk semua karakter).
Style: clean card, compact, mobile-friendly.
"""
import re


# ═══════════════════════════════════════════════════════════════════════════════
# MARKDOWN ESCAPING
# ═══════════════════════════════════════════════════════════════════════════════
_MD_ESCAPE_RE = re.compile(r'([_*\[\]()~`>#+\-=|{}.!\\])')

SEP = "─" * 22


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


def _score_dots(score: int, total: int = 5) -> str:
    """Compact dot indicator. score=75 → '●●●●○'"""
    filled = round(score / 100 * total)
    return "●" * filled + "○" * (total - filled)


def _regime_emoji(regime: str) -> str:
    r = regime.upper() if regime else ""
    if "STRONG BULL" in r: return "🚀"
    if "BULL" in r:        return "🟢"
    if "BEAR" in r:        return "🔴"
    if "KOREKSI" in r:     return "🟠"
    return "🟡"


def _mtf_emoji(bull: int, maxv: int = 3) -> str:
    """Convert bull score (0..maxv) to visual emoji.
    3/3 → ✅  ·  2/3 → 🟢  ·  1/3 → 🟡  ·  0/3 → 🔴
    """
    if bull >= maxv:      return "✅"
    if bull >= maxv - 1:  return "🟢"
    if bull >= 1:         return "🟡"
    return "🔴"


# ═══════════════════════════════════════════════════════════════════════════════
# SIGNAL MESSAGE FORMATTERS
# ═══════════════════════════════════════════════════════════════════════════════
def format_signal_simple(r: dict) -> str:
    """Format signal — clean card, mobile-friendly."""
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

    if score >= 75:    score_label = "Sangat Kuat"
    elif score >= 60:  score_label = "Kuat"
    elif score >= 45:  score_label = "Sedang"
    else:              score_label = "Lemah"

    rsi_fmt = fmt_num(rsi, 1)
    if rsi >= 70:   rsi_tag = " ⚠️ OB"
    elif rsi <= 30: rsi_tag = " 💡 OS"
    else:           rsi_tag = ""

    above_200 = price > r.get("ema200", 0)
    above_50  = price > r.get("ema50", 0)
    st_bull   = r.get("st_bull", False)
    macd_hist = r.get("macd_hist") or 0
    vol_ratio = r.get("vol_ratio") or 1

    chk = lambda v: "✅" if v else "❌"

    lines = [
        f"{emoji} *{esc(code)}*  —  *{esc(signal)}*",
        f"💰 Rp {fmt_rupiah(price)}  {arrow} {fmt_pct(chg_pct)}",
        "",
        f"📊 *{esc(score)}/100*  {esc(_score_dots(score))}  {esc(score_label)}  ·  {esc(conf)}/12 konfluensi",
        "",
        esc(SEP),
        "",
        f"*Trend*   {chk(above_200)} EMA200  {chk(above_50)} EMA50  {chk(st_bull)} Supertrend",
        f"*Momentum*  RSI {rsi_fmt}{esc(rsi_tag)}  ·  MACD {chk(macd_hist > 0)}  ·  Vol {fmt_num(vol_ratio, 1)}x",
    ]

    # Multi-TF confirmation badge (Daily bar + Weekly + 4H alignment)
    _mtf = r.get("mtf_data") or {}
    if _mtf:
        # Derive Daily score from current (same criteria: RSI>50, MACD+, price>EMA20)
        _daily_bull = int(r.get("rsi", 0) > 50) + int(r.get("macd_hist", 0) > 0) + int(above_200 and above_50)
        _daily_emoji = _mtf_emoji(_daily_bull, 3)

        _wk = _mtf.get("Weekly", {})
        _h4 = _mtf.get("4H", {})

        _parts = [f"D {_daily_emoji}"]
        if _wk:
            _parts.append(f"W {_mtf_emoji(_wk.get('bull', 0), 3)}")
        if _h4:
            _parts.append(f"4H {_mtf_emoji(_h4.get('bull', 0), 3)}")

        # Alignment status
        _all_bulls = [_daily_bull] + [_wk.get('bull', 0) if _wk else None] + [_h4.get('bull', 0) if _h4 else None]
        _active    = [b for b in _all_bulls if b is not None]
        _avg       = sum(_active) / len(_active) if _active else 0
        if _avg >= 2.5:
            _status = "✅ aligned bullish"
        elif _avg >= 1.5:
            _status = "⚠️ mixed"
        else:
            _status = "🔴 aligned bearish"

        lines.append(f"*Multi\\-TF*  {esc('  ·  '.join(_parts))}  ·  {esc(_status)}")

    # Level trading
    sl  = r.get("sl")
    tp1 = r.get("tp1")
    tp2 = r.get("tp2")
    rr  = r.get("rr")
    best_entry    = r.get("best_entry")
    best_entry_hi = r.get("best_entry_hi")

    # Signal engine compute level sebagai bullish (SL < entry < TP) untuk semua signal.
    # Untuk SELL → ganti dengan Panduan Bearish (resistance exit guidance).
    # Untuk NETRAL → skip section sama sekali. Reasoning: NETRAL = "no clear
    # directional edge" — nampilin Entry/SL/TP kontradiksi sama label-nya, dan
    # TP2 fallback (px + 3×ATR) di saham high-vol bisa misleading (e.g. +260%
    # bikin user pemula anchor ke upside potential walaupun signal netral).
    signal_upper = (r.get("signal") or "").upper()
    is_bearish = "SELL" in signal_upper
    is_netral  = "NETRAL" in signal_upper

    if sl and tp1 and price and price > 0 and not is_bearish and not is_netral:
        # Reference price untuk SL/TP %: pakai entry zone midpoint kalau ada,
        # fallback ke current price. User real-world entry di zone (170-179),
        # bukan di current price (185), jadi % SL/TP harus relative ke entry
        # supaya matches actual risk. Pre-fix: SL -10.8% dari current price
        # padahal entry di zone bikin real risk cuma -5% — misleading.
        if best_entry and best_entry_hi:
            _lo = min(best_entry, best_entry_hi)
            _hi = max(best_entry, best_entry_hi)
            ref_price = (_lo + _hi) / 2  # entry zone midpoint
        else:
            _lo = _hi = None
            ref_price = price

        sl_pct  = (sl  - ref_price) / ref_price * 100
        tp1_pct = (tp1 - ref_price) / ref_price * 100

        lines += ["", esc(SEP), "", "*🎯 Level Trading*"]

        if _lo is not None and _hi is not None:
            entry_str = (
                f"Rp {fmt_rupiah(_lo)} – {fmt_rupiah(_hi)}"
                if _lo != _hi
                else f"Rp {fmt_rupiah(_lo)}"
            )
            lines.append(f"🔵 Entry  {entry_str}")

        lines.append(f"✅ TP1    Rp {fmt_rupiah(tp1)} \\({fmt_pct(tp1_pct)}\\)")
        if tp2:
            tp2_pct = (tp2 - ref_price) / ref_price * 100
            lines.append(f"✅ TP2    Rp {fmt_rupiah(tp2)} \\({fmt_pct(tp2_pct)}\\)")
        lines.append(f"🛑 SL     Rp {fmt_rupiah(sl)} \\({fmt_pct(sl_pct)}\\)")
        if rr:
            lines.append(f"⚖️ R:R   1:{esc(str(rr))}")
    elif is_bearish:
        # Bearish guidance — resistance terdekat di atas price (target exit kalau ada posisi)
        resist   = r.get("resist", []) or []
        nearest_resist = min((x for x in resist if x and x > price), default=None)
        lines += ["", esc(SEP), "", "*🚪 Panduan Bearish*"]
        lines.append("❌ Hindari BUY baru — signal bearish\\.")
        if nearest_resist:
            lines.append(f"📉 Kalau punya posisi, pertimbangkan exit di resistance Rp {fmt_rupiah(nearest_resist)}")
        else:
            lines.append("📉 Kalau punya posisi, pertimbangkan exit\\.")
        lines.append("_Tunggu signal balik BUY atau netral sebelum entry baru\\._")

    # ── Entry Now (kalau price di atas zone pullback) ──
    en = r.get("entry_now")
    if en and en.get("applicable"):
        lines += ["", esc(SEP), "", "*⚡ Entry Now*"]
        score  = en.get("score", 0)
        total  = en.get("total", 8)
        if en.get("valid"):
            # Semua validasi lolos
            en_entry = en.get("entry")
            en_sl    = en.get("sl")
            en_tp1   = en.get("tp1")
            en_rr    = en.get("rr", 0)
            lines.append(f"✅ Teknikal valid \\({score}/{total} criteria lolos\\)")
            if en_entry and en_sl and en_tp1:
                en_sl_pct  = (en_sl - en_entry) / en_entry * 100
                en_tp1_pct = (en_tp1 - en_entry) / en_entry * 100
                lines.append(f"🔵 Entry  Rp {fmt_rupiah(en_entry)} \\(current\\)")
                lines.append(f"✅ TP1    Rp {fmt_rupiah(en_tp1)} \\({fmt_pct(en_tp1_pct)}\\)")
                lines.append(f"🛑 SL     Rp {fmt_rupiah(en_sl)} \\({fmt_pct(en_sl_pct)}\\)")
                lines.append(f"⚖️ R:R   1:{esc(str(en_rr))}")
                if en_rr and en_rr < 1.5:
                    lines.append(f"⚠️ _R:R {esc(str(en_rr))} rendah — reduce size\\._")
        else:
            # Ada yang fail
            lines.append(f"⚠️ Tidak disarankan \\({score}/{total} lolos\\)")
            failed = en.get("failed", [])
            for f in failed[:3]:  # max 3 reason biar ga overflow
                lines.append(f"  · {esc(f)}")
            lines.append("_Tunggu pullback ke entry zone\\._")

    # Swing setup — single compact line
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

        hold_str = ""
        if hold and isinstance(hold, (tuple, list)) and len(hold) >= 2:
            hold_str = f"  ·  {esc(hold[0])}–{esc(hold[1])} hari"

        lines += ["", esc(SEP), ""]
        lines.append(f"⚡ *{esc(setup_name)}*  {dir_emoji}  *{esc(quality)}/100* \\({esc(q_label)}\\){hold_str}")

    # Warnings
    warnings = r.get("warnings", [])
    if warnings:
        lines.append("")
        for w in warnings[:2]:
            lines.append(f"⚠️ _{esc(w)}_")

    lines += ["", "_Bukan rekomendasi investasi\\. DYOR\\._"]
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
        "*📊 Indikator*",
        f"`RSI        ` {fmt_num(r.get('rsi'), 1)}",
        f"`MACD Hist  ` {fmt_num(r.get('macd_hist'), 2)}",
        f"`ADX        ` {fmt_num(r.get('adx'), 1)}  \\+DI:{fmt_num(r.get('pdi'),1)}  \\-DI:{fmt_num(r.get('ndi'),1)}",
        f"`EMA 20/50  ` {fmt_rupiah(r.get('ema20'))} / {fmt_rupiah(r.get('ema50'))}",
        f"`EMA 200    ` Rp {fmt_rupiah(r.get('ema200'))}",
        f"`BB Upper/Lo` {fmt_rupiah(r.get('bb_upper'))} / {fmt_rupiah(r.get('bb_lower'))}",
        f"`Supertrend ` {'🟢' if r.get('st_bull') else '🔴'} Rp {fmt_rupiah(r.get('st_line'))}",
        f"`PSAR       ` Rp {fmt_rupiah(r.get('psar'))} \\({'bull' if r.get('psar_bull') else 'bear'}\\)",
        f"`MFI / CMF  ` {fmt_num(r.get('mfi'), 1)} / {fmt_num(r.get('cmf'), 3)}",
        f"`ATR        ` Rp {fmt_rupiah(r.get('atr'))}",
        f"`Vol Ratio  ` {fmt_num(r.get('vol_ratio'), 2)}x",
    ]

    cb = r.get("confluence_breakdown", [])
    if cb:
        lines += ["", "*✅ Confluence*"]
        for item in cb:
            if isinstance(item, dict):
                passed = item.get("passed")
                label  = item.get("label", "")
            else:
                label  = item[0] if len(item) > 0 else ""
                passed = item[1] if len(item) > 1 else False
            lines.append(f"{'✅' if passed else '❌'} {esc(label)}")

    sw = r.get("swing_setup")
    if sw:
        lines += ["", f"*⚡ Swing:* {esc(sw.get('setup_name', '?'))} — Q:{esc(sw.get('quality', 0))}/100"]

    risk_level = r.get("risk_level")
    risk_score = r.get("risk_score")
    if risk_level:
        lines += ["", f"*⚠️ Risk:* {esc(risk_level)} \\({esc(risk_score)}/100\\)"]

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
        f"*{esc(code)}*  {arrow}",
        f"Rp *{fmt_rupiah(price)}*  {fmt_pct(pct)} \\({chg_str}\\)",
    ]
    if volume:
        vol_m = volume / 1_000_000
        vol_label = f"{fmt_num(vol_m / 1_000, 2)}M lot" if vol_m >= 1_000 else f"{fmt_num(vol_m, 1)}jt lot"
        lines.append(f"📊 Vol {vol_label}")

    lines += ["", "_/signal untuk analisis lengkap_"]
    return "\n".join(lines)


def format_regime(d: dict) -> str:
    """Format market regime."""
    if not d:
        return "❌ Data regime tidak tersedia\\."

    regime  = d.get("regime", "UNKNOWN")
    desc    = d.get("desc", "")
    ihsg    = d.get("ihsg", 0)
    ema50   = d.get("ema50", 0)
    ema200  = d.get("ema200", 0)
    adx     = d.get("adx", 0)
    r_emoji = _regime_emoji(regime)

    guidance = {
        "STRONG BULL": "Waktu terbaik untuk swing bullish\\. Prioritaskan breakout \\& pullback uptrend\\.",
        "BULL":        "Kondisi mendukung\\. Fokus setup bullish, hindari counter\\-trend\\.",
        "SIDEWAYS":    "Pasar konsolidasi\\. Tunggu breakout atau trade range dengan SL ketat\\.",
        "KOREKSI":     "Pasar koreksi\\. Tunggu reversal konfirmasi sebelum posisi baru\\.",
        "BEAR":        "Hati\\-hati\\. Kurangi eksposur, perkecil sizing, prioritaskan cash\\.",
    }.get(regime.upper(), "Pantau kondisi sebelum mengambil posisi\\.")

    chk = lambda v: "✅" if v else "❌"

    lines = [
        f"*🌏 Market Regime IHSG*",
        "",
        f"{r_emoji} *{esc(regime)}*  —  _{esc(desc)}_",
        "",
        esc(SEP),
        "",
        f"*IHSG*  {fmt_rupiah(ihsg)}",
        f"{chk(ihsg > ema50)}  EMA50  {fmt_rupiah(ema50)}",
        f"{chk(ihsg > ema200)}  EMA200  {fmt_rupiah(ema200)}",
        f"📐 ADX  {fmt_num(adx, 1)}  \\({'Trending' if adx >= 20 else 'Sideways'}\\)",
        "",
        esc(SEP),
        "",
        f"*💡 Strategi*",
        f"{guidance}",
    ]
    return "\n".join(lines)


def format_ihsg_ta(sig: dict) -> str:
    """Format TA summary IHSG untuk caption chart — RSI, MACD, EMA stack, Vol, ATR, S/R.

    Input: hasil generate_signal('IHSG'). Output MarkdownV2 escaped.
    """
    if not sig:
        return ""

    price    = sig.get("price", 0) or 0
    rsi_v    = sig.get("rsi", 0) or 0
    macd_h   = sig.get("macd_hist", 0) or 0
    ema20    = sig.get("ema20", 0) or 0
    ema50    = sig.get("ema50", 0) or 0
    ema200   = sig.get("ema200", 0) or 0
    adx_v    = sig.get("adx", 0) or 0
    vol_r    = sig.get("vol_ratio", 0) or 0
    atr_v    = sig.get("atr", 0) or 0
    resist   = sig.get("resist", []) or []
    support  = sig.get("support", []) or []
    chg_pct  = sig.get("price_chg_pct", 0) or 0

    # RSI label
    if rsi_v >= 70:   rsi_lbl, rsi_emo = "Overbought", "🔴"
    elif rsi_v <= 30: rsi_lbl, rsi_emo = "Oversold",   "🟢"
    elif rsi_v >= 55: rsi_lbl, rsi_emo = "Bullish",    "🟢"
    elif rsi_v <= 45: rsi_lbl, rsi_emo = "Bearish",    "🟥"
    else:             rsi_lbl, rsi_emo = "Netral",     "🟡"

    # MACD label
    if   macd_h > 0:  macd_lbl, macd_emo = "Bullish", "🟢"
    elif macd_h < 0:  macd_lbl, macd_emo = "Bearish", "🔴"
    else:             macd_lbl, macd_emo = "Flat",    "🟡"

    # EMA stack
    if   price > ema20 > ema50 > ema200: ema_stack, ema_emo = "Price \\> EMA20 \\> EMA50 \\> EMA200", "🟢"
    elif price > ema50 > ema200:          ema_stack, ema_emo = "Price \\> EMA50 \\> EMA200", "🟢"
    elif price > ema200:                  ema_stack, ema_emo = "Price \\> EMA200 \\(uptrend long\\-term\\)", "🟡"
    elif price < ema20 < ema50 < ema200: ema_stack, ema_emo = "Price \\< EMA20 \\< EMA50 \\< EMA200", "🔴"
    elif price < ema200:                  ema_stack, ema_emo = "Price \\< EMA200 \\(downtrend long\\-term\\)", "🔴"
    else:                                  ema_stack, ema_emo = "Mixed \\(konsolidasi\\)", "🟡"

    atr_pct = (atr_v / price * 100) if price > 0 else 0
    chg_arrow = "📈" if chg_pct > 0 else "📉" if chg_pct < 0 else "➡️"

    lines = [
        esc(SEP),
        "",
        f"*📊 Teknikal IHSG*",
        "",
        f"{rsi_emo}  RSI  *{fmt_num(rsi_v, 1)}*  _{rsi_lbl}_",
        f"{macd_emo}  MACD  _{macd_lbl}_  \\(hist {fmt_num(macd_h, 2)}\\)",
        f"{ema_emo}  {ema_stack}",
        f"📐  ADX  *{fmt_num(adx_v, 1)}*  \\({'Trending' if adx_v >= 20 else 'Sideways'}\\)",
        f"📊  Vol  *{fmt_num(vol_r, 2)}x*  ·  ATR  *{fmt_num(atr_pct, 2)}%*",
        f"{chg_arrow}  Change  {fmt_pct(chg_pct, 2)}",
    ]

    # Filter S/R by current price — support harus < price, resist > price.
    # find_sr_levels ga filter, jadi level lama bisa "salah sisi" setelah breakdown/breakout.
    # Sort: support descending (terdekat dulu), resist ascending (terdekat dulu).
    sup_valid = sorted([s for s in support if s and s < price], reverse=True)[:3]
    res_valid = sorted([r for r in resist if r and r > price])[:3]

    if sup_valid:
        sup_str = "  ·  ".join(fmt_rupiah(s) for s in sup_valid)
        lines.append(f"🟩  Support  {sup_str}")
    if res_valid:
        res_str = "  ·  ".join(fmt_rupiah(r) for r in res_valid)
        lines.append(f"🟥  Resist   {res_str}")

    return "\n".join(lines)


def format_scan_results(results: list, sektor: str = None) -> str:
    """Format hasil scan — compact, actionable."""
    if not results:
        return f"❌ Tidak ada data untuk _{esc(sektor or 'all')}_\\."

    sorted_r = sorted(results, key=lambda x: x.get("score", 0), reverse=True)

    strong_buy  = [r for r in sorted_r if "STRONG BUY"  in r.get("signal", "").upper()]
    buy         = [r for r in sorted_r if "BUY"         in r.get("signal", "").upper() and "STRONG" not in r.get("signal", "").upper()]
    sell        = [r for r in sorted_r if "SELL"        in r.get("signal", "").upper() and "STRONG" not in r.get("signal", "").upper()]
    strong_sell = [r for r in sorted_r if "STRONG SELL" in r.get("signal", "").upper()]

    total = len(results)
    bullish_pct = round((len(strong_buy) + len(buy)) / total * 100) if total else 0

    lines = [
        f"*🔍 Scan — {esc(sektor or 'Semua')}*",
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
                f"  `{esc(code):<5}` Rp {fmt_rupiah(price)}  {esc(arrow)}{fmt_pct(abs(pct), with_sign=False)}  _{esc(score)}pt_"
            )
        lines.append("")

    add_group("STRONG BUY",  "🟢", strong_buy)
    add_group("BUY",         "🟩", buy)
    add_group("SELL",        "🟥", sell)
    add_group("STRONG SELL", "🔴", strong_sell)

    if not (strong_buy or buy or sell or strong_sell):
        lines.append("🟡 Semua saham NETRAL saat ini")
        lines.append("")

    lines.append("_/signal KODE untuk analisis lengkap_")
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
        f"*📊 Fundamental — {esc(code)}*",
        "",
        f"{g_emoji} *{esc(score)}/100  Grade {esc(grade)}*  {esc(_score_dots(score))}",
        f"_{esc(verdict)}_",
        "",
        esc(SEP),
    ]

    def row(label, val, decimals=2, suffix=""):
        v = "\\-" if val is None else f"{fmt_num(val, decimals)}{esc(suffix)}"
        return f"`{esc(label):<14}` {v}"

    def row_pct(label, val):
        v = "\\-" if val is None else fmt_pct(val * 100, with_sign=False)
        return f"`{esc(label):<14}` {v}"

    lines += ["", "*💰 Valuasi*"]
    lines.append(row("P/E",      r.get("pe"),      1, "x"))
    lines.append(row("P/B",      r.get("pb"),      2, "x"))
    if r.get("peg"):
        lines.append(row("PEG",  r.get("peg"),     2, "x"))
    if r.get("ev_ebitda"):
        lines.append(row("EV/EBITDA", r.get("ev_ebitda"), 1, "x"))

    lines += ["", "*🏆 Profitabilitas*"]
    lines.append(row_pct("ROE",        r.get("roe")))
    lines.append(row_pct("ROA",        r.get("roa")))
    lines.append(row_pct("Net Margin", r.get("net_margin")))

    lines += ["", "*🛡️ Kesehatan*"]
    if r.get("de_ratio"):
        lines.append(row("D/E Ratio",     r.get("de_ratio"),      2, "x"))
    if r.get("current_ratio"):
        lines.append(row("Current Ratio", r.get("current_ratio"), 2, "x"))

    if r.get("div_yield"):
        lines += ["", "*💸 Dividen*"]
        lines.append(row_pct("Yield",        r.get("div_yield")))
        if r.get("payout_ratio"):
            lines.append(row_pct("Payout Ratio", r.get("payout_ratio")))

    graham = r.get("graham")
    if graham:
        price = r.get("price", 0)
        mos   = (graham - price) / graham * 100 if price and graham else None
        status = "UNDERVALUE ✅" if price and price < graham else "OVERVALUE ❌"
        lines += [
            "",
            "*🧮 Graham Number*",
            f"Nilai wajar  Rp {fmt_rupiah(graham)}",
        ]
        if mos is not None:
            lines.append(f"MoS  {fmt_pct(mos)}  —  {esc(status)}")

    lines += ["", "_Bukan rekomendasi investasi\\. DYOR\\._"]
    return "\n".join(lines)


def format_swing(r: dict) -> str:
    """Format swing setup message."""
    if not r:
        return "❌ Data tidak tersedia\\."

    code        = r.get("code", "?").upper()
    price       = r.get("price", 0)
    setup       = r.get("swing_setup")
    swing_build = r.get("swing_build")

    lines = [
        f"*⚡ Swing — {esc(code)}*",
        f"💰 Rp {fmt_rupiah(price)}",
        "",
    ]

    if not setup:
        lines += [
            "Tidak ada swing setup terdeteksi saat ini\\.",
            "_Coba saat ada momentum atau volume spike\\._",
            "",
            "_Bukan rekomendasi investasi\\. DYOR\\._",
        ]
        return "\n".join(lines)

    setup_name  = setup.get("setup_type", "").replace("_", " ").title()
    quality     = setup.get("quality", 0)
    direction   = setup.get("direction", "")
    _holding    = setup.get("holding_days", "?")
    holding_str = f"{_holding[0]}–{_holding[1]}" if isinstance(_holding, (tuple, list)) and len(_holding) >= 2 else str(_holding)
    dir_emoji   = "🟢" if direction == "bullish" else "🔴"

    if quality >= 75:   q_label = "Tinggi"
    elif quality >= 55: q_label = "Sedang"
    else:               q_label = "Rendah"

    sltp          = swing_build.get("sltp", {}) if swing_build else {}
    entry         = sltp.get("entry") or setup.get("entry", 0)
    sl            = sltp.get("sl", 0)
    tp1           = sltp.get("tp1", 0)
    tp2           = sltp.get("tp2", 0)
    rr            = sltp.get("rr", "?")
    entry_zone_lo = setup.get("entry_zone_lo")
    entry_zone_hi = setup.get("entry_zone_hi")

    if tp2 and tp1 and entry:
        max_tp2 = entry + (tp1 - entry) * 3
        if tp2 > max_tp2:
            tp2 = None

    lines += [
        f"*{dir_emoji} {esc(setup_name)}*",
        f"📊 Kualitas *{quality}/100* \\({esc(q_label)}\\)  ·  Hold {esc(holding_str)} hari",
    ]

    if entry and sl and tp1:
        lines += ["", "*🎯 Level Trading*"]

        # Reference price untuk SL/TP %: pakai entry zone midpoint kalau ada
        # (real risk dari trading plan), fallback ke `entry` (= current price
        # untuk most setups). Konsisten dengan format_signal_simple.
        ref_price = entry
        if entry_zone_lo and entry_zone_hi and entry_zone_lo != entry_zone_hi:
            ez_lo = min(entry_zone_lo, entry_zone_hi)
            ez_hi = max(entry_zone_lo, entry_zone_hi)
            if ez_lo == ez_hi or ez_hi >= entry * 1.05:
                lines.append(f"🔵 Entry  Rp {fmt_rupiah(entry)}")
            else:
                lines.append(f"🔵 Entry  Rp {fmt_rupiah(ez_lo)} – {fmt_rupiah(ez_hi)}")
                ref_price = (ez_lo + ez_hi) / 2  # entry mid for % calc
        else:
            lines.append(f"🔵 Entry  Rp {fmt_rupiah(entry)}")

        # Natural signed pct relative to ref_price (entry mid kalau ada).
        # Bullish: TP+ / SL-.  Bearish: TP- (price turun = target) / SL+.
        tp1_pct = (tp1 - ref_price) / ref_price * 100 if ref_price else 0
        lines.append(f"✅ TP1    Rp {fmt_rupiah(tp1)} \\({fmt_pct(tp1_pct, 1)}\\)")
        if tp2:
            tp2_pct = (tp2 - ref_price) / ref_price * 100 if ref_price else 0
            lines.append(f"✅ TP2    Rp {fmt_rupiah(tp2)} \\({fmt_pct(tp2_pct, 1)}\\)")
        sl_pct = (sl - ref_price) / ref_price * 100 if ref_price else 0
        lines.append(f"🛑 SL     Rp {fmt_rupiah(sl)} \\({fmt_pct(sl_pct, 1)}\\)")
        if rr:
            lines.append(f"⚖️ R:R   1:{esc(str(rr))}")

    checklist = setup.get("checklist", [])
    if checklist:
        lines += ["", "*✅ Konfirmasi*"]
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
            lines.append(f"{icon} {esc(label)}")

    lines += ["", "_Bukan rekomendasi investasi\\. DYOR\\._"]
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
        if len(title) > 85:
            title = title[:82] + "..."
        line = f"{i}\\. [{esc(title)}]({link})" if link else f"{i}\\. {esc(title)}"
        lines.append(line)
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
    return "\n".join([
        f"*📊 IHSG*  {arrow}",
        f"Rp *{fmt_rupiah(price)}*",
        f"{fmt_pct(pct)} \\({fmt_rupiah(chg) if chg else '0'}\\)",
    ])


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
            f"{arrow} *{esc(label)}*  {esc(prefix)}{fmt_rupiah(d.get('price'), decimals)} "
            f"\\({fmt_pct(d.get('pct'))}\\)"
        )

    add_item("IHSG",      "IHSG",   "",  0)
    add_item("USD/IDR",   "USDIDR", "",  0)
    add_item("Gold",      "GOLD",   "$", 2)
    add_item("Oil Brent", "OIL",    "$", 2)
    return "\n".join(lines)
