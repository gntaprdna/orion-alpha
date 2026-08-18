"""core.entry_validator — Validasi "Entry Now" di harga current.

Tujuan: kalau harga udah di atas entry zone (missed pullback), check apakah
teknikal masih mendukung buat masuk di harga sekarang. Kalau semua 8 kriteria
lolos → entry now aman. Kalau ada fail → tampilkan yg gagal.

Dipakai: signal_engine → signal dict["entry_now"].
"""
from typing import Any


# ── Thresholds (hard-coded per user decision) ────────────────────────────────
_RSI_MAX              = 75.0   # bukan overbought extreme
_PRICE_EXTENDED_MAX   = 1.10   # max 10% di atas entry_zone_hi
_ATR_PCT_MAX          = 7.0    # ATR/price max 7% (bukan saham gorengan extreme)
_VOL_MIN              = 0.7    # volume min 0.7× avg
_BB_POSITION_MAX      = 0.95   # bukan di 95%+ upper BB range


def validate_entry_now(r: dict) -> dict:
    """Validasi apakah entry di current price (bukan pullback) aman secara teknikal.

    Args:
        r: Signal dict dari generate_signal. Expected fields:
            price, rsi, atr, trend, signal, swing_setup, macd_cross,
            vol_ratio, bb_upper, bb_middle, bb_lower,
            ema20, ema50, ema200, supertrend_dir (opt), macd_hist (opt)

    Returns:
        {
            "valid":    bool,        # True kalau SEMUA 8 criteria lolos
            "score":    int,         # 0-8 jumlah yg lolos
            "criteria": [            # per-criterion result (untuk display)
                {"name": str, "ok": bool, "value": str, "requirement": str},
                ...
            ],
            "failed": [str],         # list reason gagal (untuk warning)
        }
    """
    criteria: list[dict] = []

    price   = r.get("price") or 0
    rsi     = float(r.get("rsi") or 0)
    atr     = float(r.get("atr") or 0)
    vol_rat = float(r.get("vol_ratio") or 0)

    sw = r.get("swing_setup") or {}
    entry_zone_hi = sw.get("entry_zone_hi")

    # ── 1. RSI not overbought ────────────────────────────────────────────────
    ok = rsi > 0 and rsi < _RSI_MAX
    criteria.append({
        "name": "RSI tidak overbought",
        "ok": ok,
        "value": f"{rsi:.1f}",
        "requirement": f"< {_RSI_MAX:.0f}",
    })

    # ── 2. Price not too extended from zone ──────────────────────────────────
    if entry_zone_hi and entry_zone_hi > 0 and price > 0:
        extended_ratio = price / entry_zone_hi
        ok = extended_ratio <= _PRICE_EXTENDED_MAX
        criteria.append({
            "name": "Price dekat zone",
            "ok": ok,
            "value": f"{(extended_ratio - 1) * 100:+.1f}% dari zone",
            "requirement": f"≤ +{(_PRICE_EXTENDED_MAX - 1) * 100:.0f}%",
        })
    else:
        # Ga ada zone — skip, anggap lolos (ga relevan)
        criteria.append({
            "name": "Price dekat zone",
            "ok": True,
            "value": "N/A",
            "requirement": "skipped",
        })

    # ── 3. ATR/price healthy ─────────────────────────────────────────────────
    atr_pct = (atr / price * 100) if price > 0 else 0
    ok = 0 < atr_pct <= _ATR_PCT_MAX
    criteria.append({
        "name": "Volatilitas sehat",
        "ok": ok,
        "value": f"ATR {atr_pct:.1f}%",
        "requirement": f"≤ {_ATR_PCT_MAX:.0f}%",
    })

    # ── 4. EMA stack bullish ─────────────────────────────────────────────────
    ema20  = r.get("ema20")  or 0
    ema50  = r.get("ema50")  or 0
    ema200 = r.get("ema200") or 0
    ok = (price > ema20 and ema20 > ema50 and ema50 > ema200 and ema200 > 0)
    criteria.append({
        "name": "EMA stack bullish",
        "ok": ok,
        "value": "price > EMA20 > EMA50 > EMA200" if ok else "stack lemah",
        "requirement": "aligned",
    })

    # ── 5. Supertrend bullish ────────────────────────────────────────────────
    st_dir = r.get("supertrend_dir")
    if st_dir is None:
        # Fallback: cek field `supertrend` atau `trend`
        trend = str(r.get("trend", "")).upper()
        st_ok = "UPTREND" in trend or "BULL" in trend
    else:
        st_ok = int(st_dir) == 1
    criteria.append({
        "name": "Supertrend bullish",
        "ok": st_ok,
        "value": "bullish" if st_ok else "bearish",
        "requirement": "bullish",
    })

    # ── 6. Volume minat beli ─────────────────────────────────────────────────
    ok = vol_rat >= _VOL_MIN
    criteria.append({
        "name": "Volume cukup",
        "ok": ok,
        "value": f"{vol_rat:.1f}×",
        "requirement": f"≥ {_VOL_MIN}×",
    })

    # ── 7. MACD momentum ─────────────────────────────────────────────────────
    macd_hist = r.get("macd_hist")
    macd_cross = str(r.get("macd_cross", "")).lower()
    if macd_hist is not None:
        ok = float(macd_hist) > 0
        val = f"hist {macd_hist:+.2f}"
    else:
        # Fallback: pakai macd_cross label
        ok = "bullish" in macd_cross or "golden" in macd_cross or macd_cross == "✅"
        val = macd_cross or "?"
    criteria.append({
        "name": "MACD momentum",
        "ok": ok,
        "value": val,
        "requirement": "bullish / hist > 0",
    })

    # ── 8. BB position bukan extreme upper ───────────────────────────────────
    bb_upper = r.get("bb_upper")
    bb_lower = r.get("bb_lower")
    if bb_upper and bb_lower and bb_upper > bb_lower and price > 0:
        bb_pos = (price - bb_lower) / (bb_upper - bb_lower)
        ok = bb_pos <= _BB_POSITION_MAX
        criteria.append({
            "name": "BB position sehat",
            "ok": ok,
            "value": f"{bb_pos * 100:.0f}% band",
            "requirement": f"≤ {_BB_POSITION_MAX * 100:.0f}%",
        })
    else:
        # Data BB ga ada — skip, anggap lolos
        criteria.append({
            "name": "BB position sehat",
            "ok": True,
            "value": "N/A",
            "requirement": "skipped",
        })

    # ── Aggregate ────────────────────────────────────────────────────────────
    passed_count = sum(1 for c in criteria if c["ok"])
    failed_list  = [
        f"{c['name']} ({c['value']} vs {c['requirement']})"
        for c in criteria if not c["ok"]
    ]

    return {
        "valid":    all(c["ok"] for c in criteria),
        "score":    passed_count,
        "total":    len(criteria),
        "criteria": criteria,
        "failed":   failed_list,
    }


