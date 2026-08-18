#!/usr/bin/env python3
"""Generate docs/backtest_methodology.pdf from docs/backtest_methodology.md.

Usage:
    python docs/generate_methodology_pdf.py

Re-run after docs/backtest_methodology.md is edited.

Parser is the deterministic markdown subset used elsewhere in docs/ plus
fenced code blocks (```...```) needed for this doc's formulas and snippets:
    - H1 / H2 / H3 headings
    - tables (| col | col | with | --- | separator)
    - bullet lists (- item)
    - bold (**text**) and italic (_text_) inline
    - inline code (`code`)
    - fenced code blocks (```lang ... ```)
    - horizontal rule (---)
    - paragraphs

Font: DejaVu Sans (system, unicode-safe).
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "backtest_methodology.md"
PDF_PATH = ROOT / "docs" / "backtest_methodology.pdf"

DEJAVU_REG  = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
DEJAVU_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
DEJAVU_ITAL = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"
DEJAVU_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
DEJAVU_MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


class MethodologyPDF(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=18)
        self.set_margins(left=15, top=15, right=15)
        self.add_font("DejaVu", "", DEJAVU_REG)
        self.add_font("DejaVu", "B", DEJAVU_BOLD)
        self.add_font("DejaVu", "I", DEJAVU_ITAL)
        self.add_font("Mono", "", DEJAVU_MONO)
        self.add_font("Mono", "B", DEJAVU_MONO_BOLD)

    def header(self):
        if self.page_no() == 1:
            return
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, "Orion Alpha — Backtest & Walkforward Methodology",
                  align="R", new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        self.set_text_color(0, 0, 0)

    def footer(self):
        self.set_y(-12)
        self.set_font("DejaVu", "I", 7)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, f"Page {self.page_no()}", align="C")
        self.set_text_color(0, 0, 0)


# ─── Inline formatting ──────────────────────────────────────────────────────
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITAL_RE = re.compile(r"(?<!\w)_(.+?)_(?!\w)")
_CODE_RE = re.compile(r"`([^`]+)`")


def _strip_outer_italic(text: str) -> tuple[str, bool]:
    t = text.strip()
    if len(t) >= 4 and t.startswith("_") and t.endswith("_"):
        if not (t[1] == "_" or t[-2] == "_"):
            return t[1:-1], True
    return text, False


def _write_inline(pdf: FPDF, text: str, size: float = 10,
                   base_style: str = ""):
    """Write paragraph respecting **bold**, _italic_, `code` inline.

    Inline `code` renders in Mono font same size as base for visual contrast.
    """
    # Tokenise into (font, style, text) where font is "DejaVu" or "Mono".
    tokens: list[tuple[str, str, str]] = []
    pos = 0
    for m in _CODE_RE.finditer(text):
        if m.start() > pos:
            tokens.append(("DejaVu", base_style, text[pos:m.start()]))
        tokens.append(("Mono", "", m.group(1)))
        pos = m.end()
    if pos < len(text):
        tokens.append(("DejaVu", base_style, text[pos:]))

    # Expand bold + italic inside DejaVu segments
    final: list[tuple[str, str, str]] = []
    for font, base_st, seg in tokens:
        if font == "Mono":
            final.append((font, base_st, seg))
            continue
        # bold pass
        sub: list[tuple[str, str]] = []
        p = 0
        for m in _BOLD_RE.finditer(seg):
            if m.start() > p:
                sub.append((base_st, seg[p:m.start()]))
            sub.append(("B", m.group(1)))
            p = m.end()
        if p < len(seg):
            sub.append((base_st, seg[p:]))
        # italic pass
        for style, sg in sub:
            if style == "B":
                final.append(("DejaVu", "B", sg))
                continue
            q = 0
            for m in _ITAL_RE.finditer(sg):
                if m.start() > q:
                    final.append(("DejaVu", style, sg[q:m.start()]))
                final.append(("DejaVu", "I", m.group(1)))
                q = m.end()
            if q < len(sg):
                final.append(("DejaVu", style, sg[q:]))

    for font, style, seg in final:
        if seg == "":
            continue
        if font == "Mono":
            pdf.set_font("Mono", "", size - 0.5)
            pdf.set_text_color(60, 80, 120)
            pdf.write(5.5, seg)
            pdf.set_text_color(0, 0, 0)
        else:
            pdf.set_font("DejaVu", style, size)
            pdf.write(5.5, seg)
    pdf.ln(6)


# ─── Block parsing ──────────────────────────────────────────────────────────

def _parse_blocks(md_text: str) -> list[dict]:
    """Yield {type: 'heading'/'table'/'bullet'/'paragraph'/'hr'/'code'}."""
    lines = md_text.splitlines()
    blocks: list[dict] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()

        if not line.strip():
            i += 1
            continue

        # Fenced code block
        m = re.match(r"^```\s*(\w*)\s*$", line)
        if m:
            lang = m.group(1)
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].rstrip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            blocks.append({"type": "code", "lang": lang,
                           "text": "\n".join(code_lines)})
            continue

        # Heading
        m = re.match(r"^(#{1,4})\s+(.+)$", line)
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

        # Table
        if line.lstrip().startswith("|") and line.rstrip().endswith("|"):
            tbl_rows: list[list[str]] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                row_line = lines[i].strip()
                if not re.match(r"^\|[\s:|\-]+\|$", row_line):
                    cells = [c.strip() for c in row_line.strip("|").split("|")]
                    tbl_rows.append(cells)
                i += 1
            if tbl_rows:
                blocks.append({"type": "table", "rows": tbl_rows})
            continue

        # Bullet
        if line.lstrip().startswith("- "):
            items: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith("- "):
                items.append(lines[i].lstrip()[2:])
                i += 1
            blocks.append({"type": "bullet", "items": items})
            continue

        # Paragraph
        para_lines = [line]
        i += 1
        while i < len(lines) and lines[i].strip() \
                and not lines[i].lstrip().startswith(("#", "|", "- ", "```")) \
                and lines[i].strip() != "---":
            para_lines.append(lines[i].rstrip())
            i += 1
        blocks.append({"type": "paragraph", "text": " ".join(para_lines)})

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
        y = pdf.get_y()
        pdf.set_draw_color(180, 180, 180)
        pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
        pdf.ln(3)
    elif level == 3:
        pdf.ln(2)
        pdf.set_font("DejaVu", "B", 11)
        pdf.set_text_color(40, 50, 80)
        pdf.multi_cell(0, 6, text)
        pdf.set_text_color(0, 0, 0)
        pdf.ln(1)
    else:  # level 4 — inline-style sub-heading
        pdf.ln(1)
        pdf.set_font("DejaVu", "B", 10)
        pdf.set_text_color(70, 80, 110)
        pdf.multi_cell(0, 5.5, text)
        pdf.set_text_color(0, 0, 0)


def _clean_cell(s: str) -> str:
    s = _BOLD_RE.sub(r"\1", s)
    s = _CODE_RE.sub(r"\1", s)
    s = _ITAL_RE.sub(r"\1", s)
    return s


def _render_table(pdf: FPDF, rows: list[list[str]]):
    if not rows:
        return
    n_cols = max(len(r) for r in rows)
    rows = [[_clean_cell(c) for c in r] + [""] * (n_cols - len(r)) for r in rows]

    wide = n_cols >= 8
    if wide:
        pdf.add_page(orientation="L")

    pdf.ln(2)
    page_w = pdf.w - pdf.l_margin - pdf.r_margin
    header_h = 10 if wide else 6
    body_h = 5
    font_size = 7 if wide else 8

    col_max = [max(len(r[c]) for r in rows) for c in range(n_cols)]
    total = sum(col_max) or 1
    col_widths = [max(15, page_w * (cm / total)) for cm in col_max]
    scale = page_w / sum(col_widths)
    col_widths = [w * scale for w in col_widths]

    def _draw_header():
        pdf.set_font("DejaVu", "B", font_size)
        pdf.set_fill_color(230, 235, 245)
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

    if wide:
        pdf.add_page(orientation="P")


def _render_bullet(pdf: FPDF, items: list[str]):
    for item in items:
        pdf.set_font("DejaVu", "", 10)
        pdf.cell(5, 6, "•")
        _write_inline(pdf, item, size=10)
    pdf.ln(1)


def _render_paragraph(pdf: FPDF, text: str):
    stripped, is_outer_italic = _strip_outer_italic(text)
    if is_outer_italic:
        pdf.set_text_color(90, 90, 90)
        _write_inline(pdf, stripped, size=9, base_style="I")
        pdf.set_text_color(0, 0, 0)
        pdf.ln(1)
    else:
        _write_inline(pdf, text, size=10)


def _render_code(pdf: FPDF, text: str):
    """Render fenced code block: light-gray background, mono font, indented."""
    pdf.ln(1)
    lines = text.split("\n")
    # Strip empty leading/trailing lines
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return

    pdf.set_font("Mono", "", 8.5)
    line_h = 4.2
    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Estimate height; page break if needed
    block_h = line_h * len(lines) + 4
    if pdf.get_y() + block_h > pdf.h - pdf.b_margin:
        pdf.add_page()

    y0 = pdf.get_y()
    # Background
    pdf.set_fill_color(245, 246, 250)
    pdf.set_draw_color(220, 224, 232)
    pdf.rect(pdf.l_margin, y0, page_w, block_h, style="DF")

    # Text — indent 3mm from box edge
    pdf.set_text_color(40, 50, 80)
    pdf.set_xy(pdf.l_margin + 3, y0 + 2)
    for ln in lines:
        # Truncate over-long lines to fit page width — rough char count
        max_chars = int((page_w - 6) / 1.55)
        if len(ln) > max_chars:
            ln = ln[: max_chars - 1] + "…"
        pdf.set_x(pdf.l_margin + 3)
        pdf.cell(page_w - 6, line_h, ln, new_x="LMARGIN", new_y="NEXT")

    pdf.set_text_color(0, 0, 0)
    pdf.set_y(y0 + block_h)
    pdf.ln(2)


# ─── Cover ──────────────────────────────────────────────────────────────────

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
    pdf.cell(content_w, 8, "Backtest & Walkforward Methodology", align="C",
              new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)
    pdf.set_font("DejaVu", "I", 11)
    pdf.set_text_color(100, 100, 100)
    pdf.set_x(pdf.l_margin)
    pdf.cell(content_w, 6,
              "Engine v9 · 15 active swing setups · "
              "Companion to docs/backtest.md",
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
              "Auto-generated via docs/generate_methodology_pdf.py",
              align="C", new_x="LMARGIN", new_y="NEXT")


# ─── Main ───────────────────────────────────────────────────────────────────

def main():
    if not MD_PATH.exists():
        raise SystemExit(f"ERROR: {MD_PATH} not found.")

    md_text = MD_PATH.read_text(encoding="utf-8")
    blocks = _parse_blocks(md_text)

    pdf = MethodologyPDF()
    _render_cover(pdf)
    pdf.add_page()

    for b in blocks:
        t = b["type"]
        if t == "heading":
            if b["level"] == 1:
                continue   # H1 is on the cover
            _render_heading(pdf, b["level"], b["text"])
        elif t == "table":
            _render_table(pdf, b["rows"])
        elif t == "bullet":
            _render_bullet(pdf, b["items"])
        elif t == "paragraph":
            _render_paragraph(pdf, b["text"])
        elif t == "code":
            _render_code(pdf, b["text"])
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
