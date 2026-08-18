#!/usr/bin/env python3
"""Generate docs/backtest.pdf from docs/backtest.md.

Usage:
    python docs/generate_backtest_pdf.py

Re-run setelah docs/backtest.md updated.

Parser handles deterministic markdown subset that generate_backtest_md.py
emits:
    - H1 / H2 / H3 headings
    - tables (| col | col | with | --- | separator)
    - images (![alt](path))
    - bullet lists (- item)
    - bold (**text**) inline
    - italic (_text_) lines/blocks
    - horizontal rule (---)
    - paragraphs

Font: DejaVu Sans (system, unicode-safe — handles 🟢/🔴/⚡ emoji & math glyphs).
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "backtest.md"
PDF_PATH = ROOT / "docs" / "backtest.pdf"
CHARTS_DIR = ROOT / "docs" / "backtest_charts"

DEJAVU_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DEJAVU_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
DEJAVU_ITAL = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"


class BacktestPDF(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(left=15, top=15, right=15)
        self.add_font("DejaVu", "", DEJAVU_REG)
        self.add_font("DejaVu", "B", DEJAVU_BOLD)
        self.add_font("DejaVu", "I", DEJAVU_ITAL)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, "Orion Alpha — Backtest & Walkforward Report",
                  align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        self.set_text_color(0, 0, 0)

    def footer(self):
        self.set_y(-12)
        self.set_font("DejaVu", "I", 7)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)


# ─── Inline formatting (bold/italic/code) ───────────────────────────────────
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITAL_RE = re.compile(r"(?<!\w)_(.+?)_(?!\w)")
_CODE_RE = re.compile(r"`([^`]+)`")


def _strip_outer_italic(text: str) -> tuple[str, bool]:
    """Kalau text whole-wrapped pakai `_..._`, strip outer + return base_italic=True.

    Penting: jangan andalin `count == 2` (kasus `_..._md.py_` punya 3 underscore).
    """
    t = text.strip()
    if len(t) >= 4 and t.startswith("_") and t.endswith("_"):
        # Ensure outer underscores aren't `__bold__` style (we'd strip
        # accidentally). Check that immediately inside isn't another `_`.
        if not (t[1] == "_" or t[-2] == "_"):
            return t[1:-1], True
    return text, False


def _write_inline(pdf: FPDF, text: str, size: float = 10,
                   base_style: str = ""):
    """Write paragraph respecting **bold**, _italic_, `code` inline.

    base_style="I" → semua plain segments render italic (untuk whole-line _..._).
    """
    # Replace backticks: strip but keep content (no monospace rendering — DejaVu
    # default is sans, mono swap would require extra font reg).
    text = _CODE_RE.sub(r"\1", text)

    parts: list[tuple[str, str]] = []  # [(style, text)]
    pos = 0
    for m in _BOLD_RE.finditer(text):
        if m.start() > pos:
            parts.append(("plain", text[pos:m.start()]))
        parts.append(("B", m.group(1)))
        pos = m.end()
    if pos < len(text):
        parts.append(("plain", text[pos:]))

    final: list[tuple[str, str]] = []
    for style, seg in parts:
        if style == "plain":
            p = 0
            for m in _ITAL_RE.finditer(seg):
                if m.start() > p:
                    final.append((base_style, seg[p:m.start()]))
                final.append(("I", m.group(1)))
                p = m.end()
            if p < len(seg):
                final.append((base_style, seg[p:]))
        else:
            final.append((style, seg))

    for style, seg in final:
        if seg == "":
            continue
        pdf.set_font("DejaVu", style, size)
        pdf.write(5.5, seg)
    pdf.ln(6)


# ─── Block parsing ──────────────────────────────────────────────────────────

def _parse_blocks(md_text: str) -> list[dict]:
    """Yield {type: 'heading'/'table'/'image'/'bullet'/'paragraph'/'hr'}."""
    lines = md_text.splitlines()
    blocks: list[dict] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        # Skip blank lines (consumed as paragraph separator)
        if not line.strip():
            i += 1
            continue

        # Heading
        m = re.match(r"^(#{1,3})\s+(.+)$", line)
        if m:
            blocks.append({"type": "heading", "level": len(m.group(1)),
                           "text": m.group(2)})
            i += 1
            continue

        # Horizontal rule
        if line.strip() == "---":
            blocks.append({"type": "hr"})
            i += 1
            continue

        # Image
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", line)
        if m:
            blocks.append({"type": "image", "alt": m.group(1),
                           "path": m.group(2)})
            i += 1
            continue

        # Table — collect contiguous | rows
        if line.lstrip().startswith("|") and line.rstrip().endswith("|"):
            tbl_rows: list[list[str]] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                row_line = lines[i].strip()
                # Skip the separator line (|----|----|)
                if not re.match(r"^\|[\s:|\-]+\|$", row_line):
                    cells = [c.strip() for c in row_line.strip("|").split("|")]
                    tbl_rows.append(cells)
                i += 1
            if tbl_rows:
                blocks.append({"type": "table", "rows": tbl_rows})
            continue

        # Bullet (- )
        if line.lstrip().startswith("- "):
            items: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith("- "):
                items.append(lines[i].lstrip()[2:])
                i += 1
            blocks.append({"type": "bullet", "items": items})
            continue

        # Paragraph: accumulate until blank
        para_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip() \
                and not lines[i].lstrip().startswith(("#", "|", "- ", "!")) \
                and lines[i].strip() != "---":
            para_lines.append(lines[i].rstrip())
            i += 1
        blocks.append({"type": "paragraph",
                       "text": " ".join(para_lines)})

    return blocks


# ─── Renderers ──────────────────────────────────────────────────────────────

def _render_heading(pdf: FPDF, level: int, text: str):
    if level == 1:
        pdf.add_page()
        pdf.set_font("DejaVu", "B", 22)
        pdf.set_text_color(20, 30, 60)
        pdf.multi_cell(0, 10, text)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(2)
    elif level == 2:
        pdf.ln(4)
        pdf.set_font("DejaVu", "B", 14)
        pdf.set_text_color(20, 30, 60)
        pdf.multi_cell(0, 8, text)
        pdf.set_text_color(0, 0, 0)
        # Underline via line
        y = pdf.get_y()
        pdf.set_draw_color(180, 180, 180)
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(3)
    else:  # 3
        pdf.ln(2)
        pdf.set_font("DejaVu", "B", 11)
        pdf.set_text_color(40, 50, 80)
        pdf.multi_cell(0, 6, text)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(1)


def _clean_cell(s: str) -> str:
    """Strip markdown formatting in table cells (**bold**, _italic_, `code`)."""
    s = _BOLD_RE.sub(r"\1", s)
    s = _CODE_RE.sub(r"\1", s)
    s = _ITAL_RE.sub(r"\1", s)
    return s


def _render_table(pdf: FPDF, rows: list[list[str]]):
    if not rows:
        return
    n_cols = max(len(r) for r in rows)
    rows = [[_clean_cell(c) for c in r] + [""] * (n_cols - len(r)) for r in rows]

    # Wide tables (>=8 cols) → landscape page untuk readability
    wide = n_cols >= 8
    if wide:
        pdf.add_page(orientation="L")

    pdf.ln(2)
    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Header height: pakai 2-line height untuk wide table (label panjang)
    header_h = 10 if wide else 6
    body_h = 5
    font_size = 7 if wide else 8

    # Column widths: proportional to max text length per column
    col_max = [max(len(r[c]) for r in rows) for c in range(n_cols)]
    total = sum(col_max) or 1
    col_widths = [max(15, page_w * (cm / total)) for cm in col_max]
    scale = page_w / sum(col_widths)
    col_widths = [w * scale for w in col_widths]

    def _draw_header():
        pdf.set_font("DejaVu", "B", font_size)
        pdf.set_fill_color(230, 235, 245)
        # Multi-line header via multi_cell-equivalent. fpdf2 cell() doesn't
        # wrap, jadi pakai trik: render cell + wrap manually kalau text >
        # available width.
        y0 = pdf.get_y()
        x = pdf.l_margin
        for c, cell in enumerate(rows[0]):
            pdf.set_xy(x, y0)
            pdf.multi_cell(col_widths[c], header_h / 2, cell,
                            border=1, align="C", fill=True,
                            max_line_height=header_h / 2)
            x += col_widths[c]
        pdf.set_y(y0 + header_h)

    _draw_header()

    pdf.set_font("DejaVu", "", font_size)
    pdf.set_fill_color(248, 248, 250)
    fill = False
    for row in rows[1:]:
        if pdf.get_y() + body_h > pdf.h - pdf.b_margin:
            pdf.add_page(orientation="L" if wide else "P")
            _draw_header()
            pdf.set_font("DejaVu", "", font_size)
            pdf.set_fill_color(248, 248, 250)

        for c, cell in enumerate(row):
            align = "R" if re.match(r"^[+-]?[\d.,]+%?$", cell) else "L"
            pdf.cell(col_widths[c], body_h, cell,
                      border=1, align=align, fill=fill)
        pdf.ln(body_h)
        fill = not fill
    pdf.ln(2)

    # Resume portrait setelah wide table selesai
    if wide:
        pdf.add_page(orientation="P")


def _render_image(pdf: FPDF, path: str):
    # Resolve relative to docs/
    if path.startswith("backtest_charts/"):
        img_path = ROOT / "docs" / path
    else:
        img_path = ROOT / path
    if not img_path.exists():
        return
    pdf.ln(3)
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    # Center, w=80% of page
    w = page_w * 0.85
    x = pdf.l_margin + (page_w - w) / 2
    # Page-break kalau image gak muat
    if pdf.get_y() + 60 > pdf.h - pdf.b_margin:
        pdf.add_page()
    pdf.image(str(img_path), x=x, w=w)
    pdf.ln(3)


def _render_bullet(pdf: FPDF, items: list[str]):
    for item in items:
        pdf.set_font("DejaVu", "", 10)
        pdf.cell(5, 6, "•")
        _write_inline(pdf, item, size=10)
    pdf.ln(1)


def _render_paragraph(pdf: FPDF, text: str):
    stripped, is_outer_italic = _strip_outer_italic(text)
    if is_outer_italic:
        # Whole-line italic (metadata). Render base italic, tetap proses
        # **bold** + `code` di dalamnya.
        pdf.set_text_color(90, 90, 90)
        _write_inline(pdf, stripped, size=9, base_style="I")
        pdf.set_text_color(0, 0, 0)
        pdf.ln(1)
    else:
        _write_inline(pdf, text, size=10)


# ─── Cover page ─────────────────────────────────────────────────────────────

def _render_cover(pdf: FPDF):
    pdf.add_page()
    content_w = pdf.w - pdf.l_margin - pdf.r_margin
    pdf.ln(40)
    pdf.set_font("DejaVu", "B", 26)
    pdf.set_text_color(20, 30, 60)
    pdf.set_x(pdf.l_margin)
    pdf.cell(content_w, 12, "Orion Alpha", align="C",
              new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", "", 16)
    pdf.set_text_color(60, 60, 80)
    pdf.set_x(pdf.l_margin)
    pdf.cell(content_w, 8, "Backtest & Walkforward Report", align="C",
              new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_font("DejaVu", "I", 11)
    pdf.set_text_color(100, 100, 100)
    pdf.set_x(pdf.l_margin)
    pdf.cell(content_w, 6,
              "Engine v9 · 15 active swing setups · "
              "FLAT (62) vs BROADCAST (64)",
              align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(50)
    pdf.set_font("DejaVu", "", 10)
    pdf.set_text_color(0, 0, 0)
    pdf.set_x(pdf.l_margin)
    pdf.cell(content_w, 6,
              f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M WIB')}",
              align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(pdf.l_margin)
    pdf.cell(content_w, 6,
              "Auto-generated via docs/generate_backtest_pdf.py",
              align="C", new_x="LMARGIN", new_y="NEXT")


# ─── Main ───────────────────────────────────────────────────────────────────

def main():
    if not MD_PATH.exists():
        raise SystemExit(f"ERROR: {MD_PATH} tidak ditemukan. "
                          "Jalankan scripts/generate_backtest_md.py dulu.")

    md_text = MD_PATH.read_text(encoding="utf-8")
    blocks = _parse_blocks(md_text)

    pdf = BacktestPDF()
    _render_cover(pdf)
    pdf.add_page()

    for b in blocks:
        t = b["type"]
        if t == "heading":
            # H1 is the title — already in cover. Skip on subsequent.
            if b["level"] == 1:
                continue
            _render_heading(pdf, b["level"], b["text"])
        elif t == "table":
            _render_table(pdf, b["rows"])
        elif t == "image":
            _render_image(pdf, b["path"])
        elif t == "bullet":
            _render_bullet(pdf, b["items"])
        elif t == "paragraph":
            _render_paragraph(pdf, b["text"])
        elif t == "hr":
            pdf.ln(2)
            y = pdf.get_y()
            pdf.set_draw_color(200, 200, 200)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.ln(3)

    pdf.output(str(PDF_PATH))
    size_kb = PDF_PATH.stat().st_size / 1024
    print(f"✓ Wrote {PDF_PATH} ({size_kb:.1f} KB, {pdf.page_no()} pages)")


if __name__ == "__main__":
    main()
