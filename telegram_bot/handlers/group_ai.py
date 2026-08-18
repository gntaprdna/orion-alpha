"""telegram_bot.handlers.group_ai — AI invocation di grup (owner-only).

3 cara invoke AI di grup (semua owner-only):

  1. /g <pertanyaan>       — slash command, paling reliable (no inline conflict)
  2. Reply ke bot message  — natural conversation flow
  3. @bot mention          — works di desktop, kadang bentrok inline mode di mobile

Semua route ke active AI mode (dari last /ai, /research, /portfolio, /content
di DM). Default = "orion". Reply selalu threaded ke message original supaya
conversation visible di grup.

Non-owner invocation → silent skip (jaga AI mode tetap private feature).
"""
import asyncio
import logging
import re

from telegram import Update, MessageEntity
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from telegram_bot.config import OWNER_TELEGRAM_ID, TRUSTED_GROUP_IDS
from telegram_bot.handlers.ai_chat import get_mode

logger = logging.getLogger(__name__)

# Telegram internal user_id untuk anonymous admin posts. Posts dari admin
# yang pakai "Remain Anonymous" mode di-route via bot ini, jadi
# update.effective_user.id == this constant (NOT owner's real id).
# Verify via sender_chat.id == chat.id supaya tau ini anonymous post dari
# group itself, not channel cross-post (yang juga punya sender_chat tapi
# beda id).
_TELEGRAM_ANON_ADMIN_BOT_ID = 1087968824


# ═══════════════════════════════════════════════════════════════════════════════
# SHARED PROCESSOR — semua invocation method route ke sini
# ═══════════════════════════════════════════════════════════════════════════════

