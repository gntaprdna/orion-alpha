"""core.backtest — Historical backtest engine

run_backtest_json(code, period): Replay detect_swing_setup() bar-by-bar
dengan 3-phase trailing stop. Return JSON-safe dict untuk Discord/dashboard.

Logika identik dengan yang dipakai !backtest command (Discord) dan
dashboard /api/backtest endpoint.
"""
import numpy as np
import pandas as pd

from core.data import _safe_float, get_df
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_adx, calc_atr,
    calc_supertrend, calc_psar, calc_mfi, calc_cmf, calc_ichimoku,
    find_sr_levels, detect_candle_pattern, detect_rsi_divergence,
)
from core.swing_helpers import _classify_trend_profile, _calc_trendiness_score
from core.swing import detect_swing_setup

def run_backtest_json(code: str, period: str = "2y") -> dict | None:
    """
    Jalankan backtest Setup Engine dan return dict (JSON-safe).
    Sama persis dengan logika !backtest, tanpa chart matplotlib.
    """
    if period not in ("1y", "2y", "3y"):
        return None

    df_full = get_df(code, period, "1d")
    if df_full is None or len(df_full) < 100:
        return None

    close = df_full["Close"].squeeze()
    high  = df_full["High"].squeeze()
    low   = df_full["Low"].squeeze()
    vol   = df_full["Volume"].squeeze()

    rsi_s             = calc_rsi(close)
    macd_l, macd_sg, macd_h = calc_macd(close)
    ema20_s           = close.ewm(span=20,  adjust=False).mean()
    ema50_s           = close.ewm(span=50,  adjust=False).mean()
    ema100_s          = close.ewm(span=100, adjust=False).mean()
    ema200_s          = close.ewm(span=200, adjust=False).mean()
    atr_full          = calc_atr(df_full)
    adx_full, _, _, _ = calc_adx(df_full)
    st_full, st_sup_full, st_res_full = calc_supertrend(df_full)
    psar_full, _      = calc_psar(df_full)
    bb_u, bb_l, bb_m  = calc_bb(close)
    _bb_w_pct_s       = ((bb_u - bb_l) / bb_m.replace(0, np.nan) * 100).fillna(0)
    bb_w_avg_s        = _bb_w_pct_s.rolling(50, min_periods=10).mean()
    mfi_full          = calc_mfi(df_full)
    cmf_full          = calc_cmf(df_full)
    vol_avg_s         = vol.rolling(20).mean()

    results      = []
    equity       = [100.0]
    setup_stats  = {}
    position     = None
    hold_days    = 0
    MAX_HOLD     = {"1y": 22, "2y": 30, "3y": 44}.get(period, 30)

    warmup = min(200, len(df_full) - 30)
    if warmup < 60:
        return None

    for i in range(warmup, len(df_full)):
        px  = _safe_float(close.iloc[i])
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        dt  = str(df_full.index[i])[:10]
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
                s["phase"] = 2; s["sl"] = s["entry"]
            elif ph == 2 and h_v >= s["tp2"]:
                s["phase"] = 3; s["sl"] = s["tp1"]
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
                st_key = s["setup"]
                if st_key not in setup_stats:
                    setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
                if outcome == "win":
                    setup_stats[st_key]["wins"] += 1
                    setup_stats[st_key]["gain_sum"] += gain
                else:
                    setup_stats[st_key]["losses"] += 1
                    setup_stats[st_key]["loss_sum"] += gain
                position = None; hold_days = 0
            continue

        atr_v  = _safe_float(atr_full.iloc[i])
        adx_v  = _safe_float(adx_full.iloc[i])
        ema20  = _safe_float(ema20_s.iloc[i])
        ema50  = _safe_float(ema50_s.iloc[i])
        ema100 = _safe_float(ema100_s.iloc[i])
        ema200 = _safe_float(ema200_s.iloc[i])
        rsi_v  = _safe_float(rsi_s.iloc[i])
        mhi_v  = _safe_float(macd_h.iloc[i])
        st_b   = int(st_full.iloc[i]) == 1
        st_line_v = round(_safe_float(st_sup_full.iloc[i]) if st_b
                          else _safe_float(st_res_full.iloc[i]), 0)
        psar_b = _safe_float(psar_full.iloc[i]) < px
        bbu_v  = _safe_float(bb_u.iloc[i])
        bbl_v  = _safe_float(bb_l.iloc[i])
        mfi_v  = _safe_float(mfi_full.iloc[i])
        cmf_v  = _safe_float(cmf_full.iloc[i])
        vol_now = _safe_float(vol.iloc[i])
        vol_avg = _safe_float(vol_avg_s.iloc[i]) \
                  if not pd.isna(vol_avg_s.iloc[i]) else vol_now
        if atr_v <= 0 or any(v != v for v in [atr_v, adx_v, ema200, rsi_v]):
            continue
        vol_ratio = vol_now / vol_avg if vol_avg > 0 else 1.0
        bbm_v    = _safe_float(bb_m.iloc[i])
        bb_w     = round((bbu_v - bbl_v) / bbm_v * 100, 2) if bbm_v > 0 else 0
        bb_w_avg = _safe_float(bb_w_avg_s.iloc[i]) if not pd.isna(bb_w_avg_s.iloc[i]) else bb_w

        if px < 50 or vol_avg < 500_000:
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
            divergence = detect_rsi_divergence(df_slice["Close"].squeeze(), _rsi_sl)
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

        entry      = setup.get("best_entry") or setup.get("entry_zone_lo") or px
        sl         = setup.get("sl") or round(px - 1.5 * atr_v, 0)
        tp1        = setup.get("tp1") or round(px + 1.5 * atr_v, 0)
        tp2        = setup.get("tp2") or round(px + 3.0 * atr_v, 0)
        setup_name = setup.get("setup_type", "Unknown")
        if sl >= entry or tp1 <= entry:
            continue
        position = {
            "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
            "date": dt, "setup": setup_name, "phase": 1,
        }
        hold_days = 0

    # Tutup posisi terakhir jika masih open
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
            setup_stats[st_key] = {"wins":0,"losses":0,"gain_sum":0.0,"loss_sum":0.0}
        if outcome == "win":
            setup_stats[st_key]["wins"] += 1; setup_stats[st_key]["gain_sum"] += gain
        else:
            setup_stats[st_key]["losses"] += 1; setup_stats[st_key]["loss_sum"] += gain

    if not results:
        return None

    # ── Statistik ────────────────────────────────────────────────
    wins   = [r for r in results if r["outcome"] == "win"]
    losses = [r for r in results if r["outcome"] == "loss"]
    wr     = round(len(wins) / len(results) * 100, 1) if results else 0.0
    avg_g  = round(sum(r["gain"] for r in wins) / len(wins), 2) if wins else 0.0
    avg_l  = round(sum(r["gain"] for r in losses) / len(losses), 2) if losses else 0.0
    exp    = round((wr / 100 * avg_g) + ((1 - wr / 100) * avg_l), 2)
    pf     = round(abs(avg_g * len(wins)) / abs(avg_l * len(losses)), 2) \
             if losses and avg_l != 0 else 999.0
    avg_hold = round(sum(r["hold"] for r in results) / len(results), 1)

    eq_final = 100.0
    for r in results:
        eq_final *= (1 + r["gain"] / 100)
    total_return = round(eq_final - 100, 2)

    peak_eq = 100.0; max_dd = 0.0; cur_eq = 100.0
    for r in results:
        cur_eq *= (1 + r["gain"] / 100)
        if cur_eq > peak_eq: peak_eq = cur_eq
        dd = (cur_eq - peak_eq) / peak_eq * 100
        if dd < max_dd: max_dd = dd
    max_dd = round(max_dd, 2)

    max_win_streak = max_loss_streak = cur_streak = 0; last_out = None
    for r in results:
        if r["outcome"] == last_out:
            cur_streak += 1
        else:
            cur_streak = 1; last_out = r["outcome"]
        if last_out == "win": max_win_streak = max(max_win_streak, cur_streak)
        else: max_loss_streak = max(max_loss_streak, cur_streak)

    # Per-setup breakdown
    setup_breakdown = []
    for sname, ss in sorted(setup_stats.items(),
                             key=lambda x: -(x[1]["wins"] + x[1]["losses"])):
        total_s = ss["wins"] + ss["losses"]
        wr_s = round(ss["wins"] / total_s * 100) if total_s else 0
        ag_s = round(ss["gain_sum"] / ss["wins"], 1) if ss["wins"] else 0.0
        al_s = round(ss["loss_sum"] / ss["losses"], 1) if ss["losses"] else 0.0
        setup_breakdown.append({
            "name": sname, "total": total_s, "wins": ss["wins"],
            "losses": ss["losses"], "wr": wr_s,
            "avg_gain": ag_s, "avg_loss": al_s,
        })

    return {
        "code": code.upper(),
        "period": period,
        "total_trades": len(results),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": wr,
        "profit_factor": pf,
        "avg_gain": avg_g,
        "avg_loss": avg_l,
        "expectancy": exp,
        "total_return": total_return,
        "max_drawdown": max_dd,
        "avg_hold": avg_hold,
        "max_hold": MAX_HOLD,
        "max_win_streak": max_win_streak,
        "max_loss_streak": max_loss_streak,
        "equity": [round(e, 2) for e in equity],
        "trades": results,
        "setup_breakdown": setup_breakdown,
    }
