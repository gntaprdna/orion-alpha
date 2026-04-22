"""core.charts — Chart renderers (matplotlib + mplfinance)

Fungsi utama:
- generate_full_chart(code, period): chart 3 panel (Price/Volume/RSI)
  dengan pattern annotation + Entry/SL/TP levels. Return (buf, patterns, levels).
- generate_chart(code, period, interval): simple candlestick + EMA + BB +
  Supertrend + Volume + RSI + MACD (mplfinance). Return buf.
"""
import io
from datetime import datetime, timedelta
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


def _lazy_generate_signal(code):
    """Lazy import untuk hindari circular import.
    generate_signal() dipanggil oleh generate_full_chart() untuk dapat SL/TP levels.
    """
    from core.signal_engine import generate_signal
    return generate_signal(code)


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

def generate_full_chart(code, period="6mo"):
    """Chart decision-ready: 3 panel (Price/Volume/RSI) dengan level Entry/SL/TP menonjol."""
    # ── Fetch data — ambil lebih panjang untuk EMA200, lalu slice untuk display ──
    _fetch_map = {"3mo": "1y", "6mo": "2y", "1y": "2y", "ytd": "2y", "3y": "5y", "5y": "5y"}
    fetch_period = _fetch_map.get(period, "2y")
    df_full = get_df(code, period=fetch_period, interval="1d")
    if df_full is None or len(df_full) < 60:
        return None, [], {}

    # Pattern detection tetap pakai period asli
    _, patterns = detect_chart_patterns(code, period)
    if patterns is None:
        patterns = []

    # Slice df display sesuai period yang diminta
    df_display = get_df(code, period=period, interval="1d")
    if df_display is None or len(df_display) < 20:
        return None, [], {}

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
        sig_r = generate_signal(code)
    except Exception as _e:
        import traceback
        print(f"[FULLCHART] generate_signal({code}) error: {_e}")
        traceback.print_exc()
        sig_r = None
    if sig_r is None:
        print(f"[FULLCHART] generate_signal({code}) returned None")
        return None, [], {}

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

    # S/R
    resist, support = find_sr_levels(df_full)
    nr = min([r for r in resist if r > price], default=None)
    ns = max([s for s in support if s < price], default=None)

    regime_str = _get_cached_regime()

    # ── Y-axis range — pastikan SL dan TP2 terlihat ─────────────────────
    data_min = _safe_float(low.min())
    data_max = _safe_float(high.max())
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

    # Candlestick colors — bullish: light green fill, bearish: light gray
    BULL_BODY = '#bbf7d0'
    BULL_EDGE = '#16a34a'
    BEAR_BODY = '#e2e8f0'
    BEAR_EDGE = '#64748b'

    plt.rcParams.update({
        'figure.facecolor': BG, 'axes.facecolor': BG_PANEL, 'axes.edgecolor': EDGE,
        'axes.labelcolor': TEXT_DIM, 'xtick.color': TEXT_MUT, 'ytick.color': TEXT_DIM,
        'grid.color': GRID, 'grid.alpha': 0.8, 'text.color': TEXT, 'font.size': 10,
    })

    # MACD & BB data for new panels
    macd_l_full, macd_sg_full, macd_h_full = calc_macd(close_full)
    macd_l_s = macd_l_full.reindex(display_idx)
    macd_sg_s = macd_sg_full.reindex(display_idx)
    macd_h_s = macd_h_full.reindex(display_idx)
    bb_u_full, bb_l_full, _ = calc_bb(close_full)
    bb_u_s = bb_u_full.reindex(display_idx)
    bb_l_s = bb_l_full.reindex(display_idx)

    fig = plt.figure(figsize=(18, 12), dpi=110)
    gs = gridspec.GridSpec(4, 1, height_ratios=[6, 1.2, 1.2, 1.2], hspace=0.06)
    ax_price = fig.add_subplot(gs[0])
    ax_vol   = fig.add_subplot(gs[1], sharex=ax_price)
    ax_macd  = fig.add_subplot(gs[2], sharex=ax_price)
    ax_rsi   = fig.add_subplot(gs[3], sharex=ax_price)

    x = np.arange(n)

    # ── PANEL 1: HARGA ───────────────────────────────────────────────────

    # 1) Supertrend background shading
    st_vals = st_trend.values
    _i = 0
    while _i < n:
        _bull = int(st_vals[_i]) == 1 if not (st_vals[_i] != st_vals[_i]) else True
        _j = _i
        while _j < n and ((int(st_vals[_j]) == 1) == _bull if not (st_vals[_j] != st_vals[_j]) else _bull):
            _j += 1
        color_shade = (*([c/255 for c in (22,163,74)]), 0.04) if _bull else (*([c/255 for c in (220,38,38)]), 0.04)
        ax_price.axvspan(_i - 0.5, _j - 0.5, color=color_shade)
        _i = _j

    # 2) Bollinger Bands — shaded fill
    ax_price.fill_between(x, bb_l_s.values, bb_u_s.values, alpha=0.06, color=CYAN, zorder=1)
    ax_price.plot(x, bb_u_s.values, color=CYAN, linewidth=0.6, alpha=0.3, zorder=2)
    ax_price.plot(x, bb_l_s.values, color=CYAN, linewidth=0.6, alpha=0.3, zorder=2)

    # 3) EMA lines
    _ema_cfg = [
        (ema20,  '#0284c7', 1.2, 0.9, 'EMA20'),
        (ema50,  '#d97706', 1.2, 0.9, 'EMA50'),
        (ema100, PURPLE,    1.0, 0.8, 'EMA100'),
        (ema200, '#ea580c', 2.0, 0.9, 'EMA200'),
    ]
    for _ema_s, _ema_c, _ema_w, _ema_a, _ema_lbl in _ema_cfg:
        _ema_vals = _ema_s.values
        ax_price.plot(x, _ema_vals, color=_ema_c, linewidth=_ema_w, alpha=_ema_a, zorder=2)
        _last_v = _safe_float(_ema_s.iloc[-1])
        if not (_last_v != _last_v):
            ax_price.annotate(_ema_lbl, xy=(n - 1, _last_v),
                              fontsize=7, color=_ema_c, fontweight='bold',
                              xytext=(6, 0), textcoords='offset points', va='center',
                              bbox=dict(boxstyle='round,pad=0.15', facecolor=BG_PANEL, alpha=0.8, edgecolor='none'))

    # 4) Candlestick — bullish: light green fill, bearish: light gray fill
    _cw = 0.55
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
        if is_bull:
            ax_price.plot([i, i], [l_v, body_low], color=BULL_EDGE, linewidth=0.9, zorder=3)
            ax_price.plot([i, i], [body_low + body_h, h_v], color=BULL_EDGE, linewidth=0.9, zorder=3)
            ax_price.add_patch(plt.Rectangle((i - _cw/2, body_low), _cw, body_h,
                              facecolor=BULL_BODY, edgecolor=BULL_EDGE, linewidth=0.8, zorder=4))
        else:
            ax_price.plot([i, i], [l_v, h_v], color=BEAR_EDGE, linewidth=0.9, zorder=3)
            ax_price.add_patch(plt.Rectangle((i - _cw/2, body_low), _cw, body_h,
                              facecolor=BEAR_BODY, edgecolor=BEAR_EDGE, linewidth=0.8, zorder=4))

    # 5) Current price — glow dot + dashed line
    ax_price.plot(n - 1, price, marker='o', color=BLUE, markersize=6, zorder=7,
                  markeredgecolor='white', markeredgewidth=1.5)
    ax_price.axhline(y=price, color=BLUE, linewidth=0.5, linestyle=':', alpha=0.3, zorder=1)

    # 6) S/R lines
    if nr:
        ax_price.axhline(y=nr, color='#6b7280', linestyle='--', linewidth=1.0, alpha=0.6, zorder=2)
    if ns:
        ax_price.axhline(y=ns, color='#6b7280', linestyle='--', linewidth=1.0, alpha=0.6, zorder=2)

    # 6b) Pivot Points — daily PP, R1, S1
    _pvt = sig_r.get("pivot") or {}
    _dp = _pvt.get("daily") or {}
    if _dp:
        for _pk, _pc, _pl in [("pp", '#2563eb', 'PP'), ("r1", '#16a34a', 'R1'), ("s1", '#dc2626', 'S1')]:
            ax_price.axhline(y=_dp[_pk], color=_pc, linestyle='-.', linewidth=0.7, alpha=0.35, zorder=2)
            ax_price.annotate(_pl, xy=(1, _dp[_pk]), fontsize=6, color=_pc, alpha=0.6,
                              xytext=(-3, 0), textcoords='offset points', ha='right', va='center')

    # 7) Zone shading — entry zone + profit zone + risk zone
    # Entry zone: shaded band antara entry_lo dan entry_hi (biru, lebih gelap)
    ax_price.axhspan(entry_lo, entry_hi, alpha=0.15, color=BLUE, zorder=2)
    # Garis batas atas dan bawah entry zone
    ax_price.axhline(y=entry_lo, color=BLUE, linewidth=0.8, linestyle='--', alpha=0.6, zorder=4)
    ax_price.axhline(y=entry_hi, color=BLUE, linewidth=0.8, linestyle='--', alpha=0.6, zorder=4)
    if tp1 and sl:
        ax_price.axhspan(entry_hi, tp1, alpha=0.04, color=GREEN, zorder=1)
        ax_price.axhspan(sl, entry_lo, alpha=0.04, color=RED, zorder=1)

    # 8) Level lines
    sl_pct = round((price - sl) / price * 100, 1) if sl and price else 0
    tp1_pct = round((tp1 - price) / price * 100, 1) if tp1 and price else 0
    tp2_pct = round((tp2 - price) / price * 100, 1) if tp2 and price else 0

    if sl:
        ax_price.axhline(y=sl, color=RED, linewidth=1.8, alpha=0.9, zorder=5)
    if tp1:
        ax_price.axhline(y=tp1, color=GREEN, linewidth=1.8, alpha=0.9, zorder=5)
    if tp2:
        ax_price.axhline(y=tp2, color=GREEN, linewidth=1.2, linestyle='--', alpha=0.7, zorder=5)

    # 9) Anti-overlap labels — badge style
    _lbl_bbox = dict(boxstyle='round,pad=0.35', alpha=0.9)
    _raw_labels = []
    # Label entry zone: tampilkan midpoint dengan range
    _entry_zone_label = (f'IDEAL Rp {entry_lo:,.0f}  |  MAKS Rp {entry_hi:,.0f}'
                         if entry_lo != entry_hi else f'ENTRY  Rp {entry_lo:,.0f}')
    _raw_labels.append((entry, _entry_zone_label, BLUE, '#dbeafe', 9))
    if sl:
        _raw_labels.append((sl, f'SL  Rp {sl:,.0f}  (-{sl_pct:.1f}%)', RED, RED_DM, 10))
    if tp1:
        _raw_labels.append((tp1, f'TP1  Rp {tp1:,.0f}  (+{tp1_pct:.1f}%)', GREEN, GREEN_DM, 10))
    if tp2:
        _raw_labels.append((tp2, f'TP2  Rp {tp2:,.0f}  (+{tp2_pct:.1f}%)', GREEN, GREEN_DM, 9))
    if nr:
        _raw_labels.append((nr, f'R  Rp {nr:,.0f}', '#64748b', '#f1f5f9', 9))
    if ns:
        _raw_labels.append((ns, f'S  Rp {ns:,.0f}', '#64748b', '#f1f5f9', 9))

    _raw_labels.sort(key=lambda t: t[0])
    _min_gap = (y_max - y_min) * 0.035
    _placed = []
    for _lv, _lt, _lc, _lbg, _lfs in _raw_labels:
        _y = _lv
        for _py in _placed:
            if abs(_y - _py) < _min_gap:
                _y = _py + _min_gap if _lv >= _py else _py - _min_gap
        _placed.append(_y)
        ax_price.annotate(_lt, xy=(n - 1, _lv), xytext=(8, (_y - _lv) / (y_max - y_min) * 600),
                          textcoords='offset points', fontsize=_lfs, fontweight='bold',
                          color=_lc, va='center',
                          bbox={**_lbl_bbox, 'facecolor': _lbg, 'edgecolor': _lc, 'linewidth': 0.8},
                          arrowprops=dict(arrowstyle='-', color=_lc, lw=0.6, alpha=0.4)
                          if abs(_y - _lv) > _min_gap * 0.5 else None)

    # 9) Pengecualian pattern: hanya 1 confirmed pattern pada STRONG signal
    if ("STRONG" in sig_label) and patterns:
        confirmed = [p for p in patterns if p.get("confirmed")]
        if confirmed:
            best_pat = confirmed[0]
            _pat_y = best_pat.get("neckline") or best_pat.get("breakout_level")
            if _pat_y:
                ax_price.axhline(y=_pat_y, color=AMBER, linewidth=1.2,
                                 linestyle='-.', alpha=0.5, zorder=3)
                ax_price.annotate(best_pat["pattern"], xy=(n // 2, _pat_y),
                                  fontsize=9, color=AMBER, ha='center', fontweight='bold',
                                  xytext=(0, 10), textcoords='offset points', alpha=0.8,
                                  bbox=dict(boxstyle='round,pad=0.2', facecolor=BG_PANEL, edgecolor=AMBER, alpha=0.8))

    # 10) R:R visual bar (pojok kiri bawah panel harga)
    if rr > 0:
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

    ax_price.set_ylim(y_min, y_max)
    ax_price.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f'{v:,.0f}'))
    ax_price.grid(True, axis='y', color=GRID, alpha=0.4, linewidth=0.4)
    ax_price.grid(True, axis='x', color=GRID, alpha=0.15, linewidth=0.3)
    for sp in ax_price.spines.values():
        sp.set_color(EDGE)
    ax_price.spines['top'].set_visible(False)
    ax_price.spines['right'].set_visible(False)
    ax_price.tick_params(labelbottom=False, length=0)

    # Setup name di kanan atas panel harga
    _setup_title = entry_reason if entry_reason else "No Setup Detected"
    ax_price.text(
        0.99, 1.01, _setup_title,
        transform=ax_price.transAxes,
        color=BLUE, fontsize=10, fontweight='bold',
        ha='right', va='bottom')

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

    # ── X-axis: date labels ──────────────────────────────────────────────
    date_labels = [d.strftime('%d %b') for d in df.index]
    step = max(1, n // 10)
    tick_pos = list(range(0, n, step))
    ax_rsi.set_xticks(tick_pos)
    ax_rsi.set_xticklabels([date_labels[i] for i in tick_pos], fontsize=8, rotation=0)
    ax_rsi.set_xlim(-0.5, n + 8)

    # ── HEADER ───────────────────────────────────────────────────────────
    fig.subplots_adjust(top=0.88, bottom=0.13, left=0.06, right=0.94)

    _sig_color = GREEN if 'BUY' in sig_label else RED if 'SELL' in sig_label else AMBER
    _chg_sign = "+" if price_chg >= 0 else ""
    _chg_color = GREEN if price_chg > 0 else RED if price_chg < 0 else TEXT_DIM

    # Baris 1: Code + Price + Change | Signal
    fig.text(0.06, 0.97, f"{code.upper()}",
             fontsize=26, fontweight='bold', color=TEXT, va='top')
    fig.text(0.06, 0.945, f"Rp {price:,.0f}  ",
             fontsize=18, fontweight='bold', color=TEXT, va='top')
    fig.text(0.22, 0.945,
             f"{_chg_sign}{price_chg:,.0f} ({_chg_sign}{price_chg_pct:.2f}%)",
             fontsize=14, fontweight='bold', color=_chg_color, va='top')
    fig.text(0.50, 0.97, sig_label,
             fontsize=22, fontweight='bold', color=_sig_color, va='top')
    fig.text(0.50, 0.945,
             f"Score {pct_score:.0f}/100  \u00b7  Confluence {confluence}/12  \u00b7  R:R 1:{rr}",
             fontsize=12, color=TEXT_DIM, va='top')
    # Baris 2: Entry/SL/TP
    _entry_diff = f" ({(entry - price) / price * 100:+.1f}%)" if entry != price else ""
    fig.text(0.06, 0.915,
             f"Entry {entry:,.0f}{_entry_diff}  \u2192  TP1 {tp1:,.0f} (+{tp1_pct:.1f}%)  \u2192  TP2 {tp2:,.0f} (+{tp2_pct:.1f}%)  \u2192  SL {sl:,.0f} (-{sl_pct:.1f}%)",
             fontsize=11, color=TEXT_DIM, va='top')
    # Baris 3: Regime + Flow + Date
    _last_date = df.index[-1].strftime('%d %b %Y')
    _mf5 = sig_r.get("mf_5d", 0)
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
    fig.text(0.06, 0.895,
             f"{regime_str}  \u00b7  ADX {adx_v:.0f}  \u00b7  Vol {vol_ratio}x  \u00b7  {_last_date}",
             fontsize=10, color=TEXT_MUT, va='top')
    fig.text(0.50, 0.895,
             f"Flow 5D: Rp {_mf5_str} ({_flow_lbl})",
             fontsize=10, fontweight='bold', color=_flow_clr, va='top')

    # ── BOTTOM-RIGHT INFO PANEL ─────────────────────────────────────────
    # 3 columns at the bottom: Key Levels | Indicators | Pivot
    _by = 0.10  # top of bottom info area
    _bl = 0.016  # line spacing
    _col1 = 0.55; _col2 = 0.73; _col3 = 0.88

    # Column 1: KEY LEVELS
    _cy = _by
    fig.text(_col1, _cy, "KEY LEVELS", fontsize=8, fontweight='bold', color=TEXT_DIM, va='top')
    _cy -= _bl
    for _txt, _clr in [
        (f"EMA20:  {_safe_float(ema20.iloc[-1]):,.0f}", '#38bdf8'),
        (f"EMA50:  {_safe_float(ema50.iloc[-1]):,.0f}", '#fbbf24'),
        (f"EMA100: {_safe_float(ema100.iloc[-1]):,.0f}", PURPLE),
        (f"EMA200: {_safe_float(ema200.iloc[-1]):,.0f}", '#fb923c'),
    ]:
        fig.text(_col1, _cy, _txt, fontsize=7.5, color=_clr, va='top', family='monospace')
        _cy -= _bl * 0.85

    # Column 2: INDICATORS
    _cy = _by
    fig.text(_col2, _cy, "INDICATORS", fontsize=8, fontweight='bold', color=TEXT_DIM, va='top')
    _cy -= _bl
    for _txt, _clr in [
        (f"RSI:  {rsi_v:.0f}", RED if rsi_v > 70 else GREEN if rsi_v < 30 else TEXT_DIM),
        (f"ADX:  {adx_v:.0f}", GREEN if adx_v > 25 else TEXT_DIM),
        (f"Vol:  {vol_ratio}x", GREEN if vol_ratio > 1.5 else RED if vol_ratio < 0.7 else TEXT_DIM),
        (f"ST:   {'BULL' if sig_r.get('st_bull') else 'BEAR'}",
         GREEN if sig_r.get('st_bull') else RED),
        (f"PSAR: {'BULL' if sig_r.get('psar_bull') else 'BEAR'}",
         GREEN if sig_r.get('psar_bull') else RED),
    ]:
        fig.text(_col2, _cy, _txt, fontsize=7.5, color=_clr, va='top', family='monospace')
        _cy -= _bl * 0.85

    # Column 3: PIVOT (D)
    if _dp:
        _cy = _by
        fig.text(_col3, _cy, "PIVOT (D)", fontsize=8, fontweight='bold', color=TEXT_DIM, va='top')
        _cy -= _bl
        for _pk, _pc in [("r2",'#16a34a'),("r1",'#16a34a'),("pp",'#2563eb'),("s1",'#dc2626'),("s2",'#dc2626')]:
            fig.text(_col3, _cy, f"{_pk.upper():4s} {_dp[_pk]:>10,.0f}", fontsize=7.5, color=_pc, va='top', family='monospace')
            _cy -= _bl * 0.85

    # ── Chart Pattern Annotations (bullish/neutral only) ─────────────────
    if patterns:
        _annotate_patterns_on_ax(ax_price, patterns, n, close.values)

    # Footer
    fig.text(0.5, 0.008,
             f"Orion  \u00b7{_last_date}  \u00b7  Data delayed ~15min  \u00b7  Bukan rekomendasi investasi",
             fontsize=8, color=TEXT_MUT, ha='center', va='bottom', alpha=0.6)

    # ── Save ─────────────────────────────────────────────────────────────
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight',
                facecolor=BG, edgecolor='none')
    plt.close(fig)
    buf.seek(0)

    # ── Levels dict (backward-compat with command handler) ───────────────
    st_bull = int(st_trend.iloc[-1]) == 1 if not (st_trend.iloc[-1] != st_trend.iloc[-1]) else False
    levels = {
        "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2, "rr": rr,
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
        title=f'\n  {code.upper()}  —  {period_label}  |  Orion v2.0.6',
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
