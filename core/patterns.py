"""core.patterns — Chart pattern detection + rendering

Deteksi pola chart klasik: Double Top/Bottom, H&S, Triangle, Wedge,
Flag/Pennant, Cup & Handle, Channel, Rectangle.

Plus orchestrator `detect_chart_patterns()` dan chart renderer
`generate_pattern_chart()`.

Dipakai oleh: signal, swing, charts.
"""
import io
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import mplfinance as mpf

from core.data import get_df
from core.indicators import find_peaks_troughs

def detect_double_top(close, peaks, troughs, tol=0.03):
    """
    Deteksi Double Top: dua puncak di level mirip dengan lembah di antaranya.
    tol = toleransi selisih harga kedua puncak (3%).
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    results = []
    for i in range(len(peaks) - 1):
        p1_idx, p2_idx = peaks[i], peaks[i+1]
        p1_val, p2_val = float(vals[p1_idx]), float(vals[p2_idx])
        # Kedua puncak harus mirip levelnya
        if abs(p1_val - p2_val) / p1_val > tol:
            continue
        # Cari trough di antara kedua peak
        mid_troughs = [t for t in troughs if p1_idx < t < p2_idx]
        if not mid_troughs:
            continue
        neckline = float(vals[min(mid_troughs, key=lambda t: vals[t])])
        # Pattern valid jika harga saat ini di bawah atau dekat puncak
        if price > p1_val * 1.05:
            continue
        # Harus cukup recent (dalam 60 candle terakhir)
        if len(vals) - p2_idx > 60:
            continue
        confirmed = price < neckline
        target = neckline - (max(p1_val, p2_val) - neckline) if confirmed else None
        results.append({
            "pattern": "Double Top",
            "type": "bearish",
            "emoji": "🔻",
            "p1_idx": p1_idx, "p1_val": round(p1_val, 0),
            "p2_idx": p2_idx, "p2_val": round(p2_val, 0),
            "neckline": round(neckline, 0),
            "neckline_idx": min(mid_troughs, key=lambda t: vals[t]),
            "confirmed": confirmed,
            "target": round(target, 0) if target else None,
            "price": price,
        })
    return results[-1] if results else None


def detect_double_bottom(close, peaks, troughs, tol=0.03):
    """
    Deteksi Double Bottom: dua lembah di level mirip dengan puncak di antaranya.
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    results = []
    for i in range(len(troughs) - 1):
        t1_idx, t2_idx = troughs[i], troughs[i+1]
        t1_val, t2_val = float(vals[t1_idx]), float(vals[t2_idx])
        if abs(t1_val - t2_val) / t1_val > tol:
            continue
        mid_peaks = [p for p in peaks if t1_idx < p < t2_idx]
        if not mid_peaks:
            continue
        neckline = float(vals[max(mid_peaks, key=lambda p: vals[p])])
        if price < t1_val * 0.95:
            continue
        if len(vals) - t2_idx > 60:
            continue
        confirmed = price > neckline
        target = neckline + (neckline - min(t1_val, t2_val)) if confirmed else None
        results.append({
            "pattern": "Double Bottom",
            "type": "bullish",
            "emoji": "🔺",
            "p1_idx": t1_idx, "p1_val": round(t1_val, 0),
            "p2_idx": t2_idx, "p2_val": round(t2_val, 0),
            "neckline": round(neckline, 0),
            "neckline_idx": max(mid_peaks, key=lambda p: vals[p]),
            "confirmed": confirmed,
            "target": round(target, 0) if target else None,
            "price": price,
        })
    return results[-1] if results else None


