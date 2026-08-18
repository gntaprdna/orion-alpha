"""core.charts — Chart renderers (matplotlib + mplfinance)

Fungsi utama:
- generate_full_chart(code, period): chart 3 panel (Price/Volume/RSI)
  dengan pattern annotation + Entry/SL/TP levels. Return (buf, patterns, levels).
- generate_chart(code, period, interval): simple candlestick + EMA + BB +
  Supertrend + Volume + RSI + MACD (mplfinance). Return buf.
"""
import io
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
import mplfinance as mpf

from core.data import _safe_float, get_df, get_price
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_adx, calc_atr, calc_supertrend,
    find_sr_levels,
)
from core.patterns import detect_chart_patterns, _annotate_patterns_on_ax
from core.market import _get_cached_regime
from core.config import WIB


def _lazy_generate_signal(code, target_date=None):
    """
    Lazy import signal_engine untuk menghindari circular dependency:
    generate_full_chart() butuh generate_signal() buat dapat SL/TP,
    generate_signal() dipanggil oleh generate_full_chart() untuk dapat SL/TP levels.
    """
    from core.signal_engine import generate_signal as _gen_sig
    return _gen_sig(code, target_date=target_date)


# Alias supaya existing code di generate_full_chart yang panggil generate_signal() tetap jalan
generate_signal = _lazy_generate_signal


def _fmt_rupiah_short(val):
    """Format Rupiah singkat: jt / M / T."""
    if val is None:
        return "0"
    sign = "+" if val > 0 else ""
    av = abs(val)
    if av >= 1e12:   return f"{sign}{val/1e12:.1f}T"
    if av >= 1e9:    return f"{sign}{val/1e9:.1f}M"
    if av >= 1e6:    return f"{sign}{val/1e6:.1f}jt"
    return f"{sign}{val:,.0f}"

