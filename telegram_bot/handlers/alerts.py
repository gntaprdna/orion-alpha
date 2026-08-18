"""telegram_bot.handlers.alerts — Personal price alerts.

Commands:
  /alert                    — list alert aktif
  /alert BBCA >9500         — bikin alert "BBCA di atas 9500"
  /alert BBCA <9000 catatan — bikin alert dgn catatan
  /alert del 5              — hapus alert id 5
  /alert clear              — hapus semua alert aktif

Background job: check_alerts_job() dipanggil tiap 15 menit saat jam bursa.
"""
import asyncio
import html
import logging
import re
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from core import alerts as alerts_db
from core import saas
from core.config import WIB
from core.data import get_price
from telegram_bot.keyboards import upgrade_keyboard


def _confirm_clear_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🗑 Ya, hapus semua", callback_data="alert:clear_confirm"),
        InlineKeyboardButton("❌ Batal",            callback_data="alert:clear_cancel"),
    ]])

logger = logging.getLogger(__name__)

MAX_ALERTS_PER_USER = 20


# ── Parsing ────────────────────────────────────────────────────────────────────

_RE_ALERT = re.compile(r"^([A-Z]{2,6})\s*([<>])\s*(\d+(?:\.\d+)?)\s*(.*)$", re.IGNORECASE)


def _parse_alert_args(args_text: str) -> tuple[str, str, float, str] | None:
    """Parse 'BBCA >9500 entry plan' → ('BBCA', '>', 9500.0, 'entry plan').
    Return None kalau tidak match format."""
    m = _RE_ALERT.match(args_text.strip())
    if not m:
        return None
    code, op, thr_str, note = m.groups()
    try:
        thr = float(thr_str)
    except ValueError:
        return None
    return code.upper(), op, thr, (note or "").strip()


# ── Formatter ─────────────────────────────────────────────────────────────────

def _format_alert_list(alerts: list[dict]) -> str:
    if not alerts:
        return (
            "🔔 <b>Price Alert</b>\n\n"
            "<i>Belum ada alert aktif.</i>\n\n"
            "Buat alert dengan format:\n"
            "<code>/alert BBCA &gt;9500</code>\n"
            "<code>/alert TLKM &lt;3000 cut loss plan</code>"
        )

    lines = [f"🔔 <b>Price Alert</b> — {len(alerts)} aktif\n"]
    for a in alerts:
        op_sym = "≥" if a["operator"] == ">" else "≤"
        safe_note = html.escape(a["note"]) if a.get("note") else ""
        note_str = f" · <i>{safe_note}</i>" if safe_note else ""
        lines.append(
            f"<code>#{a['id']:<3}</code> <b>{a['code']}</b> {op_sym} "
            f"Rp {a['threshold']:,.0f}{note_str}"
        )
    lines.append("")
    lines.append("<i>Hapus: /alert del &lt;id&gt;  ·  Reset: /alert clear</i>")
    return "\n".join(lines)


# ── Command handler ───────────────────────────────────────────────────────────

