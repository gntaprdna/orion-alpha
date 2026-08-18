"""Unit tests — fee deduction in calc_pnl."""
import pytest
from core.portfolio import calc_pnl


def _pos(entry=100, lot=10, exit_=None, status="open", sl=None, tp1=None):
    return {
        "id": 1, "code": "TEST", "entry_price": entry, "lot": lot,
        "exit_price": exit_, "status": status, "sl": sl, "tp1": tp1, "tp2": None,
        "date_open": "2026-04-15 09:00",
        "date_close": None if status == "open" else "2026-04-20 14:00",
    }


def test_calc_pnl_deducts_buy_and_sell_fee():
    # Entry 100, exit 110, 10 lot (1000 shares), fee 0.15%/0.15%
    # gross = (110-100)*1000 = 10_000
    # buy fee  = 100 * 1000 * 0.0015 = 150
    # sell fee = 110 * 1000 * 0.0015 = 165
    # net = 10_000 - 150 - 165 = 9_685
    pos = _pos(entry=100, exit_=110, status="closed")
    r = calc_pnl(pos, 110, buy_fee_pct=0.15, sell_fee_pct=0.15)
    assert r["gross_pnl"] == 10_000
    assert r["buy_fee"]   == 150
    assert r["sell_fee"]  == 165
    assert r["total_fee"] == 315
    assert r["raw_pnl"]   == 9_685


def test_pct_pnl_uses_net():
    # Pct should be computed from net, not gross
    pos = _pos(entry=100, exit_=110, status="closed")
    r = calc_pnl(pos, 110, buy_fee_pct=0.15, sell_fee_pct=0.15)
    # net = 9685, modal = 100_000 → 9.685%
    assert r["pct_pnl"] == 9.69  # rounded


def test_open_position_deducts_estimated_sell_fee():
    pos = _pos(entry=100, status="open")
    r = calc_pnl(pos, 105, buy_fee_pct=0.15, sell_fee_pct=0.15)
    # sell fee estimated at current price 105
    assert r["sell_fee"] == round(105 * 1000 * 0.0015, 0)
    assert r["buy_fee"]  == 150


def test_custom_fee_rate():
    pos = _pos(entry=100, exit_=110, status="closed")
    # Fee 0 → net == gross
    r = calc_pnl(pos, 110, buy_fee_pct=0, sell_fee_pct=0)
    assert r["total_fee"] == 0
    assert r["raw_pnl"] == r["gross_pnl"]


def test_breakeven_becomes_negative_with_fee():
    # Entry = exit → gross = 0, but fee makes it loss
    pos = _pos(entry=100, exit_=100, status="closed")
    r = calc_pnl(pos, 100, buy_fee_pct=0.15, sell_fee_pct=0.15)
    assert r["gross_pnl"] == 0
    assert r["raw_pnl"] < 0  # kena fee


def test_default_fee_from_prefs(monkeypatch):
    """Default tanpa override pakai prefs (atau 0.15%/0.15% fallback)."""
    pos = _pos(entry=100, exit_=110, status="closed")
    # No override → calc_pnl auto-reads prefs / fallback
    r = calc_pnl(pos, 110)
    assert r["buy_fee"] > 0  # defaults non-zero
    assert r["sell_fee"] > 0
    assert r["raw_pnl"] < r["gross_pnl"]  # net < gross
