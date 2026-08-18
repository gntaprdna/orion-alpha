"""telegram_bot.handlers.closing_digest — End-of-day setup brief 16:15 WIB.

Distinct dari realtime broadcast:
  - Realtime broadcast    : Starter+/Pro, 15-min scan, 1-per-stock dedup
  - EOD digest (this file): SEMUA user (Free + Starter+ + Pro), 1× per hari
                             di 16:15 WIB. Kurated top setups confirmed pada
                             daily candle close (post-market settle).

Tier differentiation:
  - Free        : Top 3 preview (code + setup + quality + price).
                  Upgrade CTA tampil di bottom.
  - Starter+/Pro: Full top 5 dengan Entry/SL/TP detail.

Job dijadwalkan via JobQueue.run_daily() di telegram_bot/main.py.
"""
import asyncio
import logging
from datetime import datetime, time as dt_time

from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from core import saas
from core.cache import cached_signal
from core.config import WATCHLIST_FLAT, WIB

from telegram_bot.formatting import esc, fmt_rupiah
from telegram_bot.keyboards import upgrade_keyboard

logger = logging.getLogger(__name__)

# Quality threshold sedikit relaxed dari realtime broadcast (65) supaya digest
# capture more setups untuk preview Free user. Daily candle close = strongest
# confirmation, jadi bisa toleransi quality 60+ sebagai "watch list".
CLOSING_MIN_QUALITY = 60


def _is_market_day(now: datetime | None = None) -> bool:
    now = now or datetime.now(WIB)
    return now.weekday() < 5  # Mon-Fri


def _format_setup_full(rank: int, code: str, r: dict, setup: dict) -> list[str]:
    """Full detail line untuk Starter+/Pro user."""
    quality = setup.get("quality", 0)
    setup_type = setup.get("setup_type", "Setup")
    lines = [f"{rank}\\. *{esc(code)}* · {esc(setup_type)} · Q{quality}"]
    price = r.get("price")
    if price:
        # fmt_rupiah/fmt_pct already return MarkdownV2-escaped strings —
        # jangan wrap dengan esc() (double-escape bug).
        lines.append(f"     _Harga: {fmt_rupiah(price)}_")
    sl = r.get("sl"); tp1 = r.get("tp1"); rr = r.get("rr")
    if sl and tp1:
        rr_str = f" · RR {esc(str(rr))}" if rr else ""
        lines.append(
            f"     _SL: {fmt_rupiah(sl)} · TP1: {fmt_rupiah(tp1)}{rr_str}_"
        )
    return lines


def _format_setup_preview(rank: int, code: str, r: dict, setup: dict) -> list[str]:
    """Preview (no SL/TP) untuk Free user."""
    quality = setup.get("quality", 0)
    setup_type = setup.get("setup_type", "Setup")
    price = r.get("price")
    parts = [f"{rank}\\. *{esc(code)}* · {esc(setup_type)} · Q{quality}"]
    if price:
        parts.append(f"     _{fmt_rupiah(price)}_")
    return parts


async def _scan_top_setups(loop) -> list[tuple]:
    """Scan WATCHLIST_FLAT untuk bullish setups quality ≥ threshold.

    Pakai WATCHLIST_FLAT (62 stocks termasuk blue chip) BUKAN
    WATCHLIST_BROADCAST karena Free user terbiasa dengan blue chip seperti
    BBCA/BBRI/TLKM — digest harus include nama yang familiar.
    """
    codes = list(WATCHLIST_FLAT)

    async def analyze(code: str):
        try:
            return code, await loop.run_in_executor(None, cached_signal, code)
        except Exception:
            return code, None

    results = await asyncio.gather(*(analyze(c) for c in codes))

    hits = []
    for code, r in results:
        if r is None:
            continue
        setup = r.get("swing_setup") or {}
        if not setup or setup.get("direction") != "bullish":
            continue
        if setup.get("quality", 0) < CLOSING_MIN_QUALITY:
            continue
        hits.append((code, r, setup))

    hits.sort(key=lambda x: x[2].get("quality", 0), reverse=True)
    return hits


