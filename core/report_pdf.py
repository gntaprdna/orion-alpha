"""core.report_pdf — render an AI research response into a clean PDF report.

Input is the agent's reply (HTML-ish: <b>/<i>/<code> tags, emoji section
headers, bullet lines). We normalize HTML → markdown-ish, parse into blocks
(heading / bullet / paragraph) and render with fpdf2 + DejaVu (unicode-safe,
handles Indonesian text + emoji glyphs). Returns PDF bytes.

Font: DejaVu Sans. Sourced from matplotlib's bundled copy (always present —
matplotlib is a hard dep) so it works on slim Docker images that lack system
fonts, with a system-path fallback.
"""
from __future__ import annotations

import io
import logging
import os
import re
from datetime import datetime
from functools import lru_cache

from fpdf import FPDF
from fpdf.enums import XPos, YPos

from core.config import WIB

logger = logging.getLogger(__name__)

NAVY = (20, 30, 60)
GREY = (120, 120, 120)
RULE = (200, 200, 200)


@lru_cache(maxsize=1)
def _font_paths() -> tuple[str, str] | None:
    """(regular, bold) DejaVu TTF paths, or None if unavailable."""
    candidates = []
    try:
        import matplotlib
        ttf = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
        candidates.append((os.path.join(ttf, "DejaVuSans.ttf"),
                           os.path.join(ttf, "DejaVuSans-Bold.ttf")))
    except Exception:
        pass
    candidates.append(("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
    for reg, bold in candidates:
        if os.path.exists(reg) and os.path.exists(bold):
            return reg, bold
    return None


# ── HTML → markdown-ish normalization ─────────────────────────────────────────
_ENTITIES = [("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"),
             ("&quot;", '"'), ("&#39;", "'"), ("&nbsp;", " ")]

# Decorative emoji/pictographs not in DejaVu (would render as boxes). Arrows
# (U+2190–21FF) and math symbols are deliberately kept — DejaVu has those.
_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000026FF\U00002700-\U000027BF\U0000FE00-\U0000FE0F]+",
    flags=re.UNICODE,
)


def _normalize(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:strong|b)>", "**", text, flags=re.I)
    text = re.sub(r"</?(?:em|i)>", "_", text, flags=re.I)
    text = re.sub(r"</?code>", "`", text, flags=re.I)
    text = re.sub(r"<a\s+href=[\"']?([^\"'>]+)[\"']?>(.*?)</a>", r"\2 (\1)", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)  # strip any remaining tags
    for a, b in _ENTITIES:
        text = text.replace(a, b)
    text = _EMOJI_RE.sub("", text)
    # tidy per-line whitespace left by stripped emoji
    text = "\n".join(re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in text.splitlines())
    return text


_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITAL_RE = re.compile(r"(?<!\w)_(.+?)_(?!\w)")
_CODE_RE = re.compile(r"`([^`]+)`")
# A line that is essentially one bold span (optionally led by an emoji/symbol) → heading
_HEADING_RE = re.compile(r"^[^\w*]*\*\*(.+?)\*\*[:\s]*$")
_MD_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$")


def _parse_blocks(text: str) -> list[dict]:
    blocks: list[dict] = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        m = _MD_HEADING_RE.match(line.strip())
        if m:
            blocks.append({"t": "h", "text": m.group(2)})
            continue
        m = _HEADING_RE.match(line.strip())
        if m and len(line.strip()) < 70:
            # keep leading emoji prefix for flavor
            prefix = line.strip()[: line.strip().find("**")].strip()
            blocks.append({"t": "h", "text": (f"{prefix} " if prefix else "") + m.group(1)})
            continue
        stripped = line.lstrip()
        if stripped[:2] in ("- ", "* ", "• ") or stripped[:1] == "•":
            item = stripped.lstrip("-*• ").strip()
            if blocks and blocks[-1]["t"] == "ul":
                blocks[-1]["items"].append(item)
            else:
                blocks.append({"t": "ul", "items": [item]})
            continue
        blocks.append({"t": "p", "text": line.strip()})
    return blocks


