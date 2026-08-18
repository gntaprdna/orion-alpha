"""telegram_bot.handlers.portfolio_chat — Portfolio AI handler (owner only)."""
import asyncio
import logging
import re
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from telegram_bot.config import OWNER_TELEGRAM_ID
from core.config import WIB

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# HISTORY RENDERER — Opsi A (1 baris per trade) + pagination + filter + period
# ═══════════════════════════════════════════════════════════════════════════════

_HIST_PAGE_SIZE = 10


def _rp_compact(n: float) -> str:
    """Format Rp compact: +Rp 101k / -Rp 27k / +Rp 1.2M."""
    sign    = "+" if n >= 0 else "−"
    abs_n   = abs(n)
    if abs_n >= 1_000_000:
        return f"{sign}Rp {abs_n / 1_000_000:.1f}M"
    if abs_n >= 1_000:
        return f"{sign}Rp {abs_n / 1_000:.0f}k"
    return f"{sign}Rp {abs_n:.0f}"


def _hist_state(context: ContextTypes.DEFAULT_TYPE) -> dict:
    """Get/init state history per-user (stored di user_data)."""
    if "hist_state" not in context.user_data:
        context.user_data["hist_state"] = {
            "filter": "all",   # all | win | loss
            "period": "all",   # 30d | all
            "page":   1,
        }
    return context.user_data["hist_state"]


def _filter_sort_history(all_closed: list[dict], state: dict) -> list[dict]:
    """Apply filter + period + default sort (date desc)."""
    from core.portfolio import calc_pnl

    # Compute net pnl per trade (attach for filter/sort)
    enriched = []
    for p in all_closed:
        exit_p = p.get("exit_price") or p["entry_price"]
        pnl    = calc_pnl(p, exit_p)
        enriched.append({**p, "_net_pnl": pnl["raw_pnl"], "_pct_pnl": pnl["pct_pnl"]})

    # Filter
    f = state.get("filter", "all")
    if f == "win":
        enriched = [p for p in enriched if p["_net_pnl"] > 0]
    elif f == "loss":
        enriched = [p for p in enriched if p["_net_pnl"] < 0]

    # Period
    if state.get("period") == "30d":
        cutoff = datetime.now(WIB).replace(tzinfo=None) - timedelta(days=30)
        def _parse(s):
            try:
                return datetime.strptime((s or "").split(" ", 1)[0], "%Y-%m-%d")
            except Exception:
                return datetime.min
        enriched = [p for p in enriched if _parse(p.get("date_close")) >= cutoff]

    # Sort: date_close desc (terbaru dulu)
    def _sortkey(p):
        try:
            return datetime.strptime((p.get("date_close") or "").split(" ", 1)[0], "%Y-%m-%d")
        except Exception:
            return datetime.min
    enriched.sort(key=_sortkey, reverse=True)

    return enriched


def _format_hist_line(p: dict) -> str:
    """1-baris per trade (Opsi A). HTML-safe."""
    emo  = "🟢" if p["_net_pnl"] > 0 else "🔴" if p["_net_pnl"] < 0 else "⚪"
    code = p.get("code", "—")
    pid  = p.get("id", 0)
    pct  = p["_pct_pnl"]
    return (
        f"{emo} <b>{code}</b> <code>#{pid}</code> · "
        f"{'+' if pct >= 0 else '−'}{abs(pct):.1f}% · "
        f"{_rp_compact(p['_net_pnl'])}"
    )


