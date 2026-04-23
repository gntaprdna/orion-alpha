"""telegram_bot.handlers.threads — /threads content generator.

Owner-only. Generate draft content untuk Threads pakai Qwen 3B lokal.
User bisa copy-paste hasilnya ke Threads app manual.

Commands:
  /threads             Menu dengan tombol 4 jenis + custom
  /threads swing KODE  Draft swing alert untuk saham tertentu
  /threads custom ...  Draft dari prompt bebas

Workflow:
  click button → "⏳ Lagi nulis..." (~30-60s Qwen 3B CPU) → draft muncul
  → tombol [🔄 Regenerate] [📋 Salin teks] [✏️ Edit sendiri]
"""
import asyncio
import html
import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from telegram_bot.config import OWNER_TELEGRAM_ID

logger = logging.getLogger(__name__)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return user is not None and OWNER_TELEGRAM_ID > 0 and user.id == OWNER_TELEGRAM_ID


# ── Keyboards ─────────────────────────────────────────────────────────────────

def _menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("☀️ Morning Brief", callback_data="th:morning"),
            InlineKeyboardButton("🔔 Closing Recap", callback_data="th:closing"),
        ],
        [
            InlineKeyboardButton("💡 Edu Tip",       callback_data="th:edu"),
            InlineKeyboardButton("🚨 Swing Alert",    callback_data="th:swing_prompt"),
        ],
    ])


def _result_kb(kind: str, extra: str = "") -> InlineKeyboardMarkup:
    """Tombol bawah setelah draft dihasilkan."""
    regen_data = f"th:regen:{kind}"
    if extra:
        regen_data += f":{extra}"
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔄 Regenerate", callback_data=regen_data),
        InlineKeyboardButton("← Menu",         callback_data="th:menu"),
    ]])


# ── Message helpers ───────────────────────────────────────────────────────────

_WELCOME = (
    "✍️ <b>Threads Content Writer</b>\n\n"
    "Generate draft content pakai <b>Qwen 2.5 3B lokal</b>. Copy hasilnya, "
    "paste ke Threads app.\n\n"
    "<i>Qwen jalan di CPU — estimasi 30-60 detik per draft.</i>"
)


def _format_draft(kind_title: str, text: str, extra_tip: str = "") -> str:
    char_count = len(text)
    # Pakai <pre> supaya format preserved + copy-friendly di Telegram
    safe = html.escape(text)
    footer = f"\n\n<i>📏 {char_count}/500 char · Copy-paste block di atas ke Threads app.</i>"
    if extra_tip:
        footer += f"\n<i>{extra_tip}</i>"
    return (
        f"✍️ <b>Draft {kind_title}</b>\n\n"
        f"<pre>{safe}</pre>"
        f"{footer}"
    )


# ── Command handler ───────────────────────────────────────────────────────────

async def cmd_threads(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not _is_owner(update):
        return

    args = context.args or []

    # /threads swing KODE
    if args and args[0].lower() == "swing":
        if len(args) < 2:
            await update.message.reply_text(
                "❌ Format: <code>/threads swing KODE</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        await _generate_and_send(update, "swing", extra=args[1].upper())
        return

    # /threads custom <prompt>
    if args and args[0].lower() == "custom":
        if len(args) < 2:
            await update.message.reply_text(
                "❌ Format: <code>/threads custom &lt;topik&gt;</code>\n"
                "Contoh: <code>/threads custom cara cut loss yang disiplin</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        prompt_text = " ".join(args[1:])
        await _generate_and_send(update, "custom", extra=prompt_text)
        return

    # Default: menu
    await update.message.reply_text(
        _WELCOME, parse_mode=ParseMode.HTML,
        reply_markup=_menu_kb(),
    )


# ── Callback handler ──────────────────────────────────────────────────────────

async def callback_threads(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not _is_owner(update):
        await query.answer("🔒 Owner only.", show_alert=True)
        return

    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "menu":
        await query.edit_message_text(
            _WELCOME, parse_mode=ParseMode.HTML,
            reply_markup=_menu_kb(),
        )
        return

    if action == "swing_prompt":
        await query.edit_message_text(
            "🚨 <b>Swing Alert Draft</b>\n\n"
            "Ketik: <code>/threads swing KODE</code>\n\n"
            "<b>Contoh:</b>\n"
            "<code>/threads swing BBCA</code>\n"
            "<code>/threads swing MINA</code>",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="th:menu"),
            ]]),
        )
        return

    if action == "regen":
        # pf:regen:<kind>[:<extra>]
        kind = parts[2] if len(parts) > 2 else ""
        extra = ":".join(parts[3:]) if len(parts) > 3 else ""
        # Regenerate = kirim pesan baru (biar lu bisa bandingkan)
        await _generate_and_send_from_query(query, kind, extra)
        return

    # Direct generate
    if action in ("morning", "closing", "edu"):
        await _generate_and_send_from_query(query, action)
        return


# ── Generator dispatcher ──────────────────────────────────────────────────────

_TITLES = {
    "morning": "Morning Brief",
    "closing": "Closing Recap",
    "edu":     "Edu Tip",
    "swing":   "Swing Alert",
    "custom":  "Custom",
}


def _call_writer(kind: str, extra: str = "") -> str:
    from ai.threads_writer import (
        generate_morning_brief, generate_closing_recap,
        generate_edu_tip, generate_swing_alert, generate_custom,
    )
    if kind == "morning": return generate_morning_brief()
    if kind == "closing": return generate_closing_recap()
    if kind == "edu":     return generate_edu_tip()
    if kind == "swing":   return generate_swing_alert(extra)
    if kind == "custom":  return generate_custom(extra)
    return f"[Unknown kind: {kind}]"


async def _generate_and_send(update: Update, kind: str, extra: str = ""):
    """Called from /threads command."""
    loading = await update.message.reply_text(
        f"⏳ <i>Generate {_TITLES.get(kind, kind)}... (Qwen 3B, 30-60s)</i>",
        parse_mode=ParseMode.HTML,
    )
    loop = asyncio.get_event_loop()
    try:
        text = await loop.run_in_executor(None, _call_writer, kind, extra)
    except Exception as e:
        logger.error(f"[threads] generate {kind} gagal: {e}")
        text = f"[Error: {str(e)[:150]}]"

    try:
        await loading.edit_text(
            _format_draft(_TITLES.get(kind, kind), text),
            parse_mode=ParseMode.HTML,
            reply_markup=_result_kb(kind, extra),
        )
    except Exception:
        await update.message.reply_text(text[:4000])


async def _generate_and_send_from_query(query, kind: str, extra: str = ""):
    """Called from callback button."""
    # Kirim pesan loading BARU (preserve draft lama)
    loading = await query.message.reply_text(
        f"⏳ <i>Generate {_TITLES.get(kind, kind)}... (Qwen 3B, 30-60s)</i>",
        parse_mode=ParseMode.HTML,
    )
    loop = asyncio.get_event_loop()
    try:
        text = await loop.run_in_executor(None, _call_writer, kind, extra)
    except Exception as e:
        logger.error(f"[threads] regen {kind} gagal: {e}")
        text = f"[Error: {str(e)[:150]}]"

    try:
        await loading.edit_text(
            _format_draft(_TITLES.get(kind, kind), text),
            parse_mode=ParseMode.HTML,
            reply_markup=_result_kb(kind, extra),
        )
    except Exception:
        await query.message.reply_text(text[:4000])
