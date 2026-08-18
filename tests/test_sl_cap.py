"""Unit tests — universal SL cap in _swing_sltp."""
from core.swing_helpers import _swing_sltp


def test_vcp_sl_capped_when_swing_lo_extreme():
    """Kasus real user: VCP saham gorengan, swing_lo 42% di bawah entry → cap ke 6%."""
    entry  = 515
    atr_v  = 38   # ATR/price ≈ 7.4%
    result = _swing_sltp(
        setup_type="VCP",
        direction="bullish",
        entry=entry,
        atr_v=atr_v,
        support=[],
        resist=[],
        swing_lo=318,  # 10-bar low yang jauh → akan trigger cap
    )
    # Cap: min(2.5×38=95, 515×0.06=30.9) = 30.9
    # min_sl = 515 - 30.9 = 484.1 → round = 484
    assert result["sl"] == 484
    assert "capped" in result["sl_reason"]


def test_pullback_uptrend_sl_not_capped_when_sensible():
    """Setup yang udah tight — SL ga kena cap."""
    entry  = 9400
    atr_v  = 100  # ATR/price ≈ 1.1%
    result = _swing_sltp(
        setup_type="Pullback-Uptrend",
        direction="bullish",
        entry=entry,
        atr_v=atr_v,
        support=[9200],
        resist=[9700],
        swing_lo=9250,
    )
    # max(swing_lo-0.5×ATR=9200, entry-1.5×ATR=9250) = 9250
    # Cap: min(2.5×100=250, 9400×0.06=564) = 250 → min_sl = 9150
    # SL 9250 > 9150, ga kena cap
    assert result["sl"] == 9250
    assert "capped" not in result["sl_reason"]


def test_weakness_recovery_sl_capped():
    """Weakness-Recovery paling rentan (20-bar low). Test cap kerja."""
    entry  = 1000
    atr_v  = 20
    result = _swing_sltp(
        setup_type="Weakness-Recovery",
        direction="bullish",
        entry=entry,
        atr_v=atr_v,
        support=[],
        resist=[],
        swing_lo=800,  # 20% dari entry
    )
    # Natural SL: 800 - 0.3×20 = 794 = 20.6% di bawah entry → kena cap
    # Cap: min(2.5×20=50, 1000×0.06=60) = 50 → min_sl = 950
    assert result["sl"] == 950
    assert "capped" in result["sl_reason"]


def test_bearish_sl_capped_above_entry():
    """Bearish setup: SL di atas, cap harus limit jarak ke atas."""
    entry  = 1000
    atr_v  = 10
    result = _swing_sltp(
        setup_type="Rejection-Downtrend",
        direction="bearish",
        entry=entry,
        atr_v=atr_v,
        support=[],
        resist=[],
        swing_hi=1500,  # 50% di atas → kena cap
    )
    # Natural SL: 1500 + 0.5×10 = 1505 = 50.5% → kena cap
    # Cap: min(2.5×10=25, 1000×0.06=60) = 25 → max_sl = 1025
    assert result["sl"] == 1025
    assert "capped" in result["sl_reason"]


def test_sl_cap_respects_atr_when_atr_smaller():
    """Kalau atr_mult × ATR lebih tight daripada pct, pakai ATR."""
    entry  = 10_000
    atr_v  = 50     # 0.5% volatilitas rendah
    result = _swing_sltp(
        setup_type="VCP",
        direction="bullish",
        entry=entry,
        atr_v=atr_v,
        support=[],
        resist=[],
        swing_lo=8_000,  # Extreme
    )
    # Cap: min(2.5×50=125, 10000×0.06=600) = 125 → min_sl = 9875
    # Natural SL: 8000 - 0.2×50 = 7990 → kena cap
    assert result["sl"] == 9875
    assert "capped" in result["sl_reason"]


def test_configurable_via_prefs(monkeypatch):
    """User bisa ubah cap via /prefs set sl_max_pct 8."""
    from core import prefs

    # Set via owner pref
    monkeypatch.setenv("OWNER_TELEGRAM_ID", "999999999")
    prefs.set_pref(999999999, "sl_max_pct", "8.0")
    try:
        result = _swing_sltp(
            setup_type="VCP", direction="bullish",
            entry=515, atr_v=38, support=[], resist=[],
            swing_lo=318,
        )
        # Cap dgn 8%: min(2.5×38=95, 515×0.08=41.2) = 41.2 → min_sl = 473.8 → 474
        assert result["sl"] == 474
    finally:
        prefs.delete_pref(999999999, "sl_max_pct")
