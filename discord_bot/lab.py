"""
discord_bot.lab — Strategy Lab backtest engine + LabView.

Contains:
- LAB_STRATEGIES catalog
- IDX transaction costs
- _run_lab_backtest_v1_legacy (legacy v1)
- _run_lab_backtest (v2 with realistic costs)
- _lab_compare_chart
- LabView (Discord UI)
"""
import asyncio
import io
import statistics
from datetime import datetime

import discord
from discord import ui
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from core.config import WIB
from core.data import _safe_float, get_df
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_atr, calc_adx,
    calc_supertrend, calc_stoch_rsi_series,
)

from .helpers import _trunc


# ══════════════════════════════════════════════════════════════════════════════
# LAB STRATEGIES CATALOG
# ══════════════════════════════════════════════════════════════════════════════
LAB_STRATEGIES = {
    "ema_cross": {
        "name": "EMA Crossover (20/50)",
        "desc": "Buy saat EMA20 cross di atas EMA50, sell saat cross di bawah",
        "emoji": "📈",
    },
    "rsi_reversal": {
        "name": "RSI Mean Reversion",
        "desc": "Buy saat RSI < 30 (oversold), exit saat RSI > 65 atau hit SL",
        "emoji": "🔄",
    },
    "macd_momentum": {
        "name": "MACD Momentum",
        "desc": "Buy saat MACD histogram cross positif + signal line, exit saat negatif",
        "emoji": "📊",
    },
    "bb_bounce": {
        "name": "Bollinger Band Bounce",
        "desc": "Buy saat harga sentuh lower BB + RSI < 40, exit upper BB atau SL",
        "emoji": "🎯",
    },
    "supertrend_follow": {
        "name": "Supertrend Trend Follow",
        "desc": "Buy saat Supertrend flip bullish, exit saat flip bearish",
        "emoji": "🚀",
    },
    "stochrsi_oversold": {
        "name": "StochRSI Oversold Bounce",
        "desc": "Buy saat StochRSI K < 20 & cross di atas D, exit K > 80",
        "emoji": "⚡",
    },
    "live_signal": {
        "name": "Live Signal (Simplified)",
        "desc": "Replica scoring bot: EMA, RSI, MACD, BB, Supertrend, ADX — threshold ≥+2",
        "emoji": "🤖",
    },
    "pullback_uptrend": {
        "name": "Pullback in Uptrend",
        "desc": "EMA stack bullish (20>50>100) + RSI 38-62 + harga pullback ke EMA20 — highest edge IDX",
        "emoji": "🔵",
    },
    "donchian_break": {
        "name": "Donchian Breakout (Turtle)",
        "desc": "Close > 20-day Donchian high + volume ≥1.2x, exit saat close < 10-day Donchian low",
        "emoji": "🐢",
    },
    "breakout_volume": {
        "name": "Breakout + Volume",
        "desc": "Close > 20-bar high setelah BB squeeze + volume surge ≥1.5x",
        "emoji": "💥",
    },
    "weakness_recovery": {
        "name": "Weakness Recovery",
        "desc": "Koreksi ≥5% dari 20-bar high + fresh golden cross EMA20×EMA50 dalam 7 bar",
        "emoji": "♻️",
    },
}

# ── IDX Transaction Costs ────────────────────────────────────────────────────
IDX_FEE_BUY = 0.0015    # 0.15% broker fee beli
IDX_FEE_SELL = 0.0025   # 0.25% broker fee jual
IDX_SLIPPAGE = 0.0015   # 0.15% slippage estimate


DEFAULT_LABMATRIX_STOCKS = ["BBCA", "TLKM", "ASII", "ANTM", "UNVR",
                            "GOTO", "ADRO", "ICBP"]

_RATING_ORDER = ["F", "D", "C", "B", "A", "A+"]


def _apply_costs(entry_price, exit_price):
    """Hitung net exit price setelah biaya transaksi IDX.
    Returns (net_entry, net_exit, total_cost_pct).
    """
    net_entry = entry_price * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)
    net_exit = exit_price * (1 - IDX_FEE_SELL - IDX_SLIPPAGE)
    cost_pct = round(((net_entry - entry_price) / entry_price +
                      (exit_price - net_exit) / exit_price) * 100, 3)
    return net_entry, net_exit, cost_pct


def _cap_rating(r, cap):
    """Cap rating agar tidak melebihi batas."""
    r_idx = _RATING_ORDER.index(r) if r in _RATING_ORDER else 0
    cap_idx = _RATING_ORDER.index(cap) if cap in _RATING_ORDER else 5
    return _RATING_ORDER[min(r_idx, cap_idx)]