def calc_entry_now_levels(r: dict, atr_mult: float = 2.5,
                           sl_pct_cap: float = 6.0) -> dict:
    """Hitung SL/TP untuk entry di current price (bukan pullback).

    Returns dict: {entry, sl, tp1, tp2, rr}
    """
    price = r.get("price") or 0
    atr   = r.get("atr")   or 0
    if price <= 0 or atr <= 0:
        return {"entry": price, "sl": None, "tp1": None, "tp2": None, "rr": 0}

    # SL: tighter of 2.5×ATR or 6%
    max_dist = min(atr_mult * atr, price * sl_pct_cap / 100.0)
    sl = price - max_dist
    risk = price - sl

    # TP1: resistance dalam range atau 2R default
    resist = sorted([x for x in (r.get("resist") or []) if x > price])
    tp1 = None
    if resist:
        r1 = resist[0]
        dist_r = (r1 - price) / risk if risk > 0 else 0
        if 1.5 <= dist_r <= 6.0:
            tp1 = r1 * 0.995
        elif dist_r > 6.0:
            tp1 = price + risk * 3.0
        else:
            tp1 = price + risk * 2.0
    else:
        tp1 = price + risk * 2.0

    # TP2: resistance kedua atau 3R
    tp2 = price + risk * 3.5
    if len(resist) >= 2 and resist[1] * 0.995 > tp1:
        tp2 = resist[1] * 0.995

    rr = round((tp1 - price) / risk, 2) if risk > 0 else 0

    return {
        "entry": round(price, 0),
        "sl":    round(sl, 0),
        "tp1":   round(tp1, 0),
        "tp2":   round(tp2, 0),
        "rr":    rr,
    }
