"""Unit tests — TP1 resistance-first logic (fix R:R selalu 1:1)."""
from core.swing_helpers import _swing_sltp


def test_tp1_uses_resistance_when_in_range():
    """Resistance dalam 1.5R-6R → TP1 = resistance (R:R natural)."""
    entry  = 1000
    atr_v  = 20
    # Resistance 1200 = 10R (terlalu jauh) — test below first
    # Resistance di 2.5R: 1000 + 2.5×40 = 1100 → resistance = 1100
    result = _swing_sltp(
        setup_type="Pullback-Uptrend",
        direction="bullish",
        entry=entry, atr_v=atr_v,
        support=[],
        resist=[1100],
        swing_lo=960,   # SL ≈ 950 → risk ≈ 50 (but capped at 6% = 60)
    )
    # With risk = 50, resistance 1100 at (1100-1000)/50 = 2.0R → in range [1.5, 6]
    # TP1 = 1100 × 0.995 = 1094.5 → 1094 or 1095
    assert 1094 <= result["tp1"] <= 1095
    assert "Resistance Rp 1,100" in result["tp1_reason"]
    assert result["rr"] >= 1.5


def test_tp1_fallback_3r_when_resistance_too_far():
    """Resistance >6R → pakai 3R supaya ga over-optimistic.

    Pullback SL: max(swing_lo-0.5ATR, entry-1.5ATR) = max(950, 970) = 970.
    risk = 30. Resistance 1400 → dist = 430/30 = 14.3R → too far.
    """
    entry  = 1000
    atr_v  = 20
    result = _swing_sltp(
        setup_type="Pullback-Uptrend",
        direction="bullish",
        entry=entry, atr_v=atr_v,
        support=[],
        resist=[1400],
        swing_lo=960,
    )
    # risk = 30, dist > 6R → fallback 3R → TP1 = 1000 + 3×30 = 1090
    assert result["tp1"] == 1090
    assert "terlalu jauh" in result["tp1_reason"]
    assert result["rr"] == 3.0


def test_tp1_fallback_2r_when_resistance_too_close():
    """Resistance <1.5R → dianggap noise, pakai 2R default.

    risk = 30, resistance 1020 → dist = 20/30 ≈ 0.67R < 1.5R.
    """
    entry  = 1000
    atr_v  = 20
    result = _swing_sltp(
        setup_type="Pullback-Uptrend",
        direction="bullish",
        entry=entry, atr_v=atr_v,
        support=[],
        resist=[1020],
        swing_lo=960,
    )
    # risk = 30, dist < 1.5R → fallback 2R → TP1 = 1060
    assert result["tp1"] == 1060
    assert "terlalu dekat" in result["tp1_reason"]
    assert result["rr"] == 2.0


def test_tp1_no_resistance_defaults_2r():
    """No resistance → TP1 = 2R."""
    entry  = 1000
    atr_v  = 20
    result = _swing_sltp(
        setup_type="Pullback-Uptrend",
        direction="bullish",
        entry=entry, atr_v=atr_v,
        support=[],
        resist=[],
        swing_lo=960,
    )
    # risk = 30 → TP1 = 1060
    assert result["tp1"] == 1060
    assert "no resistance" in result["tp1_reason"]
    assert result["rr"] == 2.0


def test_vcp_saham_gorengan_fix():
    """Kasus real user: VCP saham Rp 535, ATR 38, resistance jauh.
    Sebelum fix: R:R 1:1.0 (stuck). Sesudah: R:R >= 1:2.0."""
    entry = 515
    atr_v = 38   # ATR/price 7.4%
    # SL akan di-cap ke 6% = 484. risk = 31.
    # Resistance di 760 (hipotesis setup di data user): dist = 245/31 = 7.9R → out of range → 3R
    result = _swing_sltp(
        setup_type="VCP",
        direction="bullish",
        entry=entry, atr_v=atr_v,
        support=[],
        resist=[760],
        swing_lo=318,   # akan di-cap
    )
    # risk = 31 (after cap), TP1 should be either R1=~756 (7.9R, out of range) → 3R fallback
    # TP1 = 515 + 3×31 = 608
    assert result["rr"] >= 2.5
    assert result["rr"] != 1.0  # bug fixed


def test_bearish_tp1_uses_support_in_range():
    """Bearish setup: support di bawah dalam range → TP1 = support."""
    entry  = 1000
    atr_v  = 10
    # SL = 1015 (bearish), risk = 15
    # Support di 940: dist = 60/15 = 4R → in range [1.5, 6]
    result = _swing_sltp(
        setup_type="Rejection-Downtrend",
        direction="bearish",
        entry=entry, atr_v=atr_v,
        support=[940],
        resist=[],
        swing_hi=1010,
    )
    # TP1 = 940 × 1.005 ≈ 945
    assert 943 <= result["tp1"] <= 948
    assert "Support Rp 940" in result["tp1_reason"]


def test_bearish_tp1_fallback_when_support_too_far():
    """Bearish: support jauh >6R → 3R fallback."""
    entry  = 1000
    atr_v  = 10
    # risk = 15, support at 800 → dist = 200/15 = 13.3R → too far
    result = _swing_sltp(
        setup_type="Rejection-Downtrend",
        direction="bearish",
        entry=entry, atr_v=atr_v,
        support=[800],
        resist=[],
        swing_hi=1010,
    )
    # TP1 = 1000 - 3×15 = 955
    assert 950 <= result["tp1"] <= 960
    assert "terlalu jauh" in result["tp1_reason"]
