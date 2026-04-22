"""telegram_bot.handlers.edu — /edu [topik]

Materi edukasi 30 topik dari core/config.py EDU_TOPICS.
Tersedia untuk semua tier (Free) — hook untuk convert ke paid.
"""
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.config import EDU_TOPICS
from core import saas
from telegram_bot.formatting import esc


# Kategori topik untuk menu
EDU_KATEGORI = {
    "Analisis Teknikal": "📊",
    "Analisis Fundamental": "💰",
    "Strategi Trading": "🎯",
    "Makroekonomi": "🌏",
    "Corporate Action": "🏢",
}


def _edu_keyboard(current_topic: str = "") -> InlineKeyboardMarkup:
    """Keyboard navigasi topik terkait."""
    topic_data = EDU_TOPICS.get(current_topic, {})
    terkait    = topic_data.get("terkait", [])
    buttons    = []
    row        = []
    for t in terkait[:4]:
        if t in EDU_TOPICS:
            label = EDU_TOPICS[t].get("emoji", "📚") + " " + t.upper()
            row.append(InlineKeyboardButton(label, callback_data=f"edu:{t}"))
            if len(row) == 2:
                buttons.append(row)
                row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton("📚 Daftar Topik", callback_data="edu:list")])
    return InlineKeyboardMarkup(buttons)


def _format_topic(topic_key: str) -> str:
    """Format satu topik EDU ke MarkdownV2."""
    data = EDU_TOPICS.get(topic_key)
    if not data:
        return f"❌ Topik *{esc(topic_key)}* tidak ditemukan\\."

    emoji    = data.get("emoji", "📚")
    judul    = data.get("judul", topic_key)
    kategori = data.get("kategori", "")
    deskripsi = data.get("deskripsi", "")
    poin     = data.get("poin", [])
    contoh   = data.get("contoh", "")

    lines = [
        f"{emoji} *{esc(judul)}*",
        f"_{esc(kategori)}_",
        "",
        esc(deskripsi),
        "",
    ]

    if poin:
        lines.append("*📌 Poin Penting:*")
        for p in poin:
            # Bold text dalam poin: **text** → *text* (MarkdownV2)
            p_clean = p.replace("**", "")
            lines.append(f"• {esc(p_clean)}")
        lines.append("")

    if contoh:
        lines.append(f"*💡 Contoh:*")
        lines.append(f"_{esc(contoh)}_")

    return "\n".join(lines)


def _format_topic_list() -> str:
    """Format daftar semua topik yang tersedia."""
    # Group by kategori
    grouped: dict[str, list] = {}
    for key, data in EDU_TOPICS.items():
        kat = data.get("kategori", "Lainnya")
        grouped.setdefault(kat, []).append((key, data))

    lines = ["*📚 Daftar Topik Edukasi*", ""]
    for kat, topics in grouped.items():
        emoji = EDU_KATEGORI.get(kat, "📖")
        lines.append(f"*{emoji} {esc(kat)}*")
        for key, data in topics:
            lines.append(f"  `/edu {esc(key)}` — {esc(data.get('judul', key))}")
        lines.append("")

    lines.append("_Contoh: `/edu rsi` atau `/edu macd`_")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# /edu [topik]
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_edu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan materi edukasi. Semua tier bisa akses."""
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    args = context.args

    if not args:
        await update.message.reply_text(
            _format_topic_list(),
            parse_mode=ParseMode.MARKDOWN_V2,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📖 Help", callback_data="help:news"),
            ]]),
        )
        return

    topic_key = args[0].lower().strip()

    if topic_key not in EDU_TOPICS:
        # Coba partial match
        matches = [k for k in EDU_TOPICS if topic_key in k]
        if len(matches) == 1:
            topic_key = matches[0]
        elif matches:
            options = ", ".join(f"`{m}`" for m in matches[:5])
            await update.message.reply_text(
                f"❓ Topik *{esc(topic_key)}* tidak ditemukan\\.\n"
                f"Maksud kamu: {options}?",
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📚 Daftar Topik", callback_data="edu:list"),
                ]]),
            )
            return
        else:
            await update.message.reply_text(
                f"❓ Topik *{esc(topic_key)}* tidak ditemukan\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("📚 Daftar Topik", callback_data="edu:list"),
                ]]),
            )
            return

    msg = _format_topic(topic_key)
    await update.message.reply_text(
        msg,
        parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=_edu_keyboard(topic_key),
        disable_web_page_preview=True,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# Callback: edu:TOPIK atau edu:list
# ═══════════════════════════════════════════════════════════════════════════════
async def callback_edu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle tombol navigasi topik edukasi."""
    query = update.callback_query
    await query.answer()
    parts     = query.data.split(":", 1)
    topic_key = parts[1] if len(parts) > 1 else "list"

    if topic_key == "list":
        await query.edit_message_text(
            _format_topic_list(),
            parse_mode=ParseMode.MARKDOWN_V2,
            disable_web_page_preview=True,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📖 Help", callback_data="help:news"),
            ]]),
        )
        return

    if topic_key not in EDU_TOPICS:
        await query.answer("Topik tidak ditemukan.", show_alert=True)
        return

    msg = _format_topic(topic_key)
    try:
        await query.edit_message_text(
            msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=_edu_keyboard(topic_key),
            disable_web_page_preview=True,
        )
    except Exception:
        await query.message.reply_text(
            msg,
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=_edu_keyboard(topic_key),
            disable_web_page_preview=True,
        )
