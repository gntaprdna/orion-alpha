"""telegram_bot.handlers.export — /export portfolio ke XLSX.

Owner-only. Export trade history (open + closed) ke .xlsx dengan:
- Header Indonesia, bold, frozen
- Tanggal ISO (YYYY-MM-DD)
- Number format ribuan
- P&L merah/hijau (negatif/positif)
- Summary row total di bawah
"""
import asyncio
import io
import logging
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.portfolio import get_open_positions, get_closed_positions, calc_pnl, _get_fee_rates
from core.config import WIB
from telegram_bot.config import OWNER_TELEGRAM_ID

logger = logging.getLogger(__name__)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return user is not None and OWNER_TELEGRAM_ID > 0 and user.id == OWNER_TELEGRAM_ID


# ── Headers & column spec ─────────────────────────────────────────────────────
# (id_logis, label_header, width_col, number_format, alignment)
_COLS = [
    ("kode",         "Kode",          8,  None,           "center"),
    ("status",       "Status",        10, None,           "center"),
    ("lot",          "Lot",           6,  "0",            "center"),
    ("shares",       "Lembar",        10, "#,##0",        "center"),
    ("entry_price",  "Harga Entri",   13, "#,##0.00",     "center"),
    ("exit_price",   "Harga Keluar",  13, "#,##0.00",     "center"),
    ("sl",           "SL",            11, "#,##0.00",     "center"),
    ("tp1",          "TP1",           11, "#,##0.00",     "center"),
    ("tp2",          "TP2",           11, "#,##0.00",     "center"),
    ("fee_beli",     "Fee Beli",      11, "#,##0",        "center"),
    ("fee_jual",     "Fee Jual",      11, "#,##0",        "center"),
    ("pnl_gross",    "P&L Gross (Rp)",15, "#,##0;-#,##0", "center"),
    ("pnl_rp",       "P&L Net (Rp)",  15, "#,##0;-#,##0", "center"),
    ("pnl_pct",      "P&L (%)",       10, "0.00",         "center"),
    ("tgl_masuk",    "Tgl Masuk",     12, None,           "center"),
    ("tgl_keluar",   "Tgl Keluar",    12, None,           "center"),
    ("notes",        "Catatan",       30, None,           "center"),
]

# Broadcast WR export columns
_BC_COLS = [
    ("sent_date",    "Tanggal",      12, None,          "center"),
    ("code",         "Kode",          8, None,          "center"),
    ("setup_type",   "Setup",        22, None,          "left"),
    ("quality",      "Quality",       9, "0",           "center"),
    ("entry_lo",     "Entry Lo",     11, "#,##0.00",    "center"),
    ("entry_hi",     "Entry Hi",     11, "#,##0.00",    "center"),
    ("sl",           "SL",           11, "#,##0.00",    "center"),
    ("tp1",          "TP1",          11, "#,##0.00",    "center"),
    ("tp2",          "TP2",          11, "#,##0.00",    "center"),
    ("holding_days", "Hold (hari)",  11, "0",           "center"),
    ("status",       "Status",       11, None,          "center"),
    ("hit",          "Hit",           9, None,          "center"),
    ("gain_pct",     "Gain (%)",     10, "0.00;-0.00",  "center"),
    ("exit_price",   "Exit",         11, "#,##0.00",    "center"),
]


# ── Palette ───────────────────────────────────────────────────────────────────
HEADER_FILL = PatternFill("solid", fgColor="1F2937")   # slate-800
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
SUMMARY_FILL = PatternFill("solid", fgColor="F1F5F9")  # slate-100
SUMMARY_FONT = Font(bold=True)
POS_FILL    = PatternFill("solid", fgColor="DCFCE7")   # green-100
NEG_FILL    = PatternFill("solid", fgColor="FEE2E2")   # red-100
OPEN_FONT   = Font(italic=True, color="2563EB")
THIN = Side(border_style="thin", color="E5E7EB")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _iso_date(s: str | None) -> str:
    """Return YYYY-MM-DD (drop time). Input may be 'YYYY-MM-DD HH:MM' or None."""
    if not s:
        return ""
    return s.split(" ", 1)[0]


