"""core.share_card — Generate PNG share card dari signal data.

Output: 1080×1350 PNG (Instagram 4:5) cocok buat share ke Threads, IG Story,
Twitter, atau grup Telegram/WA.

Dua tema: `dark` (default, premium feel) dan `light` (kontras clean).
User toggle via `/prefs set share_theme dark|light`.
"""
import io
import logging
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from core.config import WIB

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# THEMES
# ═══════════════════════════════════════════════════════════════════════════════

_THEME_DARK = {
    "bg":          "#0a0a0a",
    "panel":       "#171717",
    "border":      "#262626",
    "text":        "#fafafa",
    "text_dim":    "#a3a3a3",
    "text_mut":    "#737373",
    "green":       "#10b981",
    "green_bg":    "#064e3b",
    "red":         "#ef4444",
    "red_bg":      "#450a0a",
    "blue":        "#3b82f6",
    "blue_bg":     "#1e3a8a",
    "purple":      "#a855f7",
    "amber":       "#f59e0b",
    "amber_bg":    "#451a03",
    "logo_bg":     "#3b82f6",
    "logo_fg":     "#ffffff",
}

_THEME_LIGHT = {
    "bg":          "#ffffff",
    "panel":       "#f8fafc",
    "border":      "#e2e8f0",
    "text":        "#0f172a",
    "text_dim":    "#475569",
    "text_mut":    "#94a3b8",
    # Match full chart palette (TradingView-style teal-green bull)
    "green":       "#089981",   # chart BULL_BODY/EDGE
    "green_bg":    "#d1fae5",   # subtle teal tint
    "red":         "#dc2626",
    "red_bg":      "#fee2e2",
    "blue":        "#2563eb",   # chart entry/blue accent
    "blue_bg":     "#dbeafe",
    "purple":      "#7c3aed",
    "amber":       "#d97706",
    "amber_bg":    "#fef3c7",
    "logo_bg":     "#089981",   # logo pakai teal (brand konsisten)
    "logo_fg":     "#ffffff",
}

_THEMES = {"dark": _THEME_DARK, "light": _THEME_LIGHT}


# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def _rp(n: float, decimals: int = 0) -> str:
    try:
        return f"{n:,.{decimals}f}".replace(",", ".")
    except Exception:
        return "—"


def _fmt_pct(pct: float) -> str:
    if pct is None:
        return "—"
    sign = "+" if pct >= 0 else "−"  # minus sign looks cleaner than hyphen
    return f"{sign}{abs(pct):.2f}%"


