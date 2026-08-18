"""telegram_bot.handlers.calculator — /kalkulator command."""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)


# ── Number helpers ────────────────────────────────────────────────────────────

def _parse_num(s: str) -> float:
    """Parse angka: support 10.000.000 / 10,000,000 / 9400 / 2.5."""
    s = s.strip()
    dot_cnt = s.count(".")
    com_cnt = s.count(",")
    if dot_cnt > 1:
        return float(s.replace(".", ""))
    if com_cnt > 1:
        return float(s.replace(",", ""))
    if dot_cnt == 1 and com_cnt == 1:
        if s.index(".") < s.index(","):
            return float(s.replace(".", "").replace(",", "."))
        return float(s.replace(",", ""))
    if com_cnt == 1:
        after = s.split(",")[1]
        if len(after) >= 3:
            return float(s.replace(",", ""))
        return float(s.replace(",", "."))
    return float(s)


def _rp(n: float, decimals: int = 0) -> str:
    """'9400.0' → 'Rp 9.400'  (Indonesian dot-thousands)."""
    s = f"{n:,.{decimals}f}".replace(",", ".")
    return f"Rp {s}"


def _num(n: float, decimals: int = 0) -> str:
    """Plain number with dot-thousands: 1500000 → '1.500.000'."""
    return f"{n:,.{decimals}f}".replace(",", ".")


# ── Core calculations ─────────────────────────────────────────────────────────

def _calc_avg(lot_have: int, avg_have: float, lot_buy: int, price_buy: float):
    total_lot   = lot_have + lot_buy
    total_cost  = (lot_have * avg_have + lot_buy * price_buy) * 100
    new_avg     = total_cost / (total_lot * 100)
    return new_avg, total_lot, total_cost


def _calc_sizing(modal: float, risk_pct: float, entry: float, sl: float):
    risk_per_share = abs(entry - sl)
    if risk_per_share <= 0:
        return None
    risk_per_lot = risk_per_share * 100
    max_loss_rp  = modal * (risk_pct / 100)
    max_lot      = int(max_loss_rp / risk_per_lot)
    total_modal  = max_lot * entry * 100
    return {
        "max_lot":      max_lot,
        "max_loss_rp":  max_loss_rp,
        "risk_per_lot": risk_per_lot,
        "total_modal":  total_modal,
        "modal_pct":    total_modal / modal * 100 if modal else 0,
        "sisa_modal":   modal - total_modal,
    }


# ── Keyboard builders ─────────────────────────────────────────────────────────

def _menu_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⬇️ Avg Down",        callback_data="calc:avg_down"),
         InlineKeyboardButton("⬆️ Avg Up",          callback_data="calc:avg_up")],
        [InlineKeyboardButton("💰 Position Sizing", callback_data="calc:sizing"),
         InlineKeyboardButton("📊 Avg Porto",       callback_data="calc:avg_porto")],
    ])


def _back_kb():
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("← Batal", callback_data="calc:menu"),
    ]])


def _result_kb(redo: str):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔄 Hitung Lagi", callback_data=f"calc:redo_{redo}"),
        InlineKeyboardButton("🧮 Menu",         callback_data="calc:menu"),
    ]])


# ── Prompt texts ──────────────────────────────────────────────────────────────

_PROMPTS = {
    "avg_down": (
        "⬇️  <b>Avg Down</b>\n\n"
        "Ketik data posisimu:\n\n"
        "<code>KODE  LOT  AVG  LOT_BELI  HARGA_BELI</code>\n\n"
        "✏️  <code>BBCA 10 9400 5 9000</code>"
    ),
    "avg_up": (
        "⬆️  <b>Avg Up</b>\n\n"
        "Ketik data posisimu:\n\n"
        "<code>KODE  LOT  AVG  LOT_BELI  HARGA_BELI</code>\n\n"
        "✏️  <code>BBCA 10 9400 5 9700</code>"
    ),
    "sizing": (
        "💰  <b>Position Sizing</b>\n\n"
        "Ketik parameter:\n\n"
        "<code>MODAL  RISK%  ENTRY  SL</code>\n\n"
        "✏️  <code>10000000 2 9400 9000</code>\n\n"
        "<i>Tanpa RISK% → default 2%\n"
        "✏️  <code>10000000 9400 9000</code></i>"
    ),
}


# ── /kalkulator ───────────────────────────────────────────────────────────────

def _upgrade_msg() -> str:
    return (
        "🔒 <b>Kalkulator</b> tersedia mulai paket <b>Starter</b>.\n\n"
        "👉 Ketik /upgrade (Rp 49.000/bulan)"
    )


