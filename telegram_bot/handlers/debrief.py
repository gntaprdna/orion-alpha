"""telegram_bot.handlers.debrief — /debrief: stats trade history personal.

Query portfolio.db closed positions, hitung win rate, avg R:R, best/worst,
breakdown per kode. Owner-only (portfolio data personal).
"""
import logging
from collections import defaultdict

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.portfolio import get_closed_positions, get_open_positions, calc_pnl
from core.data import get_price
from telegram_bot.config import OWNER_TELEGRAM_ID

logger = logging.getLogger(__name__)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return user is not None and OWNER_TELEGRAM_ID > 0 and user.id == OWNER_TELEGRAM_ID


def _pnl_closed(pos: dict) -> tuple[float, float]:
    """Return (net_pnl_rp, net_pct_pnl) setelah fee — pakai calc_pnl core."""
    exit_ = pos.get("exit_price") or pos["entry_price"]
    pnl = calc_pnl(pos, exit_)
    return pnl["raw_pnl"], pnl["pct_pnl"]


def _compute_stats(closed: list[dict]) -> dict:
    if not closed:
        return {}

    wins   = [p for p in closed if (p.get("exit_price") or 0) > p["entry_price"]]
    losses = [p for p in closed if (p.get("exit_price") or 0) < p["entry_price"]]
    even   = [p for p in closed if (p.get("exit_price") or 0) == p["entry_price"]]

    pnls_rp  = [_pnl_closed(p)[0] for p in closed]
    pnls_pct = [_pnl_closed(p)[1] for p in closed]

    win_pcts  = [_pnl_closed(p)[1] for p in wins]
    loss_pcts = [_pnl_closed(p)[1] for p in losses]

    total_win_rp  = sum(_pnl_closed(p)[0] for p in wins)
    total_loss_rp = sum(_pnl_closed(p)[0] for p in losses)  # negatif
    profit_factor = abs(total_win_rp / total_loss_rp) if total_loss_rp else None

    best  = max(closed, key=lambda p: _pnl_closed(p)[1])
    worst = min(closed, key=lambda p: _pnl_closed(p)[1])

    return {
        "total":        len(closed),
        "wins":         len(wins),
        "losses":       len(losses),
        "even":         len(even),
        "win_rate":     len(wins) / len(closed) * 100,
        "avg_pnl_pct":  sum(pnls_pct) / len(pnls_pct),
        "total_pnl_rp": sum(pnls_rp),
        "avg_win_pct":  sum(win_pcts) / len(win_pcts) if win_pcts else 0,
        "avg_loss_pct": sum(loss_pcts) / len(loss_pcts) if loss_pcts else 0,
        "profit_factor": profit_factor,
        "best":         best,
        "worst":        worst,
    }


def _per_code_stats(closed: list[dict]) -> list[dict]:
    by_code: dict[str, list] = defaultdict(list)
    for p in closed:
        by_code[p["code"]].append(p)

    rows = []
    for code, plist in by_code.items():
        wins = sum(1 for p in plist if (p.get("exit_price") or 0) > p["entry_price"])
        pnl_rp = sum(_pnl_closed(p)[0] for p in plist)
        rows.append({
            "code":     code,
            "trades":   len(plist),
            "wins":     wins,
            "win_rate": wins / len(plist) * 100,
            "pnl_rp":   pnl_rp,
        })
    # Sort by abs pnl desc
    rows.sort(key=lambda r: r["pnl_rp"], reverse=True)
    return rows


def _rp(n: float) -> str:
    sign = "-" if n < 0 else ""
    return f"{sign}Rp {abs(n):,.0f}"


def _format_stats(stats: dict, per_code: list[dict], open_positions: list[dict]) -> str:
    lines = ["📊 <b>Trade Debrief</b>",
             "<i>Semua angka = net setelah fee beli/jual.</i>\n"]

    # Overall
    total    = stats["total"]
    wins     = stats["wins"]
    losses   = stats["losses"]
    wr       = stats["win_rate"]
    avg_pct  = stats["avg_pnl_pct"]
    tot_rp   = stats["total_pnl_rp"]
    avg_w    = stats["avg_win_pct"]
    avg_l    = stats["avg_loss_pct"]
    pf       = stats["profit_factor"]

    lines.append(f"<b>Overall ({total} trade selesai)</b>")
    lines.append(
        f"<pre>"
        f"Win / Loss : {wins}W / {losses}L ({wr:.1f}% WR)\n"
        f"Total P&amp;L : {_rp(tot_rp)}\n"
        f"Avg P&amp;L   : {avg_pct:+.2f}%\n"
        f"Avg Win    : {avg_w:+.2f}%\n"
        f"Avg Loss   : {avg_l:+.2f}%\n"
        f"Profit Fac : {pf:.2f}" if pf is not None else
        f"Profit Fac : ∞ (no loss)"
    )
    lines[-1] += "</pre>"

    # Best / worst
    best  = stats["best"]
    worst = stats["worst"]
    best_pct  = _pnl_closed(best)[1]
    worst_pct = _pnl_closed(worst)[1]
    lines.append(f"🏆 <b>Best:</b>  {best['code']} {best_pct:+.2f}% ({_rp(_pnl_closed(best)[0])})")
    lines.append(f"💀 <b>Worst:</b> {worst['code']} {worst_pct:+.2f}% ({_rp(_pnl_closed(worst)[0])})")

    # Per-code top 5
    if per_code:
        lines.append("\n<b>Top kode (by P&amp;L)</b>")
        top5 = per_code[:5]
        rows = ["<pre>"]
        rows.append(f"{'KODE':<6} {'N':>2} {'WR':>5}  {'P&L':>14}")
        for r in top5:
            rows.append(
                f"{r['code']:<6} {r['trades']:>2} {r['win_rate']:>4.0f}%  {_rp(r['pnl_rp']):>14}"
            )
        rows.append("</pre>")
        lines.append("\n".join(rows))

    # Open positions summary
    if open_positions:
        lines.append(f"\n📂 <b>{len(open_positions)} posisi open</b> — cek /portfolio")

    lines.append("\n<i>Data dari /portfolio. Edukasi, bukan rekomendasi.</i>")
    return "\n".join(lines)


async def cmd_debrief(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update):
        await update.message.reply_text(
            "🔒 <b>/debrief</b> owner-only (pakai data /portfolio personal).",
            parse_mode=ParseMode.HTML,
        )
        return

    closed = get_closed_positions(limit=500)
    open_  = get_open_positions()

    if not closed:
        await update.message.reply_text(
            "📊 <b>Trade Debrief</b>\n\n"
            "<i>Belum ada posisi yg sudah ditutup.</i>\n\n"
            "Catat posisi via /portfolio, lalu tutup posisi pakai chat Portfolio AI:\n"
            "<code>tutup posisi BBCA di 9700</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    stats    = _compute_stats(closed)
    per_code = _per_code_stats(closed)
    text     = _format_stats(stats, per_code, open_)

    await update.message.reply_text(text, parse_mode=ParseMode.HTML)