def detect_triangle(close, peaks, troughs, min_points=2):
    """
    Deteksi Triangle pattern:
    - Ascending: higher lows + flat resistance
    - Descending: flat support + lower highs
    - Symmetrical: higher lows + lower highs (converging)
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    # Butuh minimal 2 peak dan 2 trough yang recent (dalam 60 candle)
    recent_peaks = [p for p in peaks if n - p <= 60]
    recent_troughs = [t for t in troughs if n - t <= 60]
    if len(recent_peaks) < min_points or len(recent_troughs) < min_points:
        return None

    # Ambil 3-4 terakhir
    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    # Cek tren peak dan trough
    peak_slope = (peak_vals[-1] - peak_vals[0]) / max(peak_vals[0], 1)
    trough_slope = (trough_vals[-1] - trough_vals[0]) / max(trough_vals[0], 1)

    # Flat threshold: ±1.5%
    flat_thresh = 0.015
    peak_flat = abs(peak_slope) < flat_thresh
    trough_flat = abs(trough_slope) < flat_thresh
    peak_down = peak_slope < -flat_thresh
    trough_up = trough_slope > flat_thresh

    pattern = None
    direction = None

    if trough_up and peak_flat:
        pattern = "Ascending Triangle"
        direction = "bullish"
        emoji = "🔺"
    elif peak_down and trough_flat:
        pattern = "Descending Triangle"
        direction = "bearish"
        emoji = "🔻"
    elif trough_up and peak_down:
        pattern = "Symmetrical Triangle"
        direction = "netral"
        emoji = "🔶"
    else:
        return None

    # Hitung trendline (linear regression sederhana)
    resist_line = np.polyfit(rp, peak_vals, 1)
    support_line = np.polyfit(rt, trough_vals, 1)

    # Project target: tinggi triangle
    height = max(peak_vals) - min(trough_vals)
    if direction == "bullish":
        breakout_level = max(peak_vals)
        target = round(breakout_level + height * 0.6, 0)
    elif direction == "bearish":
        breakout_level = min(trough_vals)
        target = round(breakout_level - height * 0.6, 0)
    else:
        breakout_level = (max(peak_vals) + min(trough_vals)) / 2
        target = None

    return {
        "pattern": pattern,
        "type": direction,
        "emoji": emoji,
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resist_line": resist_line,
        "support_line": support_line,
        "breakout_level": round(breakout_level, 0),
        "target": target,
        "price": price,
    }


def detect_head_shoulders(close, peaks, troughs, inverse=False):
    """
    Deteksi Head & Shoulders (bearish) atau Inverse H&S (bullish).
    H&S: tiga puncak — tengah paling tinggi (head), kiri-kanan mirip (shoulders).
    Inverse: tiga lembah — tengah paling rendah.
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)
    points = troughs if inverse else peaks
    others = peaks if inverse else troughs

    results = []
    for i in range(len(points) - 2):
        l_idx, h_idx, r_idx = points[i], points[i+1], points[i+2]
        l_val, h_val, r_val = float(vals[l_idx]), float(vals[h_idx]), float(vals[r_idx])

        if n - r_idx > 60:
            continue

        if inverse:
            # Head harus paling rendah
            if h_val >= l_val or h_val >= r_val:
                continue
            # Shoulders harus mirip (toleransi 5%)
            if abs(l_val - r_val) / max(l_val, r_val) > 0.05:
                continue
            # Head harus signifikan lebih rendah (>3%)
            if (min(l_val, r_val) - h_val) / min(l_val, r_val) < 0.03:
                continue
            # Neckline dari peak antara shoulders
            mid_peaks = [p for p in others if l_idx < p < r_idx]
            if not mid_peaks:
                continue
            neckline_vals = [float(vals[p]) for p in mid_peaks]
            neckline = sum(neckline_vals) / len(neckline_vals)
            neckline_idx = mid_peaks[len(mid_peaks)//2]
            confirmed = price > neckline
            height = neckline - h_val
            target = round(neckline + height, 0) if confirmed else None
        else:
            # Head harus paling tinggi
            if h_val <= l_val or h_val <= r_val:
                continue
            if abs(l_val - r_val) / max(l_val, r_val) > 0.05:
                continue
            if (h_val - max(l_val, r_val)) / max(l_val, r_val) < 0.03:
                continue
            mid_troughs = [t for t in others if l_idx < t < r_idx]
            if not mid_troughs:
                continue
            neckline_vals = [float(vals[t]) for t in mid_troughs]
            neckline = sum(neckline_vals) / len(neckline_vals)
            neckline_idx = mid_troughs[len(mid_troughs)//2]
            confirmed = price < neckline
            height = h_val - neckline
            target = round(neckline - height, 0) if confirmed else None

        pname = "Inverse Head & Shoulders" if inverse else "Head & Shoulders"
        ptype = "bullish" if inverse else "bearish"
        emoji = "🔺" if inverse else "🔻"

        results.append({
            "pattern": pname, "type": ptype, "emoji": emoji,
            "left_idx": l_idx, "left_val": round(l_val, 0),
            "head_idx": h_idx, "head_val": round(h_val, 0),
            "right_idx": r_idx, "right_val": round(r_val, 0),
            "neckline": round(neckline, 0), "neckline_idx": neckline_idx,
            "confirmed": confirmed, "target": target, "price": price,
        })

    return results[-1] if results else None


def detect_channel(close, peaks, troughs, min_points=3):
    """
    Deteksi Channel (Up/Down):
    - Up Channel: higher highs + higher lows, garis paralel
    - Down Channel: lower highs + lower lows, garis paralel
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    recent_peaks = [p for p in peaks if n - p <= 80]
    recent_troughs = [t for t in troughs if n - t <= 80]
    if len(recent_peaks) < min_points or len(recent_troughs) < min_points:
        return None

    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    # Linear regression
    resist_fit = np.polyfit(rp, peak_vals, 1)
    support_fit = np.polyfit(rt, trough_vals, 1)

    # Slopes harus searah (keduanya naik atau keduanya turun)
    if resist_fit[0] * support_fit[0] < 0:
        return None

    # Slopes harus cukup paralel (rasio slope 0.3–3.0)
    if resist_fit[0] == 0 or support_fit[0] == 0:
        return None
    slope_ratio = resist_fit[0] / support_fit[0]
    if slope_ratio < 0.3 or slope_ratio > 3.0:
        return None

    avg_slope = (resist_fit[0] + support_fit[0]) / 2

    # Harus ada kemiringan yang cukup (bukan rectangle/sideways)
    price_range = max(peak_vals) - min(trough_vals)
    if price_range == 0:
        return None
    slope_pct = abs(avg_slope * len(vals)) / price_range
    if slope_pct < 0.1:
        return None

    if avg_slope > 0:
        pattern = "Up Channel"
        direction = "bullish"
        emoji = "📈"
    else:
        pattern = "Down Channel"
        direction = "bearish"
        emoji = "📉"

    return {
        "pattern": pattern, "type": direction, "emoji": emoji,
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resist_line": resist_fit, "support_line": support_fit,
        "price": price,
        "target": None,
    }


def detect_wedge(close, peaks, troughs, min_points=2):
    """
    Deteksi Wedge:
    - Rising Wedge: higher highs + higher lows tapi converging → bearish
    - Falling Wedge: lower highs + lower lows tapi converging → bullish
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    recent_peaks = [p for p in peaks if n - p <= 70]
    recent_troughs = [t for t in troughs if n - t <= 70]
    if len(recent_peaks) < min_points or len(recent_troughs) < min_points:
        return None

    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    resist_fit = np.polyfit(rp, peak_vals, 1)
    support_fit = np.polyfit(rt, trough_vals, 1)

    # Keduanya harus naik atau keduanya turun
    if resist_fit[0] * support_fit[0] < 0:
        return None

    # Harus converging (slope berbeda magnitude) — support slope > resist slope (atau sebaliknya)
    # Rising wedge: keduanya naik tapi support naik lebih cepat
    # Falling wedge: keduanya turun tapi resistance turun lebih cepat
    both_up = resist_fit[0] > 0 and support_fit[0] > 0
    both_down = resist_fit[0] < 0 and support_fit[0] < 0

    if not (both_up or both_down):
        return None

    # Cek converging: jarak antara garis menyempit
    start_gap = abs(np.polyval(resist_fit, rp[0]) - np.polyval(support_fit, rt[0]))
    end_gap = abs(np.polyval(resist_fit, n-1) - np.polyval(support_fit, n-1))
    if start_gap == 0 or end_gap >= start_gap * 0.9:
        return None  # Tidak converging

    if both_up:
        pattern = "Rising Wedge"
        direction = "bearish"
        emoji = "🔻"
        height = max(peak_vals) - min(trough_vals)
        target = round(price - height * 0.5, 0)
    else:
        pattern = "Falling Wedge"
        direction = "bullish"
        emoji = "🔺"
        height = max(peak_vals) - min(trough_vals)
        target = round(price + height * 0.5, 0)

    return {
        "pattern": pattern, "type": direction, "emoji": emoji,
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resist_line": resist_fit, "support_line": support_fit,
        "price": price, "target": target,
    }


def detect_flag_pennant(close, peaks, troughs):
    """
    Deteksi Flag / Pennant:
    - Bull Flag: rally tajam → konsolidasi menurun kecil (flag) → lanjut naik
    - Bear Flag: penurunan tajam → konsolidasi naik kecil → lanjut turun
    - Pennant: mirip flag tapi konsolidasi converging (segitiga kecil)
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)
    if n < 40:
        return None

    recent_peaks = [p for p in peaks if n - p <= 40]
    recent_troughs = [t for t in troughs if n - t <= 40]
    if len(recent_peaks) < 2 or len(recent_troughs) < 2:
        return None

    # Cari pole: pergerakan tajam sebelum konsolidasi (30 candle sebelum area terakhir)
    pole_end = max(min(recent_peaks[0], recent_troughs[0]) - 2, 20)
    pole_start = max(pole_end - 20, 0)
    pole_move = float(vals[pole_end]) - float(vals[pole_start])
    pole_pct = pole_move / float(vals[pole_start]) if float(vals[pole_start]) > 0 else 0

    # Pole harus cukup besar (>5%)
    if abs(pole_pct) < 0.05:
        return None

    # Area konsolidasi (flag/pennant)
    flag_peaks = recent_peaks[-3:]
    flag_troughs = recent_troughs[-3:]
    fp_vals = [float(vals[p]) for p in flag_peaks]
    ft_vals = [float(vals[t]) for t in flag_troughs]

    # Range konsolidasi harus kecil vs pole (<50% dari pole)
    flag_range = max(fp_vals) - min(ft_vals)
    if flag_range > abs(pole_move) * 0.5:
        return None

    # Cek apakah pennant (converging) atau flag (parallel)
    if len(flag_peaks) >= 2 and len(flag_troughs) >= 2:
        resist_fit = np.polyfit(flag_peaks, fp_vals, 1)
        support_fit = np.polyfit(flag_troughs, ft_vals, 1)
        start_gap = abs(np.polyval(resist_fit, flag_peaks[0]) - np.polyval(support_fit, flag_troughs[0]))
        end_gap = abs(np.polyval(resist_fit, n-1) - np.polyval(support_fit, n-1))
        is_pennant = start_gap > 0 and end_gap < start_gap * 0.6
    else:
        is_pennant = False
        resist_fit = np.array([0, max(fp_vals)])
        support_fit = np.array([0, min(ft_vals)])

    if pole_pct > 0:
        pattern = "Bull Pennant" if is_pennant else "Bull Flag"
        direction = "bullish"
        emoji = "🏁"
        target = round(price + abs(pole_move) * 0.7, 0)
    else:
        pattern = "Bear Pennant" if is_pennant else "Bear Flag"
        direction = "bearish"
        emoji = "🚩"
        target = round(price - abs(pole_move) * 0.7, 0)

    return {
        "pattern": pattern, "type": direction, "emoji": emoji,
        "pole_start": pole_start, "pole_end": pole_end,
        "pole_pct": round(pole_pct * 100, 1),
        "peaks_idx": flag_peaks, "peaks_val": [round(v, 0) for v in fp_vals],
        "troughs_idx": flag_troughs, "troughs_val": [round(v, 0) for v in ft_vals],
        "resist_line": resist_fit, "support_line": support_fit,
        "is_pennant": is_pennant,
        "price": price, "target": target,
    }


def detect_cup_handle(close, troughs, peaks):
    """
    Deteksi Cup & Handle (bullish continuation):
    - Cup: penurunan bertahap → bottom rounded → naik kembali ke level awal
    - Handle: koreksi kecil setelah cup selesai
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)
    if n < 60:
        return None

    # Cari cup: dua peak yang mirip levelnya dengan trough di antaranya
    for i in range(len(peaks) - 1):
        p1_idx, p2_idx = peaks[i], peaks[i+1]
        if n - p2_idx > 40:
            continue
        p1_val, p2_val = float(vals[p1_idx]), float(vals[p2_idx])

        # Kedua sisi cup harus mirip (toleransi 5%)
        if abs(p1_val - p2_val) / max(p1_val, p2_val) > 0.05:
            continue

        # Cup harus cukup lebar (minimal 20 candle)
        if p2_idx - p1_idx < 20:
            continue

        # Cari bottom cup
        mid_troughs = [t for t in troughs if p1_idx < t < p2_idx]
        if not mid_troughs:
            continue
        cup_bottom_idx = min(mid_troughs, key=lambda t: vals[t])
        cup_bottom = float(vals[cup_bottom_idx])
        rim = max(p1_val, p2_val)

        # Cup depth harus signifikan (>5%) tapi tidak terlalu dalam (< 40%)
        depth_pct = (rim - cup_bottom) / rim
        if depth_pct < 0.05 or depth_pct > 0.40:
            continue

        # Cek roundedness: bottom harus di sekitar tengah (bukan V-shape)
        mid_point = (p1_idx + p2_idx) // 2
        if abs(cup_bottom_idx - mid_point) > (p2_idx - p1_idx) * 0.3:
            continue

        # Cek handle: koreksi kecil setelah p2 (opsional)
        handle_troughs = [t for t in troughs if t > p2_idx and n - t <= 20]
        has_handle = False
        handle_low = None
        if handle_troughs:
            handle_low_idx = min(handle_troughs, key=lambda t: vals[t])
            handle_low = float(vals[handle_low_idx])
            handle_depth = (rim - handle_low) / rim
            if 0.01 < handle_depth < depth_pct * 0.5:
                has_handle = True

        confirmed = price >= rim
        target = round(rim + (rim - cup_bottom), 0) if confirmed else None

        return {
            "pattern": "Cup & Handle" if has_handle else "Cup",
            "type": "bullish", "emoji": "☕",
            "left_rim_idx": p1_idx, "left_rim_val": round(p1_val, 0),
            "right_rim_idx": p2_idx, "right_rim_val": round(p2_val, 0),
            "bottom_idx": cup_bottom_idx, "bottom_val": round(cup_bottom, 0),
            "rim": round(rim, 0),
            "has_handle": has_handle,
            "handle_low": round(handle_low, 0) if handle_low else None,
            "depth_pct": round(depth_pct * 100, 1),
            "confirmed": confirmed, "target": target, "price": price,
        }

    return None


def detect_rectangle(close, peaks, troughs, tol=0.02):
    """
    Deteksi Rectangle / Range:
    Harga bolak-balik antara resistance dan support yang relatif flat.
    """
    vals = close.values if hasattr(close, 'values') else close
    price = float(vals[-1])
    n = len(vals)

    recent_peaks = [p for p in peaks if n - p <= 70]
    recent_troughs = [t for t in troughs if n - t <= 70]
    if len(recent_peaks) < 2 or len(recent_troughs) < 2:
        return None

    rp = recent_peaks[-4:]
    rt = recent_troughs[-4:]
    peak_vals = [float(vals[p]) for p in rp]
    trough_vals = [float(vals[t]) for t in rt]

    # Peaks harus flat (semua dalam toleransi)
    peak_avg = sum(peak_vals) / len(peak_vals)
    peak_flat = all(abs(v - peak_avg) / peak_avg < tol for v in peak_vals)

    # Troughs harus flat
    trough_avg = sum(trough_vals) / len(trough_vals)
    trough_flat = all(abs(v - trough_avg) / trough_avg < tol for v in trough_vals)

    if not (peak_flat and trough_flat):
        return None

    # Range harus cukup besar (>3%)
    range_pct = (peak_avg - trough_avg) / trough_avg
    if range_pct < 0.03:
        return None

    resistance = round(peak_avg, 0)
    support = round(trough_avg, 0)

    # Breakout direction based on price position
    if price > resistance * 1.005:
        direction = "bullish"
        confirmed = True
        target = round(resistance + (resistance - support), 0)
    elif price < support * 0.995:
        direction = "bearish"
        confirmed = True
        target = round(support - (resistance - support), 0)
    else:
        direction = "netral"
        confirmed = False
        target = None

    return {
        "pattern": "Rectangle", "type": direction,
        "emoji": "⬜" if not confirmed else ("🔺" if direction == "bullish" else "🔻"),
        "peaks_idx": rp, "peaks_val": [round(v, 0) for v in peak_vals],
        "troughs_idx": rt, "troughs_val": [round(v, 0) for v in trough_vals],
        "resistance": resistance, "support": support,
        "range_pct": round(range_pct * 100, 1),
        "confirmed": confirmed, "target": target, "price": price,
    }


def detect_chart_patterns(code, period="6mo"):
    """Deteksi semua chart pattern untuk satu saham."""
    df = get_df(code, period, "1d")
    if df is None or len(df) < 60:
        return None, None

    close = df["Close"].squeeze()
    peaks, troughs = find_peaks_troughs(close, order=7)
    if len(peaks) < 2 or len(troughs) < 2:
        return df, []

    patterns = []

    dt = detect_double_top(close, peaks, troughs)
    if dt:
        patterns.append(dt)

    db = detect_double_bottom(close, peaks, troughs)
    if db:
        patterns.append(db)

    hs = detect_head_shoulders(close, peaks, troughs, inverse=False)
    if hs:
        patterns.append(hs)

    ihs = detect_head_shoulders(close, peaks, troughs, inverse=True)
    if ihs:
        patterns.append(ihs)

    tri = detect_triangle(close, peaks, troughs)
    if tri:
        patterns.append(tri)

    wedge = detect_wedge(close, peaks, troughs)
    if wedge:
        patterns.append(wedge)

    chan = detect_channel(close, peaks, troughs)
    if chan:
        patterns.append(chan)

    flag = detect_flag_pennant(close, peaks, troughs)
    if flag:
        patterns.append(flag)

    cup = detect_cup_handle(close, troughs, peaks)
    if cup:
        patterns.append(cup)

    rect = detect_rectangle(close, peaks, troughs)
    if rect:
        patterns.append(rect)

    return df, patterns


def generate_pattern_chart(code, period="6mo"):
    """Generate chart image dengan annotasi chart pattern."""
    df, patterns = detect_chart_patterns(code, period)
    if df is None:
        return None, []

    close = df["Close"].squeeze()
    vals = close.values
    n = len(df)

    style = mpf.make_mpf_style(
        base_mpf_style='nightclouds',
        facecolor='#1c1b19', gridcolor='#2d2c2a',
        figcolor='#171614', edgecolor='#393836',
        rc={'font.size': 8, 'axes.labelcolor': '#cdccca',
            'xtick.color': '#797876', 'ytick.color': '#797876',
            'figure.titlesize': 11, 'figure.titleweight': 'bold'}
    )

    period_label = {"3mo":"3 Bulan","6mo":"6 Bulan","1y":"1 Tahun"}.get(period, period)
    buf = io.BytesIO()
    fig, axes = mpf.plot(
        df, type='candle', style=style,
        volume=True, panel_ratios=(4, 1),
        title=f'\n  {code.upper()}  —  Chart Pattern  |  {period_label}',
        figsize=(13, 7), returnfig=True,
        volume_panel=1, tight_layout=False,
    )
    ax = axes[0]

    for pat in patterns:
        if pat["pattern"] in ("Double Top", "Double Bottom"):
            is_top = pat["pattern"] == "Double Top"
            color = '#ff1744' if is_top else '#00e676'
            marker = 'v' if is_top else '^'

            # Plot kedua titik puncak/lembah
            ax.plot(pat["p1_idx"], pat["p1_val"], marker=marker, color=color,
                    markersize=10, zorder=5)
            ax.plot(pat["p2_idx"], pat["p2_val"], marker=marker, color=color,
                    markersize=10, zorder=5)

            # Garis horizontal di level puncak/lembah
            ax.axhline(y=(pat["p1_val"] + pat["p2_val"]) / 2, color=color,
                       linestyle='--', linewidth=1, alpha=0.6)

            # Neckline
            ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='-',
                       linewidth=1.2, alpha=0.8)
            ax.annotate(f'Neckline Rp {pat["neckline"]:,.0f}',
                        xy=(pat["neckline_idx"], pat["neckline"]),
                        fontsize=7, color='#ffc107',
                        xytext=(10, -15 if is_top else 15),
                        textcoords='offset points')

            # Label pattern
            label_idx = (pat["p1_idx"] + pat["p2_idx"]) // 2
            label_y = pat["p1_val"] * (1.02 if is_top else 0.98)
            status = "CONFIRMED ✓" if pat["confirmed"] else "FORMING"
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]} ({status})',
                        xy=(label_idx, label_y),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            # Target line
            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':',
                           linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n - 1, pat["target"]),
                            fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] in ("Head & Shoulders", "Inverse Head & Shoulders"):
            is_inv = "Inverse" in pat["pattern"]
            color = '#00e676' if is_inv else '#ff1744'
            marker = '^' if is_inv else 'v'

            # Plot three points
            for idx, val, lbl in [(pat["left_idx"], pat["left_val"], "S"),
                                   (pat["head_idx"], pat["head_val"], "H"),
                                   (pat["right_idx"], pat["right_val"], "S")]:
                ax.plot(idx, val, marker=marker, color=color, markersize=10, zorder=5)
                ax.annotate(lbl, xy=(idx, val), fontsize=7, color=color,
                            ha='center', xytext=(0, -12 if not is_inv else 12),
                            textcoords='offset points', fontweight='bold')

            # Neckline
            ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='-',
                       linewidth=1.2, alpha=0.8)
            ax.annotate(f'Neckline Rp {pat["neckline"]:,.0f}',
                        xy=(pat["neckline_idx"], pat["neckline"]),
                        fontsize=7, color='#ffc107',
                        xytext=(10, -12 if not is_inv else 12),
                        textcoords='offset points')

            # Label
            status = "CONFIRMED ✓" if pat["confirmed"] else "FORMING"
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]} ({status})',
                        xy=(pat["head_idx"], pat["head_val"] * (1.02 if not is_inv else 0.98)),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] in ("Cup & Handle", "Cup"):
            color = '#00e676'
            # Draw cup outline
            cup_x = list(range(pat["left_rim_idx"], pat["right_rim_idx"] + 1))
            cup_y = [float(vals[i]) for i in cup_x]
            ax.plot(cup_x, cup_y, color=color, linewidth=1.5, alpha=0.4)

            # Rim line
            ax.axhline(y=pat["rim"], color='#ffc107', linestyle='-', linewidth=1.2, alpha=0.7)
            ax.annotate(f'Rim Rp {pat["rim"]:,.0f}',
                        xy=(pat["right_rim_idx"], pat["rim"]),
                        fontsize=7, color='#ffc107',
                        xytext=(10, 10), textcoords='offset points')

            # Markers
            ax.plot(pat["left_rim_idx"], pat["left_rim_val"], marker='v',
                    color=color, markersize=8, zorder=5)
            ax.plot(pat["right_rim_idx"], pat["right_rim_val"], marker='v',
                    color=color, markersize=8, zorder=5)
            ax.plot(pat["bottom_idx"], pat["bottom_val"], marker='^',
                    color=color, markersize=10, zorder=5)

            # Label
            status = "CONFIRMED ✓" if pat["confirmed"] else "FORMING"
            mid_idx = (pat["left_rim_idx"] + pat["right_rim_idx"]) // 2
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]} ({status})',
                        xy=(mid_idx, pat["bottom_val"] * 0.98),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] == "Rectangle":
            color = '#00e676' if pat["type"] == "bullish" else \
                    '#ff1744' if pat["type"] == "bearish" else '#ffc107'

            # Draw resistance and support horizontal bands
            ax.axhline(y=pat["resistance"], color='#ff1744', linestyle='-',
                       linewidth=1.5, alpha=0.7)
            ax.axhline(y=pat["support"], color='#00e676', linestyle='-',
                       linewidth=1.5, alpha=0.7)

            # Shade the rectangle area
            start_x = min(pat["peaks_idx"][0], pat["troughs_idx"][0])
            ax.axhspan(pat["support"], pat["resistance"], xmin=start_x/n,
                       alpha=0.08, color='#ffc107')

            ax.annotate(f'R: Rp {pat["resistance"]:,.0f}',
                        xy=(n-1, pat["resistance"]), fontsize=7, color='#ff1744',
                        xytext=(5, 5), textcoords='offset points')
            ax.annotate(f'S: Rp {pat["support"]:,.0f}',
                        xy=(n-1, pat["support"]), fontsize=7, color='#00e676',
                        xytext=(5, -12), textcoords='offset points')

            # Label
            mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
            mid_val = (pat["resistance"] + pat["support"]) / 2
            status = "BREAKOUT ✓" if pat["confirmed"] else f"Range {pat['range_pct']}%"
            ax.annotate(f'{pat["emoji"]} Rectangle ({status})',
                        xy=(mid_idx, mid_val),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif pat["pattern"] in ("Bull Flag", "Bear Flag", "Bull Pennant", "Bear Pennant"):
            is_bull = "Bull" in pat["pattern"]
            color = '#00e676' if is_bull else '#ff1744'

            # Draw pole
            ax.plot([pat["pole_start"], pat["pole_end"]],
                    [float(vals[pat["pole_start"]]), float(vals[pat["pole_end"]])],
                    color=color, linewidth=2, alpha=0.6)
            ax.annotate(f'Pole ({pat["pole_pct"]:+.1f}%)',
                        xy=((pat["pole_start"]+pat["pole_end"])//2,
                            (float(vals[pat["pole_start"]])+float(vals[pat["pole_end"]]))/2),
                        fontsize=6, color=color, ha='center',
                        xytext=(0, 10), textcoords='offset points')

            # Draw flag/pennant trendlines
            for idx, val in zip(pat["peaks_idx"], pat["peaks_val"]):
                ax.plot(idx, val, marker='v', color='#ff1744', markersize=6, zorder=5)
            for idx, val in zip(pat["troughs_idx"], pat["troughs_val"]):
                ax.plot(idx, val, marker='^', color='#00e676', markersize=6, zorder=5)

            x_range = np.arange(pat["peaks_idx"][0], n)
            resist_y = np.polyval(pat["resist_line"], x_range)
            support_y = np.polyval(pat["support_line"], x_range)
            ax.plot(x_range, resist_y, color='#ff1744', linewidth=1.2, linestyle='--', alpha=0.7)
            ax.plot(x_range, support_y, color='#00e676', linewidth=1.2, linestyle='--', alpha=0.7)

            # Label
            mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
            mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]}',
                        xy=(mid_idx, mid_val),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            if pat["target"]:
                ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=1, alpha=0.5)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n-1, pat["target"]), fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

        elif "Triangle" in pat["pattern"] or "Wedge" in pat["pattern"] or "Channel" in pat["pattern"]:
            color = '#00e676' if pat["type"] == "bullish" else \
                    '#ff1744' if pat["type"] == "bearish" else '#ffc107'

            # Plot peak dan trough points
            for idx, val in zip(pat["peaks_idx"], pat["peaks_val"]):
                ax.plot(idx, val, marker='v', color='#ff1744', markersize=7, zorder=5)
            for idx, val in zip(pat["troughs_idx"], pat["troughs_val"]):
                ax.plot(idx, val, marker='^', color='#00e676', markersize=7, zorder=5)

            # Draw trendlines
            x_range = np.arange(min(pat["troughs_idx"][0], pat["peaks_idx"][0]), n)
            resist_y = np.polyval(pat["resist_line"], x_range)
            support_y = np.polyval(pat["support_line"], x_range)
            ax.plot(x_range, resist_y, color='#ff1744', linewidth=1.5,
                    linestyle='--', alpha=0.8)
            ax.plot(x_range, support_y, color='#00e676', linewidth=1.5,
                    linestyle='--', alpha=0.8)

            # Label
            mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
            mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
            ax.annotate(f'{pat["emoji"]} {pat["pattern"]}',
                        xy=(mid_idx, mid_val),
                        fontsize=8, fontweight='bold', color=color,
                        ha='center', bbox=dict(boxstyle='round,pad=0.3',
                        facecolor='#1c1b19', edgecolor=color, alpha=0.85))

            # Breakout level (for triangle)
            if "breakout_level" in pat:
                ax.axhline(y=pat["breakout_level"], color=color, linestyle=':',
                           linewidth=1, alpha=0.6)
                ax.annotate(f'Breakout Rp {pat["breakout_level"]:,.0f}',
                            xy=(n - 1, pat["breakout_level"]),
                            fontsize=7, color=color,
                            xytext=(5, 0), textcoords='offset points')

            if pat.get("target"):
                ax.axhline(y=pat["target"], color=color, linestyle=':',
                           linewidth=1, alpha=0.4)
                ax.annotate(f'Target Rp {pat["target"]:,.0f}',
                            xy=(n - 1, pat["target"]),
                            fontsize=7, color=color,
                            xytext=(5, 10), textcoords='offset points')

    # Kalau tidak ada pattern, tambah note
    if not patterns:
        ax.annotate('Tidak ada chart pattern terdeteksi',
                    xy=(0.5, 0.95), xycoords='axes fraction',
                    fontsize=10, color='#797876', ha='center',
                    bbox=dict(boxstyle='round,pad=0.3',
                    facecolor='#1c1b19', edgecolor='#393836', alpha=0.85))

    fig.savefig(buf, format='png', dpi=130, bbox_inches='tight', facecolor='#171614')
    plt.close(fig)
    buf.seek(0)
    return buf, patterns