def _pos_to_row(pos: dict) -> dict:
    entry  = pos.get("entry_price") or 0
    exit_  = pos.get("exit_price")
    lot    = pos.get("lot") or 0
    status = pos.get("status") or "open"

    # Pakai calc_pnl supaya fee & gross/net konsisten dengan summary/history
    if status == "closed" and exit_ is not None and entry:
        pnl = calc_pnl(pos, exit_)
        fee_beli  = pnl["buy_fee"]
        fee_jual  = pnl["sell_fee"]
        pnl_gross = pnl["gross_pnl"]
        pnl_net   = pnl["raw_pnl"]
        pct_pnl   = pnl["pct_pnl"]
    else:
        # Open: cuma buy fee yg pasti (sell fee belum, exit price belum ada)
        buy_pct, _ = _get_fee_rates()
        fee_beli  = round(entry * lot * 100 * buy_pct / 100, 0) if entry else None
        fee_jual  = None
        pnl_gross = None
        pnl_net   = None
        pct_pnl   = None

    return {
        "kode":        pos.get("code"),
        "status":      status,
        "lot":         lot,
        "shares":      lot * 100,
        "entry_price": entry,
        "exit_price":  exit_,
        "sl":          pos.get("sl"),
        "tp1":         pos.get("tp1"),
        "tp2":         pos.get("tp2"),
        "fee_beli":    fee_beli,
        "fee_jual":    fee_jual,
        "pnl_gross":   pnl_gross,
        "pnl_rp":      pnl_net,
        "pnl_pct":     pct_pnl,
        "tgl_masuk":   _iso_date(pos.get("date_open")),
        "tgl_keluar":  _iso_date(pos.get("date_close")),
        "notes":       pos.get("notes") or "",
    }


