"""One-shot backfill: SQLite portfolio.db → Supabase portfolio_positions.

core.sync only fires on writes (add/close/delete) made through core.portfolio,
so positions that existed before cloud sync was wired up never reach Supabase.
Run this script once after enabling sync, or whenever local SQLite has rows
the cloud doesn't.

Idempotent — Supabase upsert keys on `id`, so re-running is safe.

Usage:
    python scripts/backfill_supabase.py            # push all
    python scripts/backfill_supabase.py --dry      # list what would be pushed
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from core.paths import db_path
from core.sync import _get_client, _push_position_sync


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry", action="store_true", help="list rows without pushing")
    args = parser.parse_args()

    if _get_client() is None:
        print("ERROR: SUPABASE_URL or SUPABASE_SERVICE_KEY not set in .env")
        sys.exit(1)

    conn = sqlite3.connect(db_path("portfolio.db"))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, code, status, date_open FROM positions ORDER BY id ASC"
    ).fetchall()
    print(f"SQLite: {len(rows)} positions")

    if args.dry:
        for r in rows:
            print(f"  PUSH #{r['id']} {r['code']} ({r['status']}) {r['date_open']}")
        return

    ok = fail = 0
    for r in rows:
        try:
            _push_position_sync(r["id"])
            ok += 1
        except Exception as e:
            fail += 1
            print(f"  FAIL #{r['id']} {r['code']}: {e}")
    print(f"Done — pushed {ok}, failed {fail}")


if __name__ == "__main__":
    main()
