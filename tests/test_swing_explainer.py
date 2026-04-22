"""Unit tests — swing explainer deterministic template."""
from ai.swing_explainer import explain_swing_setup, _regime_label, _rsi_warning


def test_regime_label_normalizes():
    assert _regime_label("BULL") == "BULL"
    assert _regime_label("bull_strong") == "BULL"
    assert _regime_label("SIDEWAYS_TIGHT") == "SIDEWAYS"
    assert _regime_label("BEAR_HARD") == "BEAR"
    assert _regime_label("") == "?"


def test_rsi_warning_thresholds():
    assert _rsi_warning(72, "bullish") is not None
    assert _rsi_warning(65, "bullish") is not None
    assert _rsi_warning(50, "bullish") is None
    assert _rsi_warning(28, "bearish") is not None
    assert _rsi_warning(50, "bearish") is None


def test_explain_empty_setup_returns_fallback():
    out = explain_swing_setup("BBCA", {}, {})
    assert "BBCA" in out
    assert "tidak aktif" in out.lower() or "ga aktif" in out.lower() or "belum" in out.lower()


def test_explain_known_setup_contains_all_sections():
    setup = {"setup_type": "pullback_uptrend", "direction": "bullish", "quality": 72}
    sig   = {"price": 9400, "rsi": 58, "trend": "UPTREND", "regime": "BULL", "signal": "BUY", "confluence": 7}
    out = explain_swing_setup("BBCA", setup, sig)
    assert "BBCA" in out
    assert "Pullback Uptrend" in out
    assert "Kenapa menarik" in out
    assert "hati-hati" in out.lower()
    assert "Action" in out
    assert "Quality 72" in out


def test_explain_unknown_setup_uses_generic_reasoning():
    setup = {"setup_type": "some_new_setup", "direction": "bullish", "quality": 60}
    sig   = {"price": 1000, "rsi": 50, "regime": "SIDEWAYS"}
    out = explain_swing_setup("XYZZ", setup, sig)
    assert "XYZZ" in out
    # Unknown setup falls back to generic reasoning
    assert "teknikal terdeteksi" in out or "Kenapa menarik" in out


def test_explain_includes_rsi_warning_when_overbought():
    setup = {"setup_type": "breakout_volume", "direction": "bullish", "quality": 80}
    sig   = {"price": 3200, "rsi": 72, "trend": "UPTREND", "regime": "BULL"}
    out = explain_swing_setup("TLKM", setup, sig)
    assert "overbought" in out.lower()
