"""AnalysisCog — !swing, !sizing, !trail, !correlasi, !backtest, !btswing, !wfbt, !lab, !labmatrix, !replay."""
import asyncio
import io
import statistics
from datetime import datetime

import discord
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from discord.ext import commands

from core.config import WIB, WATCHLIST_FLAT, SEKTOR_MAP, IDX30, LQ45
from core.data import _safe_float, get_df
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_atr, calc_adx, calc_obv, calc_cmf,
    calc_mfi, calc_supertrend, calc_psar, calc_stoch, calc_stoch_rsi_series,
    calc_ichimoku, find_sr_levels, detect_candle_pattern, detect_rsi_divergence,
)
from core.signal_engine import generate_signal
from core.swing import analyze_swing, detect_swing_setup
from core.swing_helpers import (
    _classify_trend_profile, _calc_trendiness_score, _swing_sltp,
)

from discord_bot.embeds import signal_embed, swing_embed, swing_scan_embed
from discord_bot.gating import gate_pro_embed
from discord_bot.helpers import _trunc
from discord_bot.lab import (
    LAB_STRATEGIES, DEFAULT_LABMATRIX_STOCKS, _run_lab_backtest, LabView,
)
from discord_bot.views import SignalView


class AnalysisCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="swing")
    async def swing_cmd(self, ctx, arg: str = None):
        await ctx.send(embed=gate_pro_embed("Swing Setup Detection (15 active setups)", "Starter"))
        return  # noqa
        """!swing / !swing idx30 / !swing lq45 / !swing [sektor] / !swing [KODE]"""
        if arg and arg.upper() in WATCHLIST_FLAT + [c for c in IDX30 + LQ45 if c not in WATCHLIST_FLAT]:
            code = arg.upper()
            m = await ctx.send(f"⏳ Analisis swing **{code}**...")
            async with ctx.typing():
                r = await asyncio.to_thread(analyze_swing, code)
            await m.delete()
            if r is None:
                await ctx.send(f"⬜ **{code}** — tidak memenuhi kriteria swing saat ini.\n"
                               f"💡 Kriteria: RSI 35–65, MACD bullish, >EMA20, Supertrend bullish, volume OK")
            else:
                await ctx.message.add_reaction("✅")
                await ctx.send(embed=swing_embed(r), view=SignalView(code))
            return

        if arg and arg.lower() == "idx30":
            target, label = IDX30, "IDX30"
        elif arg and arg.lower() == "lq45":
            target, label = LQ45, "LQ45"
        elif arg and arg.lower() in SEKTOR_MAP:
            target, label = SEKTOR_MAP[arg.lower()], arg.upper()
        elif arg:
            m = await ctx.send(f"⏳ Analisis swing **{arg.upper()}**...")
            async with ctx.typing():
                r = await asyncio.to_thread(analyze_swing, arg.upper())
            await m.delete()
            if r is None:
                await ctx.send(f"⬜ **{arg.upper()}** — tidak memenuhi kriteria swing atau data tidak tersedia.\n"
                               f"💡 Gunakan: `!swing idx30` `!swing lq45` `!swing [sektor]` `!swing [KODE]`")
            else:
                await ctx.message.add_reaction("✅")
                await ctx.send(embed=swing_embed(r), view=SignalView(arg.upper()))
            return
        else:
            target, label = WATCHLIST_FLAT, f"Watchlist ({len(WATCHLIST_FLAT)} saham)"

        m = await ctx.send(f"⏳ Swing screening **{label}**... (~{len(target)*2}s)")
        results = []
        async with ctx.typing():
            for code in target:
                r = await asyncio.to_thread(analyze_swing, code)
                if r:
                    results.append(r)
        await m.delete()
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=swing_scan_embed(results, label))

    @commands.command(name="sizing")
    async def sizing_cmd(self, ctx, code: str = "BBCA", account: str = "10000000", risk_pct: str = "2"):
        await ctx.send(embed=gate_pro_embed("Position Sizing Calculator", "Starter"))
        return  # noqa
        """!sizing [KODE] [modal] [risk%]"""
        try:
            modal = float(account.replace(",", "").replace(".", ""))
            rpct = float(risk_pct) / 100
        except Exception:
            await ctx.send("⚠️ Format: `!sizing [KODE] [modal] [risk%]`\nContoh: `!sizing BBCA 10000000 2`"); return

        async with ctx.typing():
            r = await asyncio.to_thread(generate_signal, code)
        if r is None:
            await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia"); return

        price = r["price"]; atr = r["atr"]
        scenarios = [
            ("Konservatif", price - 2.0 * atr),
            ("Normal", price - 1.5 * atr),
            ("Agresif", price - 1.0 * atr),
        ]
        risk_per_trade = modal * rpct
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"📐 Position Sizing — {code.upper()}",
            description=(
                f"**Modal:** Rp {modal:,.0f}\n"
                f"**Risiko per trade:** {risk_pct}% = **Rp {risk_per_trade:,.0f}**\n"
                f"**Harga:** Rp {price:,.0f} | ATR: Rp {atr:,.0f}"),
            color=0x4f98a3, timestamp=datetime.now())
        for label, sl in scenarios:
            sl = round(sl, 0)
            risk_per_lot = price - sl
            if risk_per_lot <= 0:
                continue
            lot = int(risk_per_trade / risk_per_lot)
            nominal = lot * price
            pct_sl = round((price - sl) / price * 100, 1)
            tp1 = round(price + 2 * atr, 0)
            profit_if_tp1 = lot * (tp1 - price)
            e.add_field(
                name=f"{'🟢' if label=='Konservatif' else '🟡' if label=='Normal' else '🔴'} {label} (SL={sl:,.0f})",
                value=(
                    f"• Stop Loss: **Rp {sl:,.0f}** (-{pct_sl}%)\n"
                    f"• Lot (lembar): **{lot:,}** | Nominal: **Rp {nominal:,.0f}**\n"
                    f"• Maks rugi: **Rp {lot*risk_per_lot:,.0f}** = {risk_pct}% modal\n"
                    f"• Potensi profit TP1: **Rp {profit_if_tp1:,.0f}** (R:R 1:2)"),
                inline=False)
        e.add_field(name="⚠️ Catatan",
            value="Jangan pernah risiko > 2% per trade. Konsisten = kunci survival jangka panjang.",
            inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="trail")
    async def trail_cmd(self, ctx, code: str = "BBCA", entry: str = None):
        await ctx.send(embed=gate_pro_embed("Trailing Stop Calculator (Chandelier)", "Starter"))
        return  # noqa
        """!trail [KODE] [harga_entry]"""
        async with ctx.typing():
            r = await asyncio.to_thread(generate_signal, code)
        if r is None:
            await ctx.send(f"❌ Data **{code.upper()}** tidak tersedia"); return

        try:
            entry_price = float(entry.replace(",", "")) if entry else r["price"]
        except Exception:
            entry_price = r["price"]

        price = r["price"]; atr = r["atr"]
        profit_pct = round((price - entry_price) / entry_price * 100, 2) if entry_price else 0
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"🛡 Trailing Stop — {code.upper()}",
            description=(
                f"**Entry:** Rp {entry_price:,.0f}\n"
                f"**Harga saat ini:** Rp {price:,.0f} "
                f"({'🟢 +' if profit_pct>=0 else '🔴 '}{profit_pct}%)\n"
                f"**ATR(14):** Rp {atr:,.0f}"),
            color=0x4f98a3, timestamp=datetime.now())
        levels = [
            ("🟢 Konservatif (2×ATR)", price - 2.0 * atr, "Untuk swing trader, ruang nafas lebih lebar"),
            ("🟡 Normal (1.5×ATR)", price - 1.5 * atr, "Standar untuk sebagian besar setup"),
            ("🔴 Agresif (1×ATR)", price - 1.0 * atr, "Untuk scalper atau lock profit lebih cepat"),
        ]
        for label, sl, tip in levels:
            sl = round(sl, 0)
            locked = round(price - entry_price - (price - sl), 0) if entry else None
            locked_str = f"\n• Profit terkunci: **Rp {locked:,.0f}**" if locked and locked > 0 else ""
            e.add_field(name=label, value=(
                f"• Trailing SL: **Rp {sl:,.0f}** (-{round((price-sl)/price*100,1)}% dari harga kini)\n"
                f"• Jarak dari entry: **{round((sl-entry_price)/entry_price*100,2)}%**"
                f"{locked_str}\n• _{tip}_"), inline=False)
        e.add_field(name="💡 Cara Pakai",
            value="Geser SL ke atas setiap harga naik 1×ATR. Jangan pernah turunkan SL.",
            inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str} • ⚠️ Bukan rekomendasi investasi")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="correlasi")
    async def correlasi_cmd(self, ctx, sektor: str = None):
        await ctx.send(embed=gate_pro_embed("Correlation Matrix per sektor", "Starter"))
        return  # noqa
        """!correlasi / !correlasi [sektor]"""
        target = SEKTOR_MAP.get(sektor.lower(), None) if sektor else None
        if target is None:
            target = ["BBCA", "ADRO", "ASII", "TLKM", "ICBP", "ANTM", "BREN", "BSDE"]
            label = "Wakil Sektor Utama"
        else:
            label = sektor.upper()

        m = await ctx.send(f"⏳ Menghitung korelasi **{label}**...")
        async with ctx.typing():
            def _calc():
                prices = {}
                for code in target:
                    df = get_df(code, "6mo", "1d")
                    if df is not None:
                        prices[code] = df["Close"].squeeze().pct_change().dropna()
                if len(prices) < 2:
                    return None
                return pd.DataFrame(prices).corr()
            corr = await asyncio.to_thread(_calc)

        await m.delete()
        if corr is None:
            await ctx.send("❌ Data tidak cukup untuk menghitung korelasi"); return

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"🔗 Matriks Korelasi — {label}",
            description="Korelasi harga (6 bulan). **> 0.7** = sangat berkorelasi (risiko ganda jika dipegang bersamaan).",
            color=0x4f98a3, timestamp=datetime.now())
        codes = list(corr.columns)
        for c1 in codes:
            pairs = []
            for c2 in codes:
                if c1 == c2:
                    continue
                v = corr.loc[c1, c2]
                icon = "🔴" if v > 0.7 else "🟡" if v > 0.4 else "🟢"
                pairs.append(f"`{c2}` {icon} **{v:.2f}**")
            e.add_field(name=f"📌 {c1}", value="  ".join(pairs), inline=False)
        e.add_field(name="📖 Legenda",
            value="🔴 > 0.7 Berkorelasi tinggi  🟡 0.4–0.7 Sedang  🟢 < 0.4 Rendah / Diversifikasi baik",
            inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)

    @commands.command(name="backtest")
    async def backtest_cmd(self, ctx, code: str = "BBCA", period: str = "2y"):
        await ctx.send(embed=gate_pro_embed("Backtest Setup Engine", "Pro"))
        return  # noqa
        """!backtest [KODE] [period] — Historical simulation Setup Engine."""
        if period not in ["1y", "2y", "3y"]:
            await ctx.send("Period valid: `1y` `2y` `3y`"); return
        m = await ctx.send(f"⏳ Backtest Setup Engine **{code.upper()}** ({period}) — ini mungkin 15–30 detik...")
        async with ctx.typing():
            def _run_backtest():
                df_full = get_df(code, period, "1d")
                if df_full is None or len(df_full) < 100:
                    return None, None, {}

                close = df_full["Close"].squeeze()
                high = df_full["High"].squeeze()
                low = df_full["Low"].squeeze()
                vol = df_full["Volume"].squeeze()

                rsi_s = calc_rsi(close)
                macd_l, macd_sg, macd_h = calc_macd(close)
                ema20_s = close.ewm(span=20, adjust=False).mean()
                ema50_s = close.ewm(span=50, adjust=False).mean()
                ema100_s = close.ewm(span=100, adjust=False).mean()
                ema200_s = close.ewm(span=200, adjust=False).mean()
                atr_full = calc_atr(df_full)
                adx_full, _, _, _ = calc_adx(df_full)
                st_full, st_sup_full, st_res_full = calc_supertrend(df_full)
                psar_full, _ = calc_psar(df_full)
                bb_u, bb_l, bb_m = calc_bb(close)
                _bb_w_pct_s = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
                bb_w_avg_s = _bb_w_pct_s.rolling(50, min_periods=10).mean()
                mfi_full = calc_mfi(df_full)
                cmf_full = calc_cmf(df_full)
                vol_avg_s = vol.rolling(20).mean()

                SETUP_COLORS = {
                    "Donchian-Break": "#ff9800",
                    "Weakness-Recovery": "#e91e63",
                    "Pullback-Uptrend": "#4caf50",
                    "Breakout-Volume": "#2196f3",
                    "Golden-Cross": "#9c27b0",
                    "Ichimoku-Break": "#00bcd4",
                    "Cup-Handle": "#ff5722",
                    "Flag-Continuation": "#8bc34a",
                }

                results = []
                equity = [100.0]
                exit_markers = []
                setup_stats = {}
                position = None
                hold_days = 0
                MAX_HOLD = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)

                warmup = min(200, len(df_full) - 30)
                if warmup < 60:
                    return None, None, {}

                for i in range(warmup, len(df_full)):
                    px = _safe_float(close.iloc[i])
                    h_v = _safe_float(high.iloc[i])
                    l_v = _safe_float(low.iloc[i])
                    dt = str(df_full.index[i])[:10]
                    if px <= 0:
                        continue

                    if position is not None:
                        hold_days += 1
                        s = position
                        outcome = None; exit_price = None; exit_reason = None

                        ph = s["phase"]
                        if l_v <= s["sl"]:
                            if ph == 1:
                                exit_price = s["sl"]; exit_reason = "hit SL"; outcome = "loss"
                            elif ph == 2:
                                exit_price = s["entry"]; exit_reason = "breakeven exit"; outcome = "win"
                            else:
                                exit_price = s["tp1"]; exit_reason = "lock TP1"; outcome = "win"
                        elif ph == 1 and h_v >= s["tp1"]:
                            s["phase"] = 2
                            s["sl"] = s["entry"]
                        elif ph == 2 and h_v >= s["tp2"]:
                            s["phase"] = 3
                            s["sl"] = s["tp1"]
                        elif hold_days >= MAX_HOLD:
                            exit_price = px; exit_reason = "max hold"
                            outcome = "win" if px >= s["entry"] else "loss"

                        if outcome is not None:
                            gain = round((exit_price - s["entry"]) / s["entry"] * 100, 2)
                            results.append({
                                "outcome": outcome, "gain": gain,
                                "entry": s["entry"], "exit": exit_price,
                                "date_in": s["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": exit_reason,
                                "setup": s["setup"],
                            })
                            equity.append(equity[-1] * (1 + gain / 100))
                            exit_markers.append((len(equity) - 1, s["setup"], outcome))
                            st_key = s["setup"]
                            if st_key not in setup_stats:
                                setup_stats[st_key] = {"wins": 0, "losses": 0, "gain_sum": 0.0, "loss_sum": 0.0}
                            if outcome == "win":
                                setup_stats[st_key]["wins"] += 1
                                setup_stats[st_key]["gain_sum"] += gain
                            elif outcome == "loss":
                                setup_stats[st_key]["losses"] += 1
                                setup_stats[st_key]["loss_sum"] += gain
                            position = None; hold_days = 0
                        continue

                    atr_v = _safe_float(atr_full.iloc[i])
                    adx_v = _safe_float(adx_full.iloc[i])
                    ema20 = _safe_float(ema20_s.iloc[i])
                    ema50 = _safe_float(ema50_s.iloc[i])
                    ema100 = _safe_float(ema100_s.iloc[i])
                    ema200 = _safe_float(ema200_s.iloc[i])
                    rsi_v = _safe_float(rsi_s.iloc[i])
                    mhi_v = _safe_float(macd_h.iloc[i])
                    st_b = int(st_full.iloc[i]) == 1
                    st_line_v = round(_safe_float(st_sup_full.iloc[i]) if st_b
                                      else _safe_float(st_res_full.iloc[i]), 0)
                    psar_b = _safe_float(psar_full.iloc[i]) < px
                    bbu_v = _safe_float(bb_u.iloc[i])
                    bbl_v = _safe_float(bb_l.iloc[i])
                    mfi_v = _safe_float(mfi_full.iloc[i])
                    cmf_v = _safe_float(cmf_full.iloc[i])
                    vol_now = _safe_float(vol.iloc[i])
                    vol_avg = _safe_float(vol_avg_s.iloc[i]) \
                              if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                    if atr_v <= 0 or any(v != v for v in [atr_v, adx_v, ema200, rsi_v]):
                        continue
                    vol_ratio = vol_now / vol_avg if vol_avg > 0 else 1.0
                    bbm_v = _safe_float(bb_m.iloc[i])
                    bb_w = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
                    bb_w_avg = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w

                    if px < 50:
                        continue
                    if vol_avg < 500_000:
                        continue

                    df_slice = df_full.iloc[:i + 1]
                    try:
                        resist_l, support_l = find_sr_levels(df_slice)
                    except Exception:
                        resist_l, support_l = [], []
                    try:
                        ichi = calc_ichimoku(df_slice)
                    except Exception:
                        ichi = {}
                    try:
                        _rsi_sl = calc_rsi(df_slice["Close"].squeeze())
                        divergence = detect_rsi_divergence(
                            df_slice["Close"].squeeze(), _rsi_sl)
                    except Exception:
                        divergence = ""
                    try:
                        candles_l = detect_candle_pattern(df_slice)
                    except Exception:
                        candles_l = []
                    candles_str = " ".join(candles_l) if candles_l else ""
                    strong_bull_candle = any(pn in candles_str
                        for pn in ["Hammer", "Bullish Engulfing", "Morning Star"])
                    strong_bear_candle = any(pn in candles_str
                        for pn in ["Shooting Star", "Bearish Engulfing", "Evening Star"])
                    try:
                        _tp = _classify_trend_profile(
                            df_slice, atr_v, adx_v, ema20, ema50, ema100, ema200, px)
                    except Exception:
                        _tp = {"state": "UNKNOWN"}
                    try:
                        _trend = _calc_trendiness_score(
                            df_slice, lookback=min(126, len(df_slice) - 1))
                    except Exception:
                        _trend = {"score": 50, "label": "MIXED", "avg_trend_len": None}

                    _swing_ctx = {
                        "code": code, "df": df_slice, "price": px, "atr": atr_v,
                        "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
                        "rsi": rsi_v, "macd_hist": mhi_v, "adx": adx_v,
                        "vol_ratio": vol_ratio, "avg_vol_20": vol_avg,
                        "support": support_l, "resist": resist_l,
                        "bb_upper": bbu_v, "bb_lower": bbl_v,
                        "bb_width": bb_w, "bb_width_avg": bb_w_avg,
                        "st_bull": st_b, "st_line": st_line_v,
                        "psar_bull": psar_b,
                        "mfi": mfi_v, "cmf": cmf_v,
                        "divergence": divergence, "candles": candles_l,
                        "strong_bull_candle": strong_bull_candle,
                        "strong_bear_candle": strong_bear_candle,
                        "mtf_data": {}, "regime": "UNKNOWN",
                        "ichi": ichi, "mf_5d": 0, "mf_20d": 0,
                        "trend_profile": _tp, "trendiness": _trend,
                        "_st_series": st_full.iloc[:i + 1],
                    }

                    try:
                        setup = detect_swing_setup(_swing_ctx)
                    except Exception:
                        setup = None
                    if not setup:
                        continue

                    entry = setup.get("best_entry") or setup.get("entry_zone_lo") or px
                    sl = setup.get("sl") or round(px - 1.5 * atr_v, 0)
                    tp1 = setup.get("tp1") or round(px + 1.5 * atr_v, 0)
                    tp2 = setup.get("tp2") or round(px + 3.0 * atr_v, 0)
                    setup_name = setup.get("setup_type", "Unknown")
                    if sl >= entry or tp1 <= entry:
                        continue
                    position = {
                        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                        "date": dt, "setup": setup_name, "phase": 1,
                    }
                    hold_days = 0

                if position is not None:
                    px = _safe_float(close.iloc[-1])
                    dt = str(df_full.index[-1])[:10]
                    gain = round((px - position["entry"]) / position["entry"] * 100, 2)
                    outcome = "win" if gain > 0 else "loss"
                    results.append({
                        "outcome": outcome, "gain": gain,
                        "entry": position["entry"], "exit": px,
                        "date_in": position["date"], "date_out": dt + " (open)",
                        "hold": hold_days, "exit_reason": "still open",
                        "setup": position["setup"],
                    })
                    equity.append(equity[-1] * (1 + gain / 100))
                    st_key = position["setup"]
                    if st_key not in setup_stats:
                        setup_stats[st_key] = {"wins": 0, "losses": 0, "gain_sum": 0.0, "loss_sum": 0.0}
                    if outcome == "win":
                        setup_stats[st_key]["wins"] += 1; setup_stats[st_key]["gain_sum"] += gain
                    else:
                        setup_stats[st_key]["losses"] += 1; setup_stats[st_key]["loss_sum"] += gain

                if not results:
                    return None, None, {}

                plt.style.use("dark_background")
                fig, axes = plt.subplots(2, 1, figsize=(14, 7),
                                         gridspec_kw={"height_ratios": [2, 1]})
                fig.patch.set_facecolor("#1a1a2e")
                fig.suptitle(f"Backtest Setup Engine — {code.upper()} ({period})",
                             fontsize=13, fontweight="bold", color="white")

                ax1 = axes[0]
                ax1.set_facecolor("#16213e")
                eq_x = list(range(len(equity)))
                ax1.fill_between(eq_x, 100, equity,
                                 where=[e >= 100 for e in equity], alpha=0.2, color="#00c853")
                ax1.fill_between(eq_x, 100, equity,
                                 where=[e < 100 for e in equity], alpha=0.2, color="#f44336")
                ax1.plot(eq_x, equity, color="#64b5f6", linewidth=1.8)
                ax1.axhline(100, color="#607d8b", linestyle="--", alpha=0.6, linewidth=0.8)
                ax1.set_ylabel("Equity (%)", color="white", fontsize=10)
                ax1.set_title(f"Modal 100% → {equity[-1]:.1f}% | {len(results)} trades",
                              color="white", fontsize=11)
                ax1.tick_params(colors="white"); ax1.grid(True, alpha=0.15)
                for eq_idx, sname, out in exit_markers:
                    mk = "^" if out == "win" else "v"
                    mc = "#00c853" if out == "win" else "#f44336"
                    if eq_idx < len(equity):
                        ax1.plot(eq_idx, equity[eq_idx], marker=mk, color=mc,
                                 markersize=7, alpha=0.8, zorder=5)

                ax2 = axes[1]
                ax2.set_facecolor("#16213e")
                gains = [r["gain"] for r in results]
                bar_colors = [SETUP_COLORS.get(r["setup"], "#888888") for r in results]
                ax2.bar(range(len(gains)), gains, color=bar_colors, width=0.8, alpha=0.85)
                ax2.axhline(0, color="#607d8b", linewidth=0.8)
                ax2.set_ylabel("Gain %", color="white", fontsize=9)
                ax2.set_xlabel("Trade #", color="white", fontsize=9)
                ax2.set_title("Per-Trade Return (warna = jenis setup)", color="white", fontsize=10)
                ax2.tick_params(colors="white"); ax2.grid(True, alpha=0.15)
                from matplotlib.patches import Patch
                legend_elements = [Patch(facecolor=v, label=k)
                                   for k, v in SETUP_COLORS.items()
                                   if any(r["setup"] == k for r in results)]
                if legend_elements:
                    ax2.legend(handles=legend_elements, loc="upper right", fontsize=7,
                               facecolor="#1a1a2e", edgecolor="#607d8b", labelcolor="white")

                plt.tight_layout()
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=130, bbox_inches="tight",
                            facecolor=fig.get_facecolor())
                plt.close(fig)
                plt.style.use("default")
                buf.seek(0)
                return results, buf, setup_stats

            results, chart_buf, setup_stats = await asyncio.to_thread(_run_backtest)
        await m.delete()
        if not results:
            await ctx.send(f"Tidak cukup sinyal ditemukan untuk **{code.upper()}** dalam {period}"); return

        MAX_HOLD_DISP = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)
        wins = [r for r in results if r["outcome"] == "win"]
        losses = [r for r in results if r["outcome"] == "loss"]
        wr = round(len(wins) / len(results) * 100, 1) if results else 0.0
        avg_g = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0.0
        avg_l = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0.0
        exp = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
        pf = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) \
             if losses and avg_l != 0 else 999.0
        avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

        eq_final = 100.0
        for r in results:
            eq_final *= (1 + r["gain"] / 100)
        total_return = round(eq_final - 100, 2)

        peak_eq = 100.0; max_dd = 0.0; cur_eq = 100.0
        for r in results:
            cur_eq *= (1 + r["gain"] / 100)
            if cur_eq > peak_eq:
                peak_eq = cur_eq
            dd = (cur_eq - peak_eq) / peak_eq * 100
            if dd < max_dd:
                max_dd = dd
        max_dd = round(max_dd, 2)

        max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
        for r in results:
            if r["outcome"] == last_out:
                cur_streak += 1
            else:
                cur_streak = 1; last_out = r["outcome"]
            if last_out == "win":
                max_win_streak = max(max_win_streak, cur_streak)
            else:
                max_loss_streak = max(max_loss_streak, cur_streak)

        color_embed = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"Backtest Setup Engine — {code.upper()} ({period})",
            description=(
                f"Historical simulation | Logika SAMA PERSIS dengan `!signal` | "
                f"**{len(results)} trades** | Max hold **{MAX_HOLD_DISP}d**"
            ),
            color=color_embed, timestamp=datetime.now())

        e.add_field(name="Statistik Utama", value=(
            f"Total Trades: **{len(results)}** (Win: {len(wins)} | Loss: {len(losses)})\n"
            f"Win Rate: **{wr}%** {'✅' if wr>=55 else '⚠️' if wr>=45 else '❌'}\n"
            f"Profit Factor: **{pf}x**\n"
            f"Avg Hold: **{avg_hold}d**"), inline=True)

        e.add_field(name="Return & Risk", value=(
            f"Total Return: **{total_return:+.2f}%** {'✅' if total_return>0 else '❌'}\n"
            f"Avg Gain: **+{avg_g}%** | Avg Loss: **{avg_l}%**\n"
            f"Expected Value: **{exp:+.2f}%/trade**\n"
            f"Max Drawdown: **{max_dd}%**\n"
            f"R:R Aktual: **1:{round(abs(avg_g/avg_l),2) if avg_l else 'N/A'}**"), inline=True)

        e.add_field(name="Streak", value=(
            f"Win Streak Max: **{max_win_streak}**\n"
            f"Loss Streak Max: **{max_loss_streak}**"), inline=True)

        if setup_stats:
            lines = []
            for sname, ss in sorted(setup_stats.items(),
                                     key=lambda x: -(x[1]["wins"] + x[1]["losses"])):
                total_s = ss["wins"] + ss["losses"]
                wr_s = round(ss["wins"] / total_s * 100) if total_s else 0
                ag_s = round(ss["gain_sum"] / ss["wins"], 1) if ss["wins"] else 0.0
                al_s = round(ss["loss_sum"] / ss["losses"], 1) if ss["losses"] else 0.0
                lines.append(f"**{sname}** ({total_s}×) — WR {wr_s}% | +{ag_s}% / {al_s}%")
            e.add_field(name="Per-Setup Breakdown",
                        value="\n".join(lines) or "—", inline=False)

        sample = results[-5:]
        e.add_field(name="5 Trade Terakhir",
            value="\n".join([
                f"`{r['date_in']}` **{r['setup']}** {r['entry']:,.0f}→{r['exit']:,.0f} "
                f"({r['hold']}h) {'✅ +' if r['outcome']=='win' else '❌ '}{r['gain']}% "
                f"[{r.get('exit_reason','')}]"
                for r in sample]), inline=False)

        if wr >= 60 and exp > 0.5 and pf >= 1.5:
            rating = "⭐⭐⭐ A+ (Sangat Bagus)"
        elif wr >= 55 and exp > 0 and pf >= 1.2:
            rating = "⭐⭐ A (Bagus)"
        elif wr >= 50 and exp > 0:
            rating = "⭐ B (Cukup)"
        elif wr >= 45:
            rating = "C (Kurang)"
        else:
            rating = "D (Buruk)"
        e.add_field(name="Rating Strategi", value=f"**{rating}**", inline=False)
        e.add_field(name="Disclaimer",
            value="Historical simulation menggunakan `detect_swing_setup()` yang sama persis dengan "
                  "`!signal`. Trailing stop 3-fase. Past performance ≠ future results.",
            inline=False)
        e.set_footer(text=f"Orion Alpha | Setup Engine v2.0.6 | {now_str}")

        await ctx.message.add_reaction("✅")
        if chart_buf:
            await ctx.send(embed=e, file=discord.File(chart_buf, f"backtest_{code.upper()}.png"))
        else:
            await ctx.send(embed=e)

    @commands.command(name="btswing")
    async def btswing_cmd(self, ctx, code: str = "BBCA", period: str = "1y"):
        await ctx.send(embed=gate_pro_embed("Swing Backtest", "Pro"))
        return  # noqa
        """!btswing [KODE] [period] — Backtest swing."""
        if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
            await ctx.send("Period valid: `3mo` `6mo` `1y` `2y` `3y`"); return
        m = await ctx.send(f"Backtesting swing **{code.upper()}** ({period})...")
        async with ctx.typing():
            def _run():
                df = get_df(code, period, "1d")
                if df is None or len(df) < 60:
                    return None, None
                close = df["Close"].squeeze()
                high = df["High"].squeeze()
                low = df["Low"].squeeze()
                vol = df["Volume"].squeeze()

                rsi_s = calc_rsi(close)
                macd_l, macd_sg, macd_h = calc_macd(close)
                ema20_s = close.ewm(span=20, adjust=False).mean()
                ema50_s = close.ewm(span=50, adjust=False).mean()
                ema200_s = close.ewm(span=200, adjust=False).mean()
                atr_s = calc_atr(df)
                st_s, _, _ = calc_supertrend(df)
                adx_s, _, _, _ = calc_adx(df)
                obv_s = calc_obv(df)
                obv_ema_s = obv_s.ewm(span=20, adjust=False).mean()
                cmf_s = calc_cmf(df)
                vol_avg_s = vol.rolling(20).mean()
                bb_u, bb_l, bb_m = calc_bb(close)

                resist_all, support_all = find_sr_levels(df)

                results = []
                equity = [100.0]
                dates = []
                position = None
                hold_days = 0
                MAX_HOLD = {"3mo": 15, "6mo": 22, "1y": 30, "2y": 44, "3y": 44}.get(period, 30)

                warmup = min(200, len(df) - 20)
                if warmup < 30:
                    return None, None

                for i in range(warmup, len(df)):
                    p = _safe_float(close.iloc[i])
                    dt = str(df.index[i])[:10]

                    if position is not None:
                        hold_days += 1
                        h_val = _safe_float(high.iloc[i])
                        l_val = _safe_float(low.iloc[i])

                        if l_val <= position["sl"]:
                            gain = round((position["sl"] - position["entry"]) / position["entry"] * 100, 2)
                            results.append({"outcome": "loss", "gain": gain, "entry": position["entry"],
                                           "exit": position["sl"], "date_in": position["date"], "date_out": dt,
                                           "hold": hold_days, "exit_reason": "hit SL"})
                            equity.append(equity[-1] * (1 + gain / 100))
                            dates.append(dt)
                            position = None; hold_days = 0; continue
                        elif h_val >= position["tp"]:
                            gain = round((position["tp"] - position["entry"]) / position["entry"] * 100, 2)
                            results.append({"outcome": "win", "gain": gain, "entry": position["entry"],
                                           "exit": position["tp"], "date_in": position["date"], "date_out": dt,
                                           "hold": hold_days, "exit_reason": "hit TP"})
                            equity.append(equity[-1] * (1 + gain / 100))
                            dates.append(dt)
                            position = None; hold_days = 0; continue
                        elif hold_days >= MAX_HOLD:
                            gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                            results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                           "entry": position["entry"], "exit": p,
                                           "date_in": position["date"], "date_out": dt,
                                           "hold": hold_days, "exit_reason": "max hold"})
                            equity.append(equity[-1] * (1 + gain / 100))
                            dates.append(dt)
                            position = None; hold_days = 0; continue
                        continue

                    rsi_v = _safe_float(rsi_s.iloc[i])
                    mh_v = _safe_float(macd_h.iloc[i])
                    mh_prev = _safe_float(macd_h.iloc[i - 1]) if i > 0 else 0
                    macd_v = _safe_float(macd_l.iloc[i])
                    msig_v = _safe_float(macd_sg.iloc[i])
                    ema20 = _safe_float(ema20_s.iloc[i])
                    ema50 = _safe_float(ema50_s.iloc[i])
                    ema200 = _safe_float(ema200_s.iloc[i])
                    atr_v = _safe_float(atr_s.iloc[i])
                    adx_v = _safe_float(adx_s.iloc[i])
                    st_b = int(st_s.iloc[i]) == 1
                    obv_ok = _safe_float(obv_s.iloc[i]) > _safe_float(obv_ema_s.iloc[i])
                    cmf_v = _safe_float(cmf_s.iloc[i])
                    vol_now = _safe_float(vol.iloc[i])
                    vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                    vol_ratio = vol_now / vol_a if vol_a > 0 else 1
                    bbu_v = _safe_float(bb_u.iloc[i])
                    bbl_v = _safe_float(bb_l.iloc[i])
                    bbm_v = _safe_float(bb_m.iloc[i])

                    if any(v != v for v in [rsi_v, mh_v, ema200, atr_v]):
                        continue
                    if atr_v <= 0:
                        continue

                    golden_cross = mh_prev <= 0 and mh_v > 0

                    score = 0
                    if not (35 <= rsi_v <= 65):
                        continue
                    score += 1
                    if golden_cross:
                        score += 2
                    elif mh_v > 0 and macd_v > msig_v:
                        score += 1.5
                    elif mh_v > 0:
                        score += 1
                    else:
                        continue
                    if p > ema20:
                        score += 1
                    else:
                        continue
                    if p > ema50:
                        score += 0.5
                    if p > ema200:
                        score += 0.5
                    if vol_ratio >= 1.5:
                        score += 1.5
                    elif vol_ratio >= 1.0:
                        score += 0.5
                    else:
                        score -= 0.5
                    if st_b:
                        score += 1
                    else:
                        continue
                    if adx_v >= 25:
                        score += 0.5
                    if obv_ok:
                        score += 0.5
                    if cmf_v > 0.05:
                        score += 0.5
                    ns = max([s for s in support_all if s < p], default=None)
                    if ns and (p - ns) / p < 0.03:
                        score += 0.5
                    bb_width = (bbu_v - bbl_v) / bbm_v * 100 if bbm_v > 0 else 99
                    if bb_width < 10:
                        score += 0.5

                    if score < 5:
                        continue

                    sl = ns if ns and (p - ns) / p < 0.05 else round(p - 1.5 * atr_v, 0)
                    sl = round(sl, 0)
                    nr = min([r for r in resist_all if r > p], default=None)
                    tp1 = round(p + 2.0 * atr_v, 0)
                    tp = nr if nr and nr > tp1 else tp1
                    position = {"entry": p, "sl": sl, "tp": round(tp, 0), "date": dt, "score": round(score, 1)}
                    hold_days = 0

                if position is not None:
                    p = _safe_float(close.iloc[-1])
                    dt = str(df.index[-1])[:10]
                    gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                    results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                   "entry": position["entry"], "exit": p,
                                   "date_in": position["date"], "date_out": dt + " (open)",
                                   "hold": hold_days, "exit_reason": "still open"})
                    equity.append(equity[-1] * (1 + gain / 100))
                    dates.append(dt)

                if not results:
                    return None, None

                fig, axes = plt.subplots(3, 1, figsize=(14, 8), gridspec_kw={"height_ratios": [3, 1, 1]},
                                         sharex=False)
                fig.suptitle(f"Backtest Swing {code.upper()} ({period})", fontsize=14, fontweight="bold")
                ax1, ax2, ax3 = axes

                eq_x = list(range(len(equity)))
                ax1.fill_between(eq_x, 100, equity, where=[e >= 100 for e in equity], alpha=0.15, color="#00c853")
                ax1.fill_between(eq_x, 100, equity, where=[e < 100 for e in equity], alpha=0.15, color="#f44336")
                ax1.plot(eq_x, equity, color="#1976d2", linewidth=1.5, label="Equity")
                ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
                ax1.set_ylabel("Equity (%)", fontsize=10)
                ax1.set_title(f"Modal Awal 100% -> {equity[-1]:.1f}%", fontsize=11)
                ax1.legend(loc="upper left", fontsize=8)
                ax1.grid(True, alpha=0.3)
                for j, r in enumerate(results):
                    c = "#00c853" if r["outcome"] == "win" else "#f44336"
                    ax1.plot(j + 1, equity[j + 1], marker="^", color=c, markersize=6, alpha=0.7)

                gains = [r["gain"] for r in results]
                ax2.bar(range(len(gains)), gains, color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
                ax2.axhline(0, color="gray", linewidth=0.8)
                ax2.set_ylabel("Gain %", fontsize=9)
                ax2.set_title("Per-Trade Return", fontsize=10)
                ax2.grid(True, alpha=0.3)

                pk = equity[0]; dds = []
                for ev in equity:
                    if ev > pk:
                        pk = ev
                    dds.append((ev - pk) / pk * 100)
                ax3.fill_between(range(len(dds)), 0, dds, color="#f44336", alpha=0.3)
                ax3.plot(range(len(dds)), dds, color="#f44336", linewidth=1)
                ax3.set_ylabel("Drawdown %", fontsize=9)
                ax3.set_xlabel("Trade #", fontsize=9)
                ax3.grid(True, alpha=0.3)

                plt.tight_layout()
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
                plt.close(fig)
                buf.seek(0)
                return results, buf

            results, chart_buf = await asyncio.to_thread(_run)
        await m.delete()
        if not results:
            await ctx.send(f"Tidak cukup sinyal swing untuk **{code.upper()}** dalam {period}"); return

        wins = [r for r in results if r["outcome"] == "win"]
        losses = [r for r in results if r["outcome"] == "loss"]
        wr = round(len(wins) / len(results) * 100, 1)
        avg_g = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
        avg_l = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
        exp = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
        pf = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
        avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

        eq_final = 100.0
        for r in results:
            eq_final *= (1 + r["gain"] / 100)
        total_return = round(eq_final - 100, 2)

        pk = 100.0; max_dd = 0; cur = 100.0
        for r in results:
            cur *= (1 + r["gain"] / 100)
            if cur > pk:
                pk = cur
            dd = (cur - pk) / pk * 100
            if dd < max_dd:
                max_dd = dd
        max_dd = round(max_dd, 2)

        max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
        for r in results:
            if r["outcome"] == last_out:
                cur_streak += 1
            else:
                cur_streak = 1; last_out = r["outcome"]
            if last_out == "win":
                max_win_streak = max(max_win_streak, cur_streak)
            else:
                max_loss_streak = max(max_loss_streak, cur_streak)

        exit_reasons = {}
        for r in results:
            reason = r.get("exit_reason", "unknown")
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1

        color = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        mh = {"3mo": 15, "6mo": 22, "1y": 30, "2y": 44, "3y": 44}.get(period, 30)

        e = discord.Embed(
            title=f"Backtest Swing — {code.upper()} ({period})",
            description=(f"Swing Scoring (RSI+MACD+EMA+Volume+ST+ADX+OBV+CMF+BB) | "
                         f"{len(results)} sinyal | Max hold {mh} hari"),
            color=color, timestamp=datetime.now())

        e.add_field(name="Statistik", value=(
            f"Total sinyal: **{len(results)}**\n"
            f"Win: **{len(wins)}** | Loss: **{len(losses)}**\n"
            f"Win Rate: **{wr}%**\n"
            f"Profit Factor: **{pf}x**\n"
            f"Avg Hold: **{avg_hold}d**"), inline=True)

        e.add_field(name="Return & Risk", value=(
            f"Total Return: **{total_return:+.2f}%**\n"
            f"Avg Gain: **+{avg_g}%** | Avg Loss: **{avg_l}%**\n"
            f"Expected Value: **{exp:+.2f}%/trade**\n"
            f"Max Drawdown: **{max_dd}%**\n"
            f"R:R: **1:{round(abs(avg_g/avg_l),2) if avg_l else 'N/A'}**"), inline=True)

        e.add_field(name="Streak", value=(
            f"Win Streak: **{max_win_streak}**\n"
            f"Loss Streak: **{max_loss_streak}**"), inline=True)

        reason_text = " | ".join([f"{k}: {v}" for k, v in exit_reasons.items()])
        e.add_field(name="Exit Breakdown", value=f"**{reason_text}**", inline=False)

        sample = results[-5:]
        e.add_field(name="5 Trade Terakhir",
            value="\n".join([
                f"`{r['date_in']}` Rp {r['entry']:,.0f} -> Rp {r['exit']:,.0f} "
                f"({r['hold']}d) {'v +' if r['outcome']=='win' else 'x '}{r['gain']}% [{r.get('exit_reason','')}]"
                for r in sample]), inline=False)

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
        e.add_field(name="Rating", value=f"**{rating}**", inline=False)

        e.add_field(name="Disclaimer",
            value="Backtest swing menggunakan scoring yang sama dengan !swing. "
                  "SL berbasis support/ATR, TP berbasis resistance/ATR. Past performance ≠ future results.",
            inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 | {now_str}")

        await ctx.message.add_reaction("✅")
        if chart_buf:
            await ctx.send(embed=e, file=discord.File(chart_buf, f"btswing_{code.upper()}.png"))
        else:
            await ctx.send(embed=e)

    @commands.command(name="wfbt")
    async def wfbt_cmd(self, ctx, code: str = "BBCA", period: str = "2y"):
        await ctx.send(embed=gate_pro_embed("Walk-Forward Backtest", "Pro"))
        return  # noqa
        """!wfbt [KODE] [period] — Walk-Forward Backtest."""
        if period not in ["1y", "2y", "3y"]:
            await ctx.send("⚠️ Period valid: `1y` `2y` `3y`"); return
        m = await ctx.send(f"⏳ Walk-Forward Backtest **{code.upper()}** ({period})...\n"
                           "Optimasi + validasi beberapa window, harap tunggu...")
        async with ctx.typing():
            def _run_wfbt():
                df = get_df(code, period, "1d")
                if df is None or len(df) < 60:
                    return None

                close = df["Close"].squeeze()
                high = df["High"].squeeze()
                low = df["Low"].squeeze()
                vol = df["Volume"].squeeze()

                rsi_s = calc_rsi(close)
                macd_l, macd_sg, macd_h = calc_macd(close)
                bb_u, bb_l, bb_m = calc_bb(close)
                ema20_s = close.ewm(span=20, adjust=False).mean()
                ema50_s = close.ewm(span=50, adjust=False).mean()
                ema100_s = close.ewm(span=100, adjust=False).mean()
                ema200_s = close.ewm(span=200, adjust=False).mean()
                atr_s = calc_atr(df)
                adx_s, _, pdi_s, ndi_s = calc_adx(df)
                st_s, st_sup_s, st_res_s = calc_supertrend(df)
                psar_s, _ = calc_psar(df)
                stoch_k, stoch_d = calc_stoch(df)
                obv_s = calc_obv(df)
                obv_ema_s = obv_s.ewm(span=20, adjust=False).mean()
                mfi_s = calc_mfi(df)
                cmf_s = calc_cmf(df)
                srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
                vol_avg_s = vol.rolling(20).mean()

                _bb_w_pct_s = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
                bb_w_avg_s = _bb_w_pct_s.rolling(50, min_periods=10).mean()

                def _setup_at(i, min_quality):
                    if i < 60:
                        return None
                    px = _safe_float(close.iloc[i])
                    atr_v = _safe_float(atr_s.iloc[i])
                    if px <= 0 or atr_v <= 0:
                        return None

                    bbu_v = _safe_float(bb_u.iloc[i])
                    bbl_v = _safe_float(bb_l.iloc[i])
                    bbm_v = _safe_float(bb_m.iloc[i])
                    bb_w = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
                    bb_w_a = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w
                    vol_now = _safe_float(vol.iloc[i])
                    vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                    vol_ratio = round(vol_now / vol_a, 2) if vol_a > 0 else 1.0
                    st_line_v = (_safe_float(st_res_s.iloc[i])
                                 if int(st_s.iloc[i]) == 1
                                 else _safe_float(st_sup_s.iloc[i]))

                    _swing_ctx = {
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
                    }
                    try:
                        _swing_ctx["_wf_min_quality"] = min_quality
                        setup = detect_swing_setup(_swing_ctx)
                    except Exception:
                        setup = None
                    return setup

                def _backtest_window(start_i, end_i, min_quality, max_hold):
                    results = []
                    equity = [100.0]
                    pos = None
                    hd = 0
                    for i in range(start_i, end_i):
                        px = _safe_float(close.iloc[i])
                        dt = str(df.index[i])[:10]
                        h_v = _safe_float(high.iloc[i])
                        l_v = _safe_float(low.iloc[i])
                        if px <= 0:
                            continue

                        if pos is not None:
                            hd += 1
                            ph = pos["phase"]
                            outcome = None; exit_price = None; exit_reason = None

                            if l_v <= pos["sl"]:
                                if ph == 1:
                                    exit_price = pos["sl"]; exit_reason = "hit SL"; outcome = "loss"
                                elif ph == 2:
                                    exit_price = pos["entry"]; exit_reason = "breakeven"; outcome = "win"
                                else:
                                    exit_price = pos["tp1"]; exit_reason = "lock TP1"; outcome = "win"
                            elif ph == 1 and h_v >= pos["tp1"]:
                                pos["phase"] = 2; pos["sl"] = pos["entry"]
                            elif ph == 2 and h_v >= pos["tp2"]:
                                pos["phase"] = 3; pos["sl"] = pos["tp1"]
                            elif hd >= max_hold:
                                exit_price = px; exit_reason = "max hold"
                                outcome = "win" if px >= pos["entry"] else "loss"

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
                        if setup is None:
                            continue
                        if setup.get("quality", 0) < min_quality:
                            continue

                        atr_v = _safe_float(atr_s.iloc[i])
                        sltp = _swing_sltp(
                            setup["setup_type"], "bullish",
                            setup.get("entry_zone_lo", px), atr_v,
                            [], [],
                            swing_lo=setup.get("swing_lo"),
                            swing_hi=setup.get("swing_hi"),
                            pattern_target=setup.get("pattern_target"),
                        )
                        entry = setup.get("entry_zone_lo", px)
                        sl = sltp["sl"]; tp1 = sltp["tp1"]; tp2 = sltp["tp2"]
                        if sl >= entry or tp1 <= entry:
                            continue
                        pos = {"entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
                               "date": dt, "setup": setup["setup_type"], "phase": 1}
                        hd = 0

                    if pos is not None:
                        px = _safe_float(close.iloc[min(end_i - 1, len(df) - 1)])
                        dt = str(df.index[min(end_i - 1, len(df) - 1)])[:10]
                        gain = round((px - pos["entry"]) / pos["entry"] * 100, 2)
                        results.append({
                            "outcome": "win" if px >= pos["entry"] else "loss",
                            "gain": gain, "entry": pos["entry"], "exit": px,
                            "date_in": pos["date"], "date_out": dt + " (open)",
                            "hold": hd, "exit_reason": "still open",
                            "setup": pos.get("setup", ""),
                        })
                        equity.append(equity[-1] * (1 + gain / 100))

                    return results, equity

                def _optimize_threshold(start_i, end_i, max_hold):
                    best_q = 60
                    best_exp = -999
                    for q in [45, 50, 55, 60, 65, 70]:
                        res, _ = _backtest_window(start_i, end_i, q, max_hold)
                        if not res:
                            continue
                        wins = [r for r in res if r["outcome"] == "win"]
                        losses = [r for r in res if r["outcome"] == "loss"]
                        wr = len(wins) / len(res)
                        ag = sum(r["gain"] for r in wins) / len(wins) if wins else 0
                        al = sum(r["gain"] for r in losses) / len(losses) if losses else 0
                        exp = wr * ag + (1 - wr) * al
                        if exp > best_exp:
                            best_exp = exp
                            best_q = q
                    return best_q, best_exp

                n = len(df)
                if period == "1y":
                    train_bars = 90; test_bars = 30
                elif period == "2y":
                    train_bars = 120; test_bars = 44
                else:
                    train_bars = 150; test_bars = 60
                max_hold = 22
                step = test_bars

                warmup = min(50, n - (train_bars + test_bars))
                if warmup < 0 or n < warmup + train_bars + test_bars:
                    return None

                windows = []
                all_oos_results = []
                all_oos_equity = [100.0]
                window_stats = []

                i = warmup
                while i + train_bars + test_bars <= n:
                    train_start = i
                    train_end = i + train_bars
                    test_start = train_end
                    test_end = min(train_end + test_bars, n)

                    opt_q, is_exp = _optimize_threshold(train_start, train_end, max_hold)
                    oos_res, oos_eq = _backtest_window(test_start, test_end, opt_q, max_hold)

                    w_stat = {
                        "window": len(windows) + 1,
                        "train_period": f"{str(df.index[train_start])[:10]} → {str(df.index[train_end-1])[:10]}",
                        "test_period": f"{str(df.index[test_start])[:10]} → {str(df.index[min(test_end-1, n-1)])[:10]}",
                        "opt_threshold": opt_q,
                        "is_exp": round(is_exp, 2),
                        "trades": len(oos_res),
                        "wins": len([r for r in oos_res if r["outcome"] == "win"]),
                        "losses": len([r for r in oos_res if r["outcome"] == "loss"]),
                        "oos_return": round(oos_eq[-1] - 100, 2) if oos_eq else 0,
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

                wins = [r for r in all_oos_results if r["outcome"] == "win"]
                losses = [r for r in all_oos_results if r["outcome"] == "loss"]
                total_trades = len(all_oos_results)
                wr = round(len(wins) / total_trades * 100, 1)
                avg_g = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
                avg_l = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
                exp = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
                pf = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
                avg_hold = round(sum(r["hold"] for r in all_oos_results) / total_trades, 1)
                total_return = round(all_oos_equity[-1] - 100, 2)

                pk = 100.0; max_dd = 0; cur = 100.0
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

                fig, axes = plt.subplots(4, 1, figsize=(14, 10),
                                         gridspec_kw={"height_ratios": [3, 1, 1, 1.2]},
                                         sharex=False)
                fig.suptitle(f"Walk-Forward Backtest — {code.upper()} ({period}) — "
                             f"{len(windows)} Windows",
                             fontsize=13, fontweight="bold")

                ax1 = axes[0]
                eq_x = list(range(len(all_oos_equity)))
                ax1.fill_between(eq_x, 100, all_oos_equity,
                                 where=[e >= 100 for e in all_oos_equity], alpha=0.15, color="#00c853")
                ax1.fill_between(eq_x, 100, all_oos_equity,
                                 where=[e < 100 for e in all_oos_equity], alpha=0.15, color="#f44336")
                ax1.plot(eq_x, all_oos_equity, color="#1976d2", linewidth=1.5, label="OOS Equity")
                ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)

                trade_idx = 0
                colors_w = ["#4fc3f7", "#ff9800", "#ce93d8", "#00bcd4", "#ffeb3b",
                            "#f44336", "#7c4dff", "#00c853"]
                for wi, ws in enumerate(window_stats):
                    trade_idx += ws["trades"]
                    if trade_idx < len(all_oos_equity):
                        ax1.axvline(trade_idx, color=colors_w[wi % len(colors_w)],
                                    linestyle=":", alpha=0.5, linewidth=0.8)
                        ax1.text(trade_idx, ax1.get_ylim()[1] if ax1.get_ylim()[1] > 100 else 102,
                                 f"W{wi+1}", fontsize=7, ha="center", alpha=0.7)

                ax1.set_ylabel("Equity (%)", fontsize=10)
                ax1.set_title(f"Out-of-Sample Equity: 100% → {all_oos_equity[-1]:.1f}%", fontsize=11)
                ax1.legend(loc="upper left", fontsize=8)
                ax1.grid(True, alpha=0.3)

                ax2 = axes[1]
                gains = [r["gain"] for r in all_oos_results]
                ax2.bar(range(len(gains)), gains,
                        color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
                ax2.axhline(0, color="gray", linewidth=0.8)
                ax2.set_ylabel("Gain %", fontsize=9)
                ax2.set_title("Per-Trade OOS Return", fontsize=10)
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
                w_labels = [f"W{ws['window']}\n{ws['wr']}%" for ws in window_stats]
                bar_c = ["#00c853" if r > 0 else "#f44336" for r in w_returns]
                bars = ax4.bar(range(len(w_returns)), w_returns, color=bar_c, width=0.6)
                ax4.set_xticks(range(len(w_labels)))
                ax4.set_xticklabels(w_labels, fontsize=7)
                ax4.set_ylabel("OOS Return %", fontsize=9)
                ax4.set_title("Return per Window (Out-of-Sample)", fontsize=10)
                ax4.axhline(0, color="gray", linewidth=0.8)
                ax4.grid(True, alpha=0.3, axis="y")
                for bar, val in zip(bars, w_returns):
                    ax4.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                             f"{val:+.1f}%", ha="center",
                             va="bottom" if val >= 0 else "top", fontsize=7, fontweight="bold")

                plt.tight_layout()
                buf = io.BytesIO()
                fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
                plt.close(fig)
                buf.seek(0)

                return {
                    "code": code.upper(), "period": period,
                    "windows": len(windows), "window_stats": window_stats,
                    "total_trades": total_trades, "wins": len(wins), "losses": len(losses),
                    "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
                    "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
                    "max_win_streak": mws, "max_loss_streak": mls,
                    "rating": rating, "chart_buf": buf,
                    "train_bars": train_bars, "test_bars": test_bars,
                }

            result = await asyncio.to_thread(_run_wfbt)
        await m.delete()

        if not result:
            _cfg = {"1y": (90, 30), "2y": (120, 44), "3y": (150, 60)}.get(period, (120, 44))
            await ctx.send(f"⚠️ Data tidak cukup untuk walk-forward backtest **{code.upper()}** ({period}).\n"
                           f"Butuh minimal {_cfg[0]+_cfg[1]+50} bar (train {_cfg[0]} + test {_cfg[1]} + warmup 50). "
                           f"Coba period lebih panjang.")
            return

        R = result
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        color = 0x00c853 if R["wr"] >= 55 else 0xffc107 if R["wr"] >= 45 else 0xf44336

        e = discord.Embed(
            title=f"🔄 Walk-Forward Backtest — {R['code']} ({R['period']})",
            description=(
                f"**Rolling Walk-Forward** — **{R['windows']} windows** | Setup Engine (sama dengan `!signal`)\n"
                f"Train: {R['train_bars']} bar | Test: {R['test_bars']} bar | Step: {R['test_bars']} bar (no OOS overlap)\n"
                f"Optimasi: `min_quality` (45/50/55/60/65/70) → diterapkan di OOS\n"
                f"Total **{R['total_trades']}** trade (hanya data Out-of-Sample)"),
            color=color, timestamp=datetime.now())

        e.add_field(name="📈 Statistik OOS", value=(
            f"Win: **{R['wins']}** | Loss: **{R['losses']}**\n"
            f"Win Rate: **{R['wr']}%**\n"
            f"Profit Factor: **{R['pf']}x**\n"
            f"Avg Hold: **{R['avg_hold']}d**"), inline=True)

        e.add_field(name="💰 Return & Risk", value=(
            f"Total Return: **{R['total_return']:+.2f}%**\n"
            f"Avg Gain: **+{R['avg_g']}%** | Avg Loss: **{R['avg_l']}%**\n"
            f"Expected: **{R['exp']:+.2f}%/trade**\n"
            f"Max Drawdown: **{R['max_dd']}%**\n"
            f"R:R: **1:{round(abs(R['avg_g']/R['avg_l']),2) if R['avg_l'] else 'N/A'}**"), inline=True)

        e.add_field(name="🔥 Streak", value=(
            f"Win Streak: **{R['max_win_streak']}**\n"
            f"Loss Streak: **{R['max_loss_streak']}**"), inline=True)

        w_lines = []
        for ws in R["window_stats"]:
            icon = "🟢" if ws["oos_return"] > 0 else "🔴"
            w_lines.append(
                f"{icon} **W{ws['window']}** | MinQ: {ws['opt_threshold']} | "
                f"WR: {ws['wr']}% | Return: **{ws['oos_return']:+.1f}%** | "
                f"{ws['trades']} trades")
        if len(w_lines) > 8:
            shown = w_lines[:6] + [f"_...+{len(w_lines)-6} windows lainnya_"]
        else:
            shown = w_lines
        e.add_field(name="📋 Detail per Window (OOS)", value="\n".join(shown), inline=False)

        positive_windows = sum(1 for ws in R["window_stats"] if ws["oos_return"] > 0)
        total_windows = len(R["window_stats"])
        robustness = round(positive_windows / total_windows * 100, 0) if total_windows > 0 else 0
        rob_icon = "🟢" if robustness >= 70 else "🟡" if robustness >= 50 else "🔴"
        e.add_field(name="🛡 Robustness Check", value=(
            f"Window profit: **{positive_windows}/{total_windows}** ({robustness:.0f}%) {rob_icon}\n"
            f"Rating: **{R['rating']}**"), inline=False)

        e.add_field(name="💡 Interpretasi", value=(
            "Walk-forward menguji strategi pada data **yang belum pernah dilihat** "
            "(out-of-sample). Jika robustness > 70% dan return OOS positif, "
            "strategi cukup reliable.\n"
            "⚠️ Past performance ≠ future results."), inline=False)

        e.set_footer(text=f"Orion Alpha v2.0.6 • Walk-Forward • {now_str}")

        await ctx.message.add_reaction("✅")
        if R.get("chart_buf"):
            await ctx.send(embed=e, file=discord.File(R["chart_buf"], f"wfbt_{R['code']}.png"))
        else:
            await ctx.send(embed=e)

    @commands.command(name="lab")
    async def lab_cmd(self, ctx, code: str = "BBCA", period: str = "1y"):
        await ctx.send(embed=gate_pro_embed("Strategy Lab (Live Signal vs Pure)", "Pro"))
        return  # noqa
        """!lab [KODE] [period] — Strategy Lab."""
        if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
            await ctx.send("⚠️ Period valid: `3mo` `6mo` `1y` `2y` `3y`"); return

        code = code.upper()
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
        e = discord.Embed(
            title=f"🔬 Strategy Lab — {code} ({period})",
            description=(
                "Pilih strategi dari dropdown untuk backtest, "
                "atau klik **Test Semua** untuk membandingkan 11 strategi sekaligus.\n\n"
                "Setelah test ≥2 strategi, klik **Bandingkan Semua** untuk ranking & overlay chart."),
            color=0x7c4dff, timestamp=datetime.now())

        strat_list = "\n".join([
            f"{s['emoji']} **{s['name']}** — {s['desc']}"
            for s in LAB_STRATEGIES.values()])
        e.add_field(name="📋 Strategi Tersedia", value=_trunc(strat_list), inline=False)
        e.add_field(name="⚙️ Parameter", value=(
            f"SL: **1.5x ATR** | TP: **2.0–2.5x ATR**\n"
            f"Max Hold: **{dict(zip(['3mo','6mo','1y','2y','3y'],[10,15,22,30,44])).get(period,22)} hari**\n"
            f"Warmup: **200 bar**"), inline=True)
        e.add_field(name="📊 Metrik", value=(
            "Win Rate, Profit Factor, Expected Value\n"
            "Max Drawdown, R:R Ratio, Streak\n"
            "Equity Curve + Per-Trade Chart"), inline=True)
        e.set_footer(text=f"Orion Alpha v2.0.6 • Strategy Lab • {now_str}")

        await ctx.message.add_reaction("🔬")
        await ctx.send(embed=e, view=LabView(code, period))

    @commands.command(name="labmatrix")
    async def labmatrix_cmd(self, ctx, strategy: str = "live_signal", period: str = "1y"):
        await ctx.send(embed=gate_pro_embed("Strategy Lab Matrix (multi-saham)", "Pro"))
        return  # noqa
        """!labmatrix [strategy] [period] — Test 1 strategi di banyak saham."""
        if strategy not in LAB_STRATEGIES:
            await ctx.send(f"❌ Strategy `{strategy}` tidak ditemukan. "
                           f"Pilihan: {', '.join(LAB_STRATEGIES.keys())}")
            return
        if period not in ["3mo", "6mo", "1y", "2y", "3y"]:
            await ctx.send("⚠️ Period valid: `3mo` `6mo` `1y` `2y` `3y`")
            return

        stocks = DEFAULT_LABMATRIX_STOCKS
        msg = await ctx.send(f"⏳ Running **{LAB_STRATEGIES[strategy]['name']}** di "
                             f"{len(stocks)} saham ({period})...")

        matrix_results = []
        for code in stocks:
            try:
                _, _, st = await asyncio.to_thread(_run_lab_backtest, code, period, strategy)
                if st is None:
                    matrix_results.append({"code": code, "status": "no_data",
                        "wr": None, "return": None, "dd": None,
                        "trades": 0, "calmar": None, "rating": "N/A",
                        "sample_quality": "-", "survivability": "-"})
                else:
                    matrix_results.append({"code": code, "status": "ok",
                        "wr": st["wr"], "return": st["total_return"], "dd": st["max_dd"],
                        "trades": st["total"], "calmar": st.get("calmar", 0),
                        "rating": st["rating"],
                        "sample_quality": st.get("sample_quality", "?"),
                        "survivability": st.get("survivability", "?")})
            except Exception:
                matrix_results.append({"code": code, "status": "error",
                    "wr": None, "return": None, "dd": None,
                    "trades": 0, "calmar": None, "rating": "ERR",
                    "sample_quality": "-", "survivability": "-"})
            await asyncio.sleep(0.5)

        valid = [r for r in matrix_results if r["status"] == "ok" and r["return"] is not None]

        if not valid:
            await msg.edit(content=f"❌ Tidak ada hasil valid untuk **{strategy}** ({period})")
            return

        avg_return = round(sum(r["return"] for r in valid) / len(valid), 2)
        avg_wr = round(sum(r["wr"] for r in valid) / len(valid), 1)
        avg_dd = round(sum(r["dd"] for r in valid) / len(valid), 2)
        avg_calmar = round(sum(r["calmar"] for r in valid) / len(valid), 2)

        profitable = sum(1 for r in valid if r["return"] > 0)
        consistency_pct = round(profitable / len(valid) * 100, 0)

        if len(valid) >= 2:
            return_stdev = round(statistics.stdev([r["return"] for r in valid]), 2)
        else:
            return_stdev = 0

        strat_name = LAB_STRATEGIES[strategy]["name"]

        e = discord.Embed(
            title=f"📊 LabMatrix — {strat_name}",
            description=(f"Period: **{period}** | Saham: **{len(stocks)}** | "
                         f"Valid: **{len(valid)}**\n"
                         f"Incl. biaya IDX ~0.55%/trade | Next-bar entry"),
            color=0x00c853 if avg_return > 0 and consistency_pct >= 60 else
                  0xffc107 if avg_return > 0 else 0xf44336,
            timestamp=datetime.now())

        tbl = ["```"]
        tbl.append(f"{'Kode':<6} {'Ret%':>7} {'WR%':>6} {'DD%':>7} {'Cal':>5} {'N':>4} {'Rate':>4}")
        tbl.append("─" * 44)
        for r in sorted(matrix_results, key=lambda x: (x["return"] or -999), reverse=True):
            if r["status"] == "ok":
                tbl.append(f"{r['code']:<6} {r['return']:>+7.1f} {r['wr']:>5.1f} "
                           f"{r['dd']:>+7.1f} {r['calmar']:>5.2f} {r['trades']:>4} "
                           f"{r['rating']:>4}")
            else:
                tbl.append(f"{r['code']:<6} {'--':>7} {'--':>6} {'--':>7} {'--':>5} {'--':>4} {'--':>4}")
        tbl.append("```")
        e.add_field(name="📋 Per-Stock Results", value="\n".join(tbl), inline=False)

        e.add_field(name="📈 Avg Return", value=f"**{avg_return:+.2f}%**", inline=True)
        e.add_field(name="🎯 Avg WR", value=f"**{avg_wr:.1f}%**", inline=True)
        e.add_field(name="📉 Avg DD", value=f"**{avg_dd:+.2f}%**", inline=True)
        e.add_field(name="⚖️ Avg Calmar", value=f"**{avg_calmar:.2f}**", inline=True)
        e.add_field(name="✅ Profitable", value=f"**{profitable}/{len(valid)}** ({consistency_pct:.0f}%)", inline=True)
        e.add_field(name="📊 Return σ", value=f"**{return_stdev:.1f}%**", inline=True)

        vlines = []
        if consistency_pct >= 70:
            vlines.append("✅ **Consistent**: profitable di mayoritas saham")
        elif consistency_pct >= 50:
            vlines.append("⚠️ **Mixed**: profit di sebagian saham, perhatikan risk")
        else:
            vlines.append("❌ **Inconsistent**: hanya profit di minoritas saham — strategi tidak generalize")

        if return_stdev > abs(avg_return) * 2 and avg_return != 0:
            vlines.append("⚠️ Volatilitas hasil tinggi — strategi tidak stabil antar saham")
        if avg_calmar < 1:
            vlines.append("❌ Avg Calmar < 1: return tidak sebanding dengan drawdown")
        elif avg_calmar < 1.5:
            vlines.append("⚠️ Avg Calmar < 1.5: marginal risk-adjusted return")

        avg_trades = round(sum(r["trades"] for r in valid) / len(valid), 0)
        if avg_trades < 20:
            vlines.append(f"⚠️ Avg trades {avg_trades:.0f}: sample borderline untuk validasi")

        e.add_field(name="🎓 Verdict", value="\n".join(vlines) if vlines else "—", inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • !labmatrix {strategy} {period}")

        await msg.edit(content=None, embed=e)

    @commands.command(name="replay")
    async def replay_cmd(self, ctx, code: str = "BBCA", period: str = "3mo"):
        await ctx.send(embed=gate_pro_embed("Bar-by-Bar Replay", "Pro"))
        return  # noqa
        """!replay [KODE] [period] — Replay signal."""
        valid = ["1mo", "3mo", "6mo"]
        if period not in valid:
            await ctx.send(f"⚠️ Period valid: `{'` `'.join(valid)}`"); return

        m = await ctx.send(f"⏳ Replaying signal **{code.upper()}** ({period})...")
        async with ctx.typing():
            def _run_replay():
                df = get_df(code, period, "1d")
                if df is None or len(df) < 60:
                    return None
                close = df["Close"].squeeze()

                rsi_s = calc_rsi(close)
                _, _, mh_s = calc_macd(close)
                ema20_s = close.ewm(span=20, adjust=False).mean()
                ema50_s = close.ewm(span=50, adjust=False).mean()
                ema200_s = close.ewm(span=200, adjust=False).mean()
                atr_s = calc_atr(df)
                st_s, _, _ = calc_supertrend(df)
                obv_s = calc_obv(df)
                obv_ema_s = obv_s.ewm(span=20, adjust=False).mean()

                signals = []
                for i in range(50, len(df) - 5):
                    rsi_v = _safe_float(rsi_s.iloc[i])
                    mh_v = _safe_float(mh_s.iloc[i])
                    ema20 = _safe_float(ema20_s.iloc[i])
                    ema200 = _safe_float(ema200_s.iloc[i])
                    atr_v = _safe_float(atr_s.iloc[i])
                    st_b = int(st_s.iloc[i]) == 1
                    obv_up = _safe_float(obv_s.iloc[i]) > _safe_float(obv_ema_s.iloc[i])
                    p = _safe_float(close.iloc[i])

                    if any(v != v for v in [rsi_v, mh_v, ema20, ema200, atr_v]):
                        continue
                    if atr_v <= 0:
                        continue

                    buy_cond = (rsi_v < 50 and mh_v > 0 and p > ema20 and
                                p > ema200 and st_b)
                    sell_cond = (rsi_v > 55 and mh_v < 0 and p < ema20 and
                                 p < ema200 and not st_b)

                    if not buy_cond and not sell_cond:
                        continue

                    sig_type = "BUY" if buy_cond else "SELL"
                    sl = p - 1.5 * atr_v if sig_type == "BUY" else p + 1.5 * atr_v
                    tp = p + 2.0 * atr_v if sig_type == "BUY" else p - 2.0 * atr_v

                    future = close.iloc[i + 1:i + 6]
                    if len(future) == 0:
                        continue

                    if sig_type == "BUY":
                        hit_tp = any(_safe_float(v) >= tp for v in future)
                        hit_sl = any(_safe_float(v) <= sl for v in future)
                    else:
                        hit_tp = any(float(v) <= tp for v in future)
                        hit_sl = any(float(v) >= sl for v in future)

                    last = _safe_float(future.iloc[-1])

                    if hit_tp and not hit_sl:
                        outcome = "✅ WIN"
                        pnl = abs(tp - p) / p * 100
                    elif hit_sl:
                        outcome = "❌ LOSS"
                        pnl = -abs(sl - p) / p * 100
                    else:
                        chg = (last - p) / p * 100 if sig_type == "BUY" else (p - last) / p * 100
                        outcome = "✅ WIN" if chg > 0 else "❌ LOSS"
                        pnl = chg

                    signals.append({
                        "date": str(df.index[i])[:10],
                        "type": sig_type,
                        "price": round(p, 0),
                        "sl": round(sl, 0), "tp": round(tp, 0),
                        "last_5d": round(last, 0),
                        "outcome": outcome,
                        "pnl": round(pnl, 2),
                        "obv_up": obv_up,
                    })

                return signals

            signals = await asyncio.to_thread(_run_replay)
        await m.delete()

        if not signals:
            await ctx.send(f"⬜ Tidak ada signal BUY/SELL yang terdeteksi untuk **{code.upper()}** dalam {period}")
            return

        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        buys = [s for s in signals if s["type"] == "BUY"]
        sells = [s for s in signals if s["type"] == "SELL"]
        wins = [s for s in signals if "WIN" in s["outcome"]]
        losses = [s for s in signals if "LOSS" in s["outcome"]]
        total = len(signals)
        wr = round(len(wins) / total * 100, 1) if total > 0 else 0
        avg_win = round(sum(s["pnl"] for s in wins) / len(wins), 2) if wins else 0
        avg_loss = round(sum(s["pnl"] for s in losses) / len(losses), 2) if losses else 0
        expectancy = round((wr / 100 * avg_win) + ((1 - wr / 100) * avg_loss), 2)
        pf = round(abs(avg_win * len(wins)) / abs(avg_loss * len(losses)), 2) \
             if losses and avg_loss != 0 else 999

        color = 0x00c853 if wr >= 55 else 0xffc107 if wr >= 45 else 0xf44336
        period_label = {"1mo": "1 Bulan", "3mo": "3 Bulan", "6mo": "6 Bulan"}.get(period, period)

        e = discord.Embed(
            title=f"🔁 Signal Replay — {code.upper()} ({period_label})",
            description=f"Validasi **{total}** signal historis (5 hari ke depan setiap signal)",
            color=color, timestamp=datetime.now())

        e.add_field(name="📊 Akurasi", value=(
            f"• Total Signal: **{total}** (BUY: {len(buys)} | SELL: {len(sells)})\n"
            f"• Win: **{len(wins)}** | Loss: **{len(losses)}**\n"
            f"• Win Rate: **{wr}%** {'✅' if wr >= 55 else '⚠️' if wr >= 45 else '❌'}\n"
            f"• Profit Factor: **{pf}x** {'✅' if pf >= 1.5 else '⚠️'}"
        ), inline=True)

        e.add_field(name="💰 Return", value=(
            f"• Avg Win: **+{avg_win:.2f}%**\n"
            f"• Avg Loss: **{avg_loss:.2f}%**\n"
            f"• Expectancy: **{expectancy:+.2f}%** {'✅' if expectancy > 0 else '❌'}\n"
            f"• R:R Aktual: **1:{abs(avg_win/avg_loss):.2f}**" if avg_loss != 0 else
            f"• Avg Win: **+{avg_win:.2f}%**\n"
            f"• Avg Loss: **{avg_loss:.2f}%**\n"
            f"• Expectancy: **{expectancy:+.2f}%** ✅\n"
            f"• Semua WIN!"
        ), inline=True)

        recent = signals[-8:]
        lines = []
        for s in recent:
            emoji = "🟢" if s["type"] == "BUY" else "🔴"
            lines.append(
                f"`{s['date']}` {emoji} {s['type']} Rp {s['price']:,.0f} → "
                f"5d: Rp {s['last_5d']:,.0f} | {s['outcome']} ({s['pnl']:+.2f}%)"
            )
        e.add_field(name=f"🕐 {len(recent)} Signal Terakhir",
                    value="\n".join(lines), inline=False)

        if wr >= 60 and expectancy > 0:
            verdict = "🟢 **Signal cukup akurat** untuk saham ini. Bisa dijadikan referensi."
        elif wr >= 45 and expectancy > 0:
            verdict = "🟡 **Signal cukup baik** tapi perlu konfirmasi indikator lain."
        elif wr >= 45:
            verdict = "🟡 **Win rate OK** tapi expectancy negatif — perlu perbaiki R:R."
        else:
            verdict = "🔴 **Signal kurang akurat** untuk saham ini. Gunakan analisis tambahan."
        e.add_field(name="📋 Kesimpulan", value=verdict, inline=False)

        e.add_field(name="⚠️ Disclaimer", value=(
            "Replay menggunakan kondisi sinyal yang disederhanakan. "
            "Past performance ≠ future results."
        ), inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • {now_str}")
        await ctx.message.add_reaction("✅")
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(AnalysisCog(bot))
