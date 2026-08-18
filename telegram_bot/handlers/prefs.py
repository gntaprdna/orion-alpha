"""telegram_bot.handlers.prefs — /prefs command.

Lihat dan edit default values: chart period, risk%, modal, scan filter, dll.
Saat ini basic text-based (value lookup), bisa di-upgrade ke inline editor nanti.
"""
import html
import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import prefs as pref_db
from core import saas

logger = logging.getLogger(__name__)


def _format_prefs(p: dict) -> str:
    lines = ["⚙️ <b>Preferensi Pribadi</b>\n"]
    lines.append("<pre>")
    for k, v in p.items():
        lines.append(f"{k:<16} = {v}")
    lines.append("</pre>")
    lines.append(
        "\n<b>Cara edit:</b>\n"
        "<code>/prefs set KEY VALUE</code>\n"
        "<code>/prefs reset KEY</code>  (balik ke default)\n"
        "<code>/prefs reset all</code>  (reset semua)\n\n"
        "<i>Contoh:</i> <code>/prefs set risk_pct 1.5</code>"
    )
    return "\n".join(lines)


async def cmd_prefs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    args = context.args or []

    # Tanpa args: show current prefs
    if not args:
        current = pref_db.all_prefs(uid)
        await update.message.reply_text(_format_prefs(current), parse_mode=ParseMode.HTML)
        return

    cmd = args[0].lower()

    # /prefs set KEY VALUE
    if cmd == "set":
        if len(args) < 3:
            await update.message.reply_text(
                "❌ Format: <code>/prefs set KEY VALUE</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        key = args[1].lower()
        value = " ".join(args[2:])

        if key not in pref_db.DEFAULTS:
            valid = ", ".join(pref_db.DEFAULTS.keys())
            await update.message.reply_text(
                f"❌ Key <code>{html.escape(key)}</code> ga dikenal.\n"
                f"<b>Valid:</b> {html.escape(valid)}",
                parse_mode=ParseMode.HTML,
            )
            return

        pref_db.set_pref(uid, key, value)
        # Re-read dengan cast untuk konfirmasi
        stored = pref_db.get_pref(uid, key)
        await update.message.reply_text(
            f"✅ <code>{html.escape(key)}</code> = <b>{html.escape(str(stored))}</b>",
            parse_mode=ParseMode.HTML,
        )
        return

    # /prefs reset KEY | /prefs reset all
    if cmd == "reset":
        if len(args) < 2:
            await update.message.reply_text(
                "❌ Format: <code>/prefs reset KEY</code> atau <code>/prefs reset all</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        target = args[1].lower()
        if target == "all":
            n = pref_db.reset_prefs(uid)
            await update.message.reply_text(
                f"🔄 <b>{n} preferensi</b> di-reset ke default.",
                parse_mode=ParseMode.HTML,
            )
            return
        if target not in pref_db.DEFAULTS:
            await update.message.reply_text(
                f"❌ Key <code>{html.escape(target)}</code> ga dikenal.",
                parse_mode=ParseMode.HTML,
            )
            return
        pref_db.delete_pref(uid, target)
        await update.message.reply_text(
            f"🔄 <code>{html.escape(target)}</code> di-reset ke default "
            f"(<b>{pref_db.DEFAULTS[target]}</b>).",
            parse_mode=ParseMode.HTML,
        )
        return

    await update.message.reply_text(
        "❌ Subcommand ga dikenal. Pakai <code>/prefs</code>, "
        "<code>/prefs set</code>, atau <code>/prefs reset</code>.",
        parse_mode=ParseMode.HTML,
    )
