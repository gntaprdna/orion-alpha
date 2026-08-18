"""telegram_bot.cooldown_gate — Decorator wrapping core.cooldown untuk PTB handlers.

Owner-exempt: kalau uid == OWNER_TELEGRAM_ID, skip cooldown sama sekali.
Reply otomatis ke user kalau cooldown belum lulus (text reply atau callback toast).

Usage:
    from telegram_bot.cooldown_gate import cooldown_gate

    @cooldown_gate("signal")
    async def cmd_signal(update, context):
        ...
"""
from functools import wraps

from telegram import Update
from telegram.ext import ContextTypes

from core.cooldown import check_cooldown, mark_used, cooldown_msg
from telegram_bot.config import OWNER_TELEGRAM_ID


def cooldown_gate(cmd: str):
    """Decorator: gate handler dengan per-user cooldown. Owner exempt."""
    def deco(handler):
        @wraps(handler)
        async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE,
                          *args, **kwargs):
            uid = update.effective_user.id if update.effective_user else 0
            if uid != OWNER_TELEGRAM_ID and uid != 0:
                rem = check_cooldown(uid, cmd)
                if rem > 0:
                    msg = cooldown_msg(rem, cmd)
                    if update.message:
                        await update.message.reply_text(msg)
                    elif update.callback_query:
                        await update.callback_query.answer(msg, show_alert=True)
                    return
                mark_used(uid, cmd)
            return await handler(update, context, *args, **kwargs)
        return wrapper
    return deco