def _render_history(context: ContextTypes.DEFAULT_TYPE) -> tuple[str, InlineKeyboardMarkup]:
    """Render paginated history + keyboard. Return (text, markup)."""
    from core.portfolio import get_closed_positions

    state = _hist_state(context)
    all_closed = get_closed_positions(limit=10_000)
    filtered   = _filter_sort_history(all_closed, state)

    total      = len(filtered)
    total_all  = len(all_closed)
    win_count  = sum(1 for p in filtered if p["_net_pnl"] > 0)
    loss_count = sum(1 for p in filtered if p["_net_pnl"] < 0)

    if total == 0:
        lines = ["📋 <b>Riwayat Trade</b>", "", "<i>Tidak ada trade sesuai filter.</i>"]
        net_line = ""
    else:
        # Pagination
        page  = max(1, state.get("page", 1))
        pages = max(1, (total + _HIST_PAGE_SIZE - 1) // _HIST_PAGE_SIZE)
        page  = min(page, pages)
        state["page"] = page  # persist clamp

        start = (page - 1) * _HIST_PAGE_SIZE
        end   = start + _HIST_PAGE_SIZE
        chunk = filtered[start:end]

        # Stats for full filtered (not just page)
        net_total = sum(p["_net_pnl"] for p in filtered)
        wr        = win_count / total * 100 if total else 0

        # Header
        f_label = {"all": "Semua", "win": "Win", "loss": "Loss"}[state["filter"]]
        p_label = {"all": "All time", "30d": "30 hari"}[state["period"]]
        header = (
            f"📋 <b>Riwayat · {total} trade</b>\n"
            f"<i>Filter: {f_label} · Periode: {p_label} · "
            f"Halaman {page}/{pages}</i>\n"
        )

        lines = [header]
        for p in chunk:
            lines.append(_format_hist_line(p))

        # Footer
        net_line = (
            f"\nNet {_rp_compact(net_total)} · "
            f"WR <b>{wr:.0f}%</b> "
            f"(🟢 {win_count} · 🔴 {loss_count})"
        )
        lines.append(net_line)

    text = "\n".join(lines)

    # ── Keyboard ──
    rows = []

    # Filter row
    f = state["filter"]
    rows.append([
        InlineKeyboardButton(("✓ Semua" if f == "all"  else "Semua"), callback_data="pf:hist:f:all"),
        InlineKeyboardButton(("✓ Win"   if f == "win"  else "🟢 Win"),  callback_data="pf:hist:f:win"),
        InlineKeyboardButton(("✓ Loss"  if f == "loss" else "🔴 Loss"), callback_data="pf:hist:f:loss"),
    ])

    # Period row
    per = state["period"]
    rows.append([
        InlineKeyboardButton(("✓ 30 hari"  if per == "30d" else "🕐 30 hari"),  callback_data="pf:hist:p:30d"),
        InlineKeyboardButton(("✓ All time" if per == "all" else "📅 All time"), callback_data="pf:hist:p:all"),
    ])

    # Pagination — tampil cuma kalau >1 page
    if total > 0:
        pages = max(1, (total + _HIST_PAGE_SIZE - 1) // _HIST_PAGE_SIZE)
        if pages > 1:
            page = state["page"]
            pag_row = []
            if page > 1:
                pag_row.append(InlineKeyboardButton("← Prev", callback_data="pf:hist:page:prev"))
            pag_row.append(InlineKeyboardButton(f"{page}/{pages}", callback_data="pf:hist:noop"))
            if page < pages:
                pag_row.append(InlineKeyboardButton("Next →", callback_data="pf:hist:page:next"))
            rows.append(pag_row)

    # Menu row
    rows.append([InlineKeyboardButton("← Menu", callback_data="pf:menu")])

    return text, InlineKeyboardMarkup(rows)


def _is_owner(update: Update) -> bool:
    user = update.effective_user
    return (
        user is not None
        and OWNER_TELEGRAM_ID > 0
        and user.id == OWNER_TELEGRAM_ID
    )


def _portfolio_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard utama mode portfolio."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📊 Portofolio", callback_data="pf:summary"),
            InlineKeyboardButton("📋 History",    callback_data="pf:history"),
        ],
        [
            InlineKeyboardButton("➕ Cara Beli",  callback_data="pf:help_beli"),
            InlineKeyboardButton("✖️ Cara Tutup", callback_data="pf:help_tutup"),
        ],
        [
            InlineKeyboardButton("📤 Export XLSX", callback_data="pf:export"),
            InlineKeyboardButton("🔄 Reset chat",  callback_data="pf:reset"),
        ],
    ])


def _result_keyboard() -> InlineKeyboardMarkup:
    """Tombol ringkas buat refresh / balik ke menu setelah lihat hasil."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔄 Refresh", callback_data="pf:summary"),
        InlineKeyboardButton("📋 History", callback_data="pf:history"),
        InlineKeyboardButton("← Menu",     callback_data="pf:menu"),
    ]])


_WELCOME_MSG = (
    "📊 <b>Mode: Portfolio Agent</b>\n\n"
    "Pakai tombol di bawah, atau ketik langsung:\n\n"
    "• <code>beli BBCA 10 lot 9400</code>\n"
    "• <code>tutup BBCA di 9700</code>\n"
    "• <code>portofolio</code> / <code>riwayat</code>\n\n"
    "<i>Data tersimpan lokal di SQLite. Owner only.</i>"
)


async def cmd_portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/portfolio — Switch ke mode Portfolio AI."""
    if not _is_owner(update):
        return

    uid = update.effective_user.id
    from telegram_bot.handlers.ai_chat import set_mode
    set_mode(uid, "portfolio")

    await update.message.reply_text(
        _WELCOME_MSG,
        parse_mode=ParseMode.HTML,
        reply_markup=_portfolio_keyboard(),
    )


