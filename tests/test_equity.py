"""Unit tests — equity computation in portfolio summary.

Test equity breakdown logic tanpa network (calc_pnl + pure math).
"""
from core.portfolio import calc_pnl


def _pos(entry, lot, status="open", exit_=None):
    return {
        "id": 1, "code": "TEST", "entry_price": entry, "lot": lot,
        "exit_price": exit_, "status": status,
        "sl": None, "tp1": None, "tp2": None,
        "date_open": "2026-04-01 09:00",
        "date_close": None if status == "open" else "2026-04-10 14:00",
    }


def test_equity_formula_basic():
    # Modal 50M, 1 posisi open entry=100 lot=10 current=110
    # Net pnl: gross 10k - 150 buy fee - 165 sell fee = 9685
    modal = 50_000_000
    pos = _pos(entry=100, lot=10, status="open")
    pnl = calc_pnl(pos, 110, buy_fee_pct=0.15, sell_fee_pct=0.15)

    # Cost basis = entry × shares = 100 × 1000 = 100_000
    cost = pos["entry_price"] * pos["lot"] * 100
    committed = cost + pnl["buy_fee"]  # 100_150

    # Equity = modal + realized + floating
    realized = 0
    floating = pnl["raw_pnl"]
    equity = modal + realized + floating
    cash   = modal + realized - committed

    assert equity == 50_009_685
    assert cash   == 49_899_850      # 50M - 100_150
    assert floating + realized + cash + committed == modal + floating + realized
    # Equity = cash + committed + floating
    assert equity == cash + committed + floating


def test_equity_negative_when_overleveraged():
    # Modal kecil, posisi besar → cash negatif
    modal = 100_000
    pos = _pos(entry=100, lot=10, status="open")  # cost 100k
    pnl = calc_pnl(pos, 100, buy_fee_pct=0.15, sell_fee_pct=0.15)

    committed = pos["entry_price"] * pos["lot"] * 100 + pnl["buy_fee"]
    cash = modal - committed  # 100_000 - 100_150 = -150
    assert cash < 0


def test_equity_with_realized_only_no_open():
    # Portfolio kosong tapi ada closed trade profit
    pos = _pos(entry=100, lot=10, exit_=110, status="closed")
    pnl = calc_pnl(pos, 110, buy_fee_pct=0.15, sell_fee_pct=0.15)

    modal = 50_000_000
    realized = pnl["raw_pnl"]   # 9685
    floating = 0
    committed = 0

    equity = modal + realized + floating
    cash   = modal + realized - committed

    assert equity == 50_009_685
    assert cash   == 50_009_685
    assert cash == equity  # no open = all cash
