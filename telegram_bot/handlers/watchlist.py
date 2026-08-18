"""telegram_bot.handlers.watchlist — /watchlist personal.

Commands:
  /watchlist                — list watchlist pribadi
  /watchlist add BBCA MINA  — tambah (multiple OK)
  /watchlist del BBCA       — hapus
  /watchlist clear          — hapus semua (konfirmasi)
  /watchlist scan           — scan swing setup untuk personal + default
"""
import asyncio
import html
import logging
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core import saas
from core import watchlist as wl
from core.config import WIB
from core.signal_engine import generate_signal
from telegram_bot.keyboards import upgrade_keyboard
from telegram_bot.loading import Loading

logger = logging.getLogger(__name__)


def _confirm_clear_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🗑 Ya, hapus semua", callback_data="wl:clear_confirm"),
        InlineKeyboardButton("❌ Batal",            callback_data="wl:clear_cancel"),
    ]])


# ── Formatter ─────────────────────────────────────────────────────────────────

def _format_list(codes: list[dict]) -> str:
    if not codes:
        return (
            "⭐ <b>Watchlist Pribadi</b>\n\n"
            "<i>Masih kosong. Watchlist default (62 saham) tetap dipantau.</i>\n\n"
            "<b>Tambah saham:</b>\n"
            "<code>/watchlist add MINA</code>\n"
            "<code>/watchlist add AUTO ARNA ADHI</code>\n\n"
            "<i>Max 50 saham per user.</i>"
        )

    lines = [f"⭐ <b>Watchlist Pribadi</b> · {len(codes)} saham\n"]
    # Format kolom 3 per baris biar compact
    col_width = 3
    rows = []
    row: list[str] = []
    for c in codes:
        note = html.escape(c["note"]) if c["note"] else ""
        disp = f"<code>{c['code']}</code>"
        if note:
            disp += f" <i>({note[:15]})</i>"
        row.append(disp)
        if len(row) == col_width:
            rows.append(" · ".join(row))
            row = []
    if row:
        rows.append(" · ".join(row))

    lines.extend(rows)
    lines.append("")
    lines.append(
        "<i>Hapus: /watchlist del KODE  ·  "
        "Scan: /watchlist scan</i>"
    )
    return "\n".join(lines)


# ── Command handler ───────────────────────────────────────────────────────────