class _PDF(FPDF):
    title_text = ""
    subtitle_text = ""

    def header(self):
        self.set_font("DejaVu", "B", 9)
        self.set_text_color(*GREY)
        half = self.epw / 2
        self.cell(half, 6, "ORION ALPHA  ·  Equity Research", align="L")
        self.cell(half, 6, datetime.now(WIB).strftime("%d %b %Y · %H:%M WIB"),
                  align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.ln(1)
        self.set_draw_color(*RULE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-15)
        self.set_draw_color(*RULE)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(1)
        self.set_font("DejaVu", "I", 7)
        self.set_text_color(*GREY)
        self.cell(self.epw * 0.75, 5, "Bukan rekomendasi investasi — DYOR. Data delayed ~15 min.",
                  align="L")
        self.cell(self.epw * 0.25, 5, f"Hal. {self.page_no()}",
                  align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _write_inline(pdf: FPDF, text: str, size: float):
    """Render a line honoring **bold** / _italic_ / `code` inline spans."""
    text = _CODE_RE.sub(r"\1", text)
    segments: list[tuple[str, str]] = []
    pos = 0
    for m in _BOLD_RE.finditer(text):
        if m.start() > pos:
            segments.append(("", text[pos:m.start()]))
        segments.append(("B", m.group(1)))
        pos = m.end()
    if pos < len(text):
        segments.append(("", text[pos:]))
    expanded: list[tuple[str, str]] = []
    for style, seg in segments:
        if style == "":
            p = 0
            for m in _ITAL_RE.finditer(seg):
                if m.start() > p:
                    expanded.append(("", seg[p:m.start()]))
                expanded.append(("I", m.group(1)))
                p = m.end()
            if p < len(seg):
                expanded.append(("", seg[p:]))
        else:
            expanded.append((style, seg))
    for style, seg in expanded:
        if not seg:
            continue
        pdf.set_font("DejaVu", style, size)
        pdf.set_text_color(0, 0, 0)
        pdf.write(5.6, seg)
    pdf.ln(6.5)


def _render_blocks(pdf: FPDF, body: str):
    """Render one response body (HTML/markdown-ish) into the current pdf."""
    for blk in _parse_blocks(_normalize(body)):
        if blk["t"] == "h":
            pdf.ln(2)
            pdf.set_font("DejaVu", "B", 13)
            pdf.set_text_color(*NAVY)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(0, 7, _BOLD_RE.sub(r"\1", blk["text"]),
                           new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1)
        elif blk["t"] == "ul":
            for item in blk["items"]:
                pdf.set_x(pdf.l_margin + 4)
                pdf.set_font("DejaVu", "", 10.5)
                pdf.set_text_color(0, 0, 0)
                pdf.write(5.6, "•  ")
                _write_inline(pdf, item, 10.5)
        else:
            _write_inline(pdf, blk["text"], 10.5)


def render_report(title: str, sections, subtitle: str = "") -> bytes:
    """Render AI research response(s) into clean PDF bytes.

    sections: list of (section_header_or_None, body). A None/empty header skips
    the per-section heading (single-report look); a non-empty header renders a
    prominent ruled section title (multi-response digest look).
    """
    fonts = _font_paths()
    if fonts is None:
        raise RuntimeError("DejaVu font tidak ditemukan — tidak bisa render PDF unicode-safe")
    reg, bold = fonts

    pdf = _PDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 14, 18)
    pdf.add_font("DejaVu", "", reg)
    pdf.add_font("DejaVu", "B", bold)
    pdf.add_font("DejaVu", "I", reg)  # no oblique bundled — reuse regular
    pdf.add_page()

    # Title block
    pdf.set_font("DejaVu", "B", 19)
    pdf.set_text_color(*NAVY)
    pdf.set_x(pdf.l_margin)
    pdf.multi_cell(0, 9, title, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    if subtitle:
        pdf.set_font("DejaVu", "I", 10)
        pdf.set_text_color(*GREY)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 6, subtitle, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(3)

    for idx, (sec_header, body) in enumerate(sections):
        if sec_header:
            if idx > 0:
                pdf.ln(5)
            pdf.set_draw_color(*RULE)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(2)
            pdf.set_font("DejaVu", "B", 15)
            pdf.set_text_color(*NAVY)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(0, 8, sec_header, new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(1)
        _render_blocks(pdf, body)

    out = pdf.output()  # fpdf2 returns bytearray
    return bytes(out)