# ─── Callback handler ─────────────────────────────────────────────────────────

_HELP_BELI = (
    "➕ <b>Cara Catat Posisi Beli</b>\n\n"
    "Format dasar:\n"
    "<code>beli KODE JUMLAH lot HARGA</code>\n\n"
    "Dengan SL/TP:\n"
    "<code>beli BBCA 10 lot 9400 sl 9200 tp1 9700</code>\n\n"
    "Trade lampau (tambah tanggal):\n"
    "<code>beli BBCA 10 lot 9400 tgl 15 april 2026</code>\n"
    "<code>beli TLKM 5 lot 3200 tgl 2026-04-10</code>\n\n"
    "Dengan catatan:\n"
    "<code>beli GOTO 50 lot 120 catatan pullback entry</code>"
)

_HELP_TUTUP = (
    "✖️ <b>Cara Tutup Posisi</b>\n\n"
    "Format dasar:\n"
    "<code>tutup KODE di HARGA</code>\n\n"
    "Pakai ID (kalau ada beberapa posisi sama kode):\n"
    "<code>tutup #3 di 9700</code>\n\n"
    "Dengan tanggal keluar:\n"
    "<code>tutup BBCA di 9700 tgl 20 april 2026</code>\n\n"
    "<b>Tips:</b> ketik <code>posisi BBCA</code> dulu untuk lihat ID posisi-posisi BBCA."
)


async def callback_portfolio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback tombol mode portfolio."""
    query = update.callback_query
    if not _is_owner(update):
        await query.answer("🔒 Owner only.", show_alert=True)
        return

    await query.answer()
    action = query.data.split(":", 1)[1]

    # ── Menu utama ──
    if action == "menu":
        await query.edit_message_text(
            _WELCOME_MSG,
            parse_mode=ParseMode.HTML,
            reply_markup=_portfolio_keyboard(),
        )
        return

    # ── Portofolio summary ──
    if action == "summary":
        loop = asyncio.get_event_loop()
        from ai.portfolio_agent import get_portfolio_summary
        try:
            result = await loop.run_in_executor(None, get_portfolio_summary)
        except Exception as e:
            result = f"❌ Error: {str(e)[:200]}"
        await _safe_edit(query, result, _result_keyboard())
        return

    # ── Riwayat trade (rich UI) ──
    if action == "history":
        # Reset state to page 1 ketika masuk dari menu
        _hist_state(context)["page"] = 1
        text, kb = _render_history(context)
        await _safe_edit(query, text, kb)
        return

    # ── History: filter change ──
    if action.startswith("hist:"):
        sub = action.split(":", 1)[1]   # e.g. "f:all" or "page:next"
        state = _hist_state(context)

        if sub.startswith("f:"):
            new_f = sub.split(":", 1)[1]
            if new_f in ("all", "win", "loss"):
                state["filter"] = new_f
                state["page"]   = 1
        elif sub.startswith("p:"):
            new_p = sub.split(":", 1)[1]
            if new_p in ("all", "30d"):
                state["period"] = new_p
                state["page"]   = 1
        elif sub == "page:prev":
            state["page"] = max(1, state.get("page", 1) - 1)
        elif sub == "page:next":
            state["page"] = state.get("page", 1) + 1
        elif sub == "noop":
            await query.answer()
            return   # page indicator, ga do apa-apa

        text, kb = _render_history(context)
        await _safe_edit(query, text, kb)
        return

    # ── Cara Beli ──
    if action == "help_beli":
        await query.edit_message_text(
            _HELP_BELI,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="pf:menu"),
            ]]),
        )
        return

    # ── Cara Tutup ──
    if action == "help_tutup":
        await query.edit_message_text(
            _HELP_TUTUP,
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="pf:menu"),
            ]]),
        )
        return

    # ── Export (trigger /export handler) ──
    if action == "export":
        from types import SimpleNamespace
        from telegram_bot.handlers.export import cmd_export
        # cmd_export hanya baca effective_user + message (reply_document/reply_text).
        # SimpleNamespace lebih robust vs class-in-function kalau cmd_export tambah atribut.
        shim = SimpleNamespace(
            effective_user=query.from_user,
            message=query.message,
        )
        await cmd_export(shim, context)
        return

    # ── Reset portfolio chat ──
    if action == "reset":
        from ai.portfolio_agent import clear_history
        clear_history(query.from_user.id)
        await query.edit_message_text(
            "🔄 <b>Portfolio chat direset.</b>\n\nHistory kosong, siap percakapan baru.",
            parse_mode=ParseMode.HTML,
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="pf:menu"),
            ]]),
        )
        return


async def _safe_edit(query, text: str, keyboard: InlineKeyboardMarkup):
    """Edit message; fallback kirim pesan baru kalau edit fail (text panjang, dsb)."""
    try:
        await query.edit_message_text(
            text, parse_mode=ParseMode.HTML, reply_markup=keyboard,
        )
    except Exception as e:
        logger.warning(f"[portfolio] edit gagal: {e}, kirim pesan baru")
        try:
            await query.message.reply_text(
                text, parse_mode=ParseMode.HTML, reply_markup=keyboard,
            )
        except Exception:
            # Last resort: plain text
            plain = re.sub(r"<[^>]+>", "", text)
            await query.message.reply_text(plain[:4000])


async def cmd_po_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """/poreset — Reset portfolio chat history."""
    if not _is_owner(update):
        return
    from ai.portfolio_agent import clear_history
    clear_history(update.effective_user.id)
    await update.message.reply_text("🔄 Portfolio chat direset.")


_RIWAYAT_KEYWORDS = {
    "riwayat", "history", "riwayat trade", "trade history",
    "trade terakhir", "riwayat trading",
}


async def handle_portfolio_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle pesan portfolio dari owner."""
    if not _is_owner(update):
        return

    message = update.message.text or ""
    if not message.strip():
        return

    # Intercept "riwayat" keyword → rich UI dengan pagination/filter
    if message.strip().lower() in _RIWAYAT_KEYWORDS:
        _hist_state(context)["page"] = 1
        text, kb = _render_history(context)
        await update.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=kb)
        return

    uid = update.effective_user.id
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        from ai.portfolio_agent import chat
        response = await loop.run_in_executor(None, chat, uid, message)
    except Exception as e:
        logger.error(f"Portfolio chat error: {e}", exc_info=True)
        response = f"❌ Error: {str(e)[:200]}"

    try:
        await update.message.reply_text(response, parse_mode=ParseMode.HTML)
    except Exception:
        plain = re.sub(r"<[^>]+>", "", response)
        await update.message.reply_text(plain[:4000])