def generate_full_chart(code, period="6mo", skip_levels: bool = False, target_date=None):
    """Chart decision-ready: 3 panel (Price/Volume/RSI) dengan level Entry/SL/TP menonjol.

    Args:
        code: Kode saham atau 'IHSG' untuk index
        period: 3mo/6mo/1y/3y/5y
        skip_levels: True buat index/ETF — skip rendering Entry zone, SL, TP,
            setup marker (ga relevan karena ga bisa dibeli langsung).
    """
    # ── View map: period → (fetch_period, display_period, interval) ──────
    # Daily views (3mo–5y) pakai candle harian. Weekly/Monthly = zoom-out buat
    # tren jangka panjang (candle mingguan/bulanan native dari yfinance).
    # fetch_period selalu lebih panjang dari display biar EMA200 ada datanya.
    _VIEW_MAP = {
        "1m":  ("1y",  "1mo", "1d"),   # 1-month daily candles
        "3mo": ("1y",  "3mo", "1d"),
        "6mo": ("2y",  "6mo", "1d"),
        "1y":  ("2y",  "1y",  "1d"),
        "ytd": ("2y",  "ytd", "1d"),
        "3y":  ("5y",  "3y",  "1d"),
        "5y":  ("5y",  "5y",  "1d"),
        "1wk": ("5y",  "2y",  "1wk"),
        "1mo": ("max", "5y",  "1mo"),  # monthly candles
        "1d":  ("5d",  "1d",  "5m"),   # intraday: candle 5m, tampil sesi terakhir
    }
    fetch_period, display_period, interval = _VIEW_MAP.get(period, ("2y", "6mo", "1d"))
    _is_daily = interval == "1d"
    _is_intraday = interval in ("1m", "5m", "15m", "30m", "60m", "1h", "90m")
    if _is_intraday:
        _min_full, _min_display = 40, 10
    elif _is_daily:
        _min_full = 60
        _min_display = 15 if display_period == "1mo" else 20
    elif interval == "1wk":
        _min_full, _min_display = 30, 10
    else:  # 1mo
        _min_full, _min_display = 12, 6

    df_full = get_df(code, period=fetch_period, interval=interval)
    if df_full is None:
        logger.warning(f"[FULLCHART] {code} fail: df_full None (period={fetch_period}, interval={interval}) — yfinance unavailable atau kode invalid")
        return None, [], {"error": "yfinance_no_data", "stage": "df_full"}
    if len(df_full) < _min_full:
        logger.warning(f"[FULLCHART] {code} fail: df_full too short (len={len(df_full)}, need {_min_full}) — saham baru listed?")
        return None, [], {"error": "insufficient_history", "stage": "df_full", "rows": len(df_full)}

    # Pattern detection cuma relevan di candle harian (pola daily-chart)
    if _is_daily:
        _, patterns = detect_chart_patterns(code, display_period)
        if patterns is None:
            patterns = []
    else:
        patterns = []

    # Slice df display sesuai view yang diminta
    df_display = get_df(code, period=display_period, interval=interval)
    if df_display is None:
        logger.warning(f"[FULLCHART] {code} fail: df_display None (period={display_period}, interval={interval})")
        return None, [], {"error": "yfinance_no_data", "stage": "df_display"}
    if len(df_display) < _min_display:
        logger.warning(f"[FULLCHART] {code} fail: df_display too short (len={len(df_display)}, need {_min_display})")
        return None, [], {"error": "insufficient_history", "stage": "df_display", "rows": len(df_display)}

    # Hitung indikator dari data penuh, lalu slice
    close_full = df_full["Close"].squeeze()
    ema20_full  = close_full.ewm(span=20,  adjust=False).mean()
    ema50_full  = close_full.ewm(span=50,  adjust=False).mean()
    ema100_full = close_full.ewm(span=100, adjust=False).mean()
    ema200_full = close_full.ewm(span=200, adjust=False).mean()
    rsi_full = calc_rsi(close_full)
    st_trend_full, st_sup_full, st_res_full = calc_supertrend(df_full)

    # Slice ke display range
    df = df_display
    display_idx = df.index
    close = df["Close"].squeeze()
    opn = df["Open"].squeeze()
    high = df["High"].squeeze()
    low = df["Low"].squeeze()
    vol = df["Volume"].squeeze()
    n = len(df)
    price = _safe_float(close.iloc[-1])
    prev_close = _safe_float(close.iloc[-2]) if len(close) > 1 else price
    price_chg = round(price - prev_close, 2)
    price_chg_pct = round(price_chg / prev_close * 100, 2) if prev_close else 0
    # Supplement harga terbaru dari get_price()
    _gp = get_price(code)
    if _gp and _gp["price"] and not np.isnan(_gp["price"]):
        _gp_price = _gp["price"]
        if np.isnan(price) or price == 0 or abs(_gp_price - price) > 1:
            price = _gp_price
            prev_close = _gp.get("prev", prev_close)
            price_chg = round(_gp.get("change", price_chg), 2)
            price_chg_pct = round(_gp.get("pct", price_chg_pct), 2)

    ema20  = ema20_full.reindex(display_idx)
    ema50  = ema50_full.reindex(display_idx)
    ema100 = ema100_full.reindex(display_idx)
    ema200 = ema200_full.reindex(display_idx)
    rsi_s = rsi_full.reindex(display_idx)
    rsi_v = round(_safe_float(rsi_s.iloc[-1]), 2)
    st_trend = st_trend_full.reindex(display_idx)

    atr_s = calc_atr(df_full)
    atr_v = _safe_float(atr_s.iloc[-1])
    adx_s, _, pdi_s, ndi_s = calc_adx(df_full)
    adx_v = round(_safe_float(adx_s.iloc[-1]), 2)

    vol_avg = vol.rolling(20).mean()

    # ── Signal data untuk Entry/SL/TP ────────────────────────────────────
    try:
        sig_r = generate_signal(code, target_date=target_date)
    except Exception as _e:
        logger.error(f"[FULLCHART] generate_signal({code}) exception: {_e}", exc_info=True)
        sig_r = None
    if sig_r is None:
        logger.warning(f"[FULLCHART] {code} fail: generate_signal returned None")
        return None, [], {"error": "signal_failed", "stage": "signal"}

    sig_label = sig_r["signal"]
    sl = sig_r.get("sl", 0)
    tp1 = sig_r.get("tp1", 0)
    tp2 = sig_r.get("tp2", 0)
    rr = sig_r.get("rr", 0)
    confluence = sig_r.get("confluence", 0)
    pct_score = sig_r.get("score", 0)
    vol_ratio = sig_r.get("vol_ratio", 1.0)

    # ── Entry zone — gunakan setup engine entry_zone_lo/hi kalau ada (sama dengan !signal)
    _swing_setup = sig_r.get("swing_setup")
    if _swing_setup and "entry_zone_lo" in _swing_setup and "entry_zone_hi" in _swing_setup:
        entry_lo = _swing_setup["entry_zone_lo"]
        entry_hi = _swing_setup["entry_zone_hi"]
        # Pastikan lo < hi
        if entry_lo > entry_hi:
            entry_lo, entry_hi = entry_hi, entry_lo
        # Sanity: entry_hi wajib di bawah TP1 (bullish) — mirror validation di signal_engine
        _direction = _swing_setup.get("direction", "bullish")
        if _direction == "bullish" and tp1 and entry_hi >= tp1:
            _new_hi = round(tp1 * 0.99, 0)
            if _new_hi > entry_lo:
                entry_hi = _new_hi
            else:
                entry_hi = entry_lo   # collapse jadi single-point
        elif _direction == "bearish" and tp1 and entry_lo <= tp1:
            _new_lo = round(tp1 * 1.01, 0)
            if _new_lo < entry_hi:
                entry_lo = _new_lo
            else:
                entry_lo = entry_hi
        entry = (entry_lo + entry_hi) / 2  # midpoint untuk label
        entry_reason = _swing_setup.get("setup_name", "")
    else:
        # Fallback: sama dengan prioritas best_entry di !signal
        # Prioritas: swing support terdekat (P1) → EMA20 (P2) → best_entry
        _ema20_v = _safe_float(ema20.iloc[-1])
        _supports_chart = sig_r.get("support", [])
        _ns_chart = max([s for s in _supports_chart if s < price], default=None)
        if _ns_chart and (price - _ns_chart) / price <= 0.08:
            entry_lo = round(_ns_chart * 0.995, 0)
            entry_hi = round(_ns_chart * 1.005, 0)
        elif _ema20_v and _ema20_v < price:
            _atr = sig_r.get("atr", price * 0.02)
            entry_lo = round(_ema20_v - 0.1 * _atr, 0)
            entry_hi = round(_ema20_v + 0.3 * _atr, 0)
        else:
            _be = sig_r.get("best_entry", price)
            _atr = sig_r.get("atr", price * 0.02)
            entry_lo = round(_be - 0.2 * _atr, 0)
            entry_hi = round(_be + 0.2 * _atr, 0)
        entry = (entry_lo + entry_hi) / 2
        entry_reason = sig_r.get("best_entry_reason", "")

    # ── Universal sanity: entry zone wajib di dalam (SL, TP1) ────────────
    # Bullish: entry_hi < TP1 (room ke target) DAN entry_lo > SL (entry di atas
    #          stop — kalau entry di bawah SL, stop kena sebelum entry tercapai)
    # Bearish: mirror — entry_lo > TP1 dan entry_hi < SL
    if tp1 and sl:
        is_bullish = tp1 > sl   # inferred: bullish kalau TP di atas SL
        if is_bullish:
            # Zone ga valid kalau entry ≥ TP1 (no room) atau entry ≤ SL (wrong side)
            if entry_hi >= tp1 or entry_lo >= tp1 or entry_lo <= sl:
                _atr_fb = sig_r.get("atr", price * 0.02)
                # Entry = di bawah TP1 tapi masih ≥ SL
                _fallback_hi = min(price, tp1 * 0.99)
                _fallback_lo = max(sl * 1.005, _fallback_hi - 0.3 * _atr_fb)
                if _fallback_lo < _fallback_hi:
                    entry_lo, entry_hi = round(_fallback_lo, 0), round(_fallback_hi, 0)
                else:
                    entry_lo = entry_hi = round(_fallback_hi, 0)
                entry = (entry_lo + entry_hi) / 2
        else:
            if entry_lo <= tp1 or entry_hi <= tp1 or entry_hi >= sl:
                _atr_fb = sig_r.get("atr", price * 0.02)
                _fallback_lo = max(price, tp1 * 1.01)
                _fallback_hi = min(sl * 0.995, _fallback_lo + 0.3 * _atr_fb)
                if _fallback_hi > _fallback_lo:
                    entry_lo, entry_hi = round(_fallback_lo, 0), round(_fallback_hi, 0)
                else:
                    entry_lo = entry_hi = round(_fallback_lo, 0)
                entry = (entry_lo + entry_hi) / 2

    # S/R
    resist, support = find_sr_levels(df_full)
    nr = min([r for r in resist if r > price], default=None)
    ns = max([s for s in support if s < price], default=None)

    regime_str = _get_cached_regime()

    # ── Y-axis range — pastikan SL dan TP2 terlihat ─────────────────────
    data_min = _safe_float(low.min())
    data_max = _safe_float(high.max())
    if skip_levels:
        # Index / weekly / monthly / intraday — JANGAN tarik daily SL/TP/entry
        # ke range. Di intraday (1 sesi) itu bikin candle ke-squash parah.
        # Range murni dari candle yg ditampilin.
        y_min = data_min * 0.985
        y_max = data_max * 1.015
    else:
        all_levels = [v for v in [price, sl, tp1, tp2] if v and v > 0]
        if nr: all_levels.append(nr)
        if ns: all_levels.append(ns)
        # Entry zone lo/hi juga harus masuk range
        if entry_lo > 0: all_levels.append(entry_lo)
        if entry_hi > 0: all_levels.append(entry_hi)
        y_min = min(data_min, min(all_levels)) * 0.97
        y_max = max(data_max, max(all_levels)) * 1.03

    # ── Matplotlib setup — clean light theme ─────────────────────────────
    BG       = '#ffffff'
    BG_PANEL = '#f8fafc'
    EDGE     = '#e2e8f0'
    GRID     = '#f1f5f9'
    TEXT     = '#0f172a'
    TEXT_DIM = '#475569'
    TEXT_MUT = '#94a3b8'
    GREEN    = '#16a34a'
    GREEN_DM = '#dcfce7'
    RED      = '#dc2626'
    RED_DM   = '#fee2e2'
    BLUE     = '#2563eb'
    AMBER    = '#d97706'
    PURPLE   = '#7c3aed'
    CYAN     = '#0891b2'

    # Candlestick colors — TradingView-style: solid teal-green bull, dark slate bear
    BULL_BODY = '#089981'
    BULL_EDGE = '#089981'
    BEAR_BODY = '#1e293b'
    BEAR_EDGE = '#1e293b'

    plt.rcParams.update({
        'figure.facecolor': BG, 'axes.facecolor': BG, 'axes.edgecolor': EDGE,
        'axes.labelcolor': TEXT_DIM, 'xtick.color': TEXT_MUT, 'ytick.color': TEXT_DIM,
        'grid.color': GRID, 'grid.alpha': 0.5, 'text.color': TEXT, 'font.size': 10,
        'axes.linewidth': 0.5, 'xtick.major.size': 3, 'ytick.major.size': 3,
    })

    # MACD & BB data for new panels
    macd_l_full, macd_sg_full, macd_h_full = calc_macd(close_full)
    macd_l_s = macd_l_full.reindex(display_idx)
    macd_sg_s = macd_sg_full.reindex(display_idx)
    macd_h_s = macd_h_full.reindex(display_idx)
    bb_u_full, bb_l_full, _ = calc_bb(close_full)
    bb_u_s = bb_u_full.reindex(display_idx)
    bb_l_s = bb_l_full.reindex(display_idx)

    # Figure dengan extra top space buat header panel (fig.text based)
    fig = plt.figure(figsize=(18, 12.5), dpi=110)
    fig.subplots_adjust(top=0.92)  # reserve top space for header

    # ── HEADER BAR (top of figure) ───────────────────────────────────────
    # Layout: [code·period ... price ▲chg%  |  regime  |  signal badge]
    _period_label = {"1wk": "WEEKLY", "1mo": "MONTHLY", "1d": "1-DAY · 5m"}.get(period, period.upper())
    _chg_color    = '#089981' if price_chg >= 0 else '#ef4444'
    _chg_arrow    = "▲" if price_chg >= 0 else "▼"
    _sig_map = {
        "STRONG BUY":  ("#089981", "#e6f4ea", "#047857"),
        "BUY":         ("#089981", "#e6f4ea", "#047857"),
        "NETRAL":      ("#64748b", "#f1f5f9", "#475569"),
        "SELL":        ("#ef4444", "#fef2f2", "#b91c1c"),
        "STRONG SELL": ("#ef4444", "#fef2f2", "#b91c1c"),
    }
    _sig_fg, _sig_bg, _sig_border = _sig_map.get(sig_label.upper(), ("#64748b", "#f1f5f9", "#475569"))
    _regime = sig_r.get("regime", "SIDEWAYS") if sig_r else "SIDEWAYS"

    # Title (left): CODE · period
    fig.text(0.05, 0.965, f"{code.upper()}", fontsize=23, fontweight='bold',
             color=TEXT, ha='left', va='center')
    fig.text(0.05, 0.940, f"{_period_label} · Orion Alpha Quant System",
             fontsize=9.5, color=TEXT_MUT, ha='left', va='center', style='normal', fontweight='medium')

    # Center: Price + change + Market Regime Badge
    fig.text(0.38, 0.965, f"Rp {price:,.0f}", fontsize=21, fontweight='bold',
             color=TEXT, ha='left', va='center')
    fig.text(0.38, 0.940,
             f"{_chg_arrow}  {'+' if price_chg >= 0 else '−'}{abs(price_chg):,.0f}  "
             f"({'+' if price_chg_pct >= 0 else '−'}{abs(price_chg_pct):.2f}%)  ·  {_regime}",
             fontsize=10, fontweight='bold', color=_chg_color,
             ha='left', va='center')

    # Right: Signal badge (Card style with score + confluence)
    fig.text(0.95, 0.965, f"  {sig_label}  ", fontsize=14, fontweight='bold',
             color=_sig_fg, ha='right', va='center',
             bbox=dict(boxstyle='round,pad=0.4,rounding_size=0.3', facecolor=_sig_bg,
                       edgecolor=_sig_border, linewidth=1.2))
    fig.text(0.95, 0.938,
             f"Score {pct_score:.0f}/100  ·  Confl {confluence}/12",
             fontsize=8.5, fontweight='semibold', color=TEXT_DIM, ha='right', va='center')

    # Panel ratios: price dominant, volume 2nd priority, MACD/RSI compact
    gs = gridspec.GridSpec(4, 1, height_ratios=[6, 1.5, 1.0, 0.9],
                           hspace=0.05, top=0.92, bottom=0.05)
    ax_price = fig.add_subplot(gs[0])
    ax_vol   = fig.add_subplot(gs[1], sharex=ax_price)
    ax_macd  = fig.add_subplot(gs[2], sharex=ax_price)
    ax_rsi   = fig.add_subplot(gs[3], sharex=ax_price)

    x = np.arange(n)

    # ── PANEL 1: HARGA ───────────────────────────────────────────────────

    # 1) Supertrend background shading — very subtle (hampir invisible)
    st_vals = st_trend.values
    _i = 0
    while _i < n:
        _bull = int(st_vals[_i]) == 1 if not (st_vals[_i] != st_vals[_i]) else True
        _j = _i
        while _j < n and ((int(st_vals[_j]) == 1) == _bull if not (st_vals[_j] != st_vals[_j]) else _bull):
            _j += 1
        color_shade = (*([c/255 for c in (8,153,129)]), 0.025) if _bull else (*([c/255 for c in (30,41,59)]), 0.025)
        ax_price.axvspan(_i - 0.5, _j - 0.5, color=color_shade)
        _i = _j

    # 2) Bollinger Bands — ultra muted (minimalist context to avoid clutter)
    ax_price.fill_between(x, bb_l_s.values, bb_u_s.values, alpha=0.015, color=CYAN, zorder=1)
    ax_price.plot(x, bb_u_s.values, color=CYAN, linewidth=0.3, alpha=0.15, zorder=2)
    ax_price.plot(x, bb_l_s.values, color=CYAN, linewidth=0.3, alpha=0.15, zorder=2)

    # 3) EMA lines — thinner + slightly muted. Legend di top-left (bukan inline)
    _ema_cfg = [
        (ema20,  '#0284c7', 0.9, 0.75, 'EMA20'),
        (ema50,  '#d97706', 0.9, 0.75, 'EMA50'),
        (ema100, PURPLE,    0.7, 0.55, 'EMA100'),
        (ema200, '#ea580c', 1.3, 0.75, 'EMA200'),
    ]
    for _ema_s, _ema_c, _ema_w, _ema_a, _ema_lbl in _ema_cfg:
        _ema_vals = _ema_s.values
        ax_price.plot(x, _ema_vals, color=_ema_c, linewidth=_ema_w, alpha=_ema_a, zorder=2,
                      label=_ema_lbl)

    # EMA legend top-left corner — compact, no frame
    ax_price.legend(loc='upper left', fontsize=8, frameon=False,
                    ncol=4, handlelength=1.5, columnspacing=1.2,
                    bbox_to_anchor=(0.005, 0.98))

    # 4) Candlestick — TradingView-style: solid teal bull / dark slate bear
    # Wick same color as body (clean uniform look), body solid filled no outline contrast
    _cw = 0.62
    for i in range(n):
        o_v = _safe_float(opn.iloc[i])
        c_v = _safe_float(close.iloc[i])
        h_v = _safe_float(high.iloc[i])
        l_v = _safe_float(low.iloc[i])
        is_bull = c_v >= o_v
        body_low = min(o_v, c_v)
        body_h = abs(c_v - o_v)
        if body_h < (y_max - y_min) * 0.001:
            body_h = (y_max - y_min) * 0.001
        _color = BULL_EDGE if is_bull else BEAR_EDGE
        # Single wick line bottom→top (ga perlu split — body di overlay on top)
        ax_price.plot([i, i], [l_v, h_v], color=_color, linewidth=1.1, zorder=3,
                      solid_capstyle='butt')
        # Solid body — edgecolor same as face (seamless solid appearance)
        ax_price.add_patch(plt.Rectangle(
            (i - _cw/2, body_low), _cw, body_h,
            facecolor=_color, edgecolor=_color, linewidth=0, zorder=4,
        ))

    # 5) Current price — glow dot + dashed line
    ax_price.plot(n - 1, price, marker='o', color=BLUE, markersize=6, zorder=7,
                  markeredgecolor='white', markeredgewidth=1.5)
    ax_price.axhline(y=price, color=BLUE, linewidth=0.5, linestyle=':', alpha=0.3, zorder=1)

    # 6) S/R lines
    if nr:
        ax_price.axhline(y=nr, color='#6b7280', linestyle='--', linewidth=1.0, alpha=0.6, zorder=2)
    if ns:
        ax_price.axhline(y=ns, color='#6b7280', linestyle='--', linewidth=1.0, alpha=0.6, zorder=2)

    # 6b) Pivot Points — daily PP, R1, S1 (minimal, no labels to avoid clutter)
    # Lines hampir invisible sebagai context; kalau butuh precise check, user
    # lihat S/R labels di right-edge yg udah prominent.
    _pvt = sig_r.get("pivot") or {}
    _dp = _pvt.get("daily") or {}
    if _dp:
        for _pk, _pc in [("pp", '#94a3b8'), ("r1", '#94a3b8'), ("s1", '#94a3b8')]:
            if _pk in _dp and _dp[_pk]:
                ax_price.axhline(y=_dp[_pk], color=_pc, linestyle=':',
                                 linewidth=0.4, alpha=0.4, zorder=1)

    # 7) Zone shading — entry zone + profit zone + risk zone
    # Skip kalau index (skip_levels=True) — Entry/SL/TP ga relevan untuk IHSG
    if not skip_levels:
        _x_start = 0
        if target_date:
            try:
                import pandas as pd
                _td = pd.to_datetime(target_date)
                for _idx, _d in enumerate(df_display.index):
                    if pd.to_datetime(_d) >= _td:
                        _x_start = _idx
                        break
            except Exception:
                pass
        
        # Entry zone: shaded band antara entry_lo dan entry_hi (biru, kontras)
        ax_price.fill_between([_x_start, n-1], entry_lo, entry_hi, alpha=0.22, color=BLUE, zorder=2)
        # Garis batas atas dan bawah entry zone
        ax_price.plot([_x_start, n-1], [entry_lo, entry_lo], color=BLUE, linewidth=1.0, linestyle='--', alpha=0.85, zorder=4)
        ax_price.plot([_x_start, n-1], [entry_hi, entry_hi], color=BLUE, linewidth=1.0, linestyle='--', alpha=0.85, zorder=4)
        if tp1 and sl:
            # Profit Projection Box (Green)
            ax_price.fill_between([_x_start, n-1], entry_hi, tp1, alpha=0.10, color=GREEN, zorder=1)
            ax_price.plot([_x_start, n-1], [tp1, tp1], color=GREEN, linewidth=1.2, linestyle='-', alpha=0.9, zorder=4)
            if tp2 and tp2 > tp1:
                ax_price.fill_between([_x_start, n-1], tp1, tp2, alpha=0.04, color=GREEN, zorder=1)
            # Risk Projection Box (Red)
            ax_price.fill_between([_x_start, n-1], sl, entry_lo, alpha=0.10, color=RED, zorder=1)
            ax_price.plot([_x_start, n-1], [sl, sl], color=RED, linewidth=1.2, linestyle='-', alpha=0.9, zorder=4)

        # Auto Fibonacci Retracement Overlay (if price range > 10%)
        _hi_val = float(high.max())
        _lo_val = float(low.min())
        _rng_val = _hi_val - _lo_val
        if _rng_val > 0 and (_rng_val / _lo_val) >= 0.10:
            _fib382 = _hi_val - 0.382 * _rng_val
            _fib500 = _hi_val - 0.500 * _rng_val
            _fib618 = _hi_val - 0.618 * _rng_val
            _fib_x = max(0, n - 30)
            for _flvl, _flbl in [(_fib382, "Fib 38.2%"), (_fib500, "Fib 50.0%"), (_fib618, "Fib 61.8%")]:
                ax_price.plot([_fib_x, n-1], [_flvl, _flvl], color='#94a3b8', linewidth=0.4, linestyle=':', alpha=0.22, zorder=1)

    # 7b) Pattern zone shading — shade kontraksi/base area jika terdeteksi
    # Ambil last N bars dari swing_lo/swing_hi setup buat highlight compression
    if _swing_setup:
        _sw_lo = _swing_setup.get("swing_lo")
        _sw_hi = _swing_setup.get("swing_hi")
        _sw_type = (_swing_setup.get("setup_type") or "").lower()
        # Untuk setup kontraksi/base: shade region harga + bars
        if _sw_lo and _sw_hi and _sw_lo < _sw_hi and _sw_type in (
            "vcp", "flat_base", "bb_squeeze_break", "cuphandle",
            "accumulation_zone", "inside_bar_break", "flag_continuation",
        ):
            # Tentukan bar range (fallback: last 20 bars)
            _bars_back = 20
            if "vcp" in _sw_type: _bars_back = 15
            elif "flat_base" in _sw_type: _bars_back = 25
            elif "flag" in _sw_type: _bars_back = 10
            elif "inside_bar" in _sw_type: _bars_back = 3
            _x_start = max(0, n - _bars_back)
            _x_end   = n - 1
            # Rect shading — subtle amber background
            ax_price.fill_betweenx(
                [_sw_lo, _sw_hi], _x_start - 0.5, _x_end + 0.5,
                color=AMBER, alpha=0.05, zorder=1,
            )
            # Border tipis
            ax_price.plot(
                [_x_start - 0.5, _x_end + 0.5, _x_end + 0.5, _x_start - 0.5, _x_start - 0.5],
                [_sw_lo, _sw_lo, _sw_hi, _sw_hi, _sw_lo],
                color=AMBER, linewidth=0.6, alpha=0.35, zorder=1,
            )

    # 8) Level lines (skip untuk index — SL/TP ga relevan)
    _base_price = entry if (entry and entry > 0) else price
    sl_pct  = round((sl  - _base_price) / _base_price * 100, 1) if sl  and _base_price else 0
    tp1_pct = round((tp1 - _base_price) / _base_price * 100, 1) if tp1 and _base_price else 0
    tp2_pct = round((tp2 - _base_price) / _base_price * 100, 1) if tp2 and _base_price else 0

    if not skip_levels:
        _x_start = 0
        if target_date:
            try:
                import pandas as pd
                _td = pd.to_datetime(target_date)
                for _idx, _d in enumerate(df_display.index):
                    if pd.to_datetime(_d) >= _td:
                        _x_start = _idx
                        break
            except Exception:
                pass

        if sl:
            ax_price.plot([_x_start, n-1], [sl, sl], color=RED, linewidth=1.8, alpha=0.9, zorder=5)
        if tp1:
            ax_price.plot([_x_start, n-1], [tp1, tp1], color=GREEN, linewidth=1.8, alpha=0.9, zorder=5)
        if tp2:
            ax_price.plot([_x_start, n-1], [tp2, tp2], color=GREEN, linewidth=1.2, linestyle='--', alpha=0.7, zorder=5)

    # 9) Level labels — clean right-edge badges, anti-overlap
    # Untuk index: cuma R/S labels. Untuk saham: Entry/SL/TP1/TP2 + R/S.
    _raw_labels = []
    if not skip_levels:
        _entry_label = (f'Entry  {entry_lo:,.0f}–{entry_hi:,.0f}'
                        if entry_lo != entry_hi else f'Entry  {entry_lo:,.0f}')
        _raw_labels.append((entry,   _entry_label, BLUE,  9))
        if sl:
            _raw_labels.append((sl,  f'SL  {sl:,.0f}  ({sl_pct:+.1f}%)',  RED,   10))
        if tp1:
            _raw_labels.append((tp1, f'TP1  {tp1:,.0f}  ({tp1_pct:+.1f}%)', GREEN, 10))
        if tp2:
            _raw_labels.append((tp2, f'TP2  {tp2:,.0f}  ({tp2_pct:+.1f}%)', GREEN, 9))
    if nr:
        _raw_labels.append((nr,  f'R  {nr:,.0f}',  '#64748b', 8))
    if ns:
        _raw_labels.append((ns,  f'S  {ns:,.0f}',  '#64748b', 8))

    _raw_labels.sort(key=lambda t: t[0])
    _min_gap = (y_max - y_min) * 0.028
    _placed = []
    for _lv, _lt, _lc, _lfs in _raw_labels:
        _y = _lv
        for _py in _placed:
            if abs(_y - _py) < _min_gap:
                _y = _py + _min_gap if _lv >= _py else _py - _min_gap
        _placed.append(_y)
        # Minimal bbox (no bg), subtle line connector kalau offset
        ax_price.annotate(
            _lt, xy=(n - 1, _lv),
            xytext=(95, (_y - _lv) / (y_max - y_min) * 600),
            textcoords='offset points', fontsize=_lfs, fontweight='bold',
            color=_lc, va='center', ha='left',
            annotation_clip=False,
            arrowprops=dict(arrowstyle='-', color=_lc, lw=0.5, alpha=0.35)
            if abs(_y - _lv) > _min_gap * 0.5 else None,
        )

    # Setup marker — arrow ▲ di atas bar dimana setup trigger
    # Default: last candle. Kalau detector provide trigger_bar_ago, pakai itu.
    if _swing_setup and not skip_levels:
        _q = _swing_setup.get("quality", 0)
        _setup_name_short = _swing_setup.get("setup_type", "").replace("_", " ").title()
        _direction = _swing_setup.get("direction", "bullish")
        _arrow = "▲" if _direction == "bullish" else "▼"
        _marker_color = BULL_EDGE if _direction == "bullish" else BEAR_EDGE

        _bar_ago = int(_swing_setup.get("trigger_bar_ago", 0) or 0)
        _marker_idx = max(0, n - 1 - _bar_ago)
        _marker_y = _safe_float(high.iloc[_marker_idx]) if _direction == "bullish" \
                    else _safe_float(low.iloc[_marker_idx])
        _pad = (y_max - y_min) * 0.02
        _y_pos = _marker_y + _pad if _direction == "bullish" else _marker_y - _pad
        _va = 'bottom' if _direction == "bullish" else 'top'

        # Kalau trigger bar bukan last, tambahin "Xb ago" supaya user tahu
        _age_text = f"  ({_bar_ago}b ago)" if _bar_ago > 0 else ""
        ax_price.annotate(
            f"{_arrow} {_setup_name_short}  Q{_q}{_age_text}",
            xy=(_marker_idx, _y_pos),
            fontsize=9, fontweight='bold', color=_marker_color,
            ha='center', va=_va, zorder=10,
            bbox=dict(boxstyle='round,pad=0.3',
                      facecolor='white', edgecolor=_marker_color, linewidth=1.0),
        )
        # Vertical dashed line connector dari marker ke actual bar (kalau offset)
        if _bar_ago > 0:
            ax_price.plot(
                [_marker_idx, _marker_idx],
                [_marker_y, _y_pos],
                color=_marker_color, linewidth=0.6, linestyle=':', alpha=0.5, zorder=9,
            )

    # 8b) Historical Broadcast Pin Marker (jika dipanggil dengan target_date)
    if target_date and not skip_levels:
        try:
            import pandas as pd
            _td = pd.to_datetime(target_date)
            _pin_idx = None
            for _idx, _d in enumerate(df_display.index):
                if pd.to_datetime(_d) >= _td:
                    _pin_idx = _idx
                    break
            if _pin_idx is not None and _pin_idx < n:
                _pin_y = _safe_float(high.iloc[_pin_idx])
                _pin_date_label = pd.to_datetime(df_display.index[_pin_idx]).strftime("%d %b")
                ax_price.annotate(
                    f"📍 Alert ({_pin_date_label})",
                    xy=(_pin_idx, _pin_y),
                    xytext=(0, 22), textcoords='offset points',
                    fontsize=8, fontweight='bold', color=PURPLE,
                    ha='center', va='bottom', zorder=12,
                    bbox=dict(boxstyle='round,pad=0.25', facecolor='#f3e8ff', edgecolor=PURPLE, linewidth=1.0),
                    arrowprops=dict(arrowstyle='->', color=PURPLE, lw=1.0),
                )
                ax_price.axvline(x=_pin_idx, color=PURPLE, linestyle='--', linewidth=0.8, alpha=0.5, zorder=8)
        except Exception:
            pass

    # 8c) Candlestick Reversal Highlights (last 5 bars)
    try:
        from core.indicators import detect_candle_pattern
        _cp_df = detect_candle_pattern(df_display)
        if _cp_df is not None and "candle_pattern" in _cp_df.columns:
            _cp_series = _cp_df["candle_pattern"]
            for _ci in range(max(0, n - 5), n):
                _cp_val = str(_cp_series.iloc[_ci]) if _ci < len(_cp_series) else ""
                if _cp_val and _cp_val not in ("None", "nan", ""):
                    _c_low = _safe_float(low.iloc[_ci])
                    ax_price.annotate(
                        f"🕯️ {_cp_val}", xy=(_ci, _c_low),
                        xytext=(0, -14), textcoords='offset points',
                        fontsize=7, color='#d97706', ha='center', va='top', zorder=8,
                        bbox=dict(boxstyle='round,pad=0.15', facecolor=BG_PANEL, edgecolor='#d97706', alpha=0.75, linewidth=0.5)
                    )
    except Exception:
        pass

    # 9) Pattern Target Projection Line
    if patterns and not skip_levels:
        for _pat in patterns:
            _pat_name = _pat.get("pattern", "")
            _target_px = _pat.get("target") or _pat.get("target_price") or _pat.get("neckline")
            if _target_px and _target_px > price:
                _pat_target_pct = round((_target_px - price) / price * 100, 1)
                ax_price.plot([max(0, n - 25), n - 1], [_target_px, _target_px], color=AMBER, linewidth=1.0, linestyle='-.', alpha=0.8, zorder=4)
                ax_price.annotate(
                    f"🎯 Target {_pat_name}: Rp {_target_px:,.0f} (+{_pat_target_pct:.1f}%)",
                    xy=(n - 1, _target_px), xytext=(-15, 8), textcoords='offset points',
                    fontsize=8, fontweight='bold', color=AMBER, ha='right', va='bottom', zorder=10,
                    bbox=dict(boxstyle='round,pad=0.2', facecolor=BG_PANEL, edgecolor=AMBER, alpha=0.85, linewidth=0.8)
                )
                break

    # 10) R:R visual bar (pojok kiri bawah panel harga) & MTF Radar Badge (pojok kanan bawah)
    if rr > 0 and not skip_levels:
        _rr_total = 1 + rr
        _risk_w = 1 / _rr_total * 0.15
        _rew_w = rr / _rr_total * 0.15
        _bar_y = 0.04
        _bar_h = 0.025
        ax_price.add_patch(plt.Rectangle((0.02, _bar_y), _risk_w, _bar_h,
                           transform=ax_price.transAxes, facecolor=RED, alpha=0.8, zorder=10))
        ax_price.add_patch(plt.Rectangle((0.02 + _risk_w, _bar_y), _rew_w, _bar_h,
                           transform=ax_price.transAxes, facecolor=GREEN, alpha=0.8, zorder=10))
        ax_price.text(0.02 + _risk_w + _rew_w + 0.01, _bar_y + _bar_h / 2,
                      f'R:R 1:{rr}', transform=ax_price.transAxes,
                      fontsize=9, color=TEXT_DIM, va='center', fontweight='bold')

    if sig_r and not skip_levels:
        _d_st = "🟢" if sig_r.get("st_bull", True) else "🔴"
        _w_st = "🟢" if (sig_r.get("mtf_data", {}).get("Weekly", {}).get("bull_count", 2) >= 2) else "🔴"
        _h4_st = "🟢" if (sig_r.get("mtf_data", {}).get("4H", {}).get("bull_count", 2) >= 2) else "🟡"
        ax_price.text(0.98, 0.04, f"MTF: 1D {_d_st} · 1W {_w_st} · 4H {_h4_st}",
                      transform=ax_price.transAxes, fontsize=8, fontweight='bold',
                      color=TEXT, ha='right', va='center', zorder=12,
                      bbox=dict(boxstyle='round,pad=0.25', facecolor=BG_PANEL, edgecolor='#64748b', alpha=0.85, linewidth=0.6))

    # 11) Volume Profile (VPVR — Volume at Price)
    try:
        _n_bins = 12
        _p_min, _p_max = float(low.min()), float(high.max())
        if _p_max > _p_min and n >= 15:
            _bins = np.linspace(_p_min, _p_max, _n_bins + 1)
            _vp_vol = np.zeros(_n_bins)
            for _bi in range(n):
                _pv = _safe_float(close.iloc[_bi])
                _vv = _safe_float(vol.iloc[_bi])
                _b_idx = min(int((_pv - _p_min) / (_p_max - _p_min) * _n_bins), _n_bins - 1)
                _vp_vol[_b_idx] += _vv
            _max_vp = np.max(_vp_vol)
            if _max_vp > 0:
                _poc_idx = int(np.argmax(_vp_vol))
                _bar_max_len = n * 0.12  # max 12% width
                for _b in range(_n_bins):
                    _b_mid = (_bins[_b] + _bins[_b+1]) / 2
                    _b_h = (_bins[1] - _bins[0]) * 0.85
                    _w = (_vp_vol[_b] / _max_vp) * _bar_max_len
                    _is_poc = (_b == _poc_idx)
                    _vp_color = AMBER if _is_poc else CYAN
                    _vp_alpha = 0.20 if _is_poc else 0.06
                    ax_price.add_patch(plt.Rectangle(
                        (n - 1 - _w, _b_mid - _b_h/2), _w, _b_h,
                        facecolor=_vp_color, alpha=_vp_alpha, edgecolor='none', zorder=1
                    ))
                # Garis POC (Point of Control)
                _poc_price = (_bins[_poc_idx] + _bins[_poc_idx+1]) / 2
                ax_price.axhline(y=_poc_price, color=AMBER, linestyle=':', linewidth=0.7, alpha=0.6, zorder=2)
    except Exception:
        pass

    ax_price.set_ylim(y_min, y_max)
    # Y-axis di kanan (TradingView style)
    ax_price.yaxis.tick_right()
    ax_price.yaxis.set_label_position("right")
    ax_price.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    # Round y-tick ke angka bulat
    from matplotlib.ticker import MaxNLocator
    ax_price.yaxis.set_major_locator(MaxNLocator(nbins=8, steps=[1, 2, 2.5, 5, 10]))
    ax_price.grid(True, axis='y', color=GRID, alpha=0.35, linewidth=0.4)
    ax_price.grid(True, axis='x', color=GRID, alpha=0.15, linewidth=0.3)
    for sp in ax_price.spines.values():
        sp.set_color(EDGE)
    ax_price.spines['top'].set_visible(False)
    ax_price.spines['left'].set_visible(False)  # hide left, show right
    ax_price.tick_params(labelbottom=False, length=0, right=True, left=False)

    # Floating last-price badge di right edge — colored based on change
    _last_bg = '#089981' if price_chg >= 0 else '#ef4444'
    ax_price.annotate(
        f' {price:,.0f} ',
        xy=(n - 1, price), xytext=(46, 0),
        textcoords='offset points',
        fontsize=10, fontweight='bold', color='white',
        ha='center', va='center', zorder=11,
        bbox=dict(boxstyle='round,pad=0.25', facecolor=_last_bg,
                  edgecolor='none'),
        annotation_clip=False,
    )

    # (setup name sudah ditampilkan di setup marker ▲ di last candle — ga perlu duplikasi)

    # ── PANEL 2: VOLUME ──────────────────────────────────────────────────
    vol_vals = vol.values
    vol_avg_vals = vol_avg.values
    for i in range(n):
        o_v = _safe_float(opn.iloc[i])
        c_v = _safe_float(close.iloc[i])
        is_bull = c_v >= o_v
        vc = BULL_BODY if is_bull else BEAR_BODY
        ve = BULL_EDGE if is_bull else BEAR_EDGE
        v_val = float(vol_vals[i]) if not (vol_vals[i] != vol_vals[i]) else 0
        is_spike = v_val > 2 * float(vol_avg_vals[i]) if not (vol_avg_vals[i] != vol_avg_vals[i]) else False
        _alpha = 1.0 if is_spike else 0.8
        ax_vol.bar(i, v_val, width=0.6, color=vc, alpha=_alpha, zorder=3, edgecolor=ve, linewidth=0.3)
        if is_spike:
            ax_vol.bar(i, v_val, width=0.6, color='none', edgecolor=AMBER,
                       linewidth=1.5, alpha=0.8, zorder=4)

    ax_vol.plot(x, vol_avg_vals, color=AMBER, linewidth=1, alpha=0.7, zorder=5)
    ax_vol.annotate('MA20', xy=(n - 1, _safe_float(vol_avg.iloc[-1])),
                    fontsize=7, color=AMBER, xytext=(5, 0), textcoords='offset points', va='center')

    _vol_max = float(np.nanmax(vol_vals)) if len(vol_vals) > 0 else 1
    # Give volume panel 25% top padding so spikes don't hit the Flow badge
    ax_vol.set_ylim(0, _vol_max * 1.25)

    # Foreign Flow Info Badge pada Panel Volume
    if sig_r and not skip_levels:
        _mf5 = sig_r.get("mf_5d", 0) or 0
        _ff_lbl = sig_r.get("foreign_flow_label") or ("Akumulasi" if _mf5 >= 0 else "Distribusi")
        _ff_c = GREEN if _mf5 >= 0 else RED
        _ff_val_s = f"{_mf5:+.1f}M" if abs(_mf5) < 1000 else f"{_mf5/1000:+.1f}B"
        ax_vol.text(0.015, 0.85, f" Flow 5D: {_ff_val_s} ({_ff_lbl}) ", transform=ax_vol.transAxes,
                    fontsize=8, fontweight='bold', color=_ff_c, zorder=12,
                    bbox=dict(boxstyle='round,pad=0.25,rounding_size=0.2', facecolor=BG_PANEL, edgecolor=_ff_c, alpha=0.9, linewidth=0.6))

    if _vol_max >= 1e9:
        ax_vol.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v/1e9:.1f}B'))
    else:
        ax_vol.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v/1e6:.0f}M'))

    ax_vol.grid(True, axis='y', color=GRID, alpha=0.3, linewidth=0.3)
    for sp in ax_vol.spines.values():
        sp.set_color(EDGE)
    ax_vol.spines['top'].set_visible(False)
    ax_vol.spines['right'].set_visible(False)
    ax_vol.tick_params(labelbottom=False, length=0)
    ax_vol.set_ylabel('Vol', fontsize=8, color=TEXT_MUT)

    # ── PANEL 3: MACD ──────���─────────────────────────────────────────────
    _mh_vals = macd_h_s.values
    for i in range(n):
        v = float(_mh_vals[i]) if not (_mh_vals[i] != _mh_vals[i]) else 0
        _mc = GREEN if v >= 0 else RED
        _ma = 0.7 if (i > 0 and abs(v) > abs(float(_mh_vals[i-1]) if not (_mh_vals[i-1] != _mh_vals[i-1]) else 0)) else 0.4
        ax_macd.bar(i, v, width=0.5, color=_mc, alpha=_ma, zorder=3)
    ax_macd.plot(x, macd_l_s.values, color='#0284c7', linewidth=1.2, alpha=0.9, zorder=4)
    ax_macd.plot(x, macd_sg_s.values, color='#d97706', linewidth=1.0, alpha=0.8, zorder=4)
    ax_macd.axhline(0, color=TEXT_MUT, linewidth=0.5, alpha=0.6)
    _ml = _safe_float(macd_l_s.iloc[-1])
    ax_macd.annotate(f'{_ml:.0f}', xy=(n-1, _ml), fontsize=7, color='#0284c7',
                     xytext=(5, 0), textcoords='offset points', va='center', fontweight='bold')
    ax_macd.grid(True, axis='y', color=GRID, alpha=0.3, linewidth=0.3)
    for sp in ax_macd.spines.values():
        sp.set_color(EDGE)
    ax_macd.spines['top'].set_visible(False)
    ax_macd.spines['right'].set_visible(False)
    ax_macd.tick_params(labelbottom=False, length=0)
    ax_macd.set_ylabel('MACD', fontsize=8, color=TEXT_MUT)

    # ── PANEL 3: RSI ─────────────────────────────────────────────────────
    rsi_vals = rsi_s.values
    ax_rsi.axhspan(70, 100, color=RED, alpha=0.04)
    ax_rsi.axhspan(0, 30, color=GREEN, alpha=0.04)
    ax_rsi.fill_between(x, 30, 70, alpha=0.03, color='white')
    ax_rsi.plot(x, rsi_vals, color=PURPLE, linewidth=1.5, zorder=3)
    ax_rsi.axhline(70, color=TEXT_MUT, linewidth=0.6, linestyle='--', alpha=0.5)
    ax_rsi.axhline(30, color=TEXT_MUT, linewidth=0.6, linestyle='--', alpha=0.5)
    ax_rsi.axhline(50, color=TEXT_MUT, linewidth=0.4, linestyle=':', alpha=0.3)

    rsi_color = RED if rsi_v > 70 else GREEN if rsi_v < 30 else TEXT
    ax_rsi.annotate(f'{rsi_v:.0f}', xy=(n - 1, rsi_v),
                    fontsize=10, fontweight='bold', color=rsi_color,
                    xytext=(6, 0), textcoords='offset points', va='center',
                    bbox=dict(boxstyle='round,pad=0.2', facecolor=BG_PANEL, edgecolor=rsi_color, alpha=0.8, linewidth=0.5))
    for _rv, _rl in [(70, '70'), (30, '30')]:
        ax_rsi.annotate(_rl, xy=(0, _rv), fontsize=7, color=TEXT_MUT, va='center',
                        xytext=(-4, 0), textcoords='offset points', ha='right')

    ax_rsi.set_ylim(0, 100)
    ax_rsi.grid(True, axis='y', color=GRID, alpha=0.2, linewidth=0.3)
    for sp in ax_rsi.spines.values():
        sp.set_color(EDGE)
    ax_rsi.spines['top'].set_visible(False)
    ax_rsi.spines['right'].set_visible(False)
    ax_rsi.set_ylabel('RSI', fontsize=8, color=TEXT_MUT)
    ax_rsi.tick_params(length=0)

    # ── X-axis labels — jam WIB buat intraday, tanggal buat daily/weekly/monthly ──
    if _is_intraday:
        def _wib_lbl(d):
            try:
                return (d.tz_convert(WIB) if d.tzinfo else d).strftime('%H:%M')
            except Exception:
                return d.strftime('%H:%M')
        date_labels = [_wib_lbl(d) for d in df.index]
    else:
        date_labels = [d.strftime('%d %b') for d in df.index]
    step = max(1, n // 10)
    tick_pos = list(range(0, n, step))
    ax_rsi.set_xticks(tick_pos)
    ax_rsi.set_xticklabels([date_labels[i] for i in tick_pos], fontsize=8, rotation=0)
    ax_rsi.set_xlim(-0.5, n + 8)

    # (header baru sudah di-set di top of function via fig.text at y=0.94-0.97)
    # Subtitle ringkas di bawah header: regime + flow (single line, non-intrusive)
    _last_date = df.index[-1].strftime('%d %b %Y')
    _mf5  = sig_r.get("mf_5d",  0)
    _mf20 = sig_r.get("mf_20d", 0)
    if _mf5 > 0 and _mf20 > 0:
        _flow_lbl = "Akumulasi"; _flow_clr = GREEN
    elif _mf5 < 0 and _mf20 < 0:
        _flow_lbl = "Distribusi"; _flow_clr = RED
    elif _mf5 > 0 and _mf20 < 0:
        _flow_lbl = "Rev. Inflow"; _flow_clr = AMBER
    elif _mf5 < 0 and _mf20 > 0:
        _flow_lbl = "Rev. Outflow"; _flow_clr = AMBER
    else:
        _flow_lbl = "Netral"; _flow_clr = TEXT_DIM
    _mf5_str = _fmt_rupiah_short(_mf5)

    # Single subtle status line below header (regime · flow · adx · vol · date)
    fig.text(
        0.5, 0.915,
        f"{regime_str}  ·  Flow 5D {_mf5_str} ({_flow_lbl})  ·  "
        f"ADX {adx_v:.0f}  ·  Vol {vol_ratio}x  ·  {_last_date}",
        fontsize=9, color=TEXT_DIM, ha='center', va='center', alpha=0.8,
    )

    # ── BOTTOM-RIGHT INFO PANEL (CARD-BASED WIDGETS) ───────────────────
    # 3 styled card containers: Key Levels | Indicators | Pivot (D)
    _card_top = 0.105
    _card_h   = 0.088
    _card_w   = 0.145
    _cards_def = [
        (0.500, "KEY LEVELS", [
            (f"EMA20:  {_safe_float(ema20.iloc[-1]):,.0f}", '#0284c7'),
            (f"EMA50:  {_safe_float(ema50.iloc[-1]):,.0f}", '#d97706'),
            (f"EMA100: {_safe_float(ema100.iloc[-1]):,.0f}", PURPLE),
            (f"EMA200: {_safe_float(ema200.iloc[-1]):,.0f}", '#ea580c'),
        ]),
        (0.655, "INDICATORS", [
            (f"RSI:  {rsi_v:.0f}", RED if rsi_v > 70 else GREEN if rsi_v < 30 else TEXT_DIM),
            (f"ADX:  {adx_v:.0f}", GREEN if adx_v > 25 else TEXT_DIM),
            (f"Vol:  {vol_ratio}x", GREEN if vol_ratio > 1.5 else RED if vol_ratio < 0.7 else TEXT_DIM),
            (f"ST:   {'BULL' if sig_r.get('st_bull') else 'BEAR'}", GREEN if sig_r.get('st_bull') else RED),
        ]),
    ]
    if _dp:
        _cards_def.append((0.810, "PIVOT (D)", [
            (f"R2  {_dp.get('r2', 0):>8,.0f}", '#16a34a'),
            (f"R1  {_dp.get('r1', 0):>8,.0f}", '#16a34a'),
            (f"PP  {_dp.get('pp', 0):>8,.0f}", '#2563eb'),
            (f"S1  {_dp.get('s1', 0):>8,.0f}", '#dc2626'),
        ]))

    from matplotlib.patches import FancyBboxPatch
    for _cx, _ctitle, _clines in _cards_def:
        # Draw rounded card container box on figure
        _box = FancyBboxPatch((_cx, _card_top - _card_h), _card_w, _card_h,
                              boxstyle="round,pad=0.008,rounding_size=0.012",
                              facecolor='#f8fafc', edgecolor='#e2e8f0', linewidth=0.8,
                              transform=fig.transFigure, zorder=5)
        fig.patches.append(_box)

        # Card Title
        fig.text(_cx + 0.01, _card_top - 0.012, _ctitle, fontsize=8, fontweight='bold',
                 color=TEXT_DIM, va='top', ha='left')

        # Card Items
        _line_y = _card_top - 0.028
        for _ltxt, _lclr in _clines:
            fig.text(_cx + 0.01, _line_y, _ltxt, fontsize=7.5, color=_lclr,
                     va='top', ha='left', family='monospace', fontweight='semibold')
            _line_y -= 0.014

    # ── Chart Pattern Annotations (bullish/neutral only) ─────────────────
    if patterns:
        _annotate_patterns_on_ax(ax_price, patterns, n, close.values)

    # Watermark — strong enough to be visible as brand mark,
    # tapi di-zorder 0 + color mid-gray supaya ga overpower candles.
    ax_price.text(
        0.5, 0.5, "O R I O N",
        transform=ax_price.transAxes,
        fontsize=90, fontweight='bold',
        color='#94a3b8', alpha=0.12,
        ha='center', va='center', rotation=0, zorder=0,
    )

    # Footer (center)
    fig.text(0.5, 0.008,
             f"ORION  \u00b7  {_last_date}  \u00b7  Data delayed ~15 min  \u00b7  Bukan rekomendasi — DYOR",
             fontsize=8, color=TEXT_MUT, ha='center', va='bottom', alpha=0.65)

    # Footer right: bot handle (kalau ada, tambah branding)
    fig.text(0.98, 0.008, "t.me/orion_idx_bot",
             fontsize=8, color=BLUE, ha='right', va='bottom', alpha=0.7,
             fontweight='bold')

    # ── Save ─────────────────────────────────────────────────────────────
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight',
                facecolor=BG, edgecolor='none')
    plt.close(fig)
    buf.seek(0)

    # ── Levels dict (backward-compat with command handler) ───────────────
    st_bull = int(st_trend.iloc[-1]) == 1 if not (st_trend.iloc[-1] != st_trend.iloc[-1]) else False
    levels = {
        "entry":    entry,
        "entry_lo": entry_lo,
        "entry_hi": entry_hi,
        "sl": sl, "tp1": tp1, "tp2": tp2, "rr": rr,
        "atr": round(atr_v, 0), "rsi": rsi_v, "st_bull": st_bull,
        "bias": "BUY" if "BUY" in sig_label else "SELL" if "SELL" in sig_label else "WAIT",
        "entry_note": sig_r.get("best_entry_reason", ""),
        "price": round(price, 0), "adx": adx_v,
        "pdi": round(_safe_float(pdi_s.iloc[-1]), 2),
        "ndi": round(_safe_float(ndi_s.iloc[-1]), 2),
        "vwap": 0,  # removed from chart, keep key for compat
        "mtf_weekly": None,  # embed handler checks .get()
    }

    return buf, patterns, levels