def _compute_risk_metrics_and_rating(results, wr, exp, total_return, max_dd):
    """Hitung risk-adjusted metrics dan honest rating."""
    calmar = round(total_return / abs(max_dd), 2) if max_dd != 0 else 0

    all_gains = [r["gain"] for r in results]
    if len(all_gains) >= 2:
        mean_gain = statistics.mean(all_gains)
        stdev_gain = statistics.stdev(all_gains)
        sharpe_simple = round(mean_gain / stdev_gain, 2) if stdev_gain > 0 else 0
    else:
        sharpe_simple = 0

    downside_gains = [g for g in all_gains if g < 0]
    if len(downside_gains) >= 2:
        downside_dev = statistics.stdev(downside_gains)
        sortino_simple = round(statistics.mean(all_gains) / downside_dev, 2) if downside_dev > 0 else 0
    else:
        sortino_simple = 0

    n = len(results)
    if n >= 30:
        sample_quality = "OK"
    elif n >= 20:
        sample_quality = "BORDERLINE"
    elif n >= 10:
        sample_quality = "WEAK"
    else:
        sample_quality = "UNRELIABLE"

    dd_abs = abs(max_dd)
    if dd_abs > 35:
        survivability = "POOR"
    elif dd_abs > 25:
        survivability = "RISKY"
    elif dd_abs > 15:
        survivability = "ACCEPTABLE"
    else:
        survivability = "GOOD"

    if sample_quality == "UNRELIABLE":
        max_allowed = "C"
    elif sample_quality == "WEAK":
        max_allowed = "B"
    elif sample_quality == "BORDERLINE":
        max_allowed = "A"
    else:
        max_allowed = "A+"

    if survivability == "POOR":
        dd_cap = "C"
    elif survivability == "RISKY":
        dd_cap = "B"
    else:
        dd_cap = "A+"

    if calmar >= 3 and wr >= 55 and exp > 0.5:
        base_rating = "A+"
    elif calmar >= 2 and wr >= 50 and exp > 0.3:
        base_rating = "A"
    elif calmar >= 1.5 and wr >= 45 and exp > 0:
        base_rating = "B"
    elif calmar >= 1 and exp > 0:
        base_rating = "C"
    elif total_return > 0:
        base_rating = "D"
    else:
        base_rating = "F"

    rating = _cap_rating(_cap_rating(base_rating, max_allowed), dd_cap)

    rating_reasons = []
    if base_rating != rating:
        if max_allowed != "A+" and _RATING_ORDER.index(max_allowed) < _RATING_ORDER.index(base_rating):
            rating_reasons.append(f"sample {n} trades ({sample_quality})")
        if dd_cap != "A+" and _RATING_ORDER.index(dd_cap) < _RATING_ORDER.index(base_rating):
            rating_reasons.append(f"max DD {max_dd}% ({survivability})")

    return {
        "calmar": calmar, "sharpe_simple": sharpe_simple, "sortino_simple": sortino_simple,
        "sample_quality": sample_quality, "survivability": survivability,
        "rating": rating, "base_rating": base_rating, "rating_reasons": rating_reasons,
    }


def _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u, ema20_s, ema50_s, ema200_s, st_s, adx_s):
    """Simplified replica of generate_signal scoring untuk backtest."""
    score = 0
    p = _safe_float(close.iloc[i])

    e20 = _safe_float(ema20_s.iloc[i])
    e50 = _safe_float(ema50_s.iloc[i])
    e200 = _safe_float(ema200_s.iloc[i])
    if p > e20 > e50:
        score += 1
    elif p < e20 < e50:
        score -= 1
    if p > e200:
        score += 1
    elif p < e200:
        score -= 1

    rsi_v = _safe_float(rsi_s.iloc[i])
    if rsi_v == rsi_v:
        if rsi_v < 30:
            score += 1
        elif rsi_v > 70:
            score -= 1

    mh = _safe_float(macd_h.iloc[i])
    if mh == mh:
        if i > 0:
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            if mh_prev == mh_prev:
                if mh_prev <= 0 and mh > 0:
                    score += 1
                elif mh_prev >= 0 and mh < 0:
                    score -= 1

    bbl = _safe_float(bb_l.iloc[i])
    bbu = _safe_float(bb_u.iloc[i])
    if bbl == bbl and bbu == bbu:
        if p <= bbl * 1.005:
            score += 1
        elif p >= bbu * 0.995:
            score -= 1

    try:
        st_v = int(st_s.iloc[i])
        if st_v == 1:
            score += 1
        else:
            score -= 1
    except (ValueError, TypeError):
        pass

    adx_v = _safe_float(adx_s.iloc[i])
    if adx_v == adx_v and adx_v > 25:
        if score > 0:
            score += 1
        elif score < 0:
            score -= 1

    return score


