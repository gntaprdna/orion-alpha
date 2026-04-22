"""ai.swing_explainer — Narasi on-demand untuk swing alert.

Pure template (deterministic), no LLM. Output HTML untuk Telegram.
Input: dict setup + signal dari generate_signal(). Output: 4-6 baris analisa
singkat + bias challenge + action item.
"""
import logging

logger = logging.getLogger(__name__)


# ── Reasoning per setup type (kenapa setup ini menarik) ──────────────────────
_SETUP_REASONING = {
    "pullback_uptrend":       "Harga pullback ke area demand dalam tren naik — klasik healthy correction sebelum leg up berikutnya.",
    "breakout_volume":        "Breakout dari resistance diikuti volume di atas rata-rata — momentum buyer confirmed.",
    "golden_cross_fresh":     "EMA50 baru cross di atas EMA200 — sinyal trend reversal ke bullish jangka menengah.",
    "reversal_support":       "Harga reject di area support kuat dengan konfirmasi candle — potensi bottom.",
    "ichimoku_break":         "Harga tembus di atas kumo Ichimoku — struktur trend berubah ke bullish.",
    "cup_handle":             "Pola cup & handle terbentuk — konsolidasi sehat sebelum continuation.",
    "flag_continuation":      "Flag pattern setelah impulse move — kemungkinan continuation leg berikutnya.",
    "weakness_recovery":      "Recovery dari kondisi oversold dengan divergence — potensi bottom reversal.",
    "donchian_breakout":      "Tembus Donchian channel 20-hari — trend-following classic breakout.",
    "ema200_bounce":          "Bounce di EMA200 sebagai support dinamis — long-term trend masih intact.",
    "supertrend_flip":        "Supertrend baru flip ke bullish — early trend change signal.",
    "bb_squeeze_breakout":    "BB squeeze lalu breakout — volatility expansion setelah konsolidasi ketat.",
    "52week_high_breakout":   "Tembus 52-week high — strongest momentum signal, no overhead resistance.",
    "inside_bar_breakout":    "Inside bar breakout — tight consolidation lalu breakout terarah.",
    "accumulation_zone":      "Akumulasi di zona demand dengan volume meningkat — smart money entering.",
    "vcp":                    "VCP (Volatility Contraction Pattern) — konsolidasi makin ketat, siap breakout.",
    "flat_base":              "Flat base 5-7 minggu — konsolidasi sehat pasca uptrend, basis entry low-risk.",
    "rejection_downtrend":    "Rejection di resistance dalam downtrend — setup short klasik.",
    "breakdown_volume":       "Breakdown support dengan volume tinggi — selling pressure confirmed.",
    "reversal_resistance":    "Reject di resistance kuat — potensi top reversal.",
}

# ── Bias/risk challenge per direction + regime ────────────────────────────────
_BIAS_CHALLENGES = {
    ("bullish", "BULL"):      "Regime bull + setup bullish = banyak yg FOMO. Tunggu pullback kecil jangan chase harga.",
    ("bullish", "BEAR"):      "Setup bullish tapi regime bear — counter-trend, risk lebih tinggi. Ukuran posisi kecil.",
    ("bullish", "SIDEWAYS"):  "Regime sideways rentan whipsaw. Tunggu konfirmasi breakout dgn volume sebelum entry.",
    ("bearish", "BULL"):      "Setup bearish di regime bull = counter-trend. Banyak bull trap gagal break, hati-hati.",
    ("bearish", "BEAR"):      "Setup bearish + regime bear selaras, tapi jangan chase — tunggu pullback ke resistance.",
    ("bearish", "SIDEWAYS"):  "Sideways = fake breakdown sering terjadi. Konfirmasi dgn close di bawah support.",
}

# ── RSI warnings ──────────────────────────────────────────────────────────────
def _rsi_warning(rsi: float, direction: str) -> str | None:
    if rsi >= 70 and direction == "bullish":
        return f"RSI {rsi:.0f} sudah overbought — risk pullback sebelum continuation."
    if rsi <= 30 and direction == "bearish":
        return f"RSI {rsi:.0f} sudah oversold — risk technical bounce sebelum continuation."
    if rsi >= 65 and direction == "bullish":
        return f"RSI {rsi:.0f} mulai panas — entry bertahap, jangan all-in."
    return None


