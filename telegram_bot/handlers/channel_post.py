"""telegram_bot.handlers.channel_post — Auto-post ke channel Telegram.

Marketing top-of-funnel: post ringkasan setup ke channel publik 2× sehari supaya
follower lihat "ada engine kerja" → DM bot → free trial → upgrade.

Format: deterministic templating (no AI). Pakai HTML mode (cuma `<`, `>`, `&`
yang perlu escape via html.escape, jauh lebih simple dari MarkdownV2).

Differentiation dari closing_digest (DM blast):
  - DM digest: ke semua user, full Entry/SL/TP buat Starter+, top 5
  - Channel  : public-facing teaser, top 3, NO Entry/SL/TP (premium incentive),
               CTA deep-link ke /signal yang deduct quota Free 3×/hari

Schedule (di telegram_bot/main.py):
  - 08:30 WIB Mon-Fri → cmd_morning_brief / morning_brief_job
  - 16:30 WIB Mon-Fri → cmd_closing_recap / closing_recap_job
"""
import asyncio
import html
import logging
import os
from datetime import datetime

from telegram import Update
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from core.cache import cached_signal
from core.config import WATCHLIST_FLAT, WIB
from core.data import get_price
from core.market import get_market_regime

from telegram_bot.config import TELEGRAM_CHANNEL_ID

logger = logging.getLogger(__name__)

# Quality threshold buat top-3 watch list (selaras dengan closing_digest).
CHANNEL_MIN_QUALITY = 60

# Day name Bahasa Indonesia
_DAY_ID = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
_MONTH_ID = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
             "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


# ════════════════════════════════════════════════════════════════════════════
# HTML formatters (simpler than MarkdownV2 — only <, >, & escape)
# ════════════════════════════════════════════════════════════════════════════

def _fmt_rp(n) -> str:
    """Rp formatter tanpa escape (HTML mode safe). 1234567 → '1.234.567'."""
    if n is None:
        return "0"
    try:
        return f"{int(round(float(n))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(n)


def _fmt_pct(n, with_sign=True) -> str:
    """Persentase tanpa escape. 1.23 → '+1.23%'."""
    if n is None:
        return "0%"
    try:
        v = float(n)
        sign = "+" if (with_sign and v >= 0) else ""
        return f"{sign}{v:.2f}%"
    except (TypeError, ValueError):
        return str(n)


def _format_date_id(dt: datetime) -> str:
    """'Senin, 11 Mei 2026' format."""
    return f"{_DAY_ID[dt.weekday()]}, {dt.day} {_MONTH_ID[dt.month]} {dt.year}"


def _is_market_day(now: datetime | None = None) -> bool:
    now = now or datetime.now(WIB)
    return now.weekday() < 5  # Mon-Fri


# ════════════════════════════════════════════════════════════════════════════
# Setup scanner — re-pakai pattern closing_digest
# ════════════════════════════════════════════════════════════════════════════

async def _scan_top_setups(loop, top_n: int = 3) -> list[tuple]:
    """Scan WATCHLIST_FLAT, return top-N bullish setup (sorted by quality)."""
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
        if setup.get("quality", 0) < CHANNEL_MIN_QUALITY:
            continue
        hits.append((code, r, setup))

    hits.sort(key=lambda x: x[2].get("quality", 0), reverse=True)
    return hits[:top_n]


# ════════════════════════════════════════════════════════════════════════════
# Post builders (HTML)
# ════════════════════════════════════════════════════════════════════════════

def _bot_username() -> str:
    """Read OWNER_BOT_USERNAME env var or fallback to default."""
    return os.getenv("BOT_USERNAME", "orion_idx_bot").strip().lstrip("@")