def _run_lab_backtest_v1_legacy(code, period, strategy):
    """LEGACY v1 — tanpa biaya transaksi, entry di close[i]."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None, None

    close = df["Close"].squeeze()
    high = df["High"].squeeze()
    low = df["Low"].squeeze()
    vol = df["Volume"].squeeze()

    rsi_s = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m = calc_bb(close)
    ema20_s = close.ewm(span=20, adjust=False).mean()
    ema50_s = close.ewm(span=50, adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s = calc_atr(df)
    st_s, _, _ = calc_supertrend(df)
    srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
    vol_avg_s = vol.rolling(20).mean()

    results = []
    equity = [100.0]
    position = None
    hold_days = 0
    MAX_HOLD = {"3mo": 10, "6mo": 15, "1y": 22, "2y": 30, "3y": 44}.get(period, 22)

    warmup = min(200, len(df) - 20)
    if warmup < 30:
        return None, None, None

    for i in range(warmup, len(df)):
        p = _safe_float(close.iloc[i])
        dt = str(df.index[i])[:10]
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])

        if atr_v != atr_v or atr_v <= 0:
            continue

        if position is not None:
            hold_days += 1
            if l_v <= position["sl"]:
                gain = round((position["sl"] - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "loss", "gain": gain, "entry": position["entry"],
                                "exit": position["sl"], "date_in": position["date"],
                                "date_out": dt, "hold": hold_days, "exit_reason": "hit SL"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue
            elif h_v >= position["tp"]:
                gain = round((position["tp"] - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win", "gain": gain, "entry": position["entry"],
                                "exit": position["tp"], "date_in": position["date"],
                                "date_out": dt, "hold": hold_days, "exit_reason": "hit TP"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue
            elif hold_days >= MAX_HOLD:
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                "entry": position["entry"], "exit": p,
                                "date_in": position["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": "max hold"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0; continue

            exit_signal = False
            if strategy == "ema_cross":
                if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                    exit_signal = True
            elif strategy == "rsi_reversal":
                if _safe_float(rsi_s.iloc[i]) > 65:
                    exit_signal = True
            elif strategy == "macd_momentum":
                if _safe_float(macd_h.iloc[i]) < 0:
                    exit_signal = True
            elif strategy == "bb_bounce":
                if p >= _safe_float(bb_u.iloc[i]):
                    exit_signal = True
            elif strategy == "supertrend_follow":
                if int(st_s.iloc[i]) != 1:
                    exit_signal = True
            elif strategy == "stochrsi_oversold":
                if _safe_float(srsi_k_s.iloc[i]) > 80:
                    exit_signal = True

            if exit_signal:
                gain = round((p - position["entry"]) / position["entry"] * 100, 2)
                results.append({"outcome": "win" if gain > 0 else "loss", "gain": gain,
                                "entry": position["entry"], "exit": p,
                                "date_in": position["date"], "date_out": dt,
                                "hold": hold_days, "exit_reason": "signal exit"})
                equity.append(equity[-1] * (1 + gain / 100))
                position = None; hold_days = 0
            continue

        entry_signal = False
        if strategy == "ema_cross":
            ema20_now = _safe_float(ema20_s.iloc[i])
            ema50_now = _safe_float(ema50_s.iloc[i])
            ema20_prev = _safe_float(ema20_s.iloc[i - 1])
            ema50_prev = _safe_float(ema50_s.iloc[i - 1])
            if ema20_now != ema20_now or ema50_now != ema50_now:
                continue
            if ema20_prev <= ema50_prev and ema20_now > ema50_now:
                vol_now = _safe_float(vol.iloc[i])
                vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if vol_a > 0 and vol_now / vol_a >= 0.8:
                    entry_signal = True
        elif strategy == "rsi_reversal":
            rsi_v = _safe_float(rsi_s.iloc[i])
            rsi_prev = _safe_float(rsi_s.iloc[i - 1])
            if rsi_v != rsi_v:
                continue
            if rsi_prev < 30 and rsi_v >= 30 and rsi_v < 40:
                entry_signal = True
            elif rsi_v < 28:
                entry_signal = True
        elif strategy == "macd_momentum":
            mh_now = _safe_float(macd_h.iloc[i])
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            macd_v = _safe_float(macd_l.iloc[i])
            msig_v = _safe_float(macd_sg.iloc[i])
            if mh_now != mh_now:
                continue
            if mh_prev <= 0 and mh_now > 0 and macd_v > msig_v:
                entry_signal = True
        elif strategy == "bb_bounce":
            bbl_v = _safe_float(bb_l.iloc[i])
            rsi_v = _safe_float(rsi_s.iloc[i])
            if bbl_v != bbl_v or rsi_v != rsi_v:
                continue
            if p <= bbl_v * 1.005 and rsi_v < 40:
                entry_signal = True
        elif strategy == "supertrend_follow":
            st_now = int(st_s.iloc[i])
            st_prev = int(st_s.iloc[i - 1]) if i > 0 else 0
            if st_prev != 1 and st_now == 1:
                entry_signal = True
        elif strategy == "stochrsi_oversold":
            srsi_k = _safe_float(srsi_k_s.iloc[i])
            srsi_d = _safe_float(srsi_d_s.iloc[i])
            srsi_k_prev = _safe_float(srsi_k_s.iloc[i - 1])
            srsi_d_prev = _safe_float(srsi_d_s.iloc[i - 1])
            if srsi_k != srsi_k:
                continue
            if srsi_k < 25 and srsi_k_prev <= srsi_d_prev and srsi_k > srsi_d:
                entry_signal = True

        if entry_signal:
            sl_mult = 1.5
            tp_mult = 2.5 if strategy in ("ema_cross", "supertrend_follow") else 2.0
            sl = round(p - sl_mult * atr_v, 0)
            tp = round(p + tp_mult * atr_v, 0)
            position = {"entry": p, "sl": sl, "tp": tp, "date": dt}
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

    if not results:
        return None, None, None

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
    if wr >= 60 and exp > 0.5 and pf >= 1.5:
        rating = "A+"
    elif wr >= 55 and exp > 0 and pf >= 1.2:
        rating = "A"
    elif wr >= 50 and exp > 0:
        rating = "B"
    elif wr >= 45:
        rating = "C"
    else:
        rating = "D"

    stats = {
        "total": len(results), "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
        "rating": rating, "equity": equity,
    }
    return results, None, stats


def _run_lab_backtest(code, period, strategy):
    """Jalankan backtest v2 — realistic: next-bar entry, gap handling, biaya IDX."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None, None

    close = df["Close"].squeeze()
    high = df["High"].squeeze()
    low = df["Low"].squeeze()
    opn = df["Open"].squeeze()
    vol = df["Volume"].squeeze()

    rsi_s = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    bb_u, bb_l, bb_m = calc_bb(close)
    ema20_s = close.ewm(span=20, adjust=False).mean()
    ema50_s = close.ewm(span=50, adjust=False).mean()
    ema100_s = close.ewm(span=100, adjust=False).mean()
    ema200_s = close.ewm(span=200, adjust=False).mean()
    atr_s = calc_atr(df)
    st_s, _, _ = calc_supertrend(df)
    srsi_k_s, srsi_d_s = calc_stoch_rsi_series(close)
    vol_avg_s = vol.rolling(20).mean()
    adx_s, _, _, _ = calc_adx(df)
    donch_hi20_s = close.shift(1).rolling(20).max()
    donch_lo10_s = close.shift(1).rolling(10).min()
    high20_s = df["High"].shift(1).rolling(20).max() if "High" in df.columns else donch_hi20_s
    bb_width_s = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100)
    bb_width_avg_s = bb_width_s.rolling(50).mean()

    results = []
    equity = [100.0]
    equity_gross = [100.0]
    position = None
    pending_entry = None
    hold_days = 0
    total_costs = 0.0
    MAX_HOLD = {"3mo": 10, "6mo": 15, "1y": 22, "2y": 30, "3y": 44}.get(period, 22)

    warmup = min(200, len(df) - 20)
    if warmup < 30:
        return None, None, None

    for i in range(warmup, len(df)):
        p = _safe_float(close.iloc[i])
        o_v = _safe_float(opn.iloc[i])
        dt = str(df.index[i])[:10]
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        atr_v = _safe_float(atr_s.iloc[i])

        if atr_v != atr_v or atr_v <= 0:
            continue

        if pending_entry is not None and position is None:
            entry_price = o_v
            sl_mult = pending_entry["sl_mult"]
            tp_mult = pending_entry["tp_mult"]
            atr_at_signal = pending_entry["atr"]
            sl = round(entry_price - sl_mult * atr_at_signal, 0)
            tp = round(entry_price + tp_mult * atr_at_signal, 0)
            if sl >= entry_price or tp <= entry_price:
                pending_entry = None
                continue
            position = {"entry": entry_price, "sl": sl, "tp": tp,
                        "date": dt, "raw_entry": entry_price}
            hold_days = 0
            pending_entry = None

        if position is not None:
            hold_days += 1
            exit_price = None
            exit_reason = None

            if o_v <= position["sl"]:
                exit_price = o_v
                exit_reason = "gap SL"
            elif o_v >= position["tp"]:
                exit_price = o_v
                exit_reason = "gap TP"
            elif l_v <= position["sl"]:
                exit_price = position["sl"]
                exit_reason = "hit SL"
            elif h_v >= position["tp"]:
                exit_price = position["tp"]
                exit_reason = "hit TP"
            elif hold_days >= MAX_HOLD:
                exit_price = p
                exit_reason = "max hold"
            else:
                exit_signal = False
                if strategy == "ema_cross":
                    if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                        exit_signal = True
                elif strategy == "rsi_reversal":
                    if _safe_float(rsi_s.iloc[i]) > 65:
                        exit_signal = True
                elif strategy == "macd_momentum":
                    if _safe_float(macd_h.iloc[i]) < 0:
                        exit_signal = True
                elif strategy == "bb_bounce":
                    if p >= _safe_float(bb_u.iloc[i]):
                        exit_signal = True
                elif strategy == "supertrend_follow":
                    if int(st_s.iloc[i]) != 1:
                        exit_signal = True
                elif strategy == "stochrsi_oversold":
                    if _safe_float(srsi_k_s.iloc[i]) > 80:
                        exit_signal = True
                elif strategy == "live_signal":
                    _ls_score = _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u,
                                                ema20_s, ema50_s, ema200_s, st_s, adx_s)
                    if _ls_score <= -1:
                        exit_signal = True
                elif strategy == "pullback_uptrend":
                    if p < _safe_float(ema20_s.iloc[i]):
                        exit_signal = True
                elif strategy == "donchian_break":
                    _dlo10 = _safe_float(donch_lo10_s.iloc[i])
                    if _dlo10 == _dlo10 and p < _dlo10:
                        exit_signal = True
                elif strategy == "breakout_volume":
                    if int(st_s.iloc[i]) != 1:
                        exit_signal = True
                elif strategy == "weakness_recovery":
                    if _safe_float(ema20_s.iloc[i]) < _safe_float(ema50_s.iloc[i]):
                        exit_signal = True
                if exit_signal:
                    exit_price = p
                    exit_reason = "signal exit"

            if exit_price is not None:
                gross_gain = round((exit_price - position["entry"]) / position["entry"] * 100, 2)
                _, net_exit, cost_pct = _apply_costs(position["entry"], exit_price)
                net_gain = round((net_exit - position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE))
                                 / (position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)) * 100, 2)
                total_costs += cost_pct
                outcome = "win" if net_gain > 0 else "loss"

                results.append({
                    "outcome": outcome, "gain": net_gain, "gross_gain": gross_gain,
                    "cost": cost_pct, "entry": position["entry"], "exit": exit_price,
                    "date_in": position["date"], "date_out": dt,
                    "hold": hold_days, "exit_reason": exit_reason,
                })
                equity.append(equity[-1] * (1 + net_gain / 100))
                equity_gross.append(equity_gross[-1] * (1 + gross_gain / 100))
                position = None; hold_days = 0
                continue

            continue

        entry_signal = False

        if strategy == "ema_cross":
            ema20_now = _safe_float(ema20_s.iloc[i])
            ema50_now = _safe_float(ema50_s.iloc[i])
            ema20_prev = _safe_float(ema20_s.iloc[i - 1])
            ema50_prev = _safe_float(ema50_s.iloc[i - 1])
            if ema20_now != ema20_now or ema50_now != ema50_now:
                continue
            if ema20_prev <= ema50_prev and ema20_now > ema50_now:
                vol_now = _safe_float(vol.iloc[i])
                vol_a = _safe_float(vol_avg_s.iloc[i]) if not pd.isna(vol_avg_s.iloc[i]) else vol_now
                if vol_a > 0 and vol_now / vol_a >= 0.8:
                    entry_signal = True

        elif strategy == "rsi_reversal":
            rsi_v = _safe_float(rsi_s.iloc[i])
            rsi_prev = _safe_float(rsi_s.iloc[i - 1])
            if rsi_v != rsi_v:
                continue
            if rsi_prev < 30 and rsi_v >= 30 and rsi_v < 40:
                entry_signal = True
            elif rsi_v < 28:
                entry_signal = True

        elif strategy == "macd_momentum":
            mh_now = _safe_float(macd_h.iloc[i])
            mh_prev = _safe_float(macd_h.iloc[i - 1])
            macd_v = _safe_float(macd_l.iloc[i])
            msig_v = _safe_float(macd_sg.iloc[i])
            if mh_now != mh_now:
                continue
            if mh_prev <= 0 and mh_now > 0 and macd_v > msig_v:
                entry_signal = True

        elif strategy == "bb_bounce":
            bbl_v = _safe_float(bb_l.iloc[i])
            rsi_v = _safe_float(rsi_s.iloc[i])
            if bbl_v != bbl_v or rsi_v != rsi_v:
                continue
            if p <= bbl_v * 1.005 and rsi_v < 40:
                entry_signal = True

        elif strategy == "supertrend_follow":
            st_now = int(st_s.iloc[i])
            st_prev = int(st_s.iloc[i - 1]) if i > 0 else 0
            if st_prev != 1 and st_now == 1:
                entry_signal = True

        elif strategy == "stochrsi_oversold":
            srsi_k = _safe_float(srsi_k_s.iloc[i])
            srsi_d = _safe_float(srsi_d_s.iloc[i])
            srsi_k_prev = _safe_float(srsi_k_s.iloc[i - 1])
            srsi_d_prev = _safe_float(srsi_d_s.iloc[i - 1])
            if srsi_k != srsi_k:
                continue
            if srsi_k < 25 and srsi_k_prev <= srsi_d_prev and srsi_k > srsi_d:
                entry_signal = True

        elif strategy == "live_signal":
            _ls_score = _lab_live_score(i, close, rsi_s, macd_h, bb_l, bb_u,
                                        ema20_s, ema50_s, ema200_s, st_s, adx_s)
            if _ls_score >= 2:
                entry_signal = True

        elif strategy == "pullback_uptrend":
            _e20 = _safe_float(ema20_s.iloc[i])
            _e50 = _safe_float(ema50_s.iloc[i])
            _e100 = _safe_float(ema100_s.iloc[i])
            _e200 = _safe_float(ema200_s.iloc[i])
            _rsi = _safe_float(rsi_s.iloc[i])
            _atv = _safe_float(atr_s.iloc[i])
            if _e20 != _e20 or _e50 != _e50 or _rsi != _rsi:
                continue
            _ema_stack = _e20 > _e50 > _e100 and p > _e20
            _above200 = p > _e200
            _near_ema20 = 0 <= (p - _e20) <= _atv * 1.2
            _vol_ok = (_safe_float(vol.iloc[i]) /
                       (_safe_float(vol_avg_s.iloc[i]) or 1)) <= 2.5
            if _ema_stack and _above200 and _near_ema20 and 38 <= _rsi <= 62 and _vol_ok:
                entry_signal = True

        elif strategy == "donchian_break":
            _dhi20 = _safe_float(donch_hi20_s.iloc[i])
            if _dhi20 != _dhi20 or _dhi20 <= 0:
                continue
            _dlo20 = _safe_float(close.shift(1).rolling(20).min().iloc[i])
            _ch_width = (_dhi20 - _dlo20) / _dlo20 * 100 if _dlo20 > 0 else 0
            _vol_a = _safe_float(vol_avg_s.iloc[i])
            _vol_r = _safe_float(vol.iloc[i]) / (_vol_a if _vol_a > 0 else 1)
            if p > _dhi20 and _vol_r >= 1.2 and _ch_width >= 3.0:
                entry_signal = True

        elif strategy == "breakout_volume":
            _hi20 = _safe_float(high20_s.iloc[i])
            _bw = _safe_float(bb_width_s.iloc[i])
            _bwa = _safe_float(bb_width_avg_s.iloc[i])
            _vol_a = _safe_float(vol_avg_s.iloc[i])
            _vol_r = _safe_float(vol.iloc[i]) / (_vol_a if _vol_a > 0 else 1)
            if _hi20 != _hi20 or _bwa != _bwa:
                continue
            _was_squeeze = False
            if i >= 10 and _bwa > 0:
                _past_bw = _safe_float(bb_width_s.iloc[i - 5:i - 1].mean())
                _was_squeeze = _past_bw < _bwa * 0.85
            if p > _hi20 and _vol_r >= 1.5 and _was_squeeze:
                entry_signal = True

        elif strategy == "weakness_recovery":
            _hi20 = _safe_float(high20_s.iloc[i]) if "High" in df.columns else p
            _e20 = _safe_float(ema20_s.iloc[i])
            _e50 = _safe_float(ema50_s.iloc[i])
            if _hi20 != _hi20 or _e20 != _e20 or _e50 != _e50:
                continue
            _depth = (_hi20 - p) / _hi20 * 100 if _hi20 > 0 else 0
            _has_weakness = _depth >= 5.0
            _fresh_cross = False
            for _k in range(1, min(8, i)):
                _c = _safe_float(ema20_s.iloc[i - _k]) > _safe_float(ema50_s.iloc[i - _k])
                _pr = _safe_float(ema20_s.iloc[i - _k - 1]) > _safe_float(ema50_s.iloc[i - _k - 1])
                if _c and not _pr:
                    _fresh_cross = True
                    break
            if _has_weakness and _fresh_cross and p > _e20 > _e50:
                entry_signal = True

        if entry_signal and i + 1 < len(df):
            sl_mult = 1.5
            tp_mult = {
                "ema_cross": 2.5,
                "supertrend_follow": 2.5,
                "live_signal": 2.5,
                "donchian_break": 3.0,
                "breakout_volume": 2.5,
                "pullback_uptrend": 2.0,
                "weakness_recovery": 2.0,
            }.get(strategy, 2.0)
            pending_entry = {"sl_mult": sl_mult, "tp_mult": tp_mult, "atr": atr_v, "signal_date": dt}

    if position is not None:
        p = _safe_float(close.iloc[-1])
        dt = str(df.index[-1])[:10]
        gross_gain = round((p - position["entry"]) / position["entry"] * 100, 2)
        _, net_exit, cost_pct = _apply_costs(position["entry"], p)
        net_gain = round((net_exit - position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE))
                         / (position["entry"] * (1 + IDX_FEE_BUY + IDX_SLIPPAGE)) * 100, 2)
        total_costs += cost_pct
        results.append({
            "outcome": "win" if net_gain > 0 else "loss", "gain": net_gain,
            "gross_gain": gross_gain, "cost": cost_pct,
            "entry": position["entry"], "exit": p,
            "date_in": position["date"], "date_out": dt + " (open)",
            "hold": hold_days, "exit_reason": "still open",
        })
        equity.append(equity[-1] * (1 + net_gain / 100))
        equity_gross.append(equity_gross[-1] * (1 + gross_gain / 100))

    if not results:
        return None, None, None

    wins = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr = round(len(wins) / len(results) * 100, 1)
    avg_g = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0
    avg_l = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0
    exp = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) if losses and avg_l != 0 else 999
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    eq_gross_final = 100.0
    for r in results:
        eq_gross_final *= (1 + r["gross_gain"] / 100)
    gross_return = round(eq_gross_final - 100, 2)

    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    cost_impact = round(gross_return - total_return, 2)

    if len(df) >= 2:
        first_date = df.index[warmup]
        last_date = df.index[-1]
        months = max((last_date - first_date).days / 30.44, 1)
        trades_per_month = round(len(results) / months, 1)
    else:
        trades_per_month = 0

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

    _risk = _compute_risk_metrics_and_rating(results, wr, exp, total_return, max_dd)

    stats = {
        "total": len(results), "wins": len(wins), "losses": len(losses),
        "wr": wr, "avg_g": avg_g, "avg_l": avg_l, "exp": exp, "pf": pf,
        "avg_hold": avg_hold, "total_return": total_return, "max_dd": max_dd,
        "max_win_streak": max_win_streak, "max_loss_streak": max_loss_streak,
        "equity": equity,
        "gross_return": gross_return, "cost_impact": cost_impact,
        "total_costs": round(total_costs, 2), "trades_per_month": trades_per_month,
        "equity_gross": equity_gross,
        **_risk,
    }

    fig, axes = plt.subplots(3, 1, figsize=(14, 8),
                             gridspec_kw={"height_ratios": [3, 1, 1]}, sharex=False)
    strat_name = LAB_STRATEGIES[strategy]["name"]
    fig.suptitle(f"Strategy Lab v2 — {code.upper()} ({period}) — {strat_name}\n"
                 f"Incl. biaya IDX: buy {IDX_FEE_BUY*100:.2f}% + sell {IDX_FEE_SELL*100:.2f}% + slippage {IDX_SLIPPAGE*100:.2f}%",
                 fontsize=12, fontweight="bold")

    ax1 = axes[0]
    eq_x = list(range(len(equity)))
    ax1.fill_between(eq_x, 100, equity, where=[e >= 100 for e in equity],
                     alpha=0.15, color="#00c853")
    ax1.fill_between(eq_x, 100, equity, where=[e < 100 for e in equity],
                     alpha=0.15, color="#f44336")
    ax1.plot(eq_x, equity, color="#1976d2", linewidth=1.5, label=f"Net ({total_return:+.1f}%)")
    eq_gx = list(range(len(equity_gross)))
    ax1.plot(eq_gx, equity_gross, color="#888888", linewidth=1, linestyle="--",
             alpha=0.6, label=f"Gross ({gross_return:+.1f}%)")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=10)
    ax1.set_title(f"Modal 100% → Net {equity[-1]:.1f}% (biaya total ~{cost_impact:+.1f}%)",
                  fontsize=11)
    ax1.legend(loc="upper left", fontsize=8)
    ax1.grid(True, alpha=0.3)
    for j, r in enumerate(results):
        c = "#00c853" if r["outcome"] == "win" else "#f44336"
        ax1.plot(j + 1, equity[j + 1], marker="^", color=c, markersize=6, alpha=0.7)

    ax2 = axes[1]
    gains = [r["gain"] for r in results]
    ax2.bar(range(len(gains)), gains,
            color=["#00c853" if g > 0 else "#f44336" for g in gains], width=0.8)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.set_ylabel("Net Gain %", fontsize=9)
    ax2.set_title("Per-Trade Return (setelah biaya)", fontsize=10)
    ax2.grid(True, alpha=0.3)

    ax3 = axes[2]
    pk_c = equity[0]; dds = []
    for ev in equity:
        if ev > pk_c:
            pk_c = ev
        dds.append((ev - pk_c) / pk_c * 100)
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
    return results, buf, stats


