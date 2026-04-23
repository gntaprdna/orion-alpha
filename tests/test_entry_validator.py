"""Unit tests — entry_validator (validasi Entry Now + level calculation)."""
from core.entry_validator import validate_entry_now, calc_entry_now_levels


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _good_signal(**overrides):
    """Base dict — semua 8 criteria lolos."""
    base = {
        "price":          300,
        "rsi":            65,
        "atr":            15,  # 5% ATR/price = OK
        "vol_ratio":      1.2,
        "trend":          "UPTREND",
        "ema20":          295,
        "ema50":          280,
        "ema200":         260,
        "swing_setup":    {"entry_zone_hi": 280},  # price 300 = 7.1% extended from 280 → OK (<10%)
        "macd_cross":     "bullish",
        "macd_hist":      0.5,
        "bb_upper":       320,
        "bb_lower":       260,
        "supertrend_dir": 1,
        "resist":         [350, 400],
    }
    base.update(overrides)
    return base


# ── validate_entry_now ────────────────────────────────────────────────────────

def test_validate_all_criteria_pass():
    r = _good_signal()
    v = validate_entry_now(r)
    assert v["valid"] is True
    assert v["score"] == v["total"]
    assert v["failed"] == []


def test_validate_fails_on_overbought_rsi():
    r = _good_signal(rsi=80)  # > 75 threshold
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("RSI" in f for f in v["failed"])


def test_validate_fails_on_extended_price():
    # price 320, zone_hi 280 → extended 14.3% > 10%
    r = _good_signal(price=320, swing_setup={"entry_zone_hi": 280})
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("zone" in f.lower() for f in v["failed"])


def test_validate_fails_on_high_atr():
    r = _good_signal(atr=30)  # 30/300 = 10% > 7%
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("Volatilitas" in f for f in v["failed"])


def test_validate_fails_on_broken_ema_stack():
    r = _good_signal(ema50=290)  # ema20(295) > ema50(290) OK but ema50(290) > ema200(260) OK
    # Force break: ema20 < ema50
    r = _good_signal(ema20=270)
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("EMA" in f for f in v["failed"])


def test_validate_fails_on_supertrend_bearish():
    r = _good_signal(supertrend_dir=-1, trend="DOWNTREND")
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("Supertrend" in f for f in v["failed"])


def test_validate_fails_on_low_volume():
    r = _good_signal(vol_ratio=0.5)  # < 0.7
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("Volume" in f for f in v["failed"])


def test_validate_fails_on_negative_macd():
    r = _good_signal(macd_hist=-0.2, macd_cross="bearish")
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("MACD" in f for f in v["failed"])


def test_validate_fails_on_extreme_bb_upper():
    # price at 318 out of BB range [260, 320] = 96.7% → > 95%
    r = _good_signal(price=318)
    v = validate_entry_now(r)
    assert v["valid"] is False
    assert any("BB" in f for f in v["failed"])


def test_validate_skips_missing_data_gracefully():
    """Kalau data BB atau zone hilang, skip criteria ga fail."""
    r = _good_signal(bb_upper=None, bb_lower=None, swing_setup={})
    v = validate_entry_now(r)
    # 6 actual checks + 2 skipped (counted as ok)
    assert v["valid"] is True


# ── calc_entry_now_levels ─────────────────────────────────────────────────────

def test_calc_levels_basic():
    r = {"price": 300, "atr": 10, "resist": [320, 400]}
    lvl = calc_entry_now_levels(r)
    # SL: tighter of 2.5*10=25 or 6%*300=18 → 18
    assert lvl["sl"] == 282
    # risk = 18
    # R1 = 320, dist = 20/18 = 1.11R < 1.5R → fallback 2R → tp1 = 336
    assert lvl["tp1"] == 336
    assert lvl["rr"] == 2.0


def test_calc_levels_uses_resistance_in_range():
    r = {"price": 300, "atr": 10, "resist": [330, 400]}
    lvl = calc_entry_now_levels(r)
    # risk = 18, R1 = 330, dist = 30/18 = 1.67R → in range [1.5, 6]
    # tp1 = 330 * 0.995 = 328.35 → 328
    assert lvl["tp1"] == round(330 * 0.995, 0)
    assert lvl["rr"] >= 1.5


def test_calc_levels_no_resistance():
    r = {"price": 300, "atr": 10, "resist": []}
    lvl = calc_entry_now_levels(r)
    # tp1 = price + 2R = 300 + 36 = 336
    assert lvl["tp1"] == 336


def test_calc_levels_safe_when_no_data():
    r = {"price": 0, "atr": 0}
    lvl = calc_entry_now_levels(r)
    assert lvl["sl"] is None
    assert lvl["rr"] == 0
