"""Download 3y daily OHLCV snapshot for all WATCHLIST_FLAT stocks.

One-time download → pickle files in data/backtest_snapshots/. Subsequent
backtest runs read from these snapshots so results are deterministic and
fast (no network).

Usage:
    python scripts/download_backtest_snapshot.py [--period 3y] [--force]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.config import ALL_IDX_STOCKS, WATCHLIST_FLAT
from core.data import _flatten_yf, _yf_lock, _yf_retry

SNAPSHOT_DIR = ROOT / "data" / "backtest_snapshots"


def fetch_one(code: str, period: str) -> pd.DataFrame | None:
    sym = f"{code.upper()}.JK"
    try:
        with _yf_lock:
            df = _yf_retry(
                yf.download, sym, period=period, interval="1d",
                progress=False, auto_adjust=True, multi_level_index=False,
            )
        if df is None or df.empty:
            return None
        return _flatten_yf(df)
    except Exception as e:
        print(f"  [{code}] error: {e}", file=sys.stderr)
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--period", default="3y", choices=["1y", "2y", "3y", "5y"])
    parser.add_argument("--force", action="store_true",
                        help="Re-download even if pickle already exists")
    parser.add_argument("--universe", default="watchlist",
                        choices=["watchlist", "all_idx"],
                        help="watchlist=62 default; all_idx=~150 LQ45/IDX80")
    parser.add_argument("--codes", default=None,
                        help="Comma-separated tickers (overrides --universe). "
                             "Example: --codes FORE,BNBR,OASA")
    args = parser.parse_args()

    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

    if args.codes:
        codes = [c.strip().upper() for c in args.codes.split(",") if c.strip()]
    elif args.universe == "all_idx":
        codes = list(ALL_IDX_STOCKS)
    else:
        codes = list(WATCHLIST_FLAT)
    print(f"Snapshotting {len(codes)} stocks × {args.period} daily → {SNAPSHOT_DIR}")
    print()

    saved = skipped = failed = 0
    for i, code in enumerate(codes, 1):
        target = SNAPSHOT_DIR / f"{code.upper()}.pkl"
        if target.exists() and not args.force:
            skipped += 1
            print(f"  [{i:>2}/{len(codes)}] {code:>6} → skipped (exists)")
            continue

        df = fetch_one(code, args.period)
        if df is None or len(df) < 100:
            failed += 1
            print(f"  [{i:>2}/{len(codes)}] {code:>6} → FAILED")
            continue

        df.to_pickle(target)
        saved += 1
        print(f"  [{i:>2}/{len(codes)}] {code:>6} → {len(df):>4} bars saved")
        # Polite delay vs yfinance — already serialized via _yf_lock, but extra cushion
        time.sleep(0.2)

    print()
    print(f"Done — saved {saved}, skipped {skipped}, failed {failed}")


if __name__ == "__main__":
    main()
