"""telegram_bot.handlers.fundamental — /fa, /news

Handler fundamental analysis dan berita.
"""
import asyncio
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.fundamental import get_fundamental, analyze_fundamental
from core.data import get_global_news, get_indonesia_news, get_emiten_news
from core.cache import cached_fundamental
from core import saas

from telegram_bot.formatting import (
    format_fundamental, format_news, esc,
)
from telegram_bot.keyboards import news_source_keyboard, signal_keyboard, upgrade_keyboard
from telegram_bot.cooldown_gate import cooldown_gate


# ═══════════════════════════════════════════════════════════════════════════════
# /fa KODE
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("fa")
async def cmd_fa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send fundamental analysis."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/fa KODE`\nContoh: `/fa BBCA`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    # ── Plan check ───────────────────────────────────────────────────────────
    if not saas.can_use_fa(uid):
        await update.message.reply_text(
            "🔒 */fa* tersedia mulai paket *Starter*\\.\n\n"
            "Upgrade dan dapatkan:\n"
            "• Scoring fundamental 0\\-100\n"
            "• P/E, P/B, ROE, Graham Number\n"
            "• /signal unlimited \\+ /chart",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    code = args[0].upper().strip()
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        r = await loop.run_in_executor(None, cached_fundamental, code)
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {esc(str(e)[:100])}",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    if not r:
        await update.message.reply_text(
            f"❌ Data fundamental tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    fa = await loop.run_in_executor(None, analyze_fundamental, r)
    msg = format_fundamental(r, fa)
    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


async def callback_fa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'fa:CODE' callback — from /signal button."""
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0
    saas.ensure_user(uid, getattr(query.from_user, "username", "") or "")

    if not saas.can_use_fa(uid):
        await query.answer("🔒 /fa untuk Starter+. Ketik /upgrade", show_alert=True)
        return

    await query.answer()
    parts = query.data.split(":")
    code = parts[1].upper() if len(parts) > 1 else ""

    await query.message.chat.send_action("typing")
    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, cached_fundamental, code)
    if not r:
        await query.message.reply_text(
            f"❌ Data fundamental tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    fa = await loop.run_in_executor(None, analyze_fundamental, r)
    msg = format_fundamental(r, fa)
    await query.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /news [source|code]
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send news — all / global / id / emiten code."""
    args = context.args
    source = "all"
    emiten_code = None

    if args:
        arg = args[0].lower().strip()
        if arg in ("global", "id", "all", "semua", "indonesia"):
            source = {"semua": "all", "indonesia": "id"}.get(arg, arg)
        else:
            # Anggap sebagai kode emiten
            emiten_code = args[0].upper().strip()

    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()

    if emiten_code:
        # News per emiten
        try:
            news_list = await loop.run_in_executor(None, get_emiten_news, emiten_code, 5)
        except Exception as e:
            await update.message.reply_text(
                f"❌ Error: {esc(str(e)[:100])}",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        if not news_list:
            await update.message.reply_text(
                f"❌ Tidak ada berita untuk *{esc(emiten_code)}*\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        header = f"*📰 Berita {esc(emiten_code)}*\n"
        msg = header + "\n" + format_news(news_list, source="emiten")
        await update.message.reply_text(
            msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            disable_web_page_preview=True,
        )
        return

    # News umum
    await _fetch_and_send_news(update.message, source)


async def callback_news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle 'news:SOURCE' or 'news:CODE' callback."""
    query = update.callback_query
    await query.answer("Memuat berita...")
    parts = query.data.split(":")
    arg = parts[1] if len(parts) > 1 else "all"

    if arg.lower() in ("all", "global", "id"):
        # Ganti source — edit existing message
        await query.message.chat.send_action("typing")
        news_list = await _get_news_by_source(arg)
        msg = format_news(news_list, source=arg)
        try:
            await query.edit_message_text(
                msg,
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=news_source_keyboard(active=arg),
                disable_web_page_preview=True,
            )
        except Exception:
            await query.message.reply_text(
                msg,
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=news_source_keyboard(active=arg),
                disable_web_page_preview=True,
            )
    else:
        # Kode emiten
        loop = asyncio.get_event_loop()
        news_list = await loop.run_in_executor(None, get_emiten_news, arg.upper(), 5)
        if not news_list:
            await query.message.reply_text(
                f"❌ Tidak ada berita untuk *{esc(arg.upper())}*\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return
        header = f"*📰 Berita {esc(arg.upper())}*\n"
        msg = header + "\n" + format_news(news_list, source="emiten")
        await query.message.reply_text(
            msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            disable_web_page_preview=True,
        )


async def _fetch_and_send_news(message, source: str):
    """Fetch dan kirim news."""
    news_list = await _get_news_by_source(source)
    if not news_list:
        await message.reply_text(
            "❌ Tidak ada berita tersedia saat ini\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=news_source_keyboard(active=source),
        )
        return

    msg = format_news(news_list, source=source)
    await message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=news_source_keyboard(active=source),
        disable_web_page_preview=True,
    )


async def _get_news_by_source(source: str):
    """Get news based on source filter."""
    loop = asyncio.get_event_loop()
    result = []
    try:
        if source in ("all", "global"):
            items = await loop.run_in_executor(None, get_global_news, 8)
            if items:
                result.extend(items)
        if source in ("all", "id"):
            items = await loop.run_in_executor(None, get_indonesia_news, 8)
            if items:
                result.extend(items)
    except Exception as e:
        print(f"[NEWS] Error fetching news: {e}")
    return result