async def cmd_kalkulator(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from core import saas
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_kalkulator(uid):
        await update.message.reply_text(_upgrade_msg(), parse_mode=ParseMode.HTML)
        return

    await update.message.reply_text(
        "🧮  <b>Kalkulator Saham</b>\n\nPilih kalkulasi:",
        reply_markup=_menu_kb(),
        parse_mode=ParseMode.HTML,
    )


# ── Callback ──────────────────────────────────────────────────────────────────

async def callback_calc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid   = query.from_user.id if query.from_user else 0

    from core import saas
    if not saas.can_use_kalkulator(uid):
        await query.answer("🔒 Fitur ini hanya untuk Starter+", show_alert=True)
        return

    await query.answer()
    action = query.data.split(":", 1)[1]

    # ── Back to menu ──
    if action == "menu":
        context.user_data.pop("calc_state", None)
        await query.edit_message_text(
            "🧮  <b>Kalkulator Saham</b>\n\nPilih kalkulasi:",
            reply_markup=_menu_kb(),
            parse_mode=ParseMode.HTML,
        )
        return

    # ── Redo — re-show prompt on the same message ──
    if action.startswith("redo_"):
        calc_type = action[5:]
        context.user_data["calc_state"] = calc_type
        await query.edit_message_text(
            _PROMPTS[calc_type],
            reply_markup=_back_kb(),
            parse_mode=ParseMode.HTML,
        )
        return

    # ── Avg Porto — immediate, no input needed ──
    if action == "avg_porto":
        await _show_avg_porto(query)
        return

    # ── Avg Down / Avg Up / Sizing — show prompt ──
    if action in _PROMPTS:
        context.user_data["calc_state"] = action
        await query.edit_message_text(
            _PROMPTS[action],
            reply_markup=_back_kb(),
            parse_mode=ParseMode.HTML,
        )


# ── Avg Porto ─────────────────────────────────────────────────────────────────

async def _show_avg_porto(query):
    from core.portfolio import get_open_positions

    positions = get_open_positions()
    if not positions:
        await query.edit_message_text(
            "📊  <b>Avg Porto</b>\n\n"
            "<i>Belum ada posisi open.\nCatat posisi dulu lewat /portfolio</i>",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("← Menu", callback_data="calc:menu")
            ]]),
            parse_mode=ParseMode.HTML,
        )
        return

    by_code: dict[str, list] = {}
    for pos in positions:
        by_code.setdefault(pos["code"], []).append(pos)

    rows = []
    total_all = 0.0
    for code, plist in sorted(by_code.items()):
        total_lot  = sum(p["lot"] for p in plist)
        if total_lot <= 0:
            continue
        total_cost = sum(p["lot"] * p["entry_price"] for p in plist)
        avg_price  = total_cost / total_lot
        modal_rp   = total_lot * avg_price * 100
        total_all += modal_rp
        rows.append(f"{code:<6}  {total_lot:>3} lot  {_rp(avg_price):>12}  {_rp(modal_rp):>16}")

    header = f"{'KODE':<6}  {'LOT':>3}      {'AVG':>12}  {'MODAL':>16}"
    sep    = "─" * len(header)
    table  = "\n".join([header, sep] + rows + [sep, f"{'TOTAL MODAL':>44}  {_rp(total_all):>16}"])

    text = (
        f"📊  <b>Avg Porto</b>\n\n"
        f"<pre>{table}</pre>"
    )
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🔄 Refresh", callback_data="calc:avg_porto"),
            InlineKeyboardButton("← Menu",    callback_data="calc:menu"),
        ]]),
        parse_mode=ParseMode.HTML,
    )


# ── Input dispatcher ──────────────────────────────────────────────────────────

