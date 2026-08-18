"""Train/test split harness for swing setup validation.

For each stock, split the 3-year snapshot into TRAIN (older 2y) and TEST
(newer 1y) windows. Run the existing run_backtest_json walk-forward engine
on each window independently, then aggregate per-setup metrics
side-by-side. This is the honest way to see whether the engine's edge
holds out-of-sample or is curve-fit to recent history.

Output: data/reports/setup_traintest[_<tag>].csv with columns:
  setup, train_n, train_wr, train_exp, test_n, test_wr, test_exp,
  wr_drift, exp_drift, status
where status flags overfitting risk:
  STABLE      — both windows positive expectancy, drift small
  DEGRADED    — test expectancy materially lower than train
  REVERSED    — train positive, test negative (or vice versa)
  THIN        — fewer than 10 trades in either window (no signal either way)

Usage:
    python scripts/setup_winrate_traintest.py
    python scripts/setup_winrate_traintest.py --stocks data/reports/trendy_top30.txt --tag trendy30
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

# ── Patch core.data.get_df with a window-aware loader ────────────────────────
import core.data as _core_data
_real_get_df = _core_data.get_df

# Mutable mode: "TRAIN" returns older 2y of the snapshot, "TEST" returns newer 1y,
# "FULL" returns all. Set by main() before each backtest pass.
_MODE = "FULL"


def _get_df_windowed(code: str, period: str = "1y", interval: str = "1d"):
    if interval != "1d":
        return _real_get_df(code, period, interval)
    p = SNAPSHOT_DIR / f"{code.upper()}.pkl"
    if not p.exists():
        return _real_get_df(code, period, interval)
    df = pd.read_pickle(p)
    if df.empty:
        return df

    # Split point: 2/3 of the time range = train, last 1/3 = test
    end_date   = df.index.max()
    start_date = df.index.min()
    span       = end_date - start_date
    split_at   = start_date + (span * 2 / 3)

    if _MODE == "TRAIN":
        return df[df.index <= split_at].copy()
    if _MODE == "TEST":
        return df[df.index > split_at].copy()
    return df


_core_data.get_df = _get_df_windowed
import core.backtest as _cb
import core.swing as _cs
import core.signal_engine as _se
_cb.get_df = _get_df_windowed
_cs.get_df = _get_df_windowed
_se.get_df = _get_df_windowed

from core.backtest import run_backtest_json
from core.config import WATCHLIST_FLAT


def _aggregate(stocks: list[str], window_label: str) -> dict[str, dict]:
    """Run backtest for every stock in current _MODE and aggregate by setup."""
    agg: dict[str, dict] = defaultdict(
        lambda: {"wins": 0, "losses": 0, "gain_sum": 0.0, "loss_sum": 0.0, "n": 0}
    )
    for i, code in enumerate(stocks, 1):
        # The backtest's "period" arg only controls MAX_HOLD; the actual data
        # window comes from our patched get_df. Using "3y" gives the most
        # generous max_hold (44 bars) which fits both train and test.
        try:
            r = run_backtest_json(code, "3y")
        except Exception:
            r = None
        if r is None:
            continue
        for trade in r.get("trades", []):
            sname = trade["setup"]
            agg[sname]["n"] += 1
            if trade["outcome"] == "win":
                agg[sname]["wins"] += 1
                agg[sname]["gain_sum"] += trade["gain"]
            else:
                agg[sname]["losses"] += 1
                agg[sname]["loss_sum"] += trade["gain"]
        if i % 10 == 0:
            print(f"  [{window_label}] {i}/{len(stocks)} stocks done")
    return agg


def _metrics(s: dict) -> dict:
    n  = s["n"]
    if n == 0:
        return {"n": 0, "wr": 0.0, "exp": 0.0, "avg_w": 0.0, "avg_l": 0.0}
    wr = s["wins"] / n * 100
    avg_w = s["gain_sum"] / s["wins"] if s["wins"] else 0
    avg_l = s["loss_sum"] / s["losses"] if s["losses"] else 0
    exp = (wr / 100 * avg_w) + ((1 - wr / 100) * avg_l)
    return {"n": n, "wr": round(wr, 1), "exp": round(exp, 2),
            "avg_w": round(avg_w, 2), "avg_l": round(avg_l, 2)}


def _classify(m_train: dict, m_test: dict, exp_drift: float) -> str:
    if m_train["n"] < 10 or m_test["n"] < 10:
        return "THIN"
    train_pos = m_train["exp"] > 0
    test_pos  = m_test["exp"] > 0
    if train_pos != test_pos:
        return "REVERSED"
    if train_pos and exp_drift < -3.0:  # test exp at least 3pp lower than train
        return "DEGRADED"
    return "STABLE"


def main():
    global _MODE
    parser = argparse.ArgumentParser()
    parser.add_argument("--stocks", type=Path, default=None,
                        help="Override stock universe — text file with one code per line")
    parser.add_argument("--tag", default=None,
                        help="Suffix for output CSV (e.g. 'trendy30' → setup_traintest_trendy30.csv)")
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    if args.stocks:
        if not args.stocks.exists():
            print(f"ERROR: stocks file not found: {args.stocks}")
            sys.exit(1)
        with open(args.stocks) as f:
            requested = [ln.strip().upper() for ln in f if ln.strip()]
        stocks = sorted(c for c in requested
                        if (SNAPSHOT_DIR / f"{c}.pkl").exists())
        missing = [c for c in requested if not (SNAPSHOT_DIR / f"{c}.pkl").exists()]
        if missing:
            print(f"WARN: {len(missing)} requested stocks have no snapshot, skipping: "
                  f"{', '.join(missing[:10])}{'…' if len(missing) > 10 else ''}")
    else:
        stocks = sorted(c for c in WATCHLIST_FLAT
                        if (SNAPSHOT_DIR / f"{c}.pkl").exists())

    if not stocks:
        print("ERROR: no snapshots. Run scripts/download_backtest_snapshot.py first.")
        sys.exit(1)

    print(f"Train/test split: {len(stocks)} stocks × 3y → 2y train + 1y test")
    print()

    print("=== Pass 1: TRAIN (older 2/3 of each snapshot) ===")
    _MODE = "TRAIN"
    train_agg = _aggregate(stocks, "TRAIN")

    print()
    print("=== Pass 2: TEST (newer 1/3 of each snapshot) ===")
    _MODE = "TEST"
    test_agg = _aggregate(stocks, "TEST")

    # Combine
    all_setups = set(train_agg.keys()) | set(test_agg.keys())
    rows = []
    for sname in sorted(all_setups):
        m_tr = _metrics(train_agg[sname])
        m_te = _metrics(test_agg[sname])
        wr_drift  = round(m_te["wr"]  - m_tr["wr"],  1)
        exp_drift = round(m_te["exp"] - m_tr["exp"], 2)
        status = _classify(m_tr, m_te, exp_drift)
        rows.append({
            "setup":     sname,
            "train_n":   m_tr["n"],
            "train_wr":  m_tr["wr"],
            "train_avgW": m_tr["avg_w"],
            "train_avgL": m_tr["avg_l"],
            "train_exp": m_tr["exp"],
            "test_n":    m_te["n"],
            "test_wr":   m_te["wr"],
            "test_avgW": m_te["avg_w"],
            "test_avgL": m_te["avg_l"],
            "test_exp":  m_te["exp"],
            "wr_drift":  wr_drift,
            "exp_drift": exp_drift,
            "status":    status,
        })

    # Sort: bigger sample first (most reliable verdict at top)
    rows.sort(key=lambda r: -(r["train_n"] + r["test_n"]))

    out_name = "setup_traintest.csv" if not args.tag else f"setup_traintest_{args.tag}.csv"
    out = REPORT_DIR / out_name
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    # Print summary table
    print()
    print("=" * 96)
    print(f"{'Setup':<22} | {'TRAIN n  WR%  exp%':<22} | "
          f"{'TEST  n  WR%  exp%':<22} | {'drift WR/exp':<14} | status")
    print("-" * 96)
    for r in rows:
        train_cell = f"{r['train_n']:>4} {r['train_wr']:>5.1f} {r['train_exp']:>+6.2f}"
        test_cell  = f"{r['test_n']:>4} {r['test_wr']:>5.1f} {r['test_exp']:>+6.2f}"
        drift_cell = f"{r['wr_drift']:>+5.1f} / {r['exp_drift']:>+6.2f}"
        print(f"{r['setup']:<22} | {train_cell:<22} | {test_cell:<22} | "
              f"{drift_cell:<14} | {r['status']}")

    # Top-level summary
    n_total = sum(r["train_n"] + r["test_n"] for r in rows)
    n_stable    = sum(1 for r in rows if r["status"] == "STABLE")
    n_degraded  = sum(1 for r in rows if r["status"] == "DEGRADED")
    n_reversed  = sum(1 for r in rows if r["status"] == "REVERSED")
    n_thin      = sum(1 for r in rows if r["status"] == "THIN")
    print()
    print(f"Total trades: {n_total} ({sum(r['train_n'] for r in rows)} train + "
          f"{sum(r['test_n'] for r in rows)} test)")
    print(f"Setup verdicts: {n_stable} STABLE, {n_degraded} DEGRADED, "
          f"{n_reversed} REVERSED, {n_thin} THIN")
    print(f"Report: {out}")


if __name__ == "__main__":
    main()