def _lab_compare_chart(code, period, all_stats):
    """Generate perbandingan equity curve semua strategi yang sudah ditest."""
    fig, axes = plt.subplots(2, 1, figsize=(14, 7),
                             gridspec_kw={"height_ratios": [3, 2]}, sharex=False)
    fig.suptitle(f"Strategy Lab — Perbandingan {code.upper()} ({period})",
                 fontsize=13, fontweight="bold")

    colors = ["#1976d2", "#00c853", "#ff9800", "#e040fb", "#00bcd4", "#f44336",
              "#7c4dff", "#ffeb3b"]

    ax1 = axes[0]
    for idx, (strat_key, st) in enumerate(all_stats.items()):
        eq = st["equity"]
        c = colors[idx % len(colors)]
        label = LAB_STRATEGIES[strat_key]["name"]
        ax1.plot(range(len(eq)), eq, color=c, linewidth=1.5,
                 label=f"{label} ({eq[-1]:.1f}%)")
    ax1.axhline(100, color="gray", linestyle="--", alpha=0.5, linewidth=0.8)
    ax1.set_ylabel("Equity (%)", fontsize=10)
    ax1.set_title("Equity Curve Overlay", fontsize=11)
    ax1.legend(loc="upper left", fontsize=7, ncol=2)
    ax1.grid(True, alpha=0.3)

    ax2 = axes[1]
    strat_names = [LAB_STRATEGIES[k]["name"][:15] for k in all_stats]
    returns = [all_stats[k]["total_return"] for k in all_stats]
    bar_c = ["#00c853" if r > 0 else "#f44336" for r in returns]
    bars = ax2.bar(range(len(strat_names)), returns, color=bar_c, width=0.6)
    ax2.set_xticks(range(len(strat_names)))
    ax2.set_xticklabels(strat_names, rotation=30, ha="right", fontsize=8)
    ax2.set_ylabel("Total Return %", fontsize=9)
    ax2.set_title("Perbandingan Return", fontsize=10)
    ax2.axhline(0, color="gray", linewidth=0.8)
    ax2.grid(True, alpha=0.3, axis="y")
    for bar, val in zip(bars, returns):
        ax2.text(bar.get_x() + bar.get_width() / 2, bar.get_height(),
                 f"{val:+.1f}%", ha="center", va="bottom" if val >= 0 else "top",
                 fontsize=8, fontweight="bold")

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf


# ══════════════════════════════════════════════════════════════════════════════
# LAB VIEW
# ══════════════════════════════════════════════════════════════════════════════
class LabView(ui.View):
    def __init__(self, code: str, period: str):
        super().__init__(timeout=600)
        self.code = code
        self.period = period
        self.tested = {}

        opts = [discord.SelectOption(
            label=s["name"], value=k, description=s["desc"][:100], emoji=s["emoji"]
        ) for k, s in LAB_STRATEGIES.items()]
        self.select = ui.Select(placeholder="Pilih strategi untuk backtest...",
                                options=opts, min_values=1, max_values=1)
        self.select.callback = self.on_select
        self.add_item(self.select)

    @ui.button(label="📊 Bandingkan Semua", style=discord.ButtonStyle.success, row=2)
    async def compare_btn(self, interaction: discord.Interaction, button: ui.Button):
        if len(self.tested) < 2:
            await interaction.response.send_message(
                "⚠️ Pilih minimal **2 strategi** dulu untuk dibandingkan!", ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        buf = await asyncio.to_thread(_lab_compare_chart, self.code, self.period, self.tested)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"🔬 Strategy Lab — Perbandingan {self.code} ({self.period})",
            description=f"**{len(self.tested)} strategi** diuji | Klik strategi lain untuk menambah",
            color=0x7c4dff, timestamp=datetime.now())

        ranked = sorted(self.tested.items(), key=lambda x: x[1]["total_return"], reverse=True)
        table_lines = []
        medals = ["🥇", "🥈", "🥉"]
        for idx, (k, st) in enumerate(ranked):
            medal = medals[idx] if idx < 3 else f"`#{idx+1}`"
            sname = LAB_STRATEGIES[k]["name"][:20]
            table_lines.append(
                f"{medal} **{sname}** — {st['total_return']:+.1f}% | "
                f"WR {st['wr']}% | DD {st['max_dd']}% | **{st['rating']}**")
        e.add_field(name="🏆 Ranking", value=_trunc("\n".join(table_lines)), inline=False)

        best_k, best_st = ranked[0]
        best_name = LAB_STRATEGIES[best_k]["name"]
        e.add_field(name="💡 Rekomendasi",
                    value=f"**{best_name}** memberikan return terbaik {best_st['total_return']:+.2f}% "
                          f"dengan win rate {best_st['wr']}% dan max drawdown {best_st['max_dd']}%.\n"
                          f"⚠️ Past performance ≠ future results.",
                    inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • Strategy Lab • {now_str}")

        await interaction.followup.send(
            embed=e, file=discord.File(buf, f"lab_compare_{self.code}.png"))

    @ui.button(label="🔄 Test Semua (6 Strategi)", style=discord.ButtonStyle.primary, row=2)
    async def test_all_btn(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.defer(thinking=True)
        for strat_key in LAB_STRATEGIES:
            if strat_key not in self.tested:
                _, _, stats = await asyncio.to_thread(
                    _run_lab_backtest, self.code, self.period, strat_key)
                if stats:
                    self.tested[strat_key] = stats

        if len(self.tested) < 2:
            await interaction.followup.send(
                f"⚠️ Tidak cukup data untuk backtest **{self.code}** dalam {self.period}.")
            return

        buf = await asyncio.to_thread(_lab_compare_chart, self.code, self.period, self.tested)
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        e = discord.Embed(
            title=f"🔬 Strategy Lab — {self.code} ({self.period}) — Semua Strategi",
            description=f"**{len(self.tested)}/{len(LAB_STRATEGIES)} strategi** berhasil ditest",
            color=0x7c4dff, timestamp=datetime.now())

        ranked = sorted(self.tested.items(), key=lambda x: x[1]["total_return"], reverse=True)
        medals = ["🥇", "🥈", "🥉"]
        rank_lines = []
        for idx, (k, st) in enumerate(ranked):
            medal = medals[idx] if idx < 3 else f"`#{idx+1}`"
            sname = LAB_STRATEGIES[k]["name"][:20]
            rank_lines.append(
                f"{medal} **{sname}** — {st['total_return']:+.1f}% | "
                f"WR {st['wr']}% | DD {st['max_dd']}% | **{st['rating']}**")
        e.add_field(name="🏆 Ranking Semua Strategi",
                    value=_trunc("\n".join(rank_lines)), inline=False)

        best_k, best_st = ranked[0]
        e.add_field(name="💡 Strategi Terbaik",
                    value=f"**{LAB_STRATEGIES[best_k]['name']}** — "
                          f"return {best_st['total_return']:+.2f}%, WR {best_st['wr']}%, "
                          f"PF {best_st['pf']}x\n⚠️ Past performance ≠ future results.",
                    inline=False)
        e.set_footer(text=f"Orion Alpha v2.0.6 • Strategy Lab • {now_str}")

        await interaction.followup.send(
            embed=e, file=discord.File(buf, f"lab_all_{self.code}.png"))

    async def on_select(self, interaction: discord.Interaction):
        strat_key = self.select.values[0]
        strat = LAB_STRATEGIES[strat_key]
        await interaction.response.defer(thinking=True)

        results, chart_buf, stats = await asyncio.to_thread(
            _run_lab_backtest, self.code, self.period, strat_key)

        if not results:
            await interaction.followup.send(
                f"⚠️ Tidak cukup sinyal **{strat['name']}** untuk {self.code} dalam {self.period}.")
            return

        self.tested[strat_key] = stats
        now_str = datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")

        exit_reasons = {}
        for r in results:
            reason = r.get("exit_reason", "unknown")
            exit_reasons[reason] = exit_reasons.get(reason, 0) + 1
        reason_text = " | ".join([f"{k}: {v}" for k, v in exit_reasons.items()])

        color = 0x00c853 if stats["wr"] >= 55 else 0xffc107 if stats["wr"] >= 45 else 0xf44336

        e = discord.Embed(
            title=f"🔬 Lab: {strat['emoji']} {strat['name']} — {self.code} ({self.period})",
            description=f"{strat['desc']}\n{stats['total']} sinyal | SL 1.5x ATR | Incl. biaya IDX ~0.55%/trade",
            color=color, timestamp=datetime.now())

        e.add_field(name="📈 Statistik", value=(
            f"Total trade: **{stats['total']}**\n"
            f"Win: **{stats['wins']}** | Loss: **{stats['losses']}**\n"
            f"Win Rate: **{stats['wr']}%**\n"
            f"Profit Factor: **{stats['pf']}x**\n"
            f"Avg Hold: **{stats['avg_hold']} hari**"), inline=True)

        _rr_str = f"1:{round(abs(stats['avg_g']/stats['avg_l']),2)}" if stats['avg_l'] else "N/A"
        _cost_line = ""
        if "gross_return" in stats:
            _cost_line = (f"Gross Return: **{stats['gross_return']:+.2f}%**\n"
                         f"Biaya IDX: **{stats['cost_impact']:+.2f}%** ({stats['trades_per_month']:.1f} trades/bln)\n")
        e.add_field(name="💰 Return & Risk", value=(
            f"{_cost_line}"
            f"Net Return: **{stats['total_return']:+.2f}%**\n"
            f"Avg Gain: **+{stats['avg_g']}%** | Avg Loss: **{stats['avg_l']}%**\n"
            f"Expected: **{stats['exp']:+.2f}%/trade**\n"
            f"Max Drawdown: **{stats['max_dd']}%**\n"
            f"R:R: **{_rr_str}**"),
            inline=True)

        _calmar = stats.get("calmar", 0)
        _sharpe = stats.get("sharpe_simple", 0)
        _sortino = stats.get("sortino_simple", 0)
        _sq = stats.get("sample_quality", "?")
        _sv = stats.get("survivability", "?")
        _sq_icon = "🟢" if _sq == "OK" else "🟡" if _sq in ("BORDERLINE", "WEAK") else "🔴"
        _sv_icon = "🟢" if _sv == "GOOD" else "🟡" if _sv == "ACCEPTABLE" else "🟠" if _sv == "RISKY" else "🔴"

        e.add_field(name="⚖️ Risk-Adjusted", value=(
            f"Calmar: **{_calmar:.2f}** {'🔥' if _calmar >= 2 else ''}\n"
            f"Sharpe: **{_sharpe:.2f}** | Sortino: **{_sortino:.2f}**\n"
            f"Max DD: **{stats['max_dd']}%** {_sv_icon} {_sv}\n"
            f"Sample: **{stats['total']}** trades {_sq_icon} {_sq}"),
            inline=False)

        e.add_field(name="🔥 Streak & Exit", value=(
            f"Win Streak: **{stats['max_win_streak']}** | "
            f"Loss Streak: **{stats['max_loss_streak']}**\n"
            f"Exit: {reason_text}"), inline=False)

        sample = results[-5:]
        trade_lines = [
            f"`{r['date_in']}` {r['entry']:,.0f}→{r['exit']:,.0f} "
            f"({r['hold']}d) {'✅' if r['outcome']=='win' else '❌'} {r['gain']:+.1f}% "
            f"[{r.get('exit_reason','')}]"
            for r in sample]
        e.add_field(name="📋 5 Trade Terakhir",
                    value=_trunc("\n".join(trade_lines)), inline=False)

        _base = stats.get("base_rating", stats["rating"])
        _reasons = stats.get("rating_reasons", [])
        _rating_text = f"**{stats['rating']}**"
        if _base != stats["rating"]:
            _rating_text += f" (base: {_base})"
        if _reasons:
            _rating_text += f"\n⚠️ Capped: {'; '.join(_reasons)}"
        e.add_field(name="⭐ Rating", value=_rating_text, inline=True)
        e.add_field(name="🧪 Tested",
                    value=f"**{len(self.tested)}/{len(LAB_STRATEGIES)}** strategi",
                    inline=True)

        e.set_footer(text=f"Orion Alpha v2.0.6 • Strategy Lab v2 • {now_str}")

        if chart_buf:
            await interaction.followup.send(
                embed=e, file=discord.File(chart_buf, f"lab_{strat_key}_{self.code}.png"))
        else:
            await interaction.followup.send(embed=e)
