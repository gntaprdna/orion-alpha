"""Read all portfolio_positions rows from Supabase and upsert them into the
Notion view database.

One-way. Bot writes to Supabase (via core.sync), this script periodically
mirrors Supabase → Notion. Idempotent — re-runs reconcile current Notion
state against current Supabase state.

Strategy:
  1. Fetch all rows from supabase.portfolio_positions
  2. Fetch all pages from the Notion data source (so we know which exist)
  3. For each Supabase row:
       - If a Notion page with matching `id` exists → PATCH (update)
       - Otherwise → POST (create)
  4. For each Notion page whose `id` no longer exists in Supabase:
       - Archive it (Notion's soft-delete)

Notion page ID is keyed off the Supabase row's `id` (stored in a hidden
property on the Notion page — we use the Title `Code` as visible label).
We map by the Notion page's `id` field where we stash the Supabase id in
the Notes column metadata? No — simpler: we use page properties' `Code`
title combined with `Date Open` as the uniqueness key. Even simpler and
more reliable: store the Supabase `id` as part of the Notes prefix
(`#42 ...`) — but that pollutes user notes.

Cleanest: Notion supports a unique `id` integer property (not the page's
internal ID, but a number column we control). We'd need to add it to the
schema. For v1, we use the Notion page object's own ID as the link key,
remembered in a small local cache (data/notion_page_map.json).

Usage:
    python scripts/sync_to_notion.py            # one-shot sync
    python scripts/sync_to_notion.py --dry      # report changes without writing
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from notion_client import Client
from notion_client.errors import APIResponseError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

NOTION_TOKEN = os.getenv("NOTION_TOKEN", "").strip()
DATABASE_ID  = os.getenv("NOTION_DATABASE_ID", "").strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "").strip()

PAGE_MAP_FILE = ROOT / "data" / "notion_page_map.json"


def _load_page_map() -> dict[str, str]:
    """{supabase_row_id_str: notion_page_id}"""
    if PAGE_MAP_FILE.exists():
        try:
            return json.loads(PAGE_MAP_FILE.read_text())
        except Exception:
            return {}
    return {}


def _save_page_map(m: dict[str, str]):
    PAGE_MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    PAGE_MAP_FILE.write_text(json.dumps(m, indent=2))


def _row_to_notion_props(row: dict) -> dict:
    """Map a supabase row to Notion property values."""
    def _date(s):
        return {"date": {"start": s}} if s else {"date": None}

    def _num(v):
        return {"number": float(v) if v is not None else None}

    return {
        "Code":       {"title": [{"text": {"content": str(row.get("code") or "")}}]},
        "Lot":        _num(row.get("lot")),
        "Entry":      _num(row.get("entry_price")),
        "SL":         _num(row.get("sl")),
        "TP1":        _num(row.get("tp1")),
        "TP2":        _num(row.get("tp2")),
        "Status":     {"select": {"name": str(row.get("status") or "open")}},
        "Date Open":  _date(row.get("date_open")),
        "Date Close": _date(row.get("date_close")),
        "Net P&L":    _num(row.get("raw_pnl")),
        "% P&L":      _num((row.get("pct_pnl") or 0) / 100 if row.get("pct_pnl") is not None else None),
        "Notes":      {"rich_text": [{"text": {"content": str(row.get("notes") or "")}}]},
    }


def _resolve_data_source_id(client: Client, database_id: str) -> str:
    db = client.databases.retrieve(database_id=database_id)
    sources = db.get("data_sources", [])
    return sources[0]["id"] if sources else database_id


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry", action="store_true", help="show changes, don't apply")
    args = parser.parse_args()

    for name, val in [("NOTION_TOKEN", NOTION_TOKEN), ("NOTION_DATABASE_ID", DATABASE_ID),
                      ("SUPABASE_URL", SUPABASE_URL), ("SUPABASE_SERVICE_KEY", SUPABASE_KEY)]:
        if not val:
            print(f"ERROR: {name} not set in .env"); sys.exit(1)

    from supabase import create_client
    sb = create_client(SUPABASE_URL, SUPABASE_KEY)
    rows = sb.table("portfolio_positions").select("*").execute().data
    print(f"Supabase: {len(rows)} rows")

    notion = Client(auth=NOTION_TOKEN, notion_version="2025-09-03")
    ds_id  = _resolve_data_source_id(notion, DATABASE_ID)

    page_map = _load_page_map()           # supabase_id (str) → notion_page_id
    seen_ids: set[str] = set()
    created = updated = archived = 0

    for row in rows:
        sid = str(row["id"])
        seen_ids.add(sid)
        props = _row_to_notion_props(row)
        existing_page = page_map.get(sid)

        if existing_page:
            if args.dry:
                print(f"  UPDATE #{sid} {row['code']}")
            else:
                try:
                    notion.pages.update(page_id=existing_page, properties=props)
                    updated += 1
                except APIResponseError as e:
                    # Page may have been deleted in Notion; treat as recreate
                    if "object_not_found" in str(e).lower():
                        page = notion.pages.create(
                            parent={"data_source_id": ds_id}, properties=props,
                        )
                        page_map[sid] = page["id"]
                        created += 1
                    else:
                        print(f"  ERROR updating #{sid}: {e}")
        else:
            if args.dry:
                print(f"  CREATE #{sid} {row['code']}")
            else:
                try:
                    page = notion.pages.create(
                        parent={"data_source_id": ds_id}, properties=props,
                    )
                    page_map[sid] = page["id"]
                    created += 1
                except APIResponseError as e:
                    print(f"  ERROR creating #{sid}: {e}")

    # Archive Notion pages whose Supabase row was deleted
    for sid, page_id in list(page_map.items()):
        if sid in seen_ids:
            continue
        if args.dry:
            print(f"  ARCHIVE #{sid} (no longer in Supabase)")
        else:
            try:
                notion.pages.update(page_id=page_id, archived=True)
                page_map.pop(sid, None)
                archived += 1
            except APIResponseError as e:
                print(f"  ERROR archiving #{sid}: {e}")

    if not args.dry:
        _save_page_map(page_map)

    print(f"Done — created {created}, updated {updated}, archived {archived}")


if __name__ == "__main__":
    main()