async def portfolio_alert_job(context: ContextTypes.DEFAULT_TYPE):
    """Job queue — cek SL/TP proximity setiap 15 menit saat jam bursa."""
    if not OWNER_TELEGRAM_ID or OWNER_TELEGRAM_ID <= 0:
        return

    from core.portfolio import check_sl_tp_alerts
    from datetime import datetime
    from core.config import WIB

    now = datetime.now(WIB)
    if now.weekday() >= 5:
        return
    if not (9 <= now.hour < 16):
        return

    try:
        alerts = await asyncio.get_event_loop().run_in_executor(None, check_sl_tp_alerts)
    except Exception as e:
        logger.error(f"Portfolio alert job — check_sl_tp_alerts gagal: {e}")
        return

    if not alerts:
        return

    # Per-alert try/except supaya satu send error (rate limit, Telegram API down)
    # ga blokir alert lain di batch yg sama.
    for alert in alerts:
        try:
            msg = (
                f"{alert['warning']}\n\n"
                f"<b>{alert['code']}</b> — Posisi ID #{alert['id']}\n"
                f"Entry: <code>Rp {alert['entry']:,.0f}</code>\n"
                f"Harga kini: <code>Rp {alert['current']:,.0f}</code> "
                f"(<b>{'+' if alert['pct_pnl'] >= 0 else ''}{alert['pct_pnl']:.1f}%</b>)\n"
            )
            if alert.get("sl"):
                msg += f"SL: <code>Rp {alert['sl']:,.0f}</code>\n"
            if alert.get("tp1"):
                msg += f"TP1: <code>Rp {alert['tp1']:,.0f}</code>\n"

            await context.bot.send_message(
                chat_id=OWNER_TELEGRAM_ID,
                text=msg,
                parse_mode=ParseMode.HTML,
            )
        except Exception as e:
            logger.error(f"Portfolio alert send gagal (pos {alert.get('id')}): {e}")