def _build_morning_brief(date_str: str, regime: dict, ihsg_p: dict,
                          hits: list) -> str:
    """08:30 morning brief — IHSG status + 3 saham watch hari ini.

    `regime` = output get_market_regime() (key 'regime' = label dengan emoji
    prefix, 'ihsg' = price). `ihsg_p` = output get_price('IHSG') untuk pct.
    """
    bot_user = _bot_username()
    regime_label = (regime or {}).get("regime", "UNKNOWN")
    ihsg_price = (regime or {}).get("ihsg") or (ihsg_p or {}).get("price")
    ihsg_pct = (ihsg_p or {}).get("pct")

    lines = [
        f"🌅 <b>Morning Brief — {html.escape(date_str)}</b>",
        "",
    ]

    if ihsg_price:
        lines.append(f"📊 <b>IHSG:</b> {html.escape(regime_label)}")
        lines.append(
            f"   Harga: Rp {_fmt_rp(ihsg_price)}"
            + (f" ({_fmt_pct(ihsg_pct)})" if ihsg_pct is not None else "")
        )
    else:
        lines.append(f"📊 <b>IHSG:</b> {html.escape(regime_label)}")
    lines.append("")

    # Top 3 watch
    if hits:
        lines.append(f"⚡ <b>Top {len(hits)} Setup Watch Hari Ini:</b>")
        for i, (code, _, setup) in enumerate(hits, 1):
            stype = setup.get("setup_type", "Setup")
            q = setup.get("quality", 0)
            lines.append(f"{i}. <b>{html.escape(code)}</b> · {html.escape(stype)} · Q{q}")
        lines.append("")
        lines.append(
            f'💬 Detail Entry/SL/TP: <a href="https://t.me/{bot_user}?start=signal_{hits[0][0]}">DM bot</a>'
        )
    else:
        lines.append("😴 Belum ada setup quality ≥60 di watchlist hari ini.")
        lines.append("")
        lines.append(f'💬 <a href="https://t.me/{bot_user}">Buka @{bot_user}</a> · /scan untuk hunt')

    lines.extend([
        "",
        f'🆓 Free 3×/hari signal · <a href="https://t.me/{bot_user}?start=upgrade">Upgrade</a> unlimited',
        "",
        "<i>Bot edukasi · bukan rekomendasi investasi · DYOR</i>",
    ])
    return "\n".join(lines)


def _build_closing_recap(date_str: str, regime: dict, ihsg_p: dict,
                          hits: list) -> str:
    """16:30 closing recap — IHSG tutup + 3 setup confirmed."""
    bot_user = _bot_username()
    regime_label = (regime or {}).get("regime", "UNKNOWN")
    ihsg_price = (regime or {}).get("ihsg") or (ihsg_p or {}).get("price")
    ihsg_pct = (ihsg_p or {}).get("pct")

    lines = [
        f"🌆 <b>Closing Recap — {html.escape(date_str)}</b>",
        "",
    ]

    if ihsg_price:
        lines.append(
            f"📊 <b>IHSG Tutup:</b> Rp {_fmt_rp(ihsg_price)}"
            + (f" ({_fmt_pct(ihsg_pct)})" if ihsg_pct is not None else "")
        )
        lines.append(f"   Regime: {html.escape(regime_label)}")
    lines.append("")

    if hits:
        lines.append(f"✅ <b>Top {len(hits)} Setup Confirmed:</b>")
        for i, (code, _, setup) in enumerate(hits, 1):
            stype = setup.get("setup_type", "Setup")
            q = setup.get("quality", 0)
            lines.append(f"{i}. <b>{html.escape(code)}</b> · {html.escape(stype)} · Q{q}")
        lines.append("")
        lines.append(
            f'💬 Trade ide buat besok: <a href="https://t.me/{bot_user}?start=signal_{hits[0][0]}">DM /signal {hits[0][0]}</a>'
        )
    else:
        lines.append("😴 Belum ada setup quality ≥60 confirmed daily close hari ini.")
        lines.append("")
        lines.append(f'💬 <a href="https://t.me/{bot_user}">Buka bot</a> buat scan custom')

    lines.extend([
        "",
        f'🆓 Free preview · <a href="https://t.me/{bot_user}?start=upgrade">Upgrade Starter</a> Rp 49rb/bln untuk full Entry/SL/TP + 15-menit broadcast',
        "",
        "<i>Bot edukasi · bukan rekomendasi investasi · DYOR</i>",
    ])
    return "\n".join(lines)


# ════════════════════════════════════════════════════════════════════════════
# Job handlers (called by JobQueue.run_daily)
# ════════════════════════════════════════════════════════════════════════════

