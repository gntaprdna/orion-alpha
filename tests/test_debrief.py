"""Unit tests — debrief stat computations (uses calc_pnl with fees)."""
from telegram_bot.handlers.debrief import _compute_stats, _per_code_stats, _pnl_closed


def _trade(code, lot, entry, exit_):
    return {
        "id": 0, "code": code, "lot": lot,
        "entry_price": entry, "exit_price": exit_,
        "status": "closed",
        "sl": None, "tp1": None, "tp2": None,
        "date_open": "2026-04-01 09:00",
        "date_close": "2026-04-10 15:00",
    }


def test_pnl_closed_net_after_fees():
    t = _trade("BBCA", 10, 9000, 9500)
    raw, pct = _pnl_closed(t)
    # gross = 500*1000 = 500k
    # fee beli = 9000*1000*0.0015 = 13_500
    # fee jual = 9500*1000*0.0015 = 14_250
    # net = 500_000 - 13_500 - 14_250 = 472_250
    assert raw == 472_250
    # pct = net / entry modal = 472_250 / 9_000_000 * 100 = 5.25%
    assert round(pct, 2) == 5.25


def test_compute_stats_empty():
    assert _compute_stats([]) == {}


def test_compute_stats_mixed_uses_net():
    closed = [
        _trade("BBCA", 10, 9000, 9500),
        _trade("TLKM", 20, 3000, 3300),
        _trade("GOTO", 50, 100, 80),
    ]
    s = _compute_stats(closed)
    assert s["total"] == 3
    assert s["wins"] == 2
    assert s["losses"] == 1
    # Semua angka sekarang net setelah fee — cuma pastikan urutan best/worst benar
    assert s["best"]["code"] == "TLKM"
    assert s["worst"]["code"] == "GOTO"


def test_per_code_stats_aggregates_and_sorts():
    closed = [
        _trade("BBCA", 10, 9000, 9500),  # win
        _trade("BBCA", 5, 9400, 9200),   # loss
        _trade("TLKM", 20, 3000, 3300),  # win
    ]
    rows = _per_code_stats(closed)
    codes = [r["code"] for r in rows]
    # Net sorting: TLKM win bigger than BBCA mixed
    assert codes[0] == "TLKM"
    bbca = next(r for r in rows if r["code"] == "BBCA")
    assert bbca["trades"] == 2
    assert bbca["wins"] == 1
    # Fee makes near-break-even wins into losses — pastikan win_rate sesuai net
    # BBCA #1 gross +500k net +472k (win). BBCA #2 gross -100k net -~128k (loss)
    assert bbca["win_rate"] == 50.0


def test_compute_stats_all_wins_has_none_profit_factor():
    closed = [_trade("BBCA", 10, 9000, 9500), _trade("TLKM", 10, 3000, 3100)]
    s = _compute_stats(closed)
    assert s["profit_factor"] is None
