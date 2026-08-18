"""Rolling out-of-sample evaluation for swing setup engine.

Slides a fixed-size test window forward in N-month increments and runs the
backtest on each window. There is NO training/selection step — every setup
runs in every fold; this script measures how each setup's edge varies over
time, not which setups to keep.

After --warmup-months of leading data, contiguous test folds are emitted:
  Fold 1: test months 13-18
  Fold 2: test months 19-24
  Fold 3: test months 25-30
  ...

Trades are filtered by entry date so indicator-warmup bars before each fold
do not bleed into that fold's results.

Output:
  data/reports/walkforward_summary.csv   — per-setup aggregate across all test folds
  data/reports/walkforward_folds.csv     — per-setup per-fold detail (time stability)

Usage:
    python scripts/setup_winrate_walkforward.py
    python scripts/setup_winrate_walkforward.py --fold-months 3  # quarterly folds
    python scripts/setup_winrate_walkforward.py --stocks data/reports/trendy_top30.txt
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

# ── Patch core.data.get_df ───────────────────────────────────────────────────
import core.data as _core_data
_real_get_df = _core_data.get_df

# Global slice endpoints — set by main() before each fold's backtest pass.
_SLICE_START: pd.Timestamp | None = None
_SLICE_END:   pd.Timestamp | None = None


def _get_df_sliced(code: str, period: str = "1y", interval: str = "1d"):
    if interval != "1d":
        return _real_get_df(code, period, interval)
    p = SNAPSHOT_DIR / f"{code.upper()}.pkl"
    if not p.exists():
        return _real_get_df(code, period, interval)
    df = pd.read_pickle(p)
    if df.empty:
        return df
    if _SLICE_START is not None:
        df = df[df.index >= _SLICE_START]
    if _SLICE_END is not None:
        df = df[df.index <= _SLICE_END]
    return df.copy()


_core_data.get_df = _get_df_sliced
import core.backtest as _cb
import core.swing as _cs
import core.signal_engine as _se
_cb.get_df = _get_df_sliced
_cs.get_df = _get_df_sliced
_se.get_df = _get_df_sliced

from core.backtest import run_backtest_json
from core.config import WATCHLIST_FLAT


def _run_fold(stocks: list[str], label: str,
              test_start: pd.Timestamp, test_end: pd.Timestamp) -> dict[str, dict]:
    """Run backtest on stocks; only count trades entered inside [test_start, test_end].

    The backtester needs ~200 bars of warmup, so _SLICE_START is set well before
    test_start. Without this filter, trades entered during the warmup buffer would
    leak into the test fold and double-count across adjacent folds (since one
    fold's warmup overlaps the previous fold's test window).
    """
    lo = test_start.strftime("%Y-%m-%d")
    hi = test_end.strftime("%Y-%m-%d")
    agg: dict[str, dict] = defaultdict(
        lambda: {"wins": 0, "losses": 0, "gain_sum": 0.0, "loss_sum": 0.0, "n": 0}
    )
    for i, code in enumerate(stocks, 1):
        try:
            r = run_backtest_json(code, "3y")
        except Exception:
            r = None
        if r is None:
            continue
        for trade in r.get("trades", []):
            d = trade.get("date_in", "")
            if not (lo <= d <= hi):
                continue
            sname = trade["setup"]
            agg[sname]["n"] += 1
            if trade["outcome"] == "win":
                agg[sname]["wins"] += 1
                agg[sname]["gain_sum"] += trade["gain"]
            else:
                agg[sname]["losses"] += 1
                agg[sname]["loss_sum"] += trade["gain"]
        if i % 10 == 0:
            print(f"    [{label}] {i}/{len(stocks)} stocks")
    return agg


def _metrics(s: dict) -> dict:
    n = s["n"]
    if n == 0:
        return {"n": 0, "wr": 0.0, "exp": 0.0, "avg_w": 0.0, "avg_l": 0.0, "pf": 0.0}
    wr = s["wins"] / n * 100
    avg_w = s["gain_sum"] / s["wins"] if s["wins"] else 0
    avg_l = s["loss_sum"] / s["losses"] if s["losses"] else 0
    exp = (wr / 100 * avg_w) + ((1 - wr / 100) * avg_l)
    pf = abs(s["gain_sum"] / s["loss_sum"]) if s["loss_sum"] != 0 else (999 if s["gain_sum"] > 0 else 0)
    return {"n": n, "wr": round(wr, 1), "exp": round(exp, 2),
            "avg_w": round(avg_w, 2), "avg_l": round(avg_l, 2), "pf": round(pf, 2)}


def main():
    global _SLICE_START, _SLICE_END

    parser = argparse.ArgumentParser()
    parser.add_argument("--fold-months", type=int, default=6,
                        help="Test fold size in months (default 6)")
    parser.add_argument("--warmup-months", type=int, default=12,
                        help="Minimum train window before first test fold (default 12)")
    parser.add_argument("--stocks", type=Path, default=None,
                        help="Override stock universe (text file, one code per line)")
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    if args.stocks:
        if not args.stocks.exists():
            print(f"ERROR: {args.stocks} not found"); sys.exit(1)
        with open(args.stocks) as f:
            stocks = sorted(ln.strip().upper() for ln in f if ln.strip())
        stocks = [c for c in stocks if (SNAPSHOT_DIR / f"{c}.pkl").exists()]
    else:
        stocks = sorted(c for c in WATCHLIST_FLAT if (SNAPSHOT_DIR / f"{c}.pkl").exists())

    if not stocks:
        print("ERROR: no snapshots found."); sys.exit(1)

    # Determine the global date range from all snapshots
    # Use MEDIAN start (not max) so a few short-history stocks don't kill the window.
    # Then drop stocks that don't have data from global_start.
    all_starts, all_ends = [], []
    stock_starts: dict[str, pd.Timestamp] = {}
    for c in stocks:
        df = pd.read_pickle(SNAPSHOT_DIR / f"{c}.pkl")
        if not df.empty:
            stock_starts[c] = df.index.min()
            all_starts.append(df.index.min())
            all_ends.append(df.index.max())
    # Pick a start that keeps at least 90% of stocks
    sorted_starts = sorted(all_starts)
    p10_idx = max(0, len(sorted_starts) // 10)  # 10th percentile
    global_start = sorted_starts[p10_idx]
    global_end   = min(all_ends)
    # Drop stocks whose data starts after global_start
    dropped = [c for c in stocks if stock_starts.get(c, global_end) > global_start]
    if dropped:
        print(f"Dropping {len(dropped)} stocks with insufficient history: {', '.join(dropped)}")
    stocks = [c for c in stocks if c not in set(dropped)]

    fold_delta   = pd.DateOffset(months=args.fold_months)
    warmup_delta = pd.DateOffset(months=args.warmup_months)

    # Build fold boundaries
    folds: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    first_test_start = global_start + warmup_delta
    fold_start = first_test_start
    while fold_start + fold_delta <= global_end + pd.Timedelta(days=7):
        fold_end = min(fold_start + fold_delta, global_end)
        folds.append((fold_start, fold_end))
        fold_start = fold_end

    print(f"Rolling OOS: {len(stocks)} stocks, {len(folds)} folds × "
          f"{args.fold_months}mo, warmup {args.warmup_months}mo")
    print(f"  Data range: {global_start.date()} → {global_end.date()}")
    for i, (fs, fe) in enumerate(folds, 1):
        print(f"  Fold {i}: test [{fs.date()} → {fe.date()}]")
    print()

    # ── Run each fold ─────────────────────────────────────────────────────────
    fold_results: list[dict[str, dict]] = []

    for i, (test_start, test_end) in enumerate(folds, 1):
        print(f"=== Fold {i}/{len(folds)}: test {test_start.date()} → {test_end.date()} ===")

        # Test pass: give the engine enough warmup bars before the test window.
        _SLICE_START = test_start - pd.Timedelta(days=300)  # extra buffer for indicators
        _SLICE_END   = test_end
        print(f"  TEST:  {test_start.date()} → {test_end.date()}")
        test_agg = _run_fold(stocks, f"F{i}-TEST", test_start, test_end)

        fold_results.append(test_agg)
        total_test_trades = sum(v["n"] for v in test_agg.values())
        print(f"  → {total_test_trades} test trades in fold {i}")
        print()

    # ── Aggregate across all test folds ───────────────────────────────────────
    all_setups = set()
    for fr in fold_results:
        all_setups.update(fr.keys())

    # Per-fold detail CSV
    fold_rows = []
    for i, fr in enumerate(fold_results, 1):
        test_start, test_end = folds[i - 1]
        for sname in sorted(all_setups):
            m = _metrics(fr.get(sname, {"wins": 0, "losses": 0, "gain_sum": 0, "loss_sum": 0, "n": 0}))
            fold_rows.append({
                "fold": i,
                "test_start": str(test_start.date()),
                "test_end":   str(test_end.date()),
                "setup":      sname,
                **m,
            })

    # Summary: aggregate all test folds as if one big test window
    summary_agg: dict[str, dict] = defaultdict(
        lambda: {"wins": 0, "losses": 0, "gain_sum": 0.0, "loss_sum": 0.0, "n": 0,
                 "fold_wrs": [], "fold_exps": [], "folds_with_trades": 0}
    )
    for i, fr in enumerate(fold_results):
        for sname, v in fr.items():
            s = summary_agg[sname]
            s["wins"]     += v["wins"]
            s["losses"]   += v["losses"]
            s["gain_sum"] += v["gain_sum"]
            s["loss_sum"] += v["loss_sum"]
            s["n"]        += v["n"]
            if v["n"] > 0:
                m = _metrics(v)
                s["fold_wrs"].append(m["wr"])
                s["fold_exps"].append(m["exp"])
                s["folds_with_trades"] += 1

    summary_rows = []
    for sname in sorted(all_setups):
        s = summary_agg[sname]
        m = _metrics(s)
        # Consistency: std dev of per-fold WR and expectancy
        import statistics
        wr_std  = round(statistics.stdev(s["fold_wrs"]),  1) if len(s["fold_wrs"]) >= 2 else 0
        exp_std = round(statistics.stdev(s["fold_exps"]), 2) if len(s["fold_exps"]) >= 2 else 0

        # Verdict
        if s["folds_with_trades"] < 2:
            verdict = "INSUFFICIENT"
        elif m["exp"] > 0 and exp_std < abs(m["exp"]):
            verdict = "CONSISTENT"
        elif m["exp"] > 0 and exp_std >= abs(m["exp"]):
            verdict = "VOLATILE"
        elif m["exp"] <= 0:
            verdict = "NEGATIVE"
        else:
            verdict = "UNKNOWN"

        summary_rows.append({
            "setup":        sname,
            "total_trades": m["n"],
            "folds_active": s["folds_with_trades"],
            "wr":           m["wr"],
            "avg_gain":     m["avg_w"],
            "avg_loss":     m["avg_l"],
            "expectancy":   m["exp"],
            "profit_factor": m["pf"],
            "wr_std":       wr_std,
            "exp_std":      exp_std,
            "verdict":      verdict,
        })

    summary_rows.sort(key=lambda r: (-r["total_trades"], -r["expectancy"]))

    # ── Write CSVs ────────────────────────────────────────────────────────────
    summary_csv = REPORT_DIR / "walkforward_summary.csv"
    folds_csv   = REPORT_DIR / "walkforward_folds.csv"

    with open(summary_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()) if summary_rows else [])
        w.writeheader(); w.writerows(summary_rows)

    with open(folds_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fold_rows[0].keys()) if fold_rows else [])
        w.writeheader(); w.writerows(fold_rows)

    # ── Print summary ─────────────────────────────────────────────────────────
    print("=" * 100)
    print(f"ROLLING OOS SUMMARY — {len(folds)} folds × {args.fold_months}mo, "
          f"{len(stocks)} stocks")
    print("=" * 100)
    print(f"{'Setup':<22} {'N':>4} {'Folds':>5} {'WR%':>6} {'avgW':>7} {'avgL':>7} "
          f"{'Exp%':>7} {'PF':>6} {'WR±':>5} {'Exp±':>6} {'verdict':<12}")
    print("-" * 100)
    for r in summary_rows:
        print(f"{r['setup']:<22} {r['total_trades']:>4} {r['folds_active']:>5} "
              f"{r['wr']:>6.1f} {r['avg_gain']:>+7.2f} {r['avg_loss']:>+7.2f} "
              f"{r['expectancy']:>+7.2f} {r['profit_factor']:>6.2f} "
              f"{r['wr_std']:>5.1f} {r['exp_std']:>6.2f} {r['verdict']:<12}")

    total_n = sum(r["total_trades"] for r in summary_rows)
    total_w = sum(summary_agg[r["setup"]]["wins"] for r in summary_rows)
    overall_wr = total_w / total_n * 100 if total_n else 0
    n_consistent = sum(1 for r in summary_rows if r["verdict"] == "CONSISTENT")
    n_volatile   = sum(1 for r in summary_rows if r["verdict"] == "VOLATILE")
    n_negative   = sum(1 for r in summary_rows if r["verdict"] == "NEGATIVE")
    n_insuf      = sum(1 for r in summary_rows if r["verdict"] == "INSUFFICIENT")
    print()
    print(f"Total: {total_n} test trades, overall WR {overall_wr:.1f}%")
    print(f"Verdicts: {n_consistent} CONSISTENT, {n_volatile} VOLATILE, "
          f"{n_negative} NEGATIVE, {n_insuf} INSUFFICIENT")
    print(f"Reports: {summary_csv}, {folds_csv}")


if __name__ == "__main__":
    main()