def generate_chart(code, period="3mo", interval=None):
    if interval is None:
        interval = "1wk" if period in ("3y","5y") else "1d"
    df = get_df(code, period=period, interval=interval)
    if df is None or len(df)<20: return None
    close = df["Close"].squeeze()
    ema20  = close.ewm(span=20,  adjust=False).mean()
    ema50  = close.ewm(span=50,  adjust=False).mean()
    ema100 = close.ewm(span=100, adjust=False).mean()
    ema200 = close.ewm(span=200, adjust=False).mean()
    rsi    = calc_rsi(close)
    macd_l,macd_sg,macd_h = calc_macd(close)
    bb_u,bb_l,bb_m = calc_bb(close)
    st_trend,st_sup,st_res = calc_supertrend(df)
    st_line = pd.Series(np.where(st_trend==1, st_sup, st_res), index=df.index)
    st_colors = ['#00e676' if v==1 else '#ff1744' for v in st_trend]

    # Bollinger Band sebagai fill
    apds = [
        mpf.make_addplot(ema20,  color='#4fc3f7', width=1.0, label='EMA20'),
        mpf.make_addplot(ema50,  color='#ffb300', width=1.0, label='EMA50'),
        mpf.make_addplot(ema100, color='#ce93d8', width=1.0, label='EMA100'),
        mpf.make_addplot(ema200, color='#ef9a9a', width=1.5, label='EMA200'),
        mpf.make_addplot(bb_u,   color='#546e7a', width=0.7, linestyle='--', label='BB Upper'),
        mpf.make_addplot(bb_l,   color='#546e7a', width=0.7, linestyle='--', label='BB Lower'),
        mpf.make_addplot(st_line,color='#00bcd4', width=1.0, linestyle=':', label='Supertrend'),
        # RSI Panel
        mpf.make_addplot(rsi, panel=2, color='#80cbc4', width=1.2,
                         ylim=(0,100), ylabel='RSI'),
        mpf.make_addplot(pd.Series(70, index=df.index), panel=2, color='#ef5350',
                         linestyle='--', width=0.7, alpha=0.6),
        mpf.make_addplot(pd.Series(30, index=df.index), panel=2, color='#66bb6a',
                         linestyle='--', width=0.7, alpha=0.6),
        # MACD Panel
        mpf.make_addplot(macd_l,  panel=3, color='#4fc3f7', width=1.0, ylabel='MACD'),
        mpf.make_addplot(macd_sg, panel=3, color='#ffb300', width=1.0),
        mpf.make_addplot(macd_h,  panel=3, type='bar',
                         color=['#00e676' if v>=0 else '#ef5350' for v in macd_h],),
    ]

    style = mpf.make_mpf_style(
        base_mpf_style='nightclouds',
        facecolor='#1c1b19', gridcolor='#2d2c2a',
        figcolor='#171614',  edgecolor='#393836',
        rc={'font.size':8, 'axes.labelcolor':'#cdccca',
            'xtick.color':'#797876','ytick.color':'#797876',
            'figure.titlesize':11, 'figure.titleweight':'bold'}
    )

    buf = io.BytesIO()
    period_label = {"1mo":"1 Bulan","3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun","ytd":"YTD","3y":"3 Tahun","5y":"5 Tahun"}.get(period,period)
    fig, axes = mpf.plot(
        df, type='candle', style=style, addplot=apds,
        volume=True, panel_ratios=(4,1.2,1.2,1.2),
        title=f'\n  {code.upper()}  —  {period_label}  |  Orion Alpha v2.0.6',
        figsize=(13, 9), returnfig=True,
        volume_panel=1, tight_layout=False,
    )
    # Legend manual di panel utama
    legend_items = [
        mpatches.Patch(color='#4fc3f7', label='EMA20'),
        mpatches.Patch(color='#ffb300', label='EMA50'),
        mpatches.Patch(color='#ce93d8', label='EMA100'),
        mpatches.Patch(color='#ef9a9a', label='EMA200'),
        mpatches.Patch(color='#546e7a', label='BB'),
        mpatches.Patch(color='#00bcd4', label='Supertrend'),
    ]
    axes[0].legend(handles=legend_items, loc='upper left', fontsize=7,
                   facecolor='#1c1b19', edgecolor='#393836',
                   labelcolor='#cdccca', framealpha=0.85)
    fig.savefig(buf, format='png', dpi=130, bbox_inches='tight', facecolor='#171614')
    plt.close(fig)
    buf.seek(0)
    return buf