async def closing_digest_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """16:15 WIB daily — top 5 setup digest ke semua user aktif.

    Free       → top 3 preview + upgrade CTA
    Starter+   → top 5 full detail
    Pro        → top 5 full detail (sama dengan Starter — differentiator
                 Pro adalah backtest tools, bukan digest content)
    """
    if not _is_market_day():
        return

    today = datetime.now(WIB).strftime("%Y-%m-%d")
    bot = context.bot
    loop = asyncio.get_event_loop()

    try:
        hits = await _scan_top_setups(loop)
    except Exception as e:
        logger.error(f"[CLOSING_DIGEST] scan failed: {e}")
        return

    top_5 = hits[:5]

    if not top_5:
        logger.info(f"[CLOSING_DIGEST] {today} — no qualifying setups, skip")
        return

    # Build full message untuk Starter+/Pro
    full_lines = [
        f"🌆 *Closing Setup Brief — {esc(today)}*",
        f"_Top {len(top_5)} setup confirmed pada daily candle close_",
        "",
    ]
    for i, (code, r, setup) in enumerate(top_5, 1):
        full_lines.extend(_format_setup_full(i, code, r, setup))
        full_lines.append("")
    full_lines.append(
        f"_Trade ide buat besok 08:45 opening · {len(hits)} setup quality ≥{CLOSING_MIN_QUALITY} hari ini_"
    )
    full_msg = "\n".join(full_lines)

    # Build preview untuk Free user (top 3 + upgrade CTA)
    preview_lines = [
        f"🌆 *Closing Brief — {esc(today)}*",
        f"_Top 3 setup hari ini \\(dari {len(hits)} kualifikasi\\)_",
        "",
    ]
    for i, (code, r, setup) in enumerate(top_5[:3], 1):
        preview_lines.extend(_format_setup_preview(i, code, r, setup))
    preview_lines.extend([
        "",
        "_⭐ Upgrade *Starter* \\(Rp 49rb/bln\\) untuk:_",
        "_• Full detail Entry/SL/TP_",
        "_• Realtime swing alert 15\\-menit_",
        "_• /signal unlimited \\(vs 3×/hari Free\\)_",
        "_• /alert dan /watchlist personal_",
    ])
    preview_msg = "\n".join(preview_lines)

    # Broadcast ke semua user
    try:
        all_users = saas.get_all_users()
    except Exception as e:
        logger.error(f"[CLOSING_DIGEST] fetch users failed: {e}")
        return

    sent_full = sent_preview = failed = 0
    for u in all_users:
        u_id = u.get("user_id")
        if not u_id:
            continue
        # Determine effective plan (handle expired Starter/Pro → fallback Free)
        plan = u.get("plan", "free")
        expire = u.get("expire_date")
        if plan != "free" and expire and expire < today:
            plan = "free"  # treat expired sebagai free

        try:
            if plan == "free":
                await bot.send_message(
                    chat_id=u_id, text=preview_msg,
                    parse_mode=ParseMode.MARKDOWN_V2,
                    reply_markup=upgrade_keyboard(),
                )
                sent_preview += 1
            else:
                await bot.send_message(
                    chat_id=u_id, text=full_msg,
                    parse_mode=ParseMode.MARKDOWN_V2,
                )
                sent_full += 1
            await asyncio.sleep(0.05)  # Telegram rate limit (30 msg/sec ke chat berbeda)
        except TelegramError as e:
            logger.warning(f"[CLOSING_DIGEST] send to {u_id} failed: {e}")
            failed += 1
        except Exception as e:
            logger.error(f"[CLOSING_DIGEST] send to {u_id} error: {e}")
            failed += 1

    logger.info(
        f"[CLOSING_DIGEST] {today} — full: {sent_full}, "
        f"preview: {sent_preview}, failed: {failed}"
    )


# Manual trigger command — owner only, untuk testing job tanpa nunggu 16:15.
async def cmd_closing_test(update, context: ContextTypes.DEFAULT_TYPE):
    """Owner-only: trigger closing digest job manual untuk testing."""
    user = update.effective_user
    if not user:
        return
    import os
    owner_id = int(os.getenv("OWNER_TELEGRAM_ID", "0") or "0")
    if user.id != owner_id:
        await update.message.reply_text("🔒 Owner only.")
        return

    await update.message.reply_text("🔄 Running closing digest job...")
    await closing_digest_job(context)
    await update.message.reply_text("✅ Done. Check log untuk hasil.")