def _build_xlsx(rows: list[dict], open_count: int, closed_count: int) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Portfolio"

    # Title row
    ws.cell(row=1, column=1, value="Portfolio — Orion Alpha").font = Font(bold=True, size=14)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(_COLS))
    ws.cell(row=2, column=1, value=f"Export: {datetime.now(WIB).strftime('%Y-%m-%d %H:%M WIB')}  ·  "
                                    f"{open_count} open, {closed_count} closed"
            ).font = Font(italic=True, color="6B7280")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(_COLS))

    # Header row (row 4)
    HEADER_ROW = 4
    for col_idx, (_, label, width, _fmt, align) in enumerate(_COLS, start=1):
        cell = ws.cell(row=HEADER_ROW, column=col_idx, value=label)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal=align, vertical="center")
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    # Data rows
    for row_i, data in enumerate(rows, start=HEADER_ROW + 1):
        for col_idx, (key, _label, _w, num_fmt, align) in enumerate(_COLS, start=1):
            value = data.get(key)
            cell = ws.cell(row=row_i, column=col_idx, value=value if value != "" else None)
            cell.alignment = Alignment(horizontal=align, vertical="center")
            cell.border = BORDER
            if num_fmt and value is not None:
                cell.number_format = num_fmt

        # Row highlight: P&L positive/negative, status open italic blue
        status = data.get("status")
        pnl = data.get("pnl_rp")
        if status == "open":
            status_cell = ws.cell(row=row_i, column=2)
            status_cell.font = OPEN_FONT
        if pnl is not None:
            pnl_fill = POS_FILL if pnl >= 0 else NEG_FILL
            # pnl_gross(12), pnl_net(13), pnl_pct(14)
            for col_target in (12, 13, 14):
                ws.cell(row=row_i, column=col_target).fill = pnl_fill

    # Summary row
    summary_row = HEADER_ROW + len(rows) + 2
    total_pnl  = sum((r.get("pnl_rp") or 0) for r in rows)
    closed     = [r for r in rows if r.get("pnl_pct") is not None]
    avg_pct    = (sum(r["pnl_pct"] for r in closed) / len(closed)) if closed else 0

    total_fee_beli  = sum((r.get("fee_beli")  or 0) for r in rows)
    total_fee_jual  = sum((r.get("fee_jual")  or 0) for r in rows)
    total_gross     = sum((r.get("pnl_gross") or 0) for r in rows)

    ws.cell(row=summary_row, column=1, value="TOTAL").font = SUMMARY_FONT
    for col_idx in range(1, len(_COLS) + 1):
        c = ws.cell(row=summary_row, column=col_idx)
        c.fill = SUMMARY_FILL
        c.border = BORDER
    # Fee totals
    ws.cell(row=summary_row, column=10, value=total_fee_beli).number_format = "#,##0"
    ws.cell(row=summary_row, column=11, value=total_fee_jual).number_format = "#,##0"
    # P&L totals
    ws.cell(row=summary_row, column=12, value=total_gross).number_format = "#,##0;-#,##0"
    ws.cell(row=summary_row, column=13, value=total_pnl).number_format = "#,##0;-#,##0"
    ws.cell(row=summary_row, column=14, value=round(avg_pct, 2)).number_format = "0.00"
    for col_idx in (10, 11, 12, 13, 14):
        ws.cell(row=summary_row, column=col_idx).font = SUMMARY_FONT
    ws.cell(row=summary_row, column=15, value=f"avg {len(closed)} closed").font = SUMMARY_FONT

    # Freeze header + first column
    ws.freeze_panes = f"B{HEADER_ROW + 1}"

    # Auto filter
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(_COLS))}{HEADER_ROW + len(rows)}"

    # Write to bytes
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _build_broadcast_xlsx(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Broadcast WR"
    ncol = len(_BC_COLS)

    win = sum(1 for r in rows if r.get("status") == "win")
    loss = sum(1 for r in rows if r.get("status") == "loss")
    unfilled = sum(1 for r in rows if r.get("status") == "unfilled")
    pending = sum(1 for r in rows if r.get("status") == "pending")
    filled = win + loss
    wr = round(win / filled * 100, 1) if filled else 0

    ws.cell(row=1, column=1, value="Broadcast Win-Rate — Orion Alpha").font = Font(bold=True, size=14)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncol)
    ws.cell(row=2, column=1,
            value=(f"Export: {datetime.now(WIB).strftime('%Y-%m-%d %H:%M WIB')}  ·  "
                   f"{len(rows)} setup · filled {filled} (W{win}/L{loss}) · "
                   f"WR {wr}% · unfilled {unfilled} · pending {pending} · entry-filled, fill window 5h")
            ).font = Font(italic=True, color="6B7280")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncol)

    HEADER_ROW = 4
    for col_idx, (_, label, width, _fmt, align) in enumerate(_BC_COLS, start=1):
        cell = ws.cell(row=HEADER_ROW, column=col_idx, value=label)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal=align, vertical="center")
        cell.border = BORDER
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    status_col = next(i for i, c in enumerate(_BC_COLS, start=1) if c[0] == "status")
    gain_col = next(i for i, c in enumerate(_BC_COLS, start=1) if c[0] == "gain_pct")

    for row_i, data in enumerate(rows, start=HEADER_ROW + 1):
        for col_idx, (key, _label, _w, num_fmt, align) in enumerate(_BC_COLS, start=1):
            value = data.get(key)
            cell = ws.cell(row=row_i, column=col_idx, value=value if value not in ("", None) else None)
            cell.alignment = Alignment(horizontal=align, vertical="center")
            cell.border = BORDER
            if num_fmt and value is not None:
                cell.number_format = num_fmt
        st = data.get("status")
        if st in ("win", "loss"):
            fill = POS_FILL if st == "win" else NEG_FILL
            ws.cell(row=row_i, column=status_col).fill = fill
            ws.cell(row=row_i, column=gain_col).fill = fill

    summary_row = HEADER_ROW + len(rows) + 2
    for col_idx in range(1, ncol + 1):
        c = ws.cell(row=summary_row, column=col_idx)
        c.fill = SUMMARY_FILL
        c.border = BORDER
    ws.cell(row=summary_row, column=1, value="TOTAL").font = SUMMARY_FONT
    ws.cell(row=summary_row, column=status_col, value=f"WR {wr}%").font = SUMMARY_FONT
    ws.cell(row=summary_row, column=gain_col, value=f"{win}W/{loss}L").font = SUMMARY_FONT

    ws.freeze_panes = f"C{HEADER_ROW + 1}"
    ws.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(ncol)}{HEADER_ROW + len(rows)}"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