async def _post_to_channel(context: ContextTypes.DEFAULT_TYPE,
                            text: str, label: str) -> None:
    """Send HTML post to TELEGRAM_CHANNEL_ID. No-op kalau channel kosong."""
    if not TELEGRAM_CHANNEL_ID:
        logger.info(f"[CHANNEL/{label}] TELEGRAM_CHANNEL_ID kosong, skip")
        return
    try:
        await context.bot.send_message(
            chat_id=TELEGRAM_CHANNEL_ID,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        logger.info(f"[CHANNEL/{label}] posted to {TELEGRAM_CHANNEL_ID}")
    except TelegramError as e:
        logger.error(f"[CHANNEL/{label}] post failed: {e}")


async def _gather_market_snapshot(loop) -> tuple[dict, dict]:
    """Fetch (regime, ihsg_price) in parallel — both safe-fallback ke {}."""
    async def _regime():
        try:
            return await loop.run_in_executor(None, get_market_regime) or {}
        except Exception as e:
            logger.warning(f"[CHANNEL] regime fetch failed: {e}")
            return {}

    async def _ihsg():
        try:
            return await loop.run_in_executor(None, get_price, "IHSG") or {}
        except Exception as e:
            logger.warning(f"[CHANNEL] ihsg price fetch failed: {e}")
            return {}

    return await asyncio.gather(_regime(), _ihsg())


async def morning_brief_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """08:30 WIB Mon-Fri — pre-market brief ke channel."""
    if not _is_market_day():
        return
    now = datetime.now(WIB)
    loop = asyncio.get_event_loop()
    regime, ihsg_p = await _gather_market_snapshot(loop)
    hits = await _scan_top_setups(loop, top_n=3)
    text = _build_morning_brief(_format_date_id(now), regime, ihsg_p, hits)
    await _post_to_channel(context, text, "morning")


async def closing_recap_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """16:30 WIB Mon-Fri — post-close recap ke channel."""
    if not _is_market_day():
        return
    now = datetime.now(WIB)
    loop = asyncio.get_event_loop()
    regime, ihsg_p = await _gather_market_snapshot(loop)
    hits = await _scan_top_setups(loop, top_n=3)
    text = _build_closing_recap(_format_date_id(now), regime, ihsg_p, hits)
    await _post_to_channel(context, text, "closing")


# ════════════════════════════════════════════════════════════════════════════
# Owner-only test commands
# ════════════════════════════════════════════════════════════════════════════

async def _check_owner(update: Update) -> bool:
    user = update.effective_user
    if not user:
        return False
    owner_id = int(os.getenv("OWNER_TELEGRAM_ID", "0") or "0")
    if user.id != owner_id:
        await update.message.reply_text("🔒 Owner only.")
        return False
    return True


async def _build_and_send_test(update: Update, context: ContextTypes.DEFAULT_TYPE,
                                builder, label: str):
    now = datetime.now(WIB)
    loop = asyncio.get_event_loop()
    regime, ihsg_p = await _gather_market_snapshot(loop)
    hits = await _scan_top_setups(loop, top_n=3)
    text = builder(_format_date_id(now), regime, ihsg_p, hits)

    await update.message.reply_text(
        text, parse_mode=ParseMode.HTML, disable_web_page_preview=True,
    )
    if TELEGRAM_CHANNEL_ID:
        await _post_to_channel(context, text, f"{label}-test")
        await update.message.reply_text(f"✅ Posted ke channel {TELEGRAM_CHANNEL_ID}")
    else:
        await update.message.reply_text(
            "⚠️ TELEGRAM_CHANNEL_ID belum di-set di .env — preview only."
        )


async def cmd_test_morning(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner-only: trigger morning brief job manual + preview di DM."""
    if not await _check_owner(update):
        return
    await update.message.reply_text("🔄 Building morning brief preview...")
    await _build_and_send_test(update, context, _build_morning_brief, "morning")


async def cmd_test_closing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner-only: trigger closing recap job manual + preview di DM."""
    if not await _check_owner(update):
        return
    await update.message.reply_text("🔄 Building closing recap preview...")
    await _build_and_send_test(update, context, _build_closing_recap, "closing")
