"""Unit tests — calculator parsers & math (pure functions)."""
import pytest
from telegram_bot.handlers.calculator import _parse_num, _calc_avg, _calc_sizing


# ── _parse_num (Indonesian locale) ────────────────────────────────────────────

@pytest.mark.parametrize("raw, expected", [
    ("9400",           9400.0),
    ("10.000.000",     10_000_000.0),   # dot-thousands
    ("10,000,000",     10_000_000.0),   # comma-thousands
    ("2.5",            2.5),            # dot-decimal (single)
    ("2,5",            2.5),            # comma-decimal (single, <3 digits after)
    ("1,000",          1000.0),         # comma-thousands (3 digits after)
    ("1.500,50",       1500.50),        # Indo format: dot thousands, comma decimal
])
def test_parse_num_handles_locale_variants(raw, expected):
    assert _parse_num(raw) == expected


# ── _calc_avg (averaging down/up) ─────────────────────────────────────────────

def test_calc_avg_down_standard():
    new_avg, total_lot, total_cost = _calc_avg(10, 9400, 5, 9000)
    # (10 * 9400 + 5 * 9000) / 15 = 139000/15 = 9266.67
    assert round(new_avg, 2) == 9266.67
    assert total_lot == 15
    assert total_cost == (10 * 9400 + 5 * 9000) * 100


def test_calc_avg_up():
    new_avg, total_lot, total_cost = _calc_avg(10, 9000, 5, 9600)
    # (90000 + 48000)/15 = 9200
    assert new_avg == 9200
    assert total_lot == 15


# ── _calc_sizing (position sizing) ────────────────────────────────────────────

def test_sizing_returns_none_when_no_risk():
    assert _calc_sizing(10_000_000, 2, 9400, 9400) is None


def test_sizing_computes_max_lot_correctly():
    r = _calc_sizing(modal=10_000_000, risk_pct=2, entry=9400, sl=9000)
    # risk_per_share = 400, risk_per_lot = 40,000
    # max_loss_rp = 200,000 → max_lot = 200000 // 40000 = 5
    assert r["max_lot"] == 5
    assert r["risk_per_lot"] == 40_000
    assert r["max_loss_rp"] == 200_000
    assert r["total_modal"] == 5 * 9400 * 100
    assert r["sisa_modal"] == 10_000_000 - r["total_modal"]


def test_sizing_handles_short_setup():
    # entry < sl (short)
    r = _calc_sizing(modal=10_000_000, risk_pct=1, entry=9000, sl=9500)
    assert r is not None
    assert r["risk_per_lot"] == 50_000


def test_sizing_max_lot_zero_when_too_small_modal():
    r = _calc_sizing(modal=10_000, risk_pct=1, entry=9400, sl=9000)
    # max_loss_rp = 100, risk_per_lot = 40_000 → 0 lot
    assert r["max_lot"] == 0
