"""telegram_bot.handlers.analysis — /swing, /sizing, /fascan, /backtest

Handler analisis lanjutan (Phase 2). Semua Starter+ kecuali /backtest (Pro only).
"""
import asyncio
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.swing import analyze_swing, detect_swing_setup, build_swing_signal
from core.signal_engine import generate_signal
from core.fundamental import get_fundamental, analyze_fundamental
from core.backtest import run_backtest_json
from core.config import WATCHLIST_FLAT, WIB
from core.cache import cached_signal, cached_fundamental, cached_backtest
from core import saas

from telegram_bot.formatting import esc, fmt_rupiah, fmt_pct
from datetime import datetime


# ── Upgrade prompt helper ─────────────────────────────────────────────────────
def _upgrade_msg(feature: str, min_plan: str = "Starter") -> str:
    price = "49\\.000" if min_plan == "Starter" else "99\\.000"
    return (
        f"🔒 */{feature}* tersedia mulai paket *{min_plan}*\\.\n\n"
        f"👉 Ketik /upgrade \\(Rp {price}/bulan\\)"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /swing KODE — Swing screener
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_swing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Swing screener — deteksi 20 setup (Starter+)."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/swing KODE`\nContoh: `/swing BBCA`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_swing(uid):
        await update.message.reply_text(
            _upgrade_msg("swing"), parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    code = args[0].upper().strip()
    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    try:
        r = await loop.run_in_executor(None, cached_signal, code)
    except Exception as e:
        await update.message.reply_text(
            f"❌ Error: {esc(str(e)[:100])}", parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    if r is None:
        await update.message.reply_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    setup       = r.get("swing_setup")   # raw setup dict
    swing_build = r.get("swing_build")   # built signal (sltp, size, label)

    lines = [f"*🔍 Swing Setup — {esc(code)}*", ""]

    price = r.get("price", 0)
    lines.append(f"💰 Harga: Rp {fmt_rupiah(price)}")
    lines.append("")

    if setup:
        setup_name = setup.get("setup_type", "").replace("_", " ").title()
        quality    = setup.get("quality", 0)
        direction  = setup.get("direction", "")
        _holding   = setup.get("holding_days", "?")
        holding_str = f"{_holding[0]}–{_holding[1]}" if isinstance(_holding, tuple) else str(_holding)
        dir_emoji  = "🟢" if direction == "bullish" else "🔴"

        sltp  = swing_build.get("sltp", {}) if swing_build else {}
        entry = sltp.get("entry") or setup.get("entry", 0)
        sl    = sltp.get("sl", 0)
        tp1   = sltp.get("tp1", 0)
        tp2   = sltp.get("tp2", 0)
        rr    = sltp.get("rr", "?")

        lines.append(f"*{dir_emoji} Setup: {esc(setup_name)}*")
        lines.append(f"📊 Quality: *{quality}/100*")
        lines.append(f"⏱ Holding: {esc(holding_str)} hari")
        lines.append("")

        if entry:
            lines.append(f"🎯 Entry: Rp {fmt_rupiah(entry)}")
        if sl:
            sl_pct = (entry - sl) / entry * 100 if entry else 0
            lines.append(f"🛑 Stop Loss: Rp {fmt_rupiah(sl)} \\({fmt_pct(-sl_pct)}\\)")
        if tp1:
            tp1_pct = (tp1 - entry) / entry * 100 if entry else 0
            lines.append(f"✅ TP1: Rp {fmt_rupiah(tp1)} \\(\\+{esc(f'{tp1_pct:.1f}')}%\\)")
        if tp2:
            tp2_pct = (tp2 - entry) / entry * 100 if entry else 0
            lines.append(f"✅ TP2: Rp {fmt_rupiah(tp2)} \\(\\+{esc(f'{tp2_pct:.1f}')}%\\)")
        if rr:
            lines.append(f"⚖️ R:R 1:{esc(str(rr))}")

        # Checklist
        checklist = setup.get("checklist", [])
        if checklist:
            lines.append("")
            lines.append("*✅ Checklist:*")
            for item in checklist[:5]:
                lines.append(f"  • {esc(str(item))}")
    else:
        lines.append("_Tidak ada swing setup terdeteksi saat ini\\._")
        lines.append("_Coba lagi saat ada momentum atau volume spike\\._")

    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")

    await update.message.reply_text(
        "\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /sizing KODE [modal] — Position sizing
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_sizing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kalkulasi position sizing & lot (Starter+)."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/sizing KODE [modal]`\n"
            "Contoh: `/sizing BBCA 10000000`\n"
            "_Modal default: Rp 10\\.000\\.000_",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_sizing(uid):
        await update.message.reply_text(
            _upgrade_msg("sizing"), parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    code = args[0].upper().strip()
    try:
        modal = float(args[1].replace(",", "").replace(".", "")) if len(args) > 1 else 10_000_000
    except ValueError:
        modal = 10_000_000

    await update.message.chat.send_action("typing")

    loop = asyncio.get_event_loop()
    r = await loop.run_in_executor(None, cached_signal, code)
    if r is None:
        await update.message.reply_text(
            f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    price = r.get("price", 0)
    atr   = r.get("atr", 0)
    if not price or not atr:
        await update.message.reply_text(
            "❌ Data ATR tidak tersedia\\.", parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    risk_pct      = 0.02  # 2% default
    risk_per_trade = modal * risk_pct

    scenarios = [
        ("Konservatif 🟢", price - 2.0 * atr),
        ("Normal 🟡",      price - 1.5 * atr),
        ("Agresif 🔴",     price - 1.0 * atr),
    ]

    lines = [
        f"*📐 Position Sizing — {esc(code)}*",
        "",
        f"💰 Modal: Rp {fmt_rupiah(modal)}",
        f"⚠️ Risiko per trade: 2% = Rp {fmt_rupiah(risk_per_trade)}",
        f"📊 Harga: Rp {fmt_rupiah(price)} \\| ATR: Rp {fmt_rupiah(atr)}",
        "",
    ]

    for label, sl in scenarios:
        sl = round(sl, 0)
        risk_per_lot = price - sl
        if risk_per_lot <= 0:
            continue
        lot     = max(1, int(risk_per_trade / risk_per_lot / 100) * 100)  # round ke 100 lembar
        nominal = lot * price
        pct_sl  = (price - sl) / price * 100
        tp1     = round(price + 2 * atr, 0)
        profit  = lot * (tp1 - price)

        lines.append(f"*{esc(label)}*")
        lines.append(f"  SL: Rp {fmt_rupiah(sl)} \\(\\-{esc(f'{pct_sl:.1f}')}%\\)")
        lines.append(f"  Lot: *{esc(f'{lot:,}')} lembar* \\| Nominal: Rp {fmt_rupiah(nominal)}")
        lines.append(f"  Max rugi: Rp {fmt_rupiah(lot * risk_per_lot)}")
        lines.append(f"  Potensi profit TP1: Rp {fmt_rupiah(profit)} \\(R:R 1:2\\)")
        lines.append("")

    lines.append("_💡 Jangan pernah risiko \\> 2% per trade\\._")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")

    await update.message.reply_text(
        "\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /fascan — Fundamental scan watchlist
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_fascan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Scan fundamental semua watchlist, tampilkan top undervalue (Starter+)."""
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_fascan(uid):
        await update.message.reply_text(
            _upgrade_msg("fascan"), parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    await update.message.chat.send_action("typing")
    info = await update.message.reply_text(
        f"🔄 Scanning fundamental *{len(WATCHLIST_FLAT)} saham*\\.\\.\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    loop = asyncio.get_event_loop()

    async def _analyze_one(code):
        try:
            r  = await loop.run_in_executor(None, cached_fundamental, code)
            if not r:
                return None
            fa = await loop.run_in_executor(None, analyze_fundamental, r)
            return (r, fa)
        except Exception:
            return None

    tasks   = [_analyze_one(code) for code in WATCHLIST_FLAT]
    results = await asyncio.gather(*tasks)
    results = [x for x in results if x is not None]
    results.sort(key=lambda x: x[1]["score"], reverse=True)

    undervalue = [(r, fa) for r, fa in results if fa["score"] >= 55][:10]
    now_str    = datetime.now(WIB).strftime("%d %b %Y")

    lines = [
        f"*🔬 FA Scan — Top Undervalue*",
        f"_{esc(now_str)} \\| {len(results)} saham dianalisa_",
        "",
    ]

    if undervalue:
        for r, fa in undervalue:
            score = fa["score"]
            pe    = r.get("pe")
            pb    = r.get("pb")
            roe   = r.get("roe")
            gm    = fa.get("graham_margin")

            pe_str  = f"PE:{esc(f'{pe:.1f}')}" if pe else "PE:n/a"
            pb_str  = f"PB:{esc(f'{pb:.1f}')}" if pb else "PB:n/a"
            roe_str = f"ROE:{esc(f'{roe:.0f}')}%" if roe else ""
            gm_str  = f" MoS:{esc(f'{gm:.0f}')}%" if gm and gm > 0 else ""

            bar = "🟢" if score >= 70 else "🟡"
            lines.append(
                f"{bar} `{esc(r['code'])}` *{score}pt* \\| {pe_str} {pb_str} {roe_str}{gm_str}"
            )
    else:
        lines.append("_Tidak ada saham dengan skor fundamental ≥ 55 saat ini\\._")

    lines.append("")
    lines.append("_⚠️ Bukan rekomendasi investasi\\. DYOR\\._")

    await info.edit_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)


# ═══════════════════════════════════════════════════════════════════════════════
# /backtest KODE [period] — Backtest historis (Pro only)
# ═══════════════════════════════════════════════════════════════════════════════
async def cmd_backtest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Backtest swing setup engine (Pro only)."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/backtest KODE [period]`\n"
            "Contoh: `/backtest BBCA 2y`\n"
            "Period: 1y, 2y, 3y",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_backtest(uid):
        await update.message.reply_text(
            _upgrade_msg("backtest", "Pro"), parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    code   = args[0].upper().strip()
    period = args[1] if len(args) > 1 and args[1] in ("1y", "2y", "3y") else "2y"

    await update.message.chat.send_action("typing")
    info = await update.message.reply_text(
        f"⏳ Backtest *{esc(code)}* periode *{esc(period)}*\\.\\.\\.",
        parse_mode=ParseMode.MARKDOWN_V2,
    )

    loop = asyncio.get_event_loop()
    try:
        bt = await loop.run_in_executor(None, cached_backtest, code, period)
    except Exception as e:
        await info.edit_text(
            f"❌ Error backtest: {esc(str(e)[:100])}", parse_mode=ParseMode.MARKDOWN_V2
        )
        return

    if not bt:
        await info.edit_text(
            f"❌ Data backtest tidak tersedia untuk *{esc(code)}* periode {esc(period)}\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    # Ringkasan hasil — key sesuai run_backtest_json return dict
    total_trades  = bt.get("total_trades", 0)
    win_rate      = bt.get("win_rate", 0)
    net_return    = bt.get("total_return", 0)   # key: total_return
    max_dd        = bt.get("max_drawdown", 0)   # key: max_drawdown
    avg_gain      = bt.get("avg_gain", 0)
    avg_loss      = bt.get("avg_loss", 0)
    profit_factor = bt.get("profit_factor", 0)
    avg_hold      = bt.get("avg_hold", 0)

    wr_emoji  = "🟢" if win_rate >= 55 else "🟡" if win_rate >= 45 else "🔴"
    ret_emoji = "📈" if net_return > 0 else "📉"

    lines = [
        f"*📊 Backtest — {esc(code)} \\({esc(period)}\\)*",
        "",
        f"📋 Total trade: *{total_trades}*",
        f"{wr_emoji} Win rate: *{esc(f'{win_rate:.1f}')}%*",
        f"{ret_emoji} Net return: *{esc(f'{net_return:+.1f}')}%*",
        f"📉 Max drawdown: *{esc(f'{max_dd:.1f}')}%*",
        f"💡 Profit factor: *{esc(f'{profit_factor:.2f}')}*",
        f"📊 Avg gain: *{esc(f'{avg_gain:+.1f}')}%* \\| Avg loss: *{esc(f'{avg_loss:.1f}')}%*",
        f"⏱ Avg hold: *{esc(f'{avg_hold:.0f}')}* hari",
    ]

    # Top setup — dari setup_breakdown (list of dicts)
    setup_breakdown = bt.get("setup_breakdown", [])
    if setup_breakdown:
        top = sorted(setup_breakdown, key=lambda x: x.get("avg_gain", 0) * x.get("wins", 0), reverse=True)[:3]
        lines.append("")
        lines.append("*🏆 Top Setup:*")
        for stat in top:
            name = stat.get("name", "?")
            n    = stat.get("total", 0)
            wr   = stat.get("wr", 0)
            ag   = stat.get("avg_gain", 0)
            lines.append(
                f"  • {esc(name.replace('-', ' ').title())}: "
                f"{n}x WR {esc(f'{wr:.0f}')}% avg\\+{esc(f'{ag:.1f}')}%"
            )

    lines.append("")
    lines.append("_⚠️ Performa historis tidak menjamin hasil masa depan\\. DYOR\\._")

    await info.edit_text("\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2)