async def handle_calc_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Cek apakah ada pending calc state; proses jika ada. Return True jika ditangani."""
    state = context.user_data.pop("calc_state", None)
    if not state:
        return False

    text = (update.message.text or "").strip()
    if state in ("avg_down", "avg_up"):
        await _process_avg(update, text, state)
    elif state == "sizing":
        await _process_sizing(update, text)
    return True


# ── Avg Down / Avg Up ─────────────────────────────────────────────────────────

async def _process_avg(update: Update, text: str, state: str):
    try:
        parts = text.upper().split()
        if len(parts) < 5:
            raise ValueError
        code       = parts[0]
        lot_have   = int(_parse_num(parts[1]))
        avg_have   = _parse_num(parts[2])
        lot_buy    = int(_parse_num(parts[3]))
        price_buy  = _parse_num(parts[4])
        if any(v <= 0 for v in [lot_have, avg_have, lot_buy, price_buy]):
            raise ValueError
    except Exception:
        ex = "9000" if state == "avg_down" else "9700"
        await update.message.reply_text(
            f"❌ Format salah.\n\n✏️  <code>BBCA 10 9400 5 {ex}</code>",
            reply_markup=_result_kb(state),
            parse_mode=ParseMode.HTML,
        )
        return

    new_avg, total_lot, total_modal = _calc_avg(lot_have, avg_have, lot_buy, price_buy)
    avg_chg_pct = (new_avg - avg_have) / avg_have * 100
    bep_pct     = (new_avg / price_buy - 1) * 100
    icon        = "⬇️" if state == "avg_down" else "⬆️"
    label       = "Avg Down" if state == "avg_down" else "Avg Up"

    # Lebar kolom harga — cukup untuk angka terbesar dari ketiga nilai
    hw = max(len(_num(avg_have)), len(_num(price_buy)), len(_num(new_avg))) + 1

    def arow(lbl, lot, harga):
        return f"{lbl:<9}{lot:>4} lot  @  {_num(harga):>{hw}}"

    r1  = arow("Punya",    lot_have,   avg_have)
    r2  = arow("Beli",     lot_buy,    price_buy)
    sep = "─" * max(len(r1), len(r2))
    r3  = arow("Avg baru", total_lot,  new_avg)
    table = "\n".join([r1, r2, sep, r3])

    if state == "avg_down":
        summary = (
            f"Modal total  {_rp(total_modal)}\n"
            f"Avg turun    <b>{abs(avg_chg_pct):.2f}%</b>  "
            f"({_num(avg_have)} → {_num(new_avg)})\n"
            f"BEP          naik <b>{bep_pct:+.2f}%</b> dari harga beli"
        )
    else:
        summary = (
            f"Modal total  {_rp(total_modal)}\n"
            f"Avg naik     <b>{avg_chg_pct:+.2f}%</b>  "
            f"({_num(avg_have)} → {_num(new_avg)})"
        )

    await update.message.reply_text(
        f"{icon}  <b>{label} — {code}</b>\n\n"
        f"<pre>{table}</pre>\n\n"
        f"{summary}",
        reply_markup=_result_kb(state),
        parse_mode=ParseMode.HTML,
    )


# ── Position Sizing ───────────────────────────────────────────────────────────

async def _process_sizing(update: Update, text: str):
    try:
        parts = text.split()
        if len(parts) == 3:
            modal, risk_pct, entry, sl = _parse_num(parts[0]), 2.0, _parse_num(parts[1]), _parse_num(parts[2])
        elif len(parts) == 4:
            modal, risk_pct, entry, sl = (_parse_num(p) for p in parts)
        else:
            raise ValueError
        if modal <= 0 or risk_pct <= 0 or entry <= 0 or sl <= 0 or entry == sl:
            raise ValueError
    except Exception:
        await update.message.reply_text(
            "❌ Format salah.\n\n"
            "✏️  <code>10000000 2 9400 9000</code>\n"
            "<i>atau tanpa RISK% (default 2%):</i>\n"
            "✏️  <code>10000000 9400 9000</code>",
            reply_markup=_result_kb("sizing"),
            parse_mode=ParseMode.HTML,
        )
        return

    r = _calc_sizing(modal, risk_pct, entry, sl)
    if not r or r["max_lot"] <= 0:
        await update.message.reply_text(
            "❌ Risk terlalu kecil untuk 1 lot pun.\n"
            "Coba perbesar modal, naikkan risk%, atau perlebar jarak SL.",
            reply_markup=_result_kb("sizing"),
            parse_mode=ParseMode.HTML,
        )
        return

    sl_pct    = abs(entry - sl) / entry * 100
    direction = "Long 📈" if entry > sl else "Short 📉"

    # Monospace table
    w = 26
    rows = [
        f"{'Modal':<14} {_rp(modal):>{w}}",
        f"{'Risk/trade':<14} {risk_pct}%  =  {_rp(r['max_loss_rp']):>{w-8}}",
        f"{'Arah':<14} {direction:>{w}}",
        f"{'Entry':<14} {_rp(entry):>{w}}",
        f"{'Stop Loss':<14} {_rp(sl):>{w}}  ({sl_pct:.1f}%)",
        "─" * (w + 16),
        f"{'Max lot':<14} {r['max_lot']:>{w}} lot  ({_num(r['max_lot'] * 100)} lbr)",
        f"{'Risk/lot':<14} {_rp(r['risk_per_lot']):>{w}}",
        f"{'Modal pakai':<14} {_rp(r['total_modal']):>{w}}  ({r['modal_pct']:.1f}%)",
        f"{'Sisa modal':<14} {_rp(r['sisa_modal']):>{w}}",
    ]
    table = "\n".join(rows)

    text_out = (
        f"💰  <b>Position Sizing</b>\n\n"
        f"<pre>{table}</pre>\n\n"
        f"<i>⚠️ Batas max {risk_pct}% risk per trade.\n"
        f"Sesuaikan dengan kondisi & confidence setup.</i>"
    )
    await update.message.reply_text(
        text_out,
        reply_markup=_result_kb("sizing"),
        parse_mode=ParseMode.HTML,
    )