def _sig_style(signal: str, theme: dict) -> tuple[str, str]:
    """Return (color, bg) untuk signal label."""
    s = (signal or "").upper()
    if "STRONG BUY" in s or s == "BUY":
        return theme["green"], theme["green_bg"]
    if "STRONG SELL" in s or s == "SELL":
        return theme["red"], theme["red_bg"]
    return theme["text_dim"], theme["panel"]


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def generate_share_card(r: dict, bot_handle: str = "", theme: str = "dark") -> bytes:
    """Generate PNG 1080×1350 dari signal dict.

    Args:
        r: Signal dict dari generate_signal / cached_signal
        bot_handle: Telegram bot username (tanpa @) untuk footer
        theme: "dark" atau "light" (invalid → fallback "dark")
    """
    T = _THEMES.get(theme, _THEME_LIGHT)

    # ── Extract data ──────────────────────────────────────────────────────────
    code       = r.get("code", "—")
    price      = r.get("price") or 0
    signal     = r.get("signal", "NETRAL")
    score      = r.get("score") or 0
    confluence = r.get("confluence") or 0
    pct_chg    = r.get("pct_chg") or r.get("change_pct") or 0

    entry      = r.get("best_entry") or r.get("entry") or price
    entry_hi   = r.get("best_entry_hi")
    sl         = r.get("sl")
    tp1        = r.get("tp1")
    tp2        = r.get("tp2")
    rr         = r.get("rr")

    sw         = r.get("swing_setup") or {}
    setup_name = sw.get("setup_type", "").replace("_", " ").title() if sw else ""
    setup_q    = sw.get("quality", 0) if sw else 0

    sig_color, sig_bg = _sig_style(signal, T)

    # ── Figure 1080×1350 @ 100 DPI ────────────────────────────────────────────
    W, H = 10.8, 13.5
    fig = plt.figure(figsize=(W, H), facecolor=T["bg"])
    ax  = fig.add_subplot(111)
    ax.set_xlim(0, 10.8)
    ax.set_ylim(0, 13.5)
    ax.axis("off")
    ax.set_facecolor(T["bg"])

    # ── Header — minimal logo + timestamp ─────────────────────────────────────
    # Logo: colored rounded square with "O"
    ax.add_patch(mpatches.FancyBboxPatch(
        (0.55, 12.68), 0.55, 0.55,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        facecolor=T["logo_bg"], edgecolor="none",
    ))
    ax.text(0.825, 12.955, "O", fontsize=22, fontweight="bold",
            color=T["logo_fg"], ha="center", va="center")
    ax.text(1.3, 12.955, "ORION", fontsize=22, fontweight="bold",
            color=T["text"], ha="left", va="center")

    now_str = datetime.now(WIB).strftime("%d %b · %H:%M")
    ax.text(10.25, 12.955, now_str, fontsize=12, color=T["text_mut"],
            ha="right", va="center")

    # Subtle divider below header (thinner biar cleaner)
    ax.plot([0.6, 10.2], [12.35, 12.35], color=T["border"], linewidth=0.6)

    # ── Hero: Ticker + Price ──────────────────────────────────────────────────
    ax.text(5.4, 11.35, code, fontsize=80, fontweight="bold",
            color=T["text"], ha="center", va="center")

    ax.text(5.4, 10.05, f"Rp {_rp(price)}", fontsize=44, fontweight="bold",
            color=T["text"], ha="center", va="center")

    # Change arrow + %
    chg_color = T["green"] if pct_chg >= 0 else T["red"]
    chg_arrow = "▲" if pct_chg >= 0 else "▼"
    ax.text(5.4, 9.35, f"{chg_arrow}  {_fmt_pct(pct_chg)}", fontsize=20,
            fontweight="bold", color=chg_color, ha="center", va="center")

    # ── Signal pill ───────────────────────────────────────────────────────────
    # Estimate text width rough — center pill
    pill_w = max(3.6, 0.16 * len(signal) + 2.0)
    pill_x = (10.8 - pill_w) / 2
    ax.add_patch(FancyBboxPatch(
        (pill_x, 8.40), pill_w, 0.75,
        boxstyle="round,pad=0.02,rounding_size=0.35",
        facecolor=sig_bg, edgecolor=sig_color, linewidth=1.5,
    ))
    ax.text(5.4, 8.78, signal, fontsize=22, fontweight="bold",
            color=sig_color, ha="center", va="center")

    # Score line
    ax.text(5.4, 7.80, f"Score {int(score)}/100  ·  {confluence}/12 konfluensi",
            fontsize=13, color=T["text_dim"], ha="center", va="center")

    # ── Divider (thinner, subtle) ──
    ax.plot([1.0, 9.8], [7.25, 7.25], color=T["border"], linewidth=0.6)

    # ── Level Trading table (monospace alignment) ─────────────────────────────
    LEVEL_X_LABEL = 1.2    # label column
    LEVEL_X_VAL   = 6.8    # value column (right-aligned)
    LEVEL_X_PCT   = 9.6    # pct column (right-aligned)
    y = 6.75
    row_h = 0.58

    def _row(label: str, val: str, pct: str = "", color: str = T["text"]):
        nonlocal y
        ax.text(LEVEL_X_LABEL, y, label, fontsize=15,
                color=T["text_dim"], ha="left", va="center",
                family="monospace")
        ax.text(LEVEL_X_VAL, y, val, fontsize=17, fontweight="bold",
                color=color, ha="right", va="center",
                family="monospace")
        if pct:
            ax.text(LEVEL_X_PCT, y, pct, fontsize=14, fontweight="bold",
                    color=color, ha="right", va="center",
                    family="monospace")
        y -= row_h

    if entry_hi and entry_hi > entry:
        entry_str = f"{_rp(entry)} – {_rp(entry_hi)}"
    else:
        entry_str = _rp(entry)
    _row("Entry",       entry_str, color=T["blue"])

    if sl:
        sl_pct = (sl - price) / price * 100 if price else 0
        _row("Stop Loss", _rp(sl),  pct=_fmt_pct(sl_pct), color=T["red"])
    if tp1:
        tp1_pct = (tp1 - price) / price * 100 if price else 0
        _row("Target 1", _rp(tp1), pct=_fmt_pct(tp1_pct), color=T["green"])
    if tp2:
        tp2_pct = (tp2 - price) / price * 100 if price else 0
        _row("Target 2", _rp(tp2), pct=_fmt_pct(tp2_pct), color=T["green"])
    if rr:
        _row("Risk : Reward", f"1 : {rr}", color=T["purple"])

    # ── Setup strip (opsional) ────────────────────────────────────────────────
    if setup_name and setup_q > 0:
        y -= 0.2
        ax.plot([1.0, 9.8], [y, y], color=T["border"], linewidth=0.6)
        y -= 0.6

        q_color = (T["green"] if setup_q >= 75
                   else T["amber"] if setup_q >= 60
                   else T["text_dim"])
        q_bg    = (T["green_bg"] if setup_q >= 75
                   else T["amber_bg"] if setup_q >= 60
                   else T["panel"])

        ax.add_patch(FancyBboxPatch(
            (0.6, y - 0.32), 9.6, 0.75,
            boxstyle="round,pad=0.02,rounding_size=0.15",
            facecolor=q_bg, edgecolor=q_color, linewidth=0.8,
        ))
        ax.add_patch(mpatches.Circle((1.05, y + 0.05), 0.14,
                                      facecolor=q_color, edgecolor="none"))
        ax.text(1.45, y + 0.05, setup_name.upper(), fontsize=15,
                fontweight="bold", color=T["text"], ha="left", va="center")
        ax.text(9.85, y + 0.05, f"Q {setup_q}/100", fontsize=13,
                fontweight="bold", color=q_color, ha="right", va="center")

    # ── Footer ────────────────────────────────────────────────────────────────
    # Thin divider (subtle)
    ax.plot([2.5, 8.3], [1.55, 1.55], color=T["border"], linewidth=0.5)

    ax.text(5.4, 1.15, "Bukan rekomendasi · DYOR",
            fontsize=11, color=T["text_mut"], ha="center", va="center",
            style="italic")

    footer_text = f"t.me/{bot_handle}" if bot_handle else "Orion Alpha"
    ax.text(5.4, 0.6, footer_text, fontsize=13, fontweight="bold",
            color=T["blue"], ha="center", va="center")

    # ── Export ────────────────────────────────────────────────────────────────
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, bbox_inches="tight",
                facecolor=T["bg"], edgecolor="none", pad_inches=0.15)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()
