"""telegram_bot.handlers.inline — Inline mode @bot KODE di chat manapun.

User ketik `@orion_idx_bot BBCA` di group/DM/channel → preview card. Tap →
share ke chat. Marketing organik untuk free signup.

Format preview: SHORT (~4 lines) — tidak include Entry/SL/TP detail karena
itu premium feature. User yang mau detail tap "Analisis Lengkap (DM)"
button → buka DM bot, /start signal_<CODE> deep-link → trigger /signal
yang DEDUCT quota properly.

Quota strategy:
  Inline preview     : NO deduct (high-frequency typing OK, cached_signal
                       hits cache 5 min — cheap)
  Tap "Analisis Lengkap" → DM /signal CODE → DEDUCT quota standard

Telegram setup prerequisite (one-time, manual via @BotFather):
  1. /setinline → select bot → set placeholder: "Cari saham IDX, mis. BBCA"
"""
import asyncio
import logging
from uuid import uuid4

from telegram import (
    Update, InlineQueryResultArticle, InputTextMessageContent,
    InlineKeyboardButton, InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.cache import cached_signal
from core.data import get_price
from telegram_bot.formatting import esc, fmt_rupiah, fmt_pct
from telegram_bot.ticker_resolve import fuzzy_match

logger = logging.getLogger(__name__)


# Default suggestions saat query kosong — saham populer + bandar momentum.
DEFAULT_SUGGESTIONS = ["BBCA", "BBRI", "ADRO", "ANTM", "BBNI"]


def _format_inline_preview(code: str, sig: dict) -> str:
    """Short shareable card (~4-5 lines MarkdownV2). NO Entry/SL/TP."""
    price = sig.get("price", 0)
    chg_pct = sig.get("price_chg_pct", 0)
    signal_label = sig.get("signal", "NETRAL")
    # signal_engine returns score sebagai float (round(., 1)), e.g. 75.5.
    # Float interpolation `{75.5}/100` = "75.5/100" yang punya UNESCAPED `.`
    # → MarkdownV2 BadRequest. Convert ke int untuk safe rendering.
    score = int(round(sig.get("score", 0) or 0))
    confluence = int(sig.get("confluence", 0) or 0)
    setup = sig.get("swing_setup") or {}
    setup_name = setup.get("setup_type", "")

    upper = signal_label.upper()
    sig_emoji = "🟢" if "BUY" in upper else ("🔴" if "SELL" in upper else "⚪")

    # Note: fmt_rupiah() & fmt_pct() already return MarkdownV2-escaped
    # strings — jangan wrap ulang dengan esc() (double-escape bug).
    lines = [
        f"{sig_emoji} *{esc(code)}* — *{esc(signal_label)}*",
        f"Rp {fmt_rupiah(price)}  {fmt_pct(chg_pct)}",
        f"📊 Score {score}/100 · {confluence}/12 konfluensi",
    ]
    if setup_name:
        lines.append(f"⚡ {esc(setup_name)}")
    lines.append("")
    lines.append("_via @orion\\_idx\\_bot — DM untuk analisis lengkap_")
    return "\n".join(lines)


def _format_inline_price_only(code: str, p: dict) -> str:
    """Fallback bila signal tidak tersedia — price card minimum."""
    price = p.get("price", 0)
    chg = p.get("change", 0)
    pct = p.get("pct", 0)
    arrow = "📈" if chg > 0 else ("📉" if chg < 0 else "➖")
    return (
        f"{arrow} *{esc(code)}*\n"
        f"Rp {fmt_rupiah(price)}  {fmt_pct(pct)}\n\n"
        f"_via @orion\\_idx\\_bot_"
    )


async def handle_inline_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User typed @bot QUERY in any chat. Return up to 5 result cards.

    Logic:
      1. Empty query → DEFAULT_SUGGESTIONS (popular IDX names)
      2. Fuzzy match query → resolve top candidates (handles typos via
         existing telegram_bot.ticker_resolve.fuzzy_match)
      3. Per candidate: cached_signal (5-min TTL) → format preview
      4. answer_inline_query with cache_time=300 (Telegram-side cache)
    """
    inline_q = update.inline_query
    if inline_q is None:
        return

    query = (inline_q.query or "").strip().upper()
    loop = asyncio.get_event_loop()

    if not query:
        candidates = DEFAULT_SUGGESTIONS
    else:
        candidates = fuzzy_match(query, limit=5)
        if not candidates:
            await inline_q.answer([], cache_time=60)
            return

    # Fetch signals in parallel — cached_signal serializes via TTL cache,
    # so concurrent same-code calls hit cache after first miss.
    async def _fetch(code: str):
        try:
            sig = await loop.run_in_executor(None, cached_signal, code)
            return code, sig
        except Exception as e:
            logger.warning(f"[INLINE] cached_signal({code}) failed: {e}")
            return code, None

    fetched = await asyncio.gather(*(_fetch(c) for c in candidates))

    # Resolve bot username once (for deep-link button).
    try:
        me = await context.bot.get_me()
        bot_username = me.username
    except Exception as e:
        logger.warning(f"[INLINE] get_me failed: {e}")
        bot_username = "orion_idx_bot"  # fallback

    inline_results = []
    for code, sig in fetched:
        if sig:
            preview = _format_inline_preview(code, sig)
            signal_label = sig.get("signal", "NETRAL")
            price = sig.get("price", 0)
            score = sig.get("score", 0)
            upper = signal_label.upper()
            sig_emoji = "🟢" if "BUY" in upper else ("🔴" if "SELL" in upper else "⚪")
            title = f"{sig_emoji} {code} — {signal_label} @ Rp {price:,.0f}".replace(",", ".")
            description = f"Score {score}/100"
        else:
            # Fallback: try get_price (no signal generation)
            try:
                p = await loop.run_in_executor(None, get_price, code)
                if not p:
                    continue
                preview = _format_inline_price_only(code, p)
                title = f"📊 {code} — Rp {p.get('price', 0):,.0f}".replace(",", ".")
                description = f"{p.get('pct', 0):+.2f}% today"
            except Exception:
                continue

        inline_results.append(InlineQueryResultArticle(
            id=str(uuid4())[:16],
            title=title,
            description=description,
            input_message_content=InputTextMessageContent(
                message_text=preview,
                parse_mode=ParseMode.MARKDOWN_V2,
            ),
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(
                    "📊 Analisis Lengkap (DM)",
                    url=f"https://t.me/{bot_username}?start=signal_{code}",
                )
            ]]),
        ))

    await inline_q.answer(inline_results, cache_time=300)
