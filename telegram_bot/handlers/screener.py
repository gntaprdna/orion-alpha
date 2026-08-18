"""telegram_bot.handlers.screener — /fascreen custom FA filter.

Contoh usage:
    /fascreen pe<15 roe>15
    /fascreen pe<20 pb<2 score>60
    /fascreen roe>20 netmargin>10

Filter AND-combined. Field yg didukung: pe, pb, peg, roe, de, netmargin,
currentratio, score, mos (graham margin of safety).
"""
import asyncio
import logging
import re
from datetime import datetime

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.cache import cached_fundamental
from core.config import WATCHLIST_FLAT, WIB
from core.fundamental import analyze_fundamental
from core import saas

from telegram_bot.formatting import esc
from telegram_bot.keyboards import upgrade_keyboard, quick_help_keyboard
from telegram_bot.loading import Loading
from telegram_bot.cooldown_gate import cooldown_gate

logger = logging.getLogger(__name__)


# Field aliases (user-input → dict key di result/fa)
_FIELDS = {
    "pe":            ("fa",   "pe"),
    "pb":            ("fa",   "pb"),
    "peg":           ("fa",   "peg"),
    "roe":           ("fa",   "roe"),
    "de":            ("fa",   "de_ratio"),
    "netmargin":     ("fa",   "net_margin"),
    "currentratio":  ("fa",   "current_ratio"),
    "score":         ("fa",   "score"),
    "mos":           ("meta", "graham_margin"),  # margin of safety %
}

_RE_TOKEN = re.compile(r"^([a-z]+)\s*([<>]=?|=)\s*(-?\d+(?:\.\d+)?)$", re.IGNORECASE)


def _parse_filter_token(tok: str) -> tuple[str, str, float] | None:
    m = _RE_TOKEN.match(tok.strip())
    if not m:
        return None
    field, op, val_str = m.groups()
    field = field.lower()
    try:
        return field, op, float(val_str)
    except ValueError:
        return None


def _apply_op(value, op: str, threshold: float) -> bool:
    if value is None:
        return False
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    return {
        "<":  v < threshold,
        ">":  v > threshold,
        "<=": v <= threshold,
        ">=": v >= threshold,
        "=":  abs(v - threshold) < 1e-6,
    }.get(op, False)


def _get_field(fa_dict: dict, meta: dict, field: str):
    source, key = _FIELDS[field]
    if source == "fa":
        return fa_dict.get(key)
    return meta.get(key)


@cooldown_gate("fascreen")
async def cmd_fascreen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_fascan(uid):
        await update.message.reply_text(
            "🔒 <b>/fascreen</b> tersedia mulai paket <b>Starter</b> (Rp 49.000/bulan).",
            parse_mode=ParseMode.HTML,
            reply_markup=upgrade_keyboard(),
        )
        return

    args = context.args or []
    if not args:
        fields = ", ".join(sorted(_FIELDS.keys()))
        await update.message.reply_text(
            "🔬 <b>FA Custom Screener</b>\n\n"
            "<b>Pakai:</b>\n"
            "<code>/fascreen pe&lt;15 roe&gt;15</code>\n"
            "<code>/fascreen pe&lt;20 pb&lt;2 score&gt;60</code>\n\n"
            f"<b>Field yg bisa dipakai:</b>\n<code>{fields}</code>\n\n"
            "<b>Operator:</b> <code>&lt;</code>, <code>&gt;</code>, "
            "<code>&lt;=</code>, <code>&gt;=</code>, <code>=</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    # Parse filter tokens
    filters = []
    invalid = []
    for tok in args:
        parsed = _parse_filter_token(tok)
        if parsed is None:
            invalid.append(tok)
            continue
        field, op, val = parsed
        if field not in _FIELDS:
            invalid.append(tok)
            continue
        filters.append((field, op, val))

    if invalid:
        await update.message.reply_text(
            f"❌ Filter ga valid: <code>{esc(' '.join(invalid))}</code>\n"
            f"Ketik <code>/fascreen</code> tanpa args untuk lihat field yg tersedia.",
            parse_mode=ParseMode.HTML,
        )
        return

    if not filters:
        return

    # Loading + scan
    async with Loading(
        update,
        f"FA screen {len(WATCHLIST_FLAT)} saham dgn {len(filters)} filter (~20-40s)...",
    ) as msg:
        loop = asyncio.get_event_loop()

        async def _analyze(code):
            try:
                r  = await loop.run_in_executor(None, cached_fundamental, code)
                if not r:
                    return None
                fa = await loop.run_in_executor(None, analyze_fundamental, r)
                return (code, r, fa)
            except Exception:
                return None

        results = await asyncio.gather(*[_analyze(c) for c in WATCHLIST_FLAT])
        results = [x for x in results if x is not None]

        # Apply filters
        matches = []
        for code, r, fa in results:
            ok = True
            for field, op, val in filters:
                v = _get_field(fa, r, field)
                if not _apply_op(v, op, val):
                    ok = False
                    break
            if ok:
                matches.append((code, r, fa))

        matches.sort(key=lambda x: x[2].get("score", 0), reverse=True)
        matches = matches[:15]

        now_str = datetime.now(WIB).strftime("%d %b %Y")
        filter_str = " · ".join(f"{f}{op}{val:g}" for f, op, val in filters)

        lines = [
            f"<b>🔬 FA Custom Screen</b>",
            f"<i>{esc(now_str)} · {len(matches)} match dari {len(results)} saham</i>",
            f"<i>Filter: {esc(filter_str)}</i>",
            "",
        ]

        if not matches:
            lines.append("<i>Ga ada saham yg lolos semua filter. Coba longgarkan threshold.</i>")
        else:
            lines.append("<pre>")
            lines.append(f"{'KODE':<6} {'SCR':>3}  {'PE':>5} {'PB':>4} {'ROE':>4} {'MoS':>4}")
            for code, r, fa in matches:
                score = fa.get("score", 0)
                pe    = r.get("pe")
                pb    = r.get("pb")
                roe   = r.get("roe")
                mos   = r.get("graham_margin")
                pe_s  = f"{pe:.1f}"   if pe  is not None else "-"
                pb_s  = f"{pb:.1f}"   if pb  is not None else "-"
                roe_s = f"{roe:.0f}%" if roe is not None else "-"
                mos_s = f"{mos:.0f}%" if mos is not None else "-"
                lines.append(f"{code:<6} {score:>3}  {pe_s:>5} {pb_s:>4} {roe_s:>4} {mos_s:>4}")
            lines.append("</pre>")

        lines.append("")
        lines.append("<i>⚠️ Bukan rekomendasi investasi. DYOR.</i>")

        await msg.finalize(
            "\n".join(lines),
            parse_mode=ParseMode.HTML,
            reply_markup=quick_help_keyboard(),
        )