_BULLISH_PATTERNS = {
    "Double Bottom", "Inverse Head & Shoulders",
    "Bull Flag", "Bull Pennant",
    "Cup & Handle", "Cup",
    "Rectangle",  # neutral — bisa breakout dua arah, tampilkan tapi tanpa bias
    "Ascending Triangle", "Symmetrical Triangle",
    "Falling Wedge",
    "Rising Channel",
}
_BEARISH_PATTERNS = {
    "Double Top", "Head & Shoulders",
    "Bear Flag", "Bear Pennant",
    "Descending Triangle", "Rising Wedge", "Falling Channel",
}


def _annotate_patterns_on_ax(ax, patterns, n, vals):
    """
    Gambar annotasi chart pattern (bullish/neutral saja) di ax panel harga.
    Dipakai oleh generate_full_chart() — ringkas, tidak penuh marker seperti !pattern.
    """
    if not patterns:
        return

    drawn = 0
    for pat in patterns:
        pname = pat.get("pattern", "")
        ptype = pat.get("type", "")

        # Filter: skip bearish patterns
        if pname in _BEARISH_PATTERNS:
            continue
        if ptype == "bearish" and pname not in _BULLISH_PATTERNS:
            continue

        color = '#00e676'  # semua bullish/neutral = hijau

        try:
            # ── Double Bottom ───────────────────────────────────────────
            if pname == "Double Bottom":
                ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='--',
                           linewidth=0.9, alpha=0.7)
                status = "✓" if pat.get("confirmed") else "forming"
                ax.annotate(f'{pat["emoji"]} Double Bottom ({status})',
                            xy=((pat["p1_idx"] + pat["p2_idx"]) // 2,
                                min(pat["p1_val"], pat["p2_val"]) * 0.985),
                            fontsize=7.5, fontweight='bold', color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Inverse H&S ─────────────────────────────────────────────
            elif pname == "Inverse Head & Shoulders":
                ax.axhline(y=pat["neckline"], color='#ffc107', linestyle='--',
                           linewidth=0.9, alpha=0.7)
                status = "✓" if pat.get("confirmed") else "forming"
                ax.annotate(f'{pat["emoji"]} Inv H&S ({status})',
                            xy=(pat["head_idx"],
                                pat["head_val"] * 0.984),
                            fontsize=7.5, fontweight='bold', color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Cup & Handle ─────────────────────────────────────────────
            elif pname in ("Cup & Handle", "Cup"):
                ax.axhline(y=pat["rim"], color='#ffc107', linestyle='--',
                           linewidth=0.9, alpha=0.7)
                status = "✓" if pat.get("confirmed") else "forming"
                mid_idx = (pat["left_rim_idx"] + pat["right_rim_idx"]) // 2
                ax.annotate(f'{pat["emoji"]} {pname} ({status})',
                            xy=(mid_idx, pat["bottom_val"] * 0.985),
                            fontsize=7.5, fontweight='bold', color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Flag / Pennant (bullish only) ────────────────────────────
            elif pname in ("Bull Flag", "Bull Pennant"):
                # Trendlines konsolidasi
                if pat.get("resist_line") is not None and pat.get("support_line") is not None:
                    x_range = np.arange(pat["peaks_idx"][0], n)
                    ax.plot(x_range, np.polyval(pat["resist_line"], x_range),
                            color='#ff7043', linewidth=1.0, linestyle='--', alpha=0.65)
                    ax.plot(x_range, np.polyval(pat["support_line"], x_range),
                            color=color, linewidth=1.0, linestyle='--', alpha=0.65)
                mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
                mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
                ax.annotate(f'{pat["emoji"]} {pname}',
                            xy=(mid_idx, mid_val), fontsize=7.5, fontweight='bold',
                            color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            # ── Rectangle (neutral) ──────────────────────────────────────
            elif pname == "Rectangle":
                ax.axhline(y=pat["resistance"], color='#ff7043', linestyle='--',
                           linewidth=0.9, alpha=0.6)
                ax.axhline(y=pat["support"], color=color, linestyle='--',
                           linewidth=0.9, alpha=0.6)
                mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
                mid_val = (pat["resistance"] + pat["support"]) / 2
                status = "breakout ✓" if pat.get("confirmed") else f"{pat.get('range_pct', '')}%"
                ax.annotate(f'{pat["emoji"]} Rectangle ({status})',
                            xy=(mid_idx, mid_val), fontsize=7.5, fontweight='bold',
                            color='#ffc107', ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#1a1600',
                                      edgecolor='#ffc107', alpha=0.85))

            # ── Triangle / Wedge / Channel (bullish/neutral) ─────────────
            elif ("Triangle" in pname or "Wedge" in pname or "Channel" in pname):
                if ptype == "bearish":
                    continue
                if pat.get("resist_line") is not None and pat.get("support_line") is not None:
                    x0 = min(pat["troughs_idx"][0], pat["peaks_idx"][0])
                    x_range = np.arange(x0, n)
                    ax.plot(x_range, np.polyval(pat["resist_line"], x_range),
                            color='#ff7043', linewidth=1.0, linestyle='--', alpha=0.65)
                    ax.plot(x_range, np.polyval(pat["support_line"], x_range),
                            color=color, linewidth=1.0, linestyle='--', alpha=0.65)
                mid_idx = (pat["peaks_idx"][0] + pat["peaks_idx"][-1]) // 2
                mid_val = (max(pat["peaks_val"]) + min(pat["troughs_val"])) / 2
                ax.annotate(f'{pat["emoji"]} {pname}',
                            xy=(mid_idx, mid_val), fontsize=7.5, fontweight='bold',
                            color=color, ha='center',
                            bbox=dict(boxstyle='round,pad=0.25', facecolor='#0d1f0d',
                                      edgecolor=color, alpha=0.85))
                if pat.get("breakout_level"):
                    ax.axhline(y=pat["breakout_level"], color=color, linestyle=':',
                               linewidth=0.8, alpha=0.6)
                if pat.get("target"):
                    ax.axhline(y=pat["target"], color=color, linestyle=':', linewidth=0.8, alpha=0.5)

            drawn += 1
        except Exception:
            continue

