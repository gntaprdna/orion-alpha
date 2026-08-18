"""telegram_bot.handlers.share — /share KODE: generate PNG card buat share.

Tier: Free (semua user). Leverage existing /signal quota supaya ga abuse.
"""
import asyncio
import io
import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import saas
from core import prefs as prefs_db
from core.cache import cached_signal
from core.share_card import generate_share_card
from telegram_bot.formatting import esc
from telegram_bot.cooldown_gate import cooldown_gate

logger = logging.getLogger(__name__)


@cooldown_gate("share")
async def cmd_share(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args or []
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: <code>/share KODE</code>\n\n"
            "Bot akan generate kartu signal PNG — bisa lu forward ke teman, "
            "grup, atau save ke galeri buat post ke Threads/IG Story.",
            parse_mode=ParseMode.HTML,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    # Quota piggyback ke /signal — free tier 3/day, Starter+ unlimited
    ok, used, limit = saas.check_signal_quota(uid)
    if not ok:
        await update.message.reply_text(
            f"❌ Kuota signal habis ({used}/{limit} hari ini).\n"
            f"Ketik /upgrade untuk unlimited.",
            parse_mode=ParseMode.HTML,
        )
        return

    code = args[0].upper().strip()
    loading = await update.message.reply_text(
        f"🎨 <i>Generate kartu share {esc(code)}...</i>",
        parse_mode=ParseMode.HTML,
    )

    loop = asyncio.get_event_loop()

    # Fetch signal data
    try:
        r = await loop.run_in_executor(None, cached_signal, code)
    except Exception as e:
        logger.error(f"[share] signal fetch gagal {code}: {e}")
        await loading.edit_text(
            f"❌ Error ambil data {code}: {str(e)[:100]}",
            parse_mode=ParseMode.HTML,
        )
        return

    if r is None:
        await loading.edit_text(
            f"❌ Data <b>{code}</b> tidak tersedia. Cek ejaan kode saham.",
            parse_mode=ParseMode.HTML,
        )
        return

    # Get bot username untuk footer branding
    bot_handle = ""
    try:
        me = await context.bot.get_me()
        bot_handle = me.username or ""
    except Exception:
        pass

    # Theme preference per user (default "dark")
    theme = str(prefs_db.get_pref(uid, "share_theme", "dark")).lower().strip()
    if theme not in ("dark", "light"):
        theme = "dark"

    # Generate PNG
    try:
        png_bytes = await loop.run_in_executor(
            None, generate_share_card, r, bot_handle, theme
        )
    except Exception as e:
        logger.error(f"[share] generate gagal: {e}", exc_info=True)
        await loading.edit_text(
            f"❌ Gagal generate kartu: {str(e)[:100]}",
            parse_mode=ParseMode.HTML,
        )
        return

    # Consume quota (hanya kalau success generate)
    try:
        saas.increment_signal_count(uid)
    except Exception:
        pass

    # Send as photo
    photo = io.BytesIO(png_bytes)
    photo.name = f"orion_{code.lower()}.png"

    caption_lines = [
        f"📊 <b>{code}</b>  ·  {r.get('signal', '—')}  ·  Score {int(r.get('score') or 0)}/100",
    ]
    sw = r.get("swing_setup") or {}
    if sw:
        setup_name = sw.get("setup_type", "").replace("_", " ").title()
        caption_lines.append(f"⚡ {setup_name} · Q{sw.get('quality', 0)}")
    caption_lines.append("")
    caption_lines.append(
        "<i>Long-press kartu → Forward ke teman atau save ke galeri</i>"
    )
    caption = "\n".join(caption_lines)

    # Delete loading message, send photo
    try:
        await loading.delete()
    except Exception:
        pass

    # Inline keyboard: link balik ke bot + /signal detail
    kb_buttons = [
        [InlineKeyboardButton("📊 Detail Signal", callback_data=f"signal:{code}")],
    ]
    if bot_handle:
        kb_buttons.append([
            InlineKeyboardButton("🤖 Buka Orion Alpha Bot", url=f"https://t.me/{bot_handle}"),
        ])

    await update.message.reply_photo(
        photo=photo,
        caption=caption,
        parse_mode=ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup(kb_buttons),
    )