async def cmd_alert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_alert(uid):
        await update.message.reply_text(
            "🔒 <b>Price Alert</b> tersedia mulai paket <b>Starter</b> (Rp 49.000/bulan).",
            parse_mode=ParseMode.HTML,
            reply_markup=upgrade_keyboard(),
        )
        return

    args_text = " ".join(context.args or []).strip()

    # /alert (no args) → list
    if not args_text:
        active = alerts_db.list_alerts(uid, status="active")
        await update.message.reply_text(
            _format_alert_list(active),
            parse_mode=ParseMode.HTML,
        )
        return

    # /alert del <id>
    if args_text.lower().startswith("del"):
        parts = args_text.split()
        if len(parts) != 2 or not parts[1].isdigit():
            await update.message.reply_text(
                "❌ Format: <code>/alert del &lt;id&gt;</code>",
                parse_mode=ParseMode.HTML,
            )
            return
        alert_id = int(parts[1])
        if alerts_db.delete_alert(uid, alert_id):
            await update.message.reply_text(f"✅ Alert #{alert_id} dihapus.")
        else:
            await update.message.reply_text(
                f"❌ Alert #{alert_id} tidak ditemukan atau bukan milikmu."
            )
        return

    # /alert clear — wajib konfirmasi
    if args_text.lower() == "clear":
        n = alerts_db.count_active_alerts(uid)
        if n == 0:
            await update.message.reply_text("ℹ️ Ga ada alert aktif yg bisa dihapus.")
            return
        await update.message.reply_text(
            f"⚠️ <b>Konfirmasi hapus semua alert</b>\n\n"
            f"Lu punya <b>{n}</b> alert aktif. Yakin mau hapus semua?",
            parse_mode=ParseMode.HTML,
            reply_markup=_confirm_clear_kb(),
        )
        return

    # /alert CODE OP THRESHOLD [note]
    parsed = _parse_alert_args(args_text)
    if not parsed:
        await update.message.reply_text(
            "❌ Format salah.\n\n"
            "<b>Contoh:</b>\n"
            "<code>/alert BBCA &gt;9500</code>\n"
            "<code>/alert TLKM &lt;3000 cut loss</code>\n"
            "<code>/alert</code> untuk lihat semua",
            parse_mode=ParseMode.HTML,
        )
        return

    code, op, thr, note = parsed

    # Cap per-user
    if alerts_db.count_active_alerts(uid) >= MAX_ALERTS_PER_USER:
        await update.message.reply_text(
            f"❌ Max {MAX_ALERTS_PER_USER} alert aktif per user.\n"
            f"Hapus alert lama dulu: <code>/alert del &lt;id&gt;</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    # Validate current price untuk sanity check
    try:
        p = get_price(code)
        if not p or not p.get("price"):
            await update.message.reply_text(
                f"⚠️ Kode <b>{code}</b> ga ketemu di yfinance. Alert tetap dibuat tapi cek ejaan.",
                parse_mode=ParseMode.HTML,
            )
            cur_price = None
        else:
            cur_price = p["price"]
    except Exception:
        cur_price = None

    # Warn kalau threshold udah tercapai sekarang
    preview = ""
    if cur_price is not None:
        already = (op == ">" and cur_price > thr) or (op == "<" and cur_price < thr)
        if already:
            op_word = "di atas" if op == ">" else "di bawah"
            preview = (
                f"\n\n⚠️ <i>Harga sekarang Rp {cur_price:,.0f} — "
                f"udah {op_word} threshold. Alert bakal langsung trigger pas checker jalan.</i>"
            )
        else:
            gap_pct = abs(cur_price - thr) / cur_price * 100
            preview = f"\n\n<i>Harga sekarang Rp {cur_price:,.0f} ({gap_pct:.1f}% dari threshold)</i>"

    try:
        new_id = alerts_db.add_alert(uid, code, op, thr, note)
    except ValueError as e:
        await update.message.reply_text(f"❌ {e}")
        return

    op_sym = "≥" if op == ">" else "≤"
    safe_note = html.escape(note) if note else ""
    note_str = f"\n📝 <i>{safe_note}</i>" if safe_note else ""
    await update.message.reply_text(
        f"🔔 <b>Alert #{new_id} dibuat</b>\n\n"
        f"<b>{code}</b> {op_sym} Rp {thr:,.0f}{note_str}"
        f"{preview}\n\n"
        f"<i>Checker jalan tiap 15 menit saat jam bursa.</i>",
        parse_mode=ParseMode.HTML,
    )


# ── Confirm clear callback ────────────────────────────────────────────────────

async def callback_alert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0
    await query.answer()

    action = query.data.split(":", 1)[1]
    if action == "clear_cancel":
        await query.edit_message_text("❌ Dibatalkan. Alert tetap aktif.")
        return

    if action == "clear_confirm":
        n = alerts_db.clear_user_alerts(uid)
        await query.edit_message_text(
            f"🗑 <b>{n} alert dihapus.</b>",
            parse_mode=ParseMode.HTML,
        )
        return


async def callback_qalert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """One-tap "Alert SL" / "Alert TP1" dari signal card.

    callback_data format: qalert:CODE:type:price
      type ∈ {"sl", "tp1"}: SL → operator '<' (price drops to SL),
                            TP1 → operator '>' (price hits TP1).
    """
    query = update.callback_query
    user  = query.from_user
    uid   = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_alert(uid):
        await query.answer(
            "🔒 /alert mulai paket Starter. Ketik /upgrade untuk info.",
            show_alert=True,
        )
        return

    parts = query.data.split(":")
    if len(parts) != 4:
        await query.answer("⚠️ Data callback rusak", show_alert=True)
        return
    _, code, atype, price_str = parts
    try:
        threshold = float(price_str)
    except ValueError:
        await query.answer("⚠️ Harga invalid", show_alert=True)
        return

    operator = "<" if atype == "sl" else ">"
    note = f"Auto: {atype.upper()} dari signal card"
    try:
        alert_id = alerts_db.add_alert(uid, code, operator, threshold, note)
    except Exception as e:
        await query.answer(f"❌ {str(e)[:60]}", show_alert=True)
        return

    label = "SL" if atype == "sl" else "TP1"
    await query.answer(
        f"✅ Alert #{alert_id} dibuat: {code} {operator} {int(threshold):,} ({label})".replace(",", "."),
        show_alert=True,
    )


# ── Background job: checker ───────────────────────────────────────────────────

async def check_alerts_job(context: ContextTypes.DEFAULT_TYPE):
    """Dipanggil tiap 15 menit. Cek semua alert aktif, trigger yg kena."""
    now = datetime.now(WIB)
    if now.weekday() >= 5:
        return
    if not (9 <= now.hour < 16):
        return

    active = alerts_db.get_all_active()
    if not active:
        return

    # Batch fetch prices per code (unik) — parallel biar event loop ga stuck
    # ~20s untuk 20+ alerts. yfinance tetap thread-safe via _yf_lock internal.
    distinct_codes = list({a["code"] for a in active})
    price_map: dict[str, float] = {}

    loop = asyncio.get_event_loop()

    async def _fetch(code: str):
        try:
            p = await loop.run_in_executor(None, get_price, code)
            if p and p.get("price"):
                price_map[code] = p["price"]
        except Exception as e:
            logger.warning(f"[ALERT] get_price({code}) error: {e}")

    await asyncio.gather(*(_fetch(c) for c in distinct_codes))

    triggered = 0
    for alert in active:
        price = price_map.get(alert["code"])
        if price is None:
            continue

        if not alerts_db.check_price_trigger(alert, price):
            continue

        # Triggered — kirim DM + mark
        op_sym = "menembus ke atas" if alert["operator"] == ">" else "turun di bawah"
        safe_note = html.escape(alert["note"]) if alert.get("note") else ""
        note_str = f"\n📝 <i>{safe_note}</i>" if safe_note else ""
        msg = (
            f"🔔 <b>Price Alert #{alert['id']}</b>\n\n"
            f"<b>{alert['code']}</b> {op_sym} <b>Rp {alert['threshold']:,.0f}</b>\n"
            f"💰 Harga sekarang: <b>Rp {price:,.0f}</b>{note_str}\n\n"
            f"<i>Dibuat: {alert['created_at']}</i>"
        )
        try:
            await context.bot.send_message(
                chat_id=alert["user_id"],
                text=msg,
                parse_mode=ParseMode.HTML,
            )
            alerts_db.mark_triggered(alert["id"], price)
            triggered += 1
            await asyncio.sleep(0.05)
        except TelegramError as e:
            logger.warning(f"[ALERT] send to {alert['user_id']} gagal: {e}")
        except Exception as e:
            logger.error(f"[ALERT] unexpected: {e}")

    if triggered:
        logger.info(f"[ALERT] {triggered} alert di-trigger dari {len(active)} aktif")