async def cmd_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    # Gate ke Starter+ (sejalan dengan /alert)
    if not saas.can_use_watchlist(uid):
        await update.message.reply_text(
            "🔒 <b>Watchlist pribadi</b> tersedia mulai paket <b>Starter</b> "
            "(Rp 49.000/bulan).",
            parse_mode=ParseMode.HTML,
            reply_markup=upgrade_keyboard(),
        )
        return

    args = context.args or []

    # Tanpa args → list
    if not args:
        codes = wl.list_codes(uid)
        await update.message.reply_text(
            _format_list(codes), parse_mode=ParseMode.HTML,
        )
        return

    sub = args[0].lower()

    # /watchlist add CODE [CODE2 ...]
    if sub == "add":
        if len(args) < 2:
            await update.message.reply_text(
                "❌ Format: <code>/watchlist add KODE [KODE2 ...]</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        result = wl.add_codes(uid, args[1:])
        added   = [c for c, s in result.items() if s == "added"]
        exists  = [c for c, s in result.items() if s == "exists"]
        invalid = [c for c, s in result.items() if s == "invalid"]
        limit   = [c for c, s in result.items() if s == "limit"]

        lines = ["⭐ <b>Watchlist update</b>"]
        if added:
            lines.append(f"✅ Ditambah: {' '.join(f'<code>{c}</code>' for c in added)}")
        if exists:
            lines.append(f"ℹ️ Sudah ada: {' '.join(f'<code>{c}</code>' for c in exists)}")
        if invalid:
            lines.append(f"❌ Invalid: {' '.join(f'<code>{c}</code>' for c in invalid)}")
        if limit:
            lines.append(
                f"⚠️ Kena limit {wl.MAX_CODES_PER_USER} saham, ga masuk: "
                f"{' '.join(f'<code>{c}</code>' for c in limit)}"
            )
        lines.append(f"\n<i>Total watchlist sekarang: {wl.count_codes(uid)} saham</i>")
        await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)
        return

    # /watchlist del CODE
    if sub in ("del", "remove", "hapus"):
        if len(args) != 2:
            await update.message.reply_text(
                "❌ Format: <code>/watchlist del KODE</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        code = args[1].upper().strip()
        if wl.remove_code(uid, code):
            await update.message.reply_text(
                f"🗑 <code>{code}</code> dihapus dari watchlist.",
                parse_mode=ParseMode.HTML,
            )
        else:
            await update.message.reply_text(
                f"❌ <code>{code}</code> ga ada di watchlist.",
                parse_mode=ParseMode.HTML,
            )
        return

    # /watchlist clear
    if sub == "clear":
        n = wl.count_codes(uid)
        if n == 0:
            await update.message.reply_text("ℹ️ Watchlist udah kosong.")
            return
        await update.message.reply_text(
            f"⚠️ <b>Konfirmasi hapus semua watchlist</b>\n\n"
            f"Lu punya <b>{n}</b> saham di watchlist pribadi. Yakin hapus semua?",
            parse_mode=ParseMode.HTML,
            reply_markup=_confirm_clear_kb(),
        )
        return

    # /watchlist scan
    if sub == "scan":
        await _do_scan(update, uid)
        return

    await update.message.reply_text(
        "❌ Subcommand ga dikenal.\n\n"
        "Valid: <code>add</code>, <code>del</code>, <code>clear</code>, <code>scan</code>",
        parse_mode=ParseMode.HTML,
    )


# ── Callback handler ──────────────────────────────────────────────────────────

async def callback_watchlist(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0

    if not saas.can_use_watchlist(uid):
        await query.answer("🔒 Starter+ only — ketik /upgrade", show_alert=True)
        return

    await query.answer()
    action = query.data.split(":", 1)[1]

    if action == "clear_cancel":
        await query.edit_message_text("❌ Dibatalkan. Watchlist tetap utuh.")
        return
    if action == "clear_confirm":
        n = wl.clear_user(uid)
        await query.edit_message_text(
            f"🗑 <b>{n} saham</b> dihapus dari watchlist pribadi.",
            parse_mode=ParseMode.HTML,
        )
        return


async def callback_qwl(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """One-tap "+Watchlist" dari signal card. callback_data: qwl:CODE."""
    query = update.callback_query
    user  = query.from_user
    uid   = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_watchlist(uid):
        await query.answer(
            "🔒 Watchlist personal mulai paket Starter. Ketik /upgrade.",
            show_alert=True,
        )
        return

    parts = query.data.split(":", 1)
    if len(parts) != 2:
        await query.answer("⚠️ Data callback rusak", show_alert=True)
        return
    code = parts[1].upper().strip()

    try:
        result = wl.add_codes(uid, [code], note="Auto: dari signal card")
    except Exception as e:
        await query.answer(f"❌ {str(e)[:60]}", show_alert=True)
        return

    status = result.get(code, "unknown")
    if status == "added":
        await query.answer(f"⭐ {code} ditambah ke watchlist", show_alert=False)
    elif status == "exists":
        await query.answer(f"ℹ️ {code} sudah ada di watchlist", show_alert=False)
    else:
        await query.answer(f"⚠️ {code}: {status}", show_alert=True)


# ── Scan logic ────────────────────────────────────────────────────────────────

async def _do_scan(update: Update, uid: int):
    """Scan swing setup untuk (default + personal watchlist)."""
    codes = wl.get_effective_codes(uid)
    personal_count = wl.count_codes(uid)

    async with Loading(
        update,
        f"Scan {len(codes)} saham (62 default + {personal_count} personal)...",
    ) as msg:
        loop = asyncio.get_event_loop()
        hits = []
        for code in codes:
            try:
                r = await loop.run_in_executor(None, generate_signal, code)
            except Exception:
                continue
            if r is None:
                continue
            setup = r.get("swing_setup") or {}
            if setup and setup.get("quality", 0) >= 60:
                hits.append((code, r, setup))

        hits.sort(key=lambda x: x[2].get("quality", 0), reverse=True)
        hits = hits[:15]

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M")

        lines = [
            f"⭐ <b>Scan Watchlist (Default + Pribadi)</b>",
            f"<i>{now_str} WIB · {len(hits)} setup ≥60 dari {len(codes)} saham</i>",
            "",
        ]

        if not hits:
            lines.append(
                "<i>Ga ada setup yg quality ≥ 60 saat ini. "
                "Coba lagi nanti atau turunin threshold manual.</i>"
            )
        else:
            personal_set = wl.get_personal_codes(uid)
            for code, r, setup in hits:
                q = setup.get("quality", 0)
                name = setup.get("setup_type", "").replace("_", " ").title()
                direction = setup.get("direction", "")
                emo = "🟢" if direction == "bullish" else "🔴"
                price = r.get("price", 0)
                tag  = " ⭐" if code in personal_set else ""
                lines.append(
                    f"{emo} <b>{code}</b>{tag} · Q{q}/100 · {name}\n"
                    f"   Harga <code>Rp {price:,.0f}</code>"
                )

        lines.append("")
        lines.append("<i>⭐ = dari watchlist pribadi · Bukan rekomendasi, DYOR.</i>")

        await msg.finalize("\n".join(lines), parse_mode=ParseMode.HTML)
