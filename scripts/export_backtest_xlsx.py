"""Combine the three backtest CSVs into a single formatted .xlsx workbook.

Reads from data/reports/{setup_winrate,per_stock,all_trades}_<period>.csv
(produced by scripts/setup_winrate_report.py) and writes one workbook with
three sheets, bold headers, frozen top row, auto-width columns, and
color-coded expectancy / total_return cells (green = positive, red =
negative).

Usage:
    python scripts/export_backtest_xlsx.py [--period 3y]
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = ROOT / "data" / "reports"

HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill("solid", fgColor="2F5597")
GREEN_FILL  = PatternFill("solid", fgColor="C6EFCE")
RED_FILL    = PatternFill("solid", fgColor="FFC7CE")
NEUTRAL     = PatternFill("solid", fgColor="FFEB9C")


def _read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    with open(path, newline="") as f:
        reader = csv.reader(f)
        rows = list(reader)
    if not rows:
        return [], []
    return rows[0], rows[1:]


def _to_num(s: str):
    """Best-effort float; return original string if it can't parse."""
    try:
        return float(s)
    except (ValueError, TypeError):
        return s


def _add_sheet(wb: Workbook, name: str, header: list[str], rows: list[list[str]],
               *, color_cols: dict[str, str] | None = None):
    """Add a sheet with header styling, frozen top row, auto-width.

    color_cols: {column_name: "by_sign"} → green/red fill based on numeric sign.
    """
    color_cols = color_cols or {}
    ws = wb.create_sheet(name)

    # Header
    for col_idx, h in enumerate(header, start=1):
        cell = ws.cell(row=1, column=col_idx, value=h)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")

    # Body — convert numerics where possible
    for r_idx, row in enumerate(rows, start=2):
        for c_idx, raw in enumerate(row):
            val = _to_num(raw)
            cell = ws.cell(row=r_idx, column=c_idx + 1, value=val)
            col_name = header[c_idx]
            if col_name in color_cols and isinstance(val, (int, float)):
                if val > 0:
                    cell.fill = GREEN_FILL
                elif val < 0:
                    cell.fill = RED_FILL
                else:
                    cell.fill = NEUTRAL

    # Freeze header row
    ws.freeze_panes = "A2"

    # Auto-width — cap at 30 to keep workbook compact
    for c_idx, h in enumerate(header, start=1):
        max_len = len(str(h))
        for r in rows:
            if c_idx - 1 < len(r):
                max_len = max(max_len, len(str(r[c_idx - 1])))
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max_len + 2, 30)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--period", default="3y", choices=["1y", "2y", "3y"])
    args = parser.parse_args()

    setup_csv = REPORT_DIR / f"setup_winrate_{args.period}.csv"
    stock_csv = REPORT_DIR / f"per_stock_{args.period}.csv"
    trade_csv = REPORT_DIR / f"all_trades_{args.period}.csv"

    missing = [p for p in (setup_csv, stock_csv, trade_csv) if not p.exists()]
    if missing:
        for p in missing:
            print(f"ERROR: missing {p}", file=sys.stderr)
        print("Run: python scripts/setup_winrate_report.py first.", file=sys.stderr)
        sys.exit(1)

    wb = Workbook()
    # openpyxl creates a default "Sheet" — remove it
    wb.remove(wb.active)

    h, rows = _read_csv(setup_csv)
    _add_sheet(wb, "Setups", h, rows,
               color_cols={"expectancy": "by_sign", "avg_gain": "by_sign",
                           "avg_loss": "by_sign"})

    h, rows = _read_csv(stock_csv)
    _add_sheet(wb, "Per stock", h, rows,
               color_cols={"expectancy": "by_sign", "total_return": "by_sign",
                           "max_drawdown": "by_sign"})

    h, rows = _read_csv(trade_csv)
    _add_sheet(wb, "All trades", h, rows, color_cols={"gain": "by_sign"})

    out = REPORT_DIR / f"backtest_{args.period}.xlsx"
    wb.save(out)
    size_kb = out.stat().st_size / 1024
    print(f"Wrote {out}  ({size_kb:.1f} KB, 3 sheets)")


if __name__ == "__main__":
    main()