async def _process_group_ai_query(update: Update, text: str) -> None:
    """Route query ke active AI mode + reply threaded di grup.

    Caller MUST sudah verify owner-check. text = pertanyaan murni (no mention/
    command prefix).
    """
    message = update.message
    user    = update.effective_user
    if not message or not text.strip():
        return

    # Untuk anonymous admin (user.id = GroupAnonymousBot id), pakai
    # OWNER_TELEGRAM_ID untuk lookup mode + history. Itu supaya mode yang
    # owner set via DM (e.g. /research) tetap effective walaupun invoke dari
    # anonymous mode di grup.
    if user and user.id == OWNER_TELEGRAM_ID:
        uid = user.id
    else:
        uid = OWNER_TELEGRAM_ID  # anonymous admin → route via owner's mode/history

    mode = get_mode(uid)
    await message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        if mode == "research":
            from ai.research_agent import chat
        elif mode == "portfolio":
            from ai.portfolio_agent import chat
        elif mode == "content":
            from ai.content_agent import chat
        elif mode == "trading":
            await message.reply_text(
                "📊 Trading mode optimized untuk DM (butuh modal context).\n"
                "Pakai /trading di DM bot.",
            )
            return
        else:
            from ai.agent import chat

        response = await loop.run_in_executor(None, chat, uid, text)
    except Exception as e:
        logger.error(f"[group_ai] error mode={mode}: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    try:
        await message.reply_text(
            response, parse_mode=ParseMode.HTML, disable_web_page_preview=True,
        )
    except Exception:
        plain = re.sub(r"<[^>]+>", "", response)
        await message.reply_text(plain[:4000])


def _is_owner(user) -> bool:
    return bool(user) and OWNER_TELEGRAM_ID > 0 and user.id == OWNER_TELEGRAM_ID


def _is_owner_or_trusted_anon(update) -> bool:
    """Owner check yang juga accept anonymous admin dari trusted groups.

    Use case: owner pakai Anonymous mode di grup (posts attributed ke group
    brand "Orion Swing Club" instead of personal name). Anonymous admin =
    bot lihat user.id sebagai GroupAnonymousBot id, NOT owner's real id.

    Fallback: kalau update dari anonymous admin (sender_chat == chat) AND
    chat.id ada di TRUSTED_GROUP_IDS env var → trust as if owner. Trade-off:
    SEMUA admin (kalau ada lebih dari 1) di trusted group bisa invoke AI.
    Acceptable kalau owner ngerti scope-nya.
    """
    user = update.effective_user
    if _is_owner(user):
        return True
    # Anonymous admin path
    msg = update.message
    if not msg or not msg.chat:
        return False
    sender_chat = getattr(msg, "sender_chat", None)
    # Anonymous admin posts: sender_chat == chat itself (group as sender).
    # Channel cross-posts also punya sender_chat tapi != chat.id (channel id beda)
    if sender_chat and sender_chat.id == msg.chat.id:
        if msg.chat.id in TRUSTED_GROUP_IDS:
            return True
    return False


# ═══════════════════════════════════════════════════════════════════════════════
# METHOD 1: /g <pertanyaan> — slash command (paling reliable)
# ═══════════════════════════════════════════════════════════════════════════════

async def cmd_g(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """`/g <pertanyaan>` — invoke active AI mode di grup. Owner-only.

    Workaround untuk inline-mode conflict saat user coba @bot di mobile.
    """
    message = update.message
    if not message or not _is_owner_or_trusted_anon(update):
        return  # silent skip non-owner / non-trusted

    # Extract query (everything setelah /g)
    text = (message.text or "").strip()
    parts = text.split(maxsplit=1)
    if len(parts) < 2:
        # Mode display: owner uid kalau ada, fallback ke 0 untuk anonymous
        user = update.effective_user
        mode_uid = user.id if user and user.id == OWNER_TELEGRAM_ID else 0
        try:
            await message.reply_text(
                "👋 Pakai: <code>/g pertanyaan</code>\n\n"
                f"Contoh:\n"
                f"<code>/g berita IDX hari ini?</code>\n"
                f"<code>/g research BBCA</code>\n"
                f"<code>/g kondisi market global gimana?</code>\n\n"
                f"<i>Mode aktif: {get_mode(mode_uid)}</i>",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass
        return

    await _process_group_ai_query(update, parts[1])


# ═══════════════════════════════════════════════════════════════════════════════
# METHOD 2: Reply ke bot message — natural conversation
# ═══════════════════════════════════════════════════════════════════════════════

async def handle_reply_to_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner reply ke pesan bot di grup → treat as AI query.

    Safety: verify reply_to_message.from_user.id == bot.id supaya kalau Privacy
    Mode OFF (bot lihat semua reply), kita ga proses reply yang bukan ke bot.
    """
    message = update.message
    if not message or not message.reply_to_message:
        return
    # Verify reply target is the bot itself
    replied_user = message.reply_to_message.from_user
    if not replied_user or replied_user.id != context.bot.id:
        return

    if not _is_owner_or_trusted_anon(update):
        return

    if not message.text or not message.text.strip():
        return
    # Skip kalau text udah berupa command (biar ga double-fire dengan /g atau lainnya)
    if message.text.startswith("/"):
        return

    await _process_group_ai_query(update, message.text.strip())


# ═══════════════════════════════════════════════════════════════════════════════
# METHOD 3: @bot mention — fallback (works di desktop, kadang bentrok inline mobile)
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_mention_text(message_text: str, entities, bot_username: str) -> str | None:
    """Return text setelah strip bot mention. None kalau bot ga di-mention."""
    if not entities or not bot_username:
        return None
    bot_handle = f"@{bot_username.lower()}"
    for entity in entities:
        if entity.type != MessageEntity.MENTION:
            continue
        mention_text = message_text[entity.offset:entity.offset + entity.length]
        if mention_text.lower() != bot_handle:
            continue
        stripped = (message_text[:entity.offset]
                    + message_text[entity.offset + entity.length:])
        return stripped.strip()
    return None


async def handle_group_mention(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Process mention bot di grup. Owner-only; non-owner silent skip."""
    message = update.message
    if not message or not message.text or not message.entities:
        return

    bot_username = context.bot.username or ""
    text_after_mention = _extract_mention_text(
        message.text, message.entities, bot_username,
    )
    if text_after_mention is None:
        return  # bot tidak di-mention

    if not _is_owner_or_trusted_anon(update):
        return

    if not text_after_mention:
        try:
            await message.reply_text(
                "👋 Tag aku + pertanyaan. Contoh:\n"
                f"<code>@{bot_username} berita IDX hari ini?</code>\n\n"
                f"Atau pakai cara lebih reliable:\n"
                f"<code>/g pertanyaan</code>  (no inline conflict)\n"
                f"Reply ke pesan bot ini  (natural)\n\n"
                f"<i>Mode aktif: {get_mode(update.effective_user.id if update.effective_user and update.effective_user.id == OWNER_TELEGRAM_ID else 0)}</i>",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass
        return

    await _process_group_ai_query(update, text_after_mention)


# ═══════════════════════════════════════════════════════════════════════════════
# DEBUG: /whoami — quick chat_id/user_id probe untuk setup TRUSTED_GROUP_IDS
# ═══════════════════════════════════════════════════════════════════════════════

async def cmd_whoami(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """`/whoami` — return chat_id + user_id + sender_chat info. Owner-only.

    Useful saat owner mau setup TRUSTED_GROUP_IDS env var — ketik di target
    grup, bot reply dengan chat.id yang bisa di-copy ke env var.

    Anonymous admin friendly: reply tetap muncul (sebelum owner check)
    supaya owner bisa identify chat_id walau lagi anonymous mode.
    """
    message = update.message
    if not message or not message.chat:
        return

    chat = message.chat
    user = update.effective_user
    sender_chat = getattr(message, "sender_chat", None)

    is_anon_admin = bool(
        sender_chat and chat and sender_chat.id == chat.id
    )

    lines = [
        "🔍 <b>whoami</b>",
        "",
        f"<b>Chat</b>:  <code>{chat.id}</code>",
        f"  type: {chat.type}",
        f"  title: {chat.title or '-'}",
        "",
        f"<b>User</b>: <code>{user.id if user else '?'}</code>",
        f"  name: {(user.first_name or '-') if user else '-'}",
        f"  username: @{(user.username or '-') if user else '-'}",
    ]
    if sender_chat:
        lines.append("")
        lines.append(f"<b>Sender Chat</b>: <code>{sender_chat.id}</code>")
        lines.append(f"  title: {sender_chat.title or '-'}")
    if is_anon_admin:
        lines.append("")
        lines.append("📌 <i>Posting via anonymous admin mode.</i>")
        lines.append(f"Add ke env: <code>TRUSTED_GROUP_IDS={chat.id}</code>")

    # Owner check: only owner OR anonymous in trusted-group sees full info.
    # Untuk debug purposes, allow ALL admin posts saat chat.type group/supergroup
    # supaya owner bisa probe chat_id sebelum whitelist.
    if not _is_owner(user) and not is_anon_admin:
        return  # silent skip random users

    try:
        await message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)
    except Exception:
        pass
