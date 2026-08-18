"""telegram_bot.handlers.analysis — /swing, /sizing, /fascan, /backtest, /wfbt

Handler analisis lanjutan (Phase 2). Semua Starter+ kecuali /backtest & /wfbt (Pro only).
"""
import asyncio
import io
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from core.swing import analyze_swing, detect_swing_setup, build_swing_signal
from core.signal_engine import generate_signal
from core.fundamental import get_fundamental, analyze_fundamental
from core.backtest import run_backtest_json
from core.config import WATCHLIST_FLAT, WIB
from core.cache import cached_signal, cached_fundamental, cached_backtest
from core.data import _safe_float, get_df
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_atr, calc_adx, calc_obv, calc_cmf,
    calc_mfi, calc_supertrend, calc_psar, calc_stoch, calc_stoch_rsi_series,
)
from core.swing_helpers import _swing_sltp
from core import saas

from telegram_bot.formatting import esc, fmt_rupiah, fmt_pct, format_swing
from telegram_bot.keyboards import signal_keyboard, upgrade_keyboard, quick_help_keyboard
from telegram_bot.loading import Loading
from telegram_bot.cooldown_gate import cooldown_gate


# ── Upgrade prompt helper ─────────────────────────────────────────────────────
def _upgrade_msg(feature: str, min_plan: str = "Starter") -> str:
    price = "49\\.000" if min_plan == "Starter" else "99\\.000"
    return (
        f"🔒 */{feature}* tersedia mulai paket *{min_plan}* \\(Rp {price}/bulan\\)\\."
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /swing KODE — Swing screener
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("swing")
async def cmd_swing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Swing screener — deteksi 15 setup aktif (Starter+)."""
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
            _upgrade_msg("swing"), parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    code = args[0].upper().strip()
    loop = asyncio.get_event_loop()

    async with Loading(update, f"Menganalisa swing setup {code}...") as msg:
        try:
            r = await loop.run_in_executor(None, cached_signal, code)
        except Exception as e:
            await msg.finalize(
                f"❌ Error: {esc(str(e)[:100])}", parse_mode=ParseMode.MARKDOWN_V2
            )
            return

        if r is None:
            await msg.finalize(
                f"❌ Data tidak tersedia untuk *{esc(code)}*\\.",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        await msg.finalize(
            format_swing(r),
            parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=signal_keyboard(code),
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
            _upgrade_msg("sizing"), parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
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
        "\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /fascan — Fundamental scan watchlist
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("fascan")
async def cmd_fascan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Scan fundamental semua watchlist, tampilkan top undervalue (Starter+)."""
    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_fascan(uid):
        await update.message.reply_text(
            _upgrade_msg("fascan"), parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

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

    async with Loading(update, f"Scanning fundamental {len(WATCHLIST_FLAT)} saham (butuh 20-40 detik)...") as msg:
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

        await msg.finalize(
            "\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=quick_help_keyboard(),
        )


# ═══════════════════════════════════════════════════════════════════════════════
# /backtest KODE [period] — Backtest historis (Pro only)
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("backtest")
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
            _upgrade_msg("backtest", "Pro"), parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    code   = args[0].upper().strip()
    period = args[1] if len(args) > 1 and args[1] in ("1y", "2y", "3y") else "2y"

    loop = asyncio.get_event_loop()

    async with Loading(update, f"Backtest {code} periode {period} (butuh 10-30 detik)...") as msg:
        try:
            bt = await loop.run_in_executor(None, cached_backtest, code, period)
        except Exception as e:
            await msg.finalize(
                f"❌ Error backtest: {esc(str(e)[:100])}",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

        if not bt:
            await msg.finalize(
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
        "",
        f"📉 Max drawdown: *{esc(f'{max_dd:.1f}')}%*",
        f"💡 Profit factor: *{esc(f'{profit_factor:.2f}')}*",
        f"📊 Avg gain/loss: *{esc(f'{avg_gain:+.1f}')}%* \\/ *{esc(f'{avg_loss:.1f}')}%*",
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

    await msg.finalize(
        "\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2,
        reply_markup=signal_keyboard(code),
    )


# ═══════════════════════════════════════════════════════════════════════════════
# /wfbt KODE [period] — Walk-Forward Backtest (Pro only)
# ═══════════════════════════════════════════════════════════════════════════════
@cooldown_gate("wfbt")
async def cmd_wfbt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Walk-Forward Backtest — rolling train/test windows (Pro only)."""
    args = context.args
    if not args:
        await update.message.reply_text(
            "ℹ️ Pakai: `/wfbt KODE \\[period\\]`\n"
            "Contoh: `/wfbt BBCA 2y`\n"
            "Period: `1y` `2y` `3y`",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    user = update.effective_user
    uid  = user.id if user else 0
    saas.ensure_user(uid, getattr(user, "username", "") or "")

    if not saas.can_use_backtest(uid):
        await update.message.reply_text(
            _upgrade_msg("wfbt", "Pro"), parse_mode=ParseMode.MARKDOWN_V2,
            reply_markup=upgrade_keyboard(),
        )
        return

    code   = args[0].upper().strip()
    period = args[1] if len(args) > 1 and args[1] in ("1y", "2y", "3y") else "2y"
    loop   = asyncio.get_event_loop()

    async with Loading(update, f"Walk-Forward Backtest {code} ({period}) — harap tunggu 15\\-30 detik\\.\\.\\.") as msg:
        try:
            result = await loop.run_in_executor(None, _run_wfbt, code, period)
        except Exception as e:
            await msg.finalize(
                f"❌ Error WFBT: {esc(str(e)[:120])}",
                parse_mode=ParseMode.MARKDOWN_V2,
            )
            return

    if result is None:
        cfg = {"1y": (90, 30), "2y": (120, 44), "3y": (150, 60)}.get(period, (120, 44))
        await update.message.reply_text(
            f"⚠️ Data tidak cukup untuk WFBT *{esc(code)}* \\({esc(period)}\\)\\.\n"
            f"Butuh minimal {cfg[0]+cfg[1]+50} bar\\. Coba period lebih panjang\\.",
            parse_mode=ParseMode.MARKDOWN_V2,
        )
        return

    R = result
    wr_emoji  = "🟢" if R["wr"] >= 55 else "🟡" if R["wr"] >= 45 else "🔴"
    ret_emoji = "📈" if R["total_return"] > 0 else "📉"
    rob_pct   = round(sum(1 for ws in R["window_stats"] if ws["oos_return"] > 0) / len(R["window_stats"]) * 100)
    rob_icon  = "🟢" if rob_pct >= 70 else "🟡" if rob_pct >= 50 else "🔴"
    rr        = round(abs(R["avg_g"] / R["avg_l"]), 2) if R["avg_l"] else 0

    s_windows    = esc(str(R["windows"]))
    s_train      = esc(str(R["train_bars"]))
    s_test       = esc(str(R["test_bars"]))
    s_wr         = esc(f"{R['wr']:.1f}")
    s_pf         = esc(f"{R['pf']:.2f}")
    s_ret        = esc(f"{R['total_return']:+.2f}")
    s_dd         = esc(f"{R['max_dd']:.2f}")
    s_exp        = esc(f"{R['exp']:+.2f}")
    s_avg_g      = esc(f"+{R['avg_g']:.1f}")
    s_avg_l      = esc(f"{R['avg_l']:.1f}")
    s_rr         = esc(str(rr))
    s_hold       = esc(f"{R['avg_hold']:.0f}")

    lines = [
        f"*🔄 Walk\\-Forward Backtest — {esc(code)} \\({esc(period)}\\)*",
        f"_{s_windows} windows \\| train {s_train} bar → test {s_test} bar_",
        "",
        f"📋 Total trade \\(OOS\\): *{R['total_trades']}*",
        f"{wr_emoji} Win rate: *{s_wr}%*  •  Profit Factor: *{s_pf}x*",
        f"{ret_emoji} Total return: *{s_ret}%*",
        f"📉 Max drawdown: *{s_dd}%*",
        f"💡 Expected/trade: *{s_exp}%*",
        f"📊 Avg gain: *{s_avg_g}%* \\| Avg loss: *{s_avg_l}%*",
        f"📐 R:R: *1:{s_rr}*  •  Avg hold: *{s_hold}* hari",
        f"🔥 Streak: menang *{R['max_win_streak']}* \\| kalah *{R['max_loss_streak']}*",
        "",
        "*📋 Per Window \\(OOS\\):*",
    ]

    shown_ws = R["window_stats"][:6]
    for ws in shown_ws:
        icon    = "🟢" if ws["oos_return"] > 0 else "🔴"
        s_ws_wr  = esc(f"{ws['wr']:.0f}")
        s_ws_ret = esc(f"{ws['oos_return']:+.1f}")
        lines.append(
            f"{icon} W{ws['window']} MinQ:{ws['opt_threshold']} "
            f"WR:{s_ws_wr}% "
            f"Return:{s_ws_ret}% "
            f"\\({ws['trades']} trade\\)"
        )
    if len(R["window_stats"]) > 6:
        extra = len(R["window_stats"]) - 6
        lines.append(f"_\\.\\.\\. \\+{extra} windows lainnya_")

    lines += [
        "",
        f"*🛡 Robustness:* {rob_icon} {rob_pct}% window profit",
        f"*Rating: {esc(R['rating'])}*",
        "",
        "_⚠️ Past performance ≠ future results\\. DYOR\\._",
    ]

    if R.get("chart_buf"):
        R["chart_buf"].seek(0)
        await update.message.reply_photo(
            photo=R["chart_buf"],
            caption="\n".join(lines),
            parse_mode=ParseMode.MARKDOWN_V2,
        )
    else:
        await update.message.reply_text(
            "\n".join(lines), parse_mode=ParseMode.MARKDOWN_V2,
        )


def _run_wfbt(code: str, period: str) -> dict | None:
    """CPU-bound walk-forward computation — run in executor."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None

    close = df["Close"].squeeze()
    high  = df["High"].squeeze()
    low   = df["Low"].squeeze()
    vol   = df["Volume"].squeeze()

    rsi_s                   = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m        = calc_bb(close)
    ema20_s  = close.ewm(span=20,  adjust=False).mean()
    ema50_s  = close.ewm(span=50,  adjust=False).mean()
    ema100_s = close.ewm(span=100, adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s                   = calc_atr(df)
    adx_s, _, pdi_s, ndi_s  = calc_adx(df)
    st_s, st_sup_s, st_res_s = calc_supertrend(df)
    psar_s, _               = calc_psar(df)
    stoch_k, stoch_d        = calc_stoch(df)
    obv_s                   = calc_obv(df)
    mfi_s                   = calc_mfi(df)
    cmf_s                   = calc_cmf(df)
    srsi_k_s, srsi_d_s      = calc_stoch_rsi_series(close)
    vol_avg_s               = vol.rolling(20).mean()

    _bb_w_pct_s = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
    bb_w_avg_s  = _bb_w_pct_s.rolling(50, min_periods=10).mean()

    def _setup_at(i, min_quality):
        if i < 60:
            return None
        px    = _safe_float(close.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])
        if px <= 0 or atr_v <= 0:
            return None

        bbu_v = _safe_float(bb_u.iloc[i])
        bbl_v = _safe_float(bb_l.iloc[i])
        bbm_v = _safe_float(bb_m.iloc[i])
        bb_w  = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
        bb_w_a = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w
        vol_now = _safe_float(vol.iloc[i])
        vol_a   = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
        vol_ratio = round(vol_now / vol_a, 2) if vol_a > 0 else 1.0
        st_line_v = (_safe_float(st_res_s.iloc[i]) if int(st_s.iloc[i]) == 1
                     else _safe_float(st_sup_s.iloc[i]))

        swing_ctx = {
            "df": df.iloc[:i + 1],
            "price": px,
            "rsi": _safe_float(rsi_s.iloc[i]),
            "macd_hist": _safe_float(macd_h.iloc[i]),
            "ema20": _safe_float(ema20_s.iloc[i]),
            "ema50": _safe_float(ema50_s.iloc[i]),
            "ema100": _safe_float(ema100_s.iloc[i]),
            "ema200": _safe_float(ema200_s.iloc[i]),
            "atr": atr_v,
            "adx": _safe_float(adx_s.iloc[i]),
            "st_bull": int(st_s.iloc[i]) == 1,
            "st_line": st_line_v,
            "bb_upper": bbu_v, "bb_lower": bbl_v,
            "bb_width": bb_w, "bb_width_avg": bb_w_a,
            "mfi": _safe_float(mfi_s.iloc[i]),
            "cmf": _safe_float(cmf_s.iloc[i]),
            "vol_ratio": vol_ratio,
            "support": [], "resist": [],
            "divergence": "", "strong_bull_candle": False,
            "regime": "", "mtf_data": {},
            "trend_profile": {}, "trendiness": {},
            "_st_series": st_s.iloc[:i + 1],
            "_wf_min_quality": min_quality,
        }
        try:
            return detect_swing_setup(swing_ctx)
        except Exception:
            return None

    def _backtest_window(start_i, end_i, min_quality, max_hold):
        results = []
        equity  = [100.0]
        pos = None
        hd  = 0
        for i in range(start_i, end_i):
            px  = _safe_float(close.iloc[i])
            dt  = str(df.index[i])[:10]
            h_v = _safe_float(high.iloc[i])
            l_v = _safe_float(low.iloc[i])
            if px <= 0:
                continue

            if pos is not None:
                hd += 1
                ph = pos["phase"]
                outcome = exit_price = exit_reason = None

                if l_v <= pos["sl"]:
                    if ph == 1:
                        exit_price, exit_reason, outcome = pos["sl"], "hit SL", "loss"
                    elif ph == 2:
                        exit_price, exit_reason, outcome = pos["entry"], "breakeven", "win"
                    else:
                        exit_price, exit_reason, outcome = pos["tp1"], "lock TP1", "win"
                elif ph == 1 and h_v >= pos["tp1"]:
                    pos["phase"] = 2; pos["sl"] = pos["entry"]
                elif ph == 2 and h_v >= pos["tp2"]:
                    pos["phase"] = 3; pos["sl"] = pos["tp1"]
                elif hd >= max_hold:
                    exit_price  = px
                    exit_reason = "max hold"
                    outcome     = "win" if px >= pos["entry"] else "loss"

                if outcome is not None:
                    gain = round((exit_price - pos["entry"]) / pos["entry"] * 100, 2)
                    results.append({
                        "outcome": outcome, "gain": gain,
                        "entry": pos["entry"], "exit": exit_price,
                        "date_in": pos["date"], "date_out": dt,
                        "hold": hd, "exit_reason": exit_reason,
                        "setup": pos.get("setup", ""),
                    })
                    equity.append(equity[-1] * (1 + gain / 100))
                    pos = None; hd = 0
                continue

            setup = _setup_at(i, min_quality)
            if setup is None or setup.get("quality", 0) < min_quality:
                continue

            atr_v = _safe_float(atr_s.iloc[i])
            sltp  = _swing_sltp(
                setup["setup_type"], "bullish",
                setup.get("entry_zone_lo", px), atr_v, [], [],
                swing_lo=setup.get("swing_lo"),
                swing_hi=setup.get("swing_hi"),
                pattern_target=setup.get("pattern_target"),
            )
            entry = setup.get("entry_zone_lo", px)
            sl, tp1, tp2 = sltp["sl"], sltp["tp1"], sltp["tp2"]
            if sl >= entry or tp1 <= entry:
                continue
            pos = {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                   "date": dt, "setup": setup["setup_type"], "phase": 1}
            hd = 0

        if pos is not None:
            i_last = min(end_i - 1, len(df) - 1)
            px = _safe_float(close.iloc[i_last])
            dt = str(df.index[i_last])[:10]
            gain = round((px - pos["entry"]) / pos["entry"] * 100, 2)
            results.append({
                "outcome": "win" if px >= pos["entry"] else "loss",
                "gain": gain, "entry": pos["entry"], "exit": px,
                "date_in": pos["date"], "date_out": dt + " (open)",
                "hold": hd, "exit_reason": "still open", "setup": pos.get("setup", ""),
            })
            equity.append(equity[-1] * (1 + gain / 100))

        return results, equity

    def _optimize_threshold(start_i, end_i, max_hold):
        best_q, best_exp = 60, -999.0
        for q in [45, 50, 55, 60, 65, 70]:
            res, _ = _backtest_window(start_i, end_i, q, max_hold)
            if not res:
                continue
            wins   = [r for r in res if r["outcome"] == "win"]
            losses = [r for r in res if r["outcome"] == "loss"]
            wr  = len(wins) / len(res)
            ag  = sum(r["gain"] for r in wins)   / len(wins)   if wins   else 0
            al  = sum(r["gain"] for r in losses) / len(losses) if losses else 0
            exp = wr * ag + (1 - wr) * al
            if exp > best_exp:
                best_exp, best_q = exp, q
        return best_q, best_exp

    n = len(df)
    if period == "1y":
        train_bars, test_bars = 90, 30
    elif period == "2y":
        train_bars, test_bars = 120, 44
    else:
        train_bars, test_bars = 150, 60
    max_hold = 22
    step     = test_bars
    warmup   = min(50, n - (train_bars + test_bars))
    if warmup < 0 or n < warmup + train_bars + test_bars:
        return None

    windows         = []
    all_oos_results = []
    all_oos_equity  = [100.0]
    window_stats    = []

    i = warmup
    while i + train_bars + test_bars <= n:
        train_start = i
        train_end   = i + train_bars
        test_start  = train_end
        test_end    = min(train_end + test_bars, n)

        opt_q, is_exp       = _optimize_threshold(train_start, train_end, max_hold)
        oos_res, oos_eq     = _backtest_window(test_start, test_end, opt_q, max_hold)

        w_stat = {
            "window":       len(windows) + 1,
            "train_period": f"{str(df.index[train_start])[:10]} → {str(df.index[train_end-1])[:10]}",
            "test_period":  f"{str(df.index[test_start])[:10]} → {str(df.index[min(test_end-1,n-1)])[:10]}",
            "opt_threshold": opt_q,
            "is_exp":        round(is_exp, 2),
            "trades":        len(oos_res),
            "wins":          len([r for r in oos_res if r["outcome"] == "win"]),
            "losses":        len([r for r in oos_res if r["outcome"] == "loss"]),
            "oos_return":    round(oos_eq[-1] - 100, 2) if oos_eq else 0,
        }
        w_stat["wr"] = round(w_stat["wins"] / w_stat["trades"] * 100, 1) if w_stat["trades"] > 0 else 0
        window_stats.append(w_stat)
        windows.append((train_start, train_end, test_start, test_end))

        for r in oos_res:
            all_oos_equity.append(all_oos_equity[-1] * (1 + r["gain"] / 100))
        all_oos_results.extend(oos_res)
        i += step

    if not all_oos_results or len(windows) < 2:
        return None

    wins   = [r for r in all_oos_results if r["outcome"] == "win"]
    losses = [r for r in all_oos_results if r["outcome"] == "loss"]
    total_trades = len(all_oos_results)
    wr       = round(len(wins) / total_trades * 100, 1)
    avg_g    = round(sum(r["gain"] for r in wins)   / len(wins),   2) if wins   else 0
    avg_l    = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
    exp      = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf       = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
    avg_hold = round(sum(r["hold"] for r in all_oos_results) / total_trades, 1)
    total_return = round(all_oos_equity[-1] - 100, 2)

    pk = cur = 100.0; max_dd = 0.0
    for r in all_oos_results:
        cur *= (1 + r["gain"] / 100)
        if cur > pk:
            pk = cur
        dd = (cur - pk) / pk * 100
        if dd < max_dd:
            max_dd = dd
    max_dd = round(max_dd, 2)

    mws = mls = cs = 0; lo = None
    for r in all_oos_results:
        if r["outcome"] == lo:
            cs += 1
        else:
            cs = 1; lo = r["outcome"]
        if lo == "win":
            mws = max(mws, cs)
        else:
            mls = max(mls, cs)

    if wr >= 60 and exp > 0.5 and pf >= 1.5:
        rating = "A+ (Sangat Bagus)"
    elif wr >= 55 and exp > 0 and pf >= 1.2:
        rating = "A (Bagus)"
    elif wr >= 50 and exp > 0:
        rating = "B (Cukup)"
    elif wr >= 45:
        rating = "C (Kurang)"
    else:
        rating = "D (Buruk)"

    # ── Chart ────────────────────────────────────────────────────────────────
    fig, axes = plt.subplots(4, 1, figsize=(12, 9),
                             gridspec_kw={"height_ratios": [3, 1, 1, 1.2]},
                             sharex=False)
    fig.suptitle(f"Walk-Forward Backtest — {code.upper()} ({period}) — {len(windows)} Windows",
                 fontsize=12, fontweight="bold")

    ax1 = axes[0]
    eq_x = list(range(len(all_oos_equity)))
    ax1.fill_between(eq_x, 100, all_oos_equity,
                     where=[e >= 100 for e in all_oos_equity], alpha=0.15, color="#00c853")
    ax1.fill_between(eq_x, 100, all_oos_equity,
                     where=[e < 100  for e in all_oos_equity], alpha=0.15, color="#f44336")
    ax1.plot(eq_x, all_oos_equity, color="#1976d2", linewidth=1.5, label="OOS Equity")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    trade_idx = 0
    colors_w  = ["#4fc3f7", "#ff9800", "#ce93d8", "#00bcd4", "#ffeb3b",
                 "#f44336", "#7c4dff", "#00c853"]
    for wi, ws in enumerate(window_stats):
        trade_idx += ws["trades"]
        if trade_idx < len(all_oos_equity):
            ax1.axvline(trade_idx, color=colors_w[wi % len(colors_w)],
                        linestyle=":", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=9)
    ax1.set_title(f"OOS Equity: 100% → {all_oos_equity[-1]:.1f}%", fontsize=10)
    ax1.legend(loc="upper left", fontsize=8)
    ax1.grid(True, alpha=0.3)

    ax2 = axes[1]
    gains = [r["gain"] for r in all_oos_results]
    ax2.bar(range(len(gains)), gains,
            color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.set_ylabel("Gain %", fontsize=9)
    ax2.set_title("Per-Trade OOS Return", fontsize=9)
    ax2.grid(True, alpha=0.3)

    ax3 = axes[2]
    pk_c = all_oos_equity[0]; dds = []
    for ev in all_oos_equity:
        if ev > pk_c:
            pk_c = ev
        dds.append((ev - pk_c) / pk_c * 100)
    ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
    ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
    ax3.set_ylabel("Drawdown %", fontsize=9)
    ax3.grid(True, alpha=0.3)

    ax4 = axes[3]
    w_returns = [ws["oos_return"] for ws in window_stats]
    w_labels  = [f"W{ws['window']}\n{ws['wr']}%" for ws in window_stats]
    bar_c = ["#00c853" if r > 0 else "#f44336" for r in w_returns]
    bars  = ax4.bar(range(len(w_returns)), w_returns, color=bar_c, width=0.6)
    ax4.set_xticks(range(len(w_labels)))
    ax4.set_xticklabels(w_labels, fontsize=7)
    ax4.set_ylabel("OOS Return %", fontsize=9)
    ax4.set_title("Return per Window (OOS)", fontsize=9)
    ax4.axhline(0, color="gray", linewidth=0.8)
    ax4.grid(True, alpha=0.3, axis="y")
    for bar, val in zip(bars, w_returns):
        ax4.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                 f"{val:+.1f}%", ha="center",
                 va="bottom" if val >= 0 else "top", fontsize=7, fontweight="bold")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)

    return {
        "code": code.upper(), "period": period,
        "windows": len(windows), "window_stats": window_stats,
        "train_bars": train_bars, "test_bars": test_bars,
        "total_trades": total_trades, "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": mws, "max_loss_streak": mls,
        "rating": rating, "chart_buf": buf,
    }
