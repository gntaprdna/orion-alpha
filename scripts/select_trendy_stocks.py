"""Score every snapshot's trendiness using TRAIN-WINDOW data only,
output a ranked list and the top-N picks for downstream backtesting.

Critical: trendiness is computed from the older 2/3 of each snapshot
(matching the train/test split in setup_winrate_traintest.py). If we
scored using full-period data we'd be peeking at the test window — the
result would be circular ("stocks that trended in test trend well").
This way we *pre-identify* trendy stocks using only data the bot would
have had access to at the train/test boundary.

Output:
  data/reports/trendiness_scores.csv — every snapshot, ranked
  data/reports/trendy_top<N>.txt      — picks (one code per line)

Usage:
    python scripts/select_trendy_stocks.py [--top 30]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.swing_helpers import _calc_trendiness_score

SNAPSHOT_DIR = ROOT / "data" / "backtest_snapshots"
REPORT_DIR   = ROOT / "data" / "reports"


def _train_window(df: pd.DataFrame) -> pd.DataFrame:
    """Return older 2/3 of the snapshot — same split as setup_winrate_traintest.py."""
    if df.empty:
        return df
    end_date   = df.index.max()
    start_date = df.index.min()
    span       = end_date - start_date
    split_at   = start_date + (span * 2 / 3)
    return df[df.index <= split_at].copy()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", type=int, default=30,
                        help="How many top-trendy stocks to write to picks file")
    parser.add_argument("--lookback", type=int, default=126,
                        help="Bars used by trendiness score (default 126 ≈ 6 months)")
    args = parser.parse_args()

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    snaps = sorted(SNAPSHOT_DIR.glob("*.pkl"))
    if not snaps:
        print(f"ERROR: no snapshots in {SNAPSHOT_DIR}.")
        print("Run: python scripts/download_backtest_snapshot.py --universe all_idx")
        sys.exit(1)

    rows = []
    for p in snaps:
        code = p.stem
        try:
            df = pd.read_pickle(p)
        except Exception as e:
            print(f"  {code}: read error {e}")
            continue

        train_df = _train_window(df)
        if len(train_df) < args.lookback // 2:
            # not enough train-window bars to score
            rows.append({
                "code": code, "score": 0, "label": "INSUFFICIENT",
                "efficiency": 0.0, "avg_trend_len": 0,
                "train_bars": len(train_df), "note": "train data too short",
            })
            continue

        try:
            t = _calc_trendiness_score(train_df, lookback=args.lookback)
        except Exception as e:
            print(f"  {code}: scoring error {e}")
            continue

        rows.append({
            "code": code,
            "score": t["score"],
            "label": t["label"].replace("🟢 ", "").replace("🟡 ", "").replace("🔴 ", ""),
            "efficiency": t["efficiency"],
            "avg_trend_len": t["avg_trend_len"],
            "train_bars": len(train_df),
            "note": t["note"],
        })

    rows.sort(key=lambda r: -r["score"])

    csv_path = REPORT_DIR / "trendiness_scores.csv"
    picks_path = REPORT_DIR / f"trendy_top{args.top}.txt"

    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    picks = [r["code"] for r in rows[: args.top]]
    with open(picks_path, "w") as f:
        for code in picks:
            f.write(code + "\n")

    # Print summary
    print(f"Scored {len(rows)} snapshots using TRAIN window "
          f"(lookback {args.lookback} bars)")
    print(f"  TRENDY (≥60): {sum(1 for r in rows if r['score'] >= 60)}")
    print(f"  MIXED (35-59): {sum(1 for r in rows if 35 <= r['score'] < 60)}")
    print(f"  CHOPPY (<35):  {sum(1 for r in rows if r['score'] < 35)}")
    print()
    print(f"Top {args.top} picks → {picks_path}")
    print(f"  {'code':<6} {'score':>5} {'eff':>6} {'avg_len':>7} {'label':<10}")
    for r in rows[: args.top]:
        print(f"  {r['code']:<6} {r['score']:>5} "
              f"{r['efficiency']:>6.3f} {r['avg_trend_len']:>7d} {r['label']:<10}")
    print()
    print(f"Full ranking → {csv_path}")


if __name__ == "__main__":
    main()