async def _export_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.chat.send_action("upload_document")
    loop = asyncio.get_event_loop()
    from core import broadcast_eval
    try:
        rows = await loop.run_in_executor(None, broadcast_eval.evaluate_rows)
    except Exception as e:
        await update.message.reply_text(f"❌ Error: {str(e)[:150]}")
        return

    if not rows:
        await update.message.reply_text(
            "ℹ️ <b>Belum ada broadcast tercatat.</b>\n\n"
            "Tabel <code>broadcast_signals</code> masih kosong — data mulai kekumpul "
            "tiap broadcast jam bursa. Cek lagi setelah beberapa hari.",
            parse_mode=ParseMode.HTML,
        )
        return

    xlsx_bytes = _build_broadcast_xlsx(rows)
    stamp = datetime.now(WIB).strftime("%Y%m%d_%H%M")
    filename = f"broadcast_wr_{stamp}.xlsx"
    document = io.BytesIO(xlsx_bytes)
    document.name = filename

    win = sum(1 for r in rows if r.get("status") == "win")
    loss = sum(1 for r in rows if r.get("status") == "loss")
    filled = win + loss
    wr = round(win / filled * 100, 1) if filled else None
    await update.message.reply_document(
        document=document,
        filename=filename,
        caption=(
            f"📤 <b>Broadcast Export</b>\n"
            f"Total setup: <b>{len(rows)}</b>  ·  filled {filled} "
            f"(W{win}/L{loss})  ·  WR {wr if wr is not None else '—'}%\n\n"
            f"<i>Entry-filled · fill window 5 hari · Excel .xlsx</i>"
        ),
        parse_mode=ParseMode.HTML,
    )


async def cmd_export(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update):
        await update.message.reply_text(
            "🔒 /export owner-only (data portfolio personal).",
        )
        return

    # Mode: /export broadcast → broadcast WR data; default → portfolio
    args = context.args or []
    if args and args[0].lower() in ("broadcast", "bc"):
        await _export_broadcast(update, context)
        return

    open_   = get_open_positions()
    closed  = get_closed_positions(limit=10_000)
    all_pos = open_ + closed

    if not all_pos:
        await update.message.reply_text(
            "ℹ️ <b>Portfolio kosong.</b>\n\nCatat posisi via /portfolio dulu.",
            parse_mode=ParseMode.HTML,
        )
        return

    rows = [_pos_to_row(p) for p in all_pos]
    xlsx_bytes = _build_xlsx(rows, len(open_), len(closed))

    stamp = datetime.now(WIB).strftime("%Y%m%d_%H%M")
    filename = f"portfolio_{stamp}.xlsx"

    document = io.BytesIO(xlsx_bytes)
    document.name = filename

    await update.message.reply_document(
        document=document,
        filename=filename,
        caption=(
            f"📤 <b>Portfolio Export</b>\n"
            f"Total posisi: <b>{len(all_pos)}</b> "
            f"(<i>{len(open_)} open, {len(closed)} closed</i>)\n\n"
            f"<i>Format: Excel .xlsx · Tanggal ISO · Siap buka di Excel/Sheets.</i>"
        ),
        parse_mode=ParseMode.HTML,
    )
