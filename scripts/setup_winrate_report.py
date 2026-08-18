"""Run run_backtest_json against every snapshot, aggregate per setup_type.

Reads pickle snapshots from data/backtest_snapshots/ (created by
scripts/download_backtest_snapshot.py), patches core.data.get_df to load
from those snapshots, runs the existing bar-by-bar backtest engine for
each stock, and aggregates the per-setup breakdown into one CSV table.

Output:
  - data/reports/setup_winrate_<period>.csv  (one row per setup_type)
  - data/reports/per_stock_<period>.csv       (one row per stock)
  - data/reports/all_trades_<period>.csv      (every trade, full detail)

Usage:
    python scripts/setup_winrate_report.py [--period 3y]
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SNAPSHOT_DIR = ROOT / "data" / "backtest_snapshots"
REPORT_DIR   = ROOT / "data" / "reports"


# ─── Patch core.data.get_df BEFORE importing modules that use it ────────────
import core.data as _core_data
_real_get_df = _core_data.get_df


def _get_df_from_snapshot(code: str, period: str = "1y", interval: str = "1d"):
    """Drop-in replacement for core.data.get_df that reads pickle snapshot."""
    if interval != "1d":
        return _real_get_df(code, period, interval)
    p = SNAPSHOT_DIR / f"{code.upper()}.pkl"
    if not p.exists():
        return _real_get_df(code, period, interval)
    df = pd.read_pickle(p)
    # Truncate to the requested period
    days = {"1y": 365, "2y": 730, "3y": 1095, "5y": 1825}.get(period, 1095)
    cutoff = df.index.max() - pd.Timedelta(days=days)
    return df[df.index >= cutoff].copy()


_core_data.get_df = _get_df_from_snapshot
# Patch every module that already did `from core.data import get_df`
import core.backtest as _cb
import core.swing as _cs
import core.signal_engine as _se
_cb.get_df = _get_df_from_snapshot
_cs.get_df = _get_df_from_snapshot
_se.get_df = _get_df_from_snapshot

from core.backtest import run_backtest_json
from core.config import WATCHLIST_FLAT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--period", default="3y", choices=["1y", "2y", "3y"])
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    codes = sorted(WATCHLIST_FLAT)
    have_snapshot = [c for c in codes if (SNAPSHOT_DIR / f"{c}.pkl").exists()]
    if not have_snapshot:
        print(f"ERROR: no snapshots in {SNAPSHOT_DIR}.")
        print("Run: python scripts/download_backtest_snapshot.py")
        sys.exit(1)

    print(f"Backtesting {len(have_snapshot)} stocks × {args.period} → "
          f"{REPORT_DIR / f'setup_winrate_{args.period}.csv'}")
    print()

    # ── Per-stock summary + per-setup aggregation ──
    per_stock_rows: list[dict] = []
    setup_agg: dict[str, dict] = defaultdict(
        lambda: {"wins": 0, "losses": 0, "gain_sum": 0.0, "loss_sum": 0.0,
                 "trades": 0, "stocks": set()}
    )
    all_trades: list[dict] = []

    for i, code in enumerate(have_snapshot, 1):
        try:
            r = run_backtest_json(code, args.period)
        except Exception as e:
            print(f"  [{i:>2}/{len(have_snapshot)}] {code:>6} → ERROR {e}")
            continue
        if r is None:
            print(f"  [{i:>2}/{len(have_snapshot)}] {code:>6} → no trades")
            continue

        per_stock_rows.append({
            "code": code,
            "trades": r["total_trades"],
            "wins":   r["wins"],
            "losses": r["losses"],
            "win_rate":     r["win_rate"],
            "profit_factor":r["profit_factor"],
            "avg_gain":     r["avg_gain"],
            "avg_loss":     r["avg_loss"],
            "expectancy":   r["expectancy"],
            "total_return": r["total_return"],
            "max_drawdown": r["max_drawdown"],
            "avg_hold":     r["avg_hold"],
        })

        for trade in r.get("trades", []):
            all_trades.append({"code": code, **trade})
            sname = trade["setup"]
            agg = setup_agg[sname]
            agg["trades"] += 1
            agg["stocks"].add(code)
            if trade["outcome"] == "win":
                agg["wins"] += 1
                agg["gain_sum"] += trade["gain"]
            else:
                agg["losses"] += 1
                agg["loss_sum"] += trade["gain"]

        print(f"  [{i:>2}/{len(have_snapshot)}] {code:>6} → "
              f"{r['total_trades']:>3} trades  "
              f"WR {r['win_rate']:>5.1f}%  "
              f"PF {r['profit_factor']:>5.2f}  "
              f"ret {r['total_return']:>+7.1f}%")

    # ── Build per-setup CSV ──
    setup_rows = []
    for sname, ss in setup_agg.items():
        n_trades = ss["trades"]
        n_wins   = ss["wins"]
        n_loss   = ss["losses"]
        wr       = round(n_wins / n_trades * 100, 1) if n_trades else 0
        avg_gain = round(ss["gain_sum"] / n_wins, 2) if n_wins else 0
        avg_loss = round(ss["loss_sum"] / n_loss, 2) if n_loss else 0
        expectancy = round(
            (wr / 100 * avg_gain) + ((1 - wr / 100) * avg_loss), 2
        )
        # Profit factor = sum of wins / abs(sum of losses)
        pf = round(
            ss["gain_sum"] / abs(ss["loss_sum"]), 2
        ) if ss["loss_sum"] != 0 else (999.0 if ss["gain_sum"] > 0 else 0)
        setup_rows.append({
            "setup":      sname,
            "trades":     n_trades,
            "stocks":     len(ss["stocks"]),
            "wins":       n_wins,
            "losses":     n_loss,
            "win_rate":   wr,
            "avg_gain":   avg_gain,
            "avg_loss":   avg_loss,
            "expectancy": expectancy,
            "profit_factor": pf,
        })

    # Sort: highest sample × expectancy first (the practically interesting ones)
    setup_rows.sort(key=lambda r: (-r["trades"], -r["expectancy"]))

    # ── Write CSVs ──
    setup_csv = REPORT_DIR / f"setup_winrate_{args.period}.csv"
    stock_csv = REPORT_DIR / f"per_stock_{args.period}.csv"
    trade_csv = REPORT_DIR / f"all_trades_{args.period}.csv"

    with open(setup_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(setup_rows[0].keys()) if setup_rows else [])
        w.writeheader(); w.writerows(setup_rows)

    if per_stock_rows:
        with open(stock_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(per_stock_rows[0].keys()))
            w.writeheader(); w.writerows(per_stock_rows)

    if all_trades:
        with open(trade_csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(all_trades[0].keys()))
            w.writeheader(); w.writerows(all_trades)

    # ── Print summary ──
    print()
    print("=" * 78)
    print(f"PER-SETUP SUMMARY — {args.period}, {len(per_stock_rows)} stocks, "
          f"{sum(r['trades'] for r in setup_rows)} total trades")
    print("=" * 78)
    print(f"{'Setup':<22} {'N':>4} {'Stk':>4} {'WR%':>6} {'avgW%':>7} "
          f"{'avgL%':>7} {'Exp%':>7} {'PF':>6}")
    print("-" * 78)
    for r in setup_rows:
        print(f"{r['setup']:<22} {r['trades']:>4} {r['stocks']:>4} "
              f"{r['win_rate']:>6.1f} {r['avg_gain']:>+7.2f} "
              f"{r['avg_loss']:>+7.2f} {r['expectancy']:>+7.2f} "
              f"{r['profit_factor']:>6.2f}")
    print()
    print(f"Reports written:\n  {setup_csv}\n  {stock_csv}\n  {trade_csv}")


if __name__ == "__main__":
    main()
