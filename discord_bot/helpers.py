"""
discord_bot.helpers — ASCII bars, formatters, progress helpers.

Small pure-functions shared by embeds and cogs. No Discord dependency.
"""


def _trunc(text: str, n: int = 1024) -> str:
    """Truncate embed field value agar tidak melebihi batas Discord (1024 char)."""
    if len(text) <= n:
        return text
    return text[:n - 3] + "…"


def _bar(val, total=100, width=8) -> str:
    """Compact ASCII progress bar. val=75 → '██████░░'"""
    filled = round(max(0, min(val, total)) / total * width)
    return "█" * filled + "░" * (width - filled)


def score_bar(score) -> str:
    icon = "🟢" if score >= 65 else "🟡" if score >= 45 else "🔴"
    return f"{icon} `{_bar(score)}` **{score:.0f}**  {score_label(score)}"


def score_label(score) -> str:
    if score >= 75:
        return "Sangat Kuat"
    if score >= 60:
        return "Kuat"
    if score >= 50:
        return "Sedang"
    if score >= 40:
        return "Lemah"
    return "Sangat Lemah"


def confluence_bar(c, total=12) -> str:
    icon = "🟢" if c >= 8 else "🟡" if c >= 5 else "🔴"
    label = "Kuat" if c >= 8 else "Sedang" if c >= 5 else "Lemah"
    return f"{icon} **{c}/{total}**  {label}"


def risk_bar(risk_score) -> str:
    if risk_score <= 25:
        icon, label = "🟢", "Rendah"
    elif risk_score <= 45:
        icon, label = "🟡", "Sedang"
    elif risk_score <= 65:
        icon, label = "🟠", "Tinggi"
    else:
        icon, label = "🔴", "Sangat Tinggi"
    return f"{icon} `{_bar(risk_score)}` {risk_score}/100  {label}"


def _fmt_rupiah_short(val):
    """Format Rupiah singkat: jt / M / T."""
    sign = "+" if val > 0 else ""
    av = abs(val)
    if av >= 1e12:
        return f"{sign}{val / 1e12:.1f}T"
    if av >= 1e9:
        return f"{sign}{val / 1e9:.1f}M"
    if av >= 1e6:
        return f"{sign}{val / 1e6:.1f}jt"
    return f"{sign}{val:,.0f}"


def _pct(v):
    return f"{v*100:.1f}%" if v is not None else "N/A"


def _x(v):
    return f"{v:.2f}x" if v is not None else "N/A"


def _rp(v):
    return f"Rp {v:,.0f}" if v is not None else "N/A"


def _rp_b(v):
    """Rupiah dalam miliar."""
    return f"Rp {v/1e9:,.1f}M" if v is not None else "N/A"