# ── Action item per setup type ────────────────────────────────────────────────
_ACTION_ITEMS = {
    "pullback_uptrend":       "Tunggu bullish candle konfirmasi di area support.",
    "breakout_volume":        "Konfirmasi: close di atas breakout + volume &gt; avg 20 hari.",
    "golden_cross_fresh":     "Entry bertahap (1/3 posisi dulu), tambah kalau retest EMA50 hold.",
    "reversal_support":       "Wajib lihat bullish engulfing/hammer sebelum entry.",
    "ichimoku_break":         "Tunggu retest kumo top jadi support.",
    "cup_handle":             "Entry saat tembus handle resistance dgn volume.",
    "flag_continuation":      "Entry di upper flag breakout, SL di lower flag.",
    "weakness_recovery":      "Konfirmasi divergence dgn bullish candle pattern.",
    "donchian_breakout":      "Trail stop pakai Donchian low sebagai dynamic SL.",
    "ema200_bounce":          "Ideal: entry di EMA200 touch, SL 2% di bawah.",
    "supertrend_flip":        "Entry saat flip, SL di Supertrend line.",
    "bb_squeeze_breakout":    "Entry setelah candle close di luar BB, bukan saat wick.",
    "52week_high_breakout":   "Jangan chase — tunggu pullback ke breakout level jadi support.",
    "inside_bar_breakout":    "Entry di breakout high/low mother bar + volume.",
    "accumulation_zone":      "Bisa scale-in bertahap di zona akumulasi.",
    "vcp":                    "Entry di pivot breakout dgn volume &gt; 1.5x avg.",
    "flat_base":              "Entry di breakout resistance flat base dgn volume.",
    "rejection_downtrend":    "Short saat bearish candle konfirmasi di resistance.",
    "breakdown_volume":       "Short di retest support-jadi-resistance.",
    "reversal_resistance":    "Wajib bearish engulfing/shooting star sebelum short.",
}


def _regime_label(regime: str) -> str:
    if not regime:
        return "?"
    r = regime.upper()
    if "BULL" in r:     return "BULL"
    if "BEAR" in r:     return "BEAR"
    if "SIDE" in r:     return "SIDEWAYS"
    return r


def explain_swing_setup(code: str, setup: dict, signal_data: dict) -> str:
    """Generate narasi deterministic untuk swing setup.

    Args:
        code: Kode saham IDX
        setup: Dict swing_setup dari generate_signal() (bisa kosong)
        signal_data: Dict signal dari generate_signal()

    Returns:
        String HTML-formatted (max ~700 char) untuk Telegram.
    """
    if not setup:
        return (
            f"<b>{code}</b>\n"
            f"<i>Setup swing sudah tidak aktif atau belum terdeteksi.</i>\n\n"
            f"Cek /swing {code} untuk analisa teknikal lengkap."
        )

    setup_type    = setup.get("setup_type", "")
    setup_name    = setup_type.replace("_", " ").title()
    direction     = setup.get("direction", "bullish")
    quality       = setup.get("quality", 0)

    rsi           = float(signal_data.get("rsi") or 0)
    regime_label  = _regime_label(signal_data.get("regime", ""))
    confluence    = signal_data.get("confluence", 0)
    trend         = signal_data.get("trend", "")

    # Line 1: Setup + why
    reasoning = _SETUP_REASONING.get(setup_type, "Setup teknikal terdeteksi.")
    line_why  = f"<b>Kenapa menarik:</b> {reasoning}"

    # Line 2: Bias/regime challenge
    challenge = _BIAS_CHALLENGES.get(
        (direction, regime_label),
        "Selalu cek trade plan — jangan entry tanpa SL jelas."
    )
    line_bias = f"<b>Tapi hati-hati:</b> {challenge}"

    # Line 3 (optional): RSI warning
    rsi_warn = _rsi_warning(rsi, direction)

    # Line 4: Action item
    action = _ACTION_ITEMS.get(setup_type, "Tunggu konfirmasi candle + volume sebelum entry.")
    line_action = f"<b>Action:</b> {action}"

    # Line 5: Context stats
    ctx_bits = [f"Quality {quality}/100"]
    if confluence:
        ctx_bits.append(f"Confluence {confluence}/12")
    if trend:
        ctx_bits.append(f"Trend {trend}")
    ctx_bits.append(f"Regime {regime_label}")
    line_ctx = "<i>" + " · ".join(ctx_bits) + "</i>"

    # Compose
    parts = [
        f"<b>{code} — {setup_name}</b>",
        "",
        line_why,
        line_bias,
    ]
    if rsi_warn:
        parts.append(f"<b>Perhatikan:</b> {rsi_warn}")
    parts.append(line_action)
    parts.append("")
    parts.append(line_ctx)
    parts.append("")
    parts.append("<i>⚠️ Bukan rekomendasi. DYOR dan pakai money management.</i>")

    return "\n".join(parts)
