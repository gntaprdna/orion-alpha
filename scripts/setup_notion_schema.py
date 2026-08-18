"""Add the portfolio columns to the existing Notion database.

Reads the database referenced by NOTION_DATABASE_ID, sees what properties
already exist, and PATCHes the database to add any missing ones. Idempotent:
running twice is a no-op.

Schema mapped from core/portfolio.py:positions:
  Code        title          (matches the existing Title column — Notion DBs
                              always have one Title property; we rename it
                              if it isn't already "Code")
  Lot         number
  Entry       number          (entry_price)
  SL          number
  TP1         number
  TP2         number
  Status      select          (open / closed)
  Date Open   date
  Date Close  date
  Net P&L     number          (raw_pnl in rupiah)
  % P&L       number          (pct_pnl)
  Notes       rich_text

Usage:
    python scripts/setup_notion_schema.py
"""
from __future__ import annotations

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


# Desired schema. Title property is special (every Notion DB has exactly one).
# We rename whatever the title is currently → "Code".
TITLE_NAME = "Code"

DESIRED_PROPERTIES: dict = {
    "Lot":         {"number": {"format": "number"}},
    "Entry":       {"number": {"format": "rupiah"}},
    "SL":          {"number": {"format": "rupiah"}},
    "TP1":         {"number": {"format": "rupiah"}},
    "TP2":         {"number": {"format": "rupiah"}},
    "Status":      {"select": {"options": [
        {"name": "open",   "color": "green"},
        {"name": "closed", "color": "gray"},
    ]}},
    "Date Open":   {"date": {}},
    "Date Close":  {"date": {}},
    "Net P&L":     {"number": {"format": "rupiah"}},
    "% P&L":       {"number": {"format": "percent"}},
    "Notes":       {"rich_text": {}},
}


def _get_data_source_id(client: Client, database_id: str) -> str:
    """Resolve the canonical data_source_id for a database.

    Notion API 2025-09 separated databases (containers) from data sources
    (where properties + rows live). Older single-source databases expose
    exactly one data_source via the database response.
    """
    db = client.databases.retrieve(database_id=database_id)
    sources = db.get("data_sources", [])
    if not sources:
        # Pre-2025-09 single-source DBs return properties directly; treat
        # the database_id as the data_source_id for backwards compat.
        return database_id
    if len(sources) > 1:
        print(f"WARN: database has {len(sources)} data sources, using first: "
              f"{sources[0]['name']}")
    return sources[0]["id"]


def main():
    if not NOTION_TOKEN:
        print("ERROR: NOTION_TOKEN not set in .env"); sys.exit(1)
    if not DATABASE_ID:
        print("ERROR: NOTION_DATABASE_ID not set in .env"); sys.exit(1)

    # Pin to the API version that returns data_sources on /databases responses.
    client = Client(auth=NOTION_TOKEN, notion_version="2025-09-03")

    try:
        ds_id = _get_data_source_id(client, DATABASE_ID)
    except APIResponseError as e:
        print(f"ERROR: cannot read database {DATABASE_ID}: {e}")
        print()
        print("Most likely cause: the integration was not added as a Connection")
        print("on this database. In Notion: open the database → '...' menu →")
        print("Connections → Add 'Orion Portfolio Sync' (or whatever you named it).")
        sys.exit(1)

    print(f"Resolved data source: {ds_id}")
    try:
        ds = client.request(path=f"data_sources/{ds_id}", method="GET")
    except APIResponseError as e:
        print(f"ERROR: cannot read data source: {e}"); sys.exit(1)

    current = ds.get("properties", {})
    print(f"Data source has {len(current)} existing properties: {sorted(current.keys())}")

    patch_props: dict = {}

    # Rename the existing title property (if needed) to "Code"
    title_prop_name = next(
        (k for k, v in current.items() if v.get("type") == "title"), None
    )
    if title_prop_name and title_prop_name != TITLE_NAME:
        patch_props[title_prop_name] = {"name": TITLE_NAME}
        print(f"  → will rename title property '{title_prop_name}' → '{TITLE_NAME}'")
    elif not title_prop_name:
        patch_props[TITLE_NAME] = {"title": {}}
        print(f"  → will add title property '{TITLE_NAME}'")

    for name, spec in DESIRED_PROPERTIES.items():
        if name not in current:
            patch_props[name] = spec
            print(f"  → will add property '{name}' ({list(spec.keys())[0]})")

    if not patch_props:
        print("Schema already matches — nothing to do.")
        return

    print()
    print(f"Applying {len(patch_props)} change(s)…")
    try:
        client.request(
            path=f"data_sources/{ds_id}",
            method="PATCH",
            body={"properties": patch_props},
        )
    except APIResponseError as e:
        print(f"ERROR: PATCH failed: {e}")
        sys.exit(1)

    print("Done. Re-running this script will be a no-op.")


if __name__ == "__main__":
    main()
