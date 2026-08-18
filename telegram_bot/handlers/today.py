"""telegram_bot.handlers.today — /today digest.

One command, one screen, top 5 setup aktif di watchlist user (default +
personal). Buat pemula yang belum tahu mau scan apa, ini entry point natural.
"""
import asyncio
import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import saas
from core import watchlist as wl
from core.cache import cached_signal
from core.config import WATCHLIST_FLAT

from telegram_bot.formatting import esc, fmt_rupiah
from telegram_bot.keyboards import signal_keyboard

logger = logging.getLogger(__name__)


def _direction_emoji(direction: str) -> str:
    return "🟢" if direction == "bullish" else ("🔴" if direction == "bearish" else "⚪")


async def cmd_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Top 5 setup aktif. Free: scan default watchlist. Starter+: + personal."""
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    # Universe: Free pakai default; Starter+ tambah personal watchlist
    if saas.can_use_watchlist(uid):
        codes = wl.get_effective_codes(uid)
        personal_n = wl.count_codes(uid)
        universe_label = f"{len(codes)} saham (62 default + {personal_n} personal)"
    else:
        codes = list(WATCHLIST_FLAT)
        universe_label = f"{len(codes)} saham (default watchlist)"

    await update.message.chat.send_action("typing")
    info = await update.message.reply_text(
        f"🌅 Cari setup aktif di {esc(universe_label)}\\.\\.\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    loop = asyncio.get_event_loop()

    async def analyze(code: str):
        try:
            return code, await loop.run_in_executor(None, cached_signal, code)
        except Exception:
            return code, None

    results = await asyncio.gather(*(analyze(c) for c in codes))

    # Filter: punya swing_setup berkualitas, bullish-only (long-only bot)
    hits = []
    for code, r in results:
        if r is None:
            continue
        setup = r.get("swing_setup") or {}
        if not setup:
            continue
        if setup.get("direction") != "bullish":
            continue
        if setup.get("quality", 0) < 60:
            continue
        hits.append((code, r, setup))

    hits.sort(key=lambda x: x[2].get("quality", 0), reverse=True)
    hits = hits[:5]

    if not hits:
        await info.edit_text(
            f"😴 Belum ada setup aktif kualitas ≥60 di {esc(universe_label)}\\.\n\n"
            "Coba lagi sore hari, atau pakai `/scan` untuk scan per\\-sektor\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    lines = [f"🌅 *Top {len(hits)} Setup Hari Ini*", f"_{esc(universe_label)}_", ""]
    for i, (code, r, setup) in enumerate(hits, 1):
        emoji = _direction_emoji(setup.get("direction", ""))
        stype = setup.get("setup_type", "Setup")
        q = setup.get("quality", 0)
        price = r.get("price")
        sl = r.get("sl"); tp1 = r.get("tp1"); rr = r.get("rr")

        lines.append(f"{i}\\. {emoji} *{esc(code)}* · {esc(stype)} · Q{q}")
        if price:
            # fmt_rupiah() already returns MarkdownV2-escaped string —
            # JANGAN wrap dengan esc() lagi (double-escape bug).
            lines.append(f"     _Price: {fmt_rupiah(price)}_")
        if sl and tp1:
            rr_part = f" · RR {esc(str(rr))}" if rr else ""
            lines.append(
                f"     _SL: {fmt_rupiah(sl)} · TP1: {fmt_rupiah(tp1)}{rr_part}_"
            )
        lines.append("")

    # Escape underscore di /signal_KODE supaya italic span ketutup benar.
    # Pre-fix: `/signal_KODE` punya unescaped `_` yang break italic span,
    # menyebabkan Telegram BadRequest "can't find end of italic entity".
    lines.append("_💡 Tap /signal\\_KODE untuk detail · /chart\\_KODE untuk grafik_")
    msg = "\n".join(lines)

    # Top hit dapet keyboard signal — tap-friendly buat user pemula
    top_code, top_r, top_setup = hits[0]
    _sl = top_r.get("sl") if top_setup.get("direction") == "bullish" else None
    _tp1 = top_r.get("tp1") if top_setup.get("direction") == "bullish" else None

    await info.edit_text(
        msg, parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(top_code, sl=_sl, tp1=_tp1),
    )
