"""core.signal_engine — Signal generation hub

Fungsi utama:
- generate_signal(code): full TA analysis, return dict 40+ field
  (price, indicators, SL/TP, swing setup, confluence, risk, dll)
- mtf_signal(code): multi-timeframe signal (Daily/Weekly/4H)
- analyze_sr(code): support/resistance analysis

Ini adalah hub — panggil hampir semua modul core:
  data, indicators, patterns, market, swing_helpers, swing.
"""
from datetime import datetime
import numpy as np
import yfinance as yf

from core.config import WIB
from core.data import _safe_float, get_df, get_price, round_idx_tick
from core.indicators import (
    calc_rsi, calc_macd, calc_bb, calc_stoch, calc_adx, calc_atr,
    calc_obv, calc_mfi, calc_cmf, calc_supertrend, calc_psar,
    calc_ichimoku, calc_stoch_rsi, calc_pivot_points,
    find_sr_levels, detect_candle_pattern, detect_rsi_divergence,
)
from core.market import (
    calc_confluence, calc_confluence_breakdown,
    _get_cached_regime, _get_cached_regime_data, get_adaptive_weights,
)
from core.swing_helpers import (
    _rsi_score_adaptive, _calc_relative_strength, _detect_ara_arb,
    _detect_recent_gap, _classify_trend_profile, _calc_trendiness_score,
    _chandelier_trail,
)
from core.swing import (
    detect_swing_setup, build_swing_signal, calc_smart_sltp,
)

def generate_signal(code, target_date=None):
    _fetch_period = "3y" if target_date else "1y"
    df=get_df(code,_fetch_period,"1d")
    if df is None or len(df)<60: return None

    if target_date:
        try:
            df = df.loc[:target_date]
        except Exception:
            pass
        if len(df)<60: return None

    close=df["Close"].squeeze(); vol=df["Volume"].squeeze(); price=_safe_float(close.iloc[-1])
    prev_close=_safe_float(close.iloc[-2]) if len(close)>1 else price
    price_chg=round(price-prev_close,2)
    price_chg_pct=round(price_chg/prev_close*100,2) if prev_close else 0
    last_date=df.index[-1].strftime("%d %b %Y") if hasattr(df.index[-1],'strftime') else ""
    
    # Supplement harga terbaru dari get_price() — yf.download kadang return NaN hari terakhir
    if not target_date:
        _gp = get_price(code)
        if _gp and _gp["price"] and not np.isnan(_gp["price"]):
            _gp_price = _gp["price"]
            # Jika price dari df NaN/0 atau berbeda dari get_price → data df tertinggal
            _price_stale = np.isnan(price) or price == 0 or abs(_gp_price - price) > 1
            if _price_stale:
                price = _gp_price
                prev_close = _gp.get("prev", prev_close)
                price_chg = round(_gp.get("change", price_chg), 2)
                price_chg_pct = round(_gp.get("pct", price_chg_pct), 2)
                last_date = datetime.now(WIB).strftime("%d %b %Y")
    
    rsi_s=calc_rsi(close); rsi_v=round(_safe_float(rsi_s.iloc[-1]),2)
    macd_l,macd_sg,macd_h=calc_macd(close)
    macd_v=round(_safe_float(macd_l.iloc[-1]),2); macd_sig=round(_safe_float(macd_sg.iloc[-1]),2)
    macd_hist=round(_safe_float(macd_h.iloc[-1]),2)
    bb_u,bb_l,bb_m=calc_bb(close)
    bb_pos=round((price-_safe_float(bb_l.iloc[-1]))/(_safe_float(bb_u.iloc[-1])-_safe_float(bb_l.iloc[-1]))*100
                 if (_safe_float(bb_u.iloc[-1])-_safe_float(bb_l.iloc[-1]))>0 else 50,1)
    bb_upper=round(_safe_float(bb_u.iloc[-1]),0); bb_lower=round(_safe_float(bb_l.iloc[-1]),0)
    stoch_k,stoch_d=calc_stoch(df); sk=round(_safe_float(stoch_k.iloc[-1]),2); sd=round(_safe_float(stoch_d.iloc[-1]),2)
    adx_s,atr_s,pdi_s,ndi_s=calc_adx(df)
    adx_v=round(_safe_float(adx_s.iloc[-1]),2); pdi_v=round(_safe_float(pdi_s.iloc[-1]),2)
    ndi_v=round(_safe_float(ndi_s.iloc[-1]),2); atr_v=round(_safe_float(atr_s.iloc[-1]),2)
    ema20=round(_safe_float(close.ewm(span=20,adjust=False).mean().iloc[-1]),2)
    ema50=round(_safe_float(close.ewm(span=50,adjust=False).mean().iloc[-1]),2)
    ema100=round(_safe_float(close.ewm(span=100,adjust=False).mean().iloc[-1]),2)
    ema200=round(_safe_float(close.ewm(span=200,adjust=False).mean().iloc[-1]),2)
    obv=calc_obv(df); obv_trend="naik" if _safe_float(obv.iloc[-1])>_safe_float(obv.iloc[-5]) else "turun"
    obv_confirm=_safe_float(obv.iloc[-1])>_safe_float(obv.ewm(span=20,adjust=False).mean().iloc[-1])
    mfi_v=round(_safe_float(calc_mfi(df).iloc[-1]),2); cmf_v=round(_safe_float(calc_cmf(df).iloc[-1]),4)
    st_trend,st_sup,st_res=calc_supertrend(df); st_bull=int(st_trend.iloc[-1])==1
    st_line=round(_safe_float(st_sup.iloc[-1]) if st_bull else _safe_float(st_res.iloc[-1]),0)
    psar_s,psar_bull=calc_psar(df); psar_v=round(_safe_float(psar_s.iloc[-1]),0)
    divergence=detect_rsi_divergence(close,rsi_s)
    candles=detect_candle_pattern(df)
    vol_avg=_safe_float(vol.iloc[-20:].mean()); vol_now=_safe_float(vol.iloc[-1])
    vol_ratio=round(vol_now/vol_avg if vol_avg else 1,2)

    # ── Estimasi Arus Dana (Accumulation/Distribution proxy) ─────────────
    _hi = df["High"].squeeze(); _lo = df["Low"].squeeze()
    _hl_range = (_hi - _lo).replace(0, np.nan)
    _clv = ((close - _lo) - (_hi - close)) / _hl_range   # Close Location Value [-1,+1]
    _clv = _clv.fillna(0)
    _money_flow = _clv * vol * close                      # daily money flow (Rp)
    mf_1d = round(_safe_float(_money_flow.iloc[-1]), 0)
    mf_5d = round(float(_money_flow.iloc[-5:].sum()), 0) if len(_money_flow) >= 5 else mf_1d
    mf_20d = round(float(_money_flow.iloc[-20:].sum()), 0) if len(_money_flow) >= 20 else mf_5d
    # Streak: berapa hari berturut-turut net inflow / outflow
    _mf_streak = 0
    if mf_1d > 0:
        for _si in range(1, min(21, len(_money_flow) + 1)):
            if _safe_float(_money_flow.iloc[-_si]) > 0: _mf_streak += 1
            else: break
    elif mf_1d < 0:
        for _si in range(1, min(21, len(_money_flow) + 1)):
            if _safe_float(_money_flow.iloc[-_si]) < 0: _mf_streak -= 1
            else: break

    resist,support=find_sr_levels(df)
    nr=min([r for r in resist if r>price],default=None)
    ns=max([s for s in support if s<price],default=None)
    # ── Indikator baru v1.5 ───────────────────────────────────────────────
    srsi_k, srsi_d = calc_stoch_rsi(close)
    ichi = calc_ichimoku(df)
    pivot = calc_pivot_points(df)

    # ── v1.6: Volatility Regime (ATR percentile + BB width) ──────────────
    atr_pctile = round(float(atr_s.rank(pct=True).iloc[-1]) * 100, 1) if len(atr_s) > 20 else 50.0
    bb_width = round((_safe_float(bb_u.iloc[-1]) - _safe_float(bb_l.iloc[-1])) /
                     _safe_float(bb_m.iloc[-1]) * 100, 2) if _safe_float(bb_m.iloc[-1]) > 0 else 0
    bb_width_avg = 0
    if len(close) >= 50:
        _bbu20 = bb_u.iloc[-50:]
        _bbl20 = bb_l.iloc[-50:]
        _bbm20 = bb_m.iloc[-50:]
        _bw_series = ((_bbu20 - _bbl20) / _bbm20.replace(0, np.nan) * 100).dropna()
        bb_width_avg = round(float(_bw_series.mean()), 2) if len(_bw_series) > 0 else bb_width
    vol_regime = ("SQUEEZE" if bb_width < bb_width_avg * 0.7 else
                  "EKSPANSI TINGGI" if bb_width > bb_width_avg * 1.5 else "NORMAL")

    # ── v1.6: Liquidity Filter ───────────────────────────────────────────
    avg_vol_20 = round(_safe_float(vol.iloc[-20:].mean()), 0)
    avg_turnover = round(avg_vol_20 * price, 0) if avg_vol_20 > 0 else 0
    liquidity_ok = avg_vol_20 >= 500_000  # minimum 500K lembar per hari
    liquidity_grade = ("🟢 Tinggi" if avg_turnover >= 10_000_000_000 else
                       "🟡 Sedang" if avg_turnover >= 1_000_000_000 else
                       "🔴 Rendah")

    # ── v1.8: Quality Filter ────────────────────────────────────────────
    # Split into HARD (block signal → SKIP with specific label) vs
    # SOFT (keep signal, only append warning). Hanya isu benar-benar fatal
    # yang di-block; likuiditas rendah & volatilitas tinggi cukup jadi warning.
    quality_ok = True            # False hanya kalau ada HARD reason
    quality_hard_label = None    # label spesifik utk SKIP (⛔ SKIP (X))
    quality_hard_reasons = []    # alasan detail (HARD)
    quality_soft_reasons = []    # alasan detail (SOFT warning)

    # HARD: gorengan (<Rp 50) — etis, jangan kasih signal sama sekali
    if price < 50:
        quality_ok = False
        quality_hard_label = quality_hard_label or "⛔ SKIP (Gorengan)"
        quality_hard_reasons.append("Harga di bawah Rp 50 — kategori gorengan, skip")
    # HARD: data historis terlalu pendek, indikator unreliable
    if len(df) < 100:
        quality_ok = False
        quality_hard_label = quality_hard_label or "⛔ SKIP (Data Kurang)"
        quality_hard_reasons.append(f"Data historis kurang ({len(df)} bar < 100)")
    # SOFT: likuiditas rendah (turnover < 1M) — signal tetap tampil + warning
    if avg_turnover < 1_000_000_000:
        quality_soft_reasons.append(
            f"Likuiditas rendah (turnover Rp {avg_turnover/1e6:,.0f} jt/hari < 1 M) — "
            f"risiko slippage, kurangi size"
        )
    # SOFT: volatilitas tinggi / ekstrem — signal TETAP tampil (user cari saham volatile)
    # Tiered: 7–10% → tinggi, >10% → ekstrem. Keduanya hanya warning.
    if price > 0 and atr_v / price > 0.10:
        quality_soft_reasons.append(
            f"Volatilitas ekstrem (ATR/price {atr_v/price*100:.1f}% > 10%) — "
            f"wide SL wajib, size ≤0.5%, monitor ketat"
        )
    elif price > 0 and atr_v / price > 0.07:
        quality_soft_reasons.append(
            f"Volatilitas tinggi (ATR/price {atr_v/price*100:.1f}%) — "
            f"perlebar SL, perkecil size"
        )

    # Legacy field utk backward-compat: gabungan hard + soft
    quality_reasons = quality_hard_reasons + quality_soft_reasons

    # ── v1.6: Confirmation Candle ────────────────────────────────────────
    candle_confirm = False
    candle_confirm_label = ""
    if len(df) >= 3:
        c_last = _safe_float(close.iloc[-1])
        o_last = _safe_float(df["Open"].squeeze().iloc[-1]) if "Open" in df.columns else c_last
        c_prev = _safe_float(close.iloc[-2])
        o_prev = _safe_float(df["Open"].squeeze().iloc[-2]) if "Open" in df.columns else c_prev
        # Bullish confirmation: candle terakhir bullish + tutup di atas open candle sebelumnya
        if c_last > o_last and c_last > o_prev:
            candle_confirm = True
            candle_confirm_label = "✅ Konfirmasi bullish"
        # Bearish confirmation for SELL
        elif c_last < o_last and c_last < o_prev:
            candle_confirm = True
            candle_confirm_label = "✅ Konfirmasi bearish"
        else:
            candle_confirm_label = "⏳ Belum ada konfirmasi candle"
    # Extra: cek pola candle reversal sebagai konfirmasi kuat
    strong_bull_candle = any(p in " ".join(candles) for p in ["Hammer", "Bullish Engulfing", "Morning Star"])
    strong_bear_candle = any(p in " ".join(candles) for p in ["Shooting Star", "Bearish Engulfing", "Evening Star"])

    # ── v1.6: MTF Quick Check (untuk integrasi scoring) ──────────────────
    mtf_penalty = 0.0
    mtf_data = {}
    for _tf_label, _tf_period, _tf_interval in [("Weekly", "1y", "1wk"), ("4H", "60d", "60m")]:
        _tf_df = get_df(code, _tf_period, _tf_interval)
        if _tf_df is not None and len(_tf_df) >= 30:
            _tf_close = _tf_df["Close"].squeeze()
            _tf_rsi = _safe_float(calc_rsi(_tf_close).iloc[-1])
            _, _, _tf_mh = calc_macd(_tf_close)
            _tf_macd_pos = _safe_float(_tf_mh.iloc[-1]) > 0
            _tf_ema20 = _safe_float(_tf_close.ewm(span=20, adjust=False).mean().iloc[-1])
            _tf_price = _safe_float(_tf_close.iloc[-1])
            _tf_bull = sum([_tf_rsi > 50, _tf_macd_pos, _tf_price > _tf_ema20])
            mtf_data[_tf_label] = {"bull": _tf_bull, "rsi": round(_tf_rsi, 1), "macd_pos": _tf_macd_pos,
                                   "price": _tf_price, "ema20": _tf_ema20, "macd_hist": _safe_float(_tf_mh.iloc[-1])}
    # Hitung penalty/bonus MTF
    mtf_bulls = sum(d["bull"] for d in mtf_data.values())
    mtf_max = len(mtf_data) * 3  # max 3 per TF
    if mtf_max > 0:
        mtf_ratio = mtf_bulls / mtf_max
        if mtf_ratio >= 0.8:
            mtf_penalty = 0.06   # bonus: semua TF selaras bullish
        elif mtf_ratio >= 0.5:
            mtf_penalty = 0.0    # netral
        elif mtf_ratio >= 0.3:
            mtf_penalty = -0.04  # penalti ringan
        else:
            mtf_penalty = -0.08  # penalti berat: higher TF berlawanan

    # ── Scoring ───────────────────────────────────────────────────────────
    _regime_str = _get_cached_regime()
    weights = get_adaptive_weights(_regime_str)
    scores={}
    scores["rsi"] = _rsi_score_adaptive(rsi_v, _regime_str)
    if macd_hist>0 and macd_v>macd_sig: scores["macd"]=1.0
    elif macd_hist>0: scores["macd"]=0.5
    elif macd_hist<0 and macd_v<macd_sig: scores["macd"]=-1.0
    elif macd_hist<0: scores["macd"]=-0.5
    else: scores["macd"]=0
    if bb_pos<20: scores["bb"]=1.0
    elif bb_pos<35: scores["bb"]=0.5
    elif bb_pos>80: scores["bb"]=-1.0
    elif bb_pos>65: scores["bb"]=-0.5
    else: scores["bb"]=0
    ema_bull=sum([price>ema20,price>ema50,price>ema100,price>ema200])
    if ema_bull==4: scores["ema"]=1.0
    elif ema_bull==3: scores["ema"]=0.5
    elif ema_bull==1: scores["ema"]=-0.5
    elif ema_bull==0: scores["ema"]=-1.0
    else: scores["ema"]=0
    if vol_ratio>1.5 and obv_confirm: scores["volume"]=1.0
    elif vol_ratio>1.2 or obv_confirm: scores["volume"]=0.5
    elif vol_ratio<0.7 and not obv_confirm: scores["volume"]=-0.5
    else: scores["volume"]=0
    if mfi_v<20: scores["mfi"]=1.0
    elif mfi_v<40: scores["mfi"]=0.5
    elif mfi_v>80: scores["mfi"]=-1.0
    elif mfi_v>60: scores["mfi"]=-0.5
    else: scores["mfi"]=0
    if cmf_v>0.1: scores["cmf"]=1.0
    elif cmf_v>0: scores["cmf"]=0.3
    elif cmf_v<-0.1: scores["cmf"]=-1.0
    elif cmf_v<0: scores["cmf"]=-0.3
    else: scores["cmf"]=0
    scores["supertrend"]=1.0 if st_bull else -1.0
    scores["psar"]=1.0 if psar_bull else -0.5
    if sk<20: scores["stoch"]=1.0
    elif sk>80: scores["stoch"]=-1.0
    else: scores["stoch"]=0
    # ADX filter — kurangi score saat sideways
    scores["adx_filter"] = 0.3 if adx_v > 25 else 0.0 if adx_v > 18 else -0.3
    # StochRSI
    if srsi_k < 20 and srsi_k > srsi_d: scores["srsi"] = 0.8
    elif srsi_k < 20: scores["srsi"] = 0.4
    elif srsi_k > 80 and srsi_k < srsi_d: scores["srsi"] = -0.8
    elif srsi_k > 80: scores["srsi"] = -0.4
    else: scores["srsi"] = 0.0
    # Ichimoku
    if ichi.get("above_cloud") is True and ichi.get("tk_bull"): scores["ichi"] = 1.0
    elif ichi.get("above_cloud") is True: scores["ichi"] = 0.5
    elif ichi.get("in_cloud"): scores["ichi"] = 0.0
    else: scores["ichi"] = -1.0

    total=sum(scores[k]*weights[k] for k in weights)
    if divergence and "BULLISH" in divergence: total+=0.05
    if divergence and "BEARISH" in divergence: total-=0.05
    # v1.6: MTF integration — bonus/penalti berdasarkan higher timeframe alignment
    total += mtf_penalty
    # v1.6: Confirmation candle bonus
    if total > 0 and (candle_confirm or strong_bull_candle): total += 0.03
    elif total < 0 and (candle_confirm or strong_bear_candle): total -= 0.03

    pct_score=round((total+1)/2*100,1)
    above_ema200=price>ema200

    # ── Signal Label ─────────────────────────────────────────────────────
    if total>=0.35: sig="🟢 STRONG BUY"
    elif total>=0.15: sig="🟩 BUY"
    elif total<=-0.35: sig="🔴 STRONG SELL"
    elif total<=-0.15: sig="🟥 SELL"
    else: sig="🟡 NETRAL"  # belum ada edge — tunggu setup, jangan entry dulu

    # ── COUNTER-TREND WARNINGS — tidak lagi hard veto ────────────────────
    # v2.2: sinyal tetap ditampilkan meskipun lawan higher TF / regime IHSG.
    # User preference: BUY signal tetap muncul kalau setup engine match,
    # walaupun market/stock masih downtrend. Counter-trend hanya jadi warning.
    veto_reasons = []   # tetap dipakai nama variabelnya utk minimize churn, tapi
                        # ISI-nya adalah warning (tidak lagi block sig ke SKIP).
    original_sig = sig
    # a) Cek Weekly MTF
    _wk = mtf_data.get("Weekly")
    if _wk:
        if "BUY" in sig and _wk["price"] < _wk["ema20"] and _wk["macd_hist"] < 0:
            veto_reasons.append("⚠️ Counter-trend: Weekly price < EMA20 & MACD histogram negatif")
        elif "SELL" in sig and _wk["price"] > _wk["ema20"] and _wk["macd_hist"] > 0:
            veto_reasons.append("⚠️ Counter-trend: Weekly price > EMA20 & MACD histogram positif")
    # b) Cek Regime IHSG
    _regime_data = _get_cached_regime_data()
    if _regime_data:
        _regime_upper = _regime_data["regime"].upper()
        if "BUY" in sig and "BEAR" in _regime_upper:
            veto_reasons.append("⚠️ Counter-trend: IHSG dalam Bear Market")
        if "BUY" in sig and not _regime_data.get("above200") and _regime_data.get("trending") and _regime_data.get("ndi", 0) > _regime_data.get("pdi", 0):
            if not any("IHSG" in v for v in veto_reasons):
                veto_reasons.append("⚠️ Counter-trend: IHSG downtrend terkonfirmasi (below EMA200, ADX trending, -DI > +DI)")
        if "SELL" in sig and "BULL" in _regime_upper:
            veto_reasons.append("⚠️ Counter-trend: IHSG dalam Bull Market")
    # NOTE: TIDAK override sig ke SKIP lagi. Warnings tetap tampil di field
    # Peringatan. Kalau setup engine match, trader bisa lihat "BUY dengan
    # caveat counter-trend" dan decide sendiri (size lebih kecil dll).

    if not quality_ok:
        # Pakai label spesifik dari quality filter (Gorengan / Data Kurang /
        # Volatilitas Ekstrem). Fallback ke legacy label kalau tidak ter-set.
        sig = quality_hard_label or "⛔ SKIP (Data Lemah)"

    # ── Smart SL/TP — S/R-aware (calc_smart_sltp) ──────────────────────
    _sltp = calc_smart_sltp(price, atr_v, support, resist)
    sl = _sltp["sl"]; tp1 = _sltp["tp1"]; tp2 = _sltp["tp2"]
    rr = _sltp["rr"]; sl_method = _sltp["sl_method"]
    tp3 = round(nr, 0) if nr and nr > tp1 else None
    # ── v2.1: Chandelier Exit — state-adaptive trailing stops ──────────────
    try:
        _tp_early = _classify_trend_profile(
            df, atr_v, adx_v, ema20, ema50, ema100, ema200, price
        )
    except Exception:
        _tp_early = {"state": "UNKNOWN"}
    try:
        _chand = _chandelier_trail(df, atr_v, _tp_early.get("state", "UNKNOWN"),
                                   direction="bullish")
        trail_sl_konservatif = _chand["konservatif"]
        trail_sl_normal      = _chand["normal"]
        trail_sl_agresif     = _chand["agresif"]
    except Exception:
        # fallback ke legacy ATR-based
        trail_sl_konservatif = round(price - 2.0*atr_v, 0)
        trail_sl_normal      = round(price - 1.5*atr_v, 0)
        trail_sl_agresif     = round(price - 1.0*atr_v, 0)
    golden20_50=ema20>ema50

    # ── v1.6: RISK METER (0–100, semakin tinggi = semakin berisiko) ──────
    risk_score = 0
    risk_factors = []
    # 1. Volatilitas tinggi
    if atr_pctile > 85:
        risk_score += 20; risk_factors.append(f"Volatilitas sangat tinggi (ATR P{atr_pctile:.0f})")
    elif atr_pctile > 70:
        risk_score += 10; risk_factors.append(f"Volatilitas tinggi (ATR P{atr_pctile:.0f})")
    elif atr_pctile < 15:
        risk_score += 5; risk_factors.append(f"Volatilitas terlalu rendah (ATR P{atr_pctile:.0f})")
    # 2. Likuiditas rendah
    if avg_turnover < 1_000_000_000:
        risk_score += 20; risk_factors.append(f"Likuiditas rendah (turnover Rp {avg_turnover/1e9:.1f}M)")
    elif avg_turnover < 5_000_000_000:
        risk_score += 8; risk_factors.append(f"Likuiditas sedang (turnover Rp {avg_turnover/1e9:.1f}M)")
    # 3. MTF berlawanan
    if mtf_penalty <= -0.08:
        risk_score += 18; risk_factors.append("MTF weekly+4H berlawanan arah")
    elif mtf_penalty <= -0.04:
        risk_score += 10; risk_factors.append("MTF sebagian berlawanan")
    # 4. Tidak ada konfirmasi candle
    if "BUY" in sig and not candle_confirm and not strong_bull_candle:
        risk_score += 10; risk_factors.append("Belum ada konfirmasi candle bullish")
    elif "SELL" in sig and not candle_confirm and not strong_bear_candle:
        risk_score += 10; risk_factors.append("Belum ada konfirmasi candle bearish")
    # 5. Dekat resistance (untuk BUY) / dekat support (untuk SELL)
    if "BUY" in sig and nr and (nr - price) / price < 0.02:
        risk_score += 12; risk_factors.append(f"Sangat dekat resistance Rp {nr:,.0f}")
    elif "BUY" in sig and nr and (nr - price) / price < 0.04:
        risk_score += 6; risk_factors.append(f"Dekat resistance Rp {nr:,.0f}")
    if "SELL" in sig and ns and (price - ns) / price < 0.02:
        risk_score += 12; risk_factors.append(f"Sangat dekat support Rp {ns:,.0f}")
    # 6. ADX sideways
    if adx_v < 15:
        risk_score += 12; risk_factors.append(f"ADX {adx_v} — sangat sideways")
    elif adx_v < 20:
        risk_score += 6; risk_factors.append(f"ADX {adx_v} — sideways")
    # 7. Confluence rendah
    _tmp_conf = calc_confluence({
        "rsi":rsi_v,"macd_hist":macd_hist,"price":price,"ema200":ema200,"ema50":ema50,
        "st_bull":st_bull,"psar_bull":psar_bull,"cmf":round(cmf_v,3),
        "obv_confirm":obv_confirm,"adx":adx_v,
    }, ichi, srsi_k, srsi_d)
    if _tmp_conf < 4:
        risk_score += 10; risk_factors.append(f"Confluence rendah ({_tmp_conf}/12)")
    elif _tmp_conf < 6:
        risk_score += 4
    # 8. BB squeeze (potensi breakout eksplosif = risiko)
    if vol_regime == "SQUEEZE":
        risk_score += 5; risk_factors.append("BB squeeze — potensi breakout besar")
    elif vol_regime == "EKSPANSI TINGGI":
        risk_score += 8; risk_factors.append("BB ekspansi tinggi — volatilitas meningkat")
    # 9. R:R buruk
    if rr < 1.0 and rr > 0:
        risk_score += 10; risk_factors.append(f"R:R buruk (1:{rr})")
    elif rr < 1.5 and rr > 0:
        risk_score += 4

    risk_score = min(100, max(0, risk_score))
    risk_level = ("🟢 RENDAH" if risk_score <= 25 else
                  "🟡 SEDANG" if risk_score <= 45 else
                  "🟠 TINGGI" if risk_score <= 65 else
                  "🔴 SANGAT TINGGI")

    # ── Confluence Score ─────────────────────────────────────────────────
    _tmp = {
        "rsi":rsi_v,"macd_hist":macd_hist,"price":price,"ema200":ema200,"ema50":ema50,
        "st_bull":st_bull,"psar_bull":psar_bull,"cmf":round(cmf_v,3),
        "obv_confirm":obv_confirm,"adx":adx_v,
    }
    confluence_breakdown = calc_confluence_breakdown(_tmp, ichi, srsi_k, srsi_d)
    confluence = sum(p for _, p in confluence_breakdown)

    # ── Warning flags ────────────────────────────────────────────────────
    warnings = list(quality_reasons) + list(veto_reasons)
    if "BUY" in sig:
        if price < ema200:
            warnings.append("Di bawah EMA200 — downtrend, sinyal BUY kurang valid")
        if adx_v < 18:
            warnings.append(f"ADX {adx_v} — sideways/tanpa trend, rawan whipsaw")
        if not st_bull:
            warnings.append("Supertrend bearish — konfirmasi trend belum ada")
        if vol_ratio < 0.8:
            warnings.append(f"Volume lemah ({vol_ratio}x avg) — minat beli rendah")
        if nr and (nr - price) / price < 0.015:
            warnings.append(f"Dekat resistance Rp {nr:,.0f} — hati-hati rejection")
        if cmf_v < -0.05:
            warnings.append(f"CMF {cmf_v:+.3f} — uang keluar (distribusi)")
        if not candle_confirm and not strong_bull_candle:
            warnings.append("Belum ada konfirmasi candle bullish — tunggu candle berikutnya")
        if not liquidity_ok:
            warnings.append(f"Likuiditas rendah (avg vol {avg_vol_20:,.0f}) — risiko slippage")
        if mtf_penalty < 0:
            warnings.append("Higher timeframe (weekly/4H) belum konfirmasi arah BUY")
    elif "SELL" in sig:
        if price > ema200:
            warnings.append("Di atas EMA200 — uptrend, sinyal SELL bisa prematur")
        if adx_v < 18:
            warnings.append(f"ADX {adx_v} — sideways, sinyal kurang valid")
        if ns and (price - ns) / price < 0.015:
            warnings.append(f"Dekat support Rp {ns:,.0f} — bisa bounce")
        if not candle_confirm and not strong_bear_candle:
            warnings.append("Belum ada konfirmasi candle bearish")
        if not liquidity_ok:
            warnings.append(f"Likuiditas rendah (avg vol {avg_vol_20:,.0f}) — risiko slippage")
        if mtf_penalty < 0:
            warnings.append("Higher timeframe (weekly/4H) belum konfirmasi arah SELL")

    # ── Best Entry & Reason ────────────────────────────────────────────
    # Gunakan arah raw score (total) agar NETRAL yang condong bullish/bearish
    # tetap dapat best entry, konsisten dengan logika fullchart.
    # Prioritas: swing S/R (price-action real) > EMA20 > Supertrend > BB Lower.
    # Swing level dapat jangkauan lebih longgar karena kualitasnya lebih tinggi.
    best_entry = price
    best_entry_hi = price
    best_entry_reason = "Harga saat ini"
    _be_max_dist       = max(3.0 * atr_v, price * 0.06)  # jangkauan standar
    _be_max_dist_swing = max(5.0 * atr_v, price * 0.08)  # longgar utk swing S/R
    # Ambang konfluensi: level lain yang berdekatan dengan pemenang dalam 1.5%
    _confluence_band = price * 0.015

    def _pick_best(cands):
        """Pilih kandidat prioritas tertinggi; deteksi konfluensi dgn level lain."""
        if not cands:
            return None, None
        # cands: list of (priority, level, label_base)
        cands.sort(key=lambda x: x[0])  # priority kecil = lebih tinggi
        top_pri, top_level, top_label = cands[0]
        # Cari level lain (prioritas berbeda) yg berdekatan → konfluensi
        confluence_labels = []
        for pri, lvl, lbl in cands[1:]:
            if abs(lvl - top_level) <= _confluence_band:
                confluence_labels.append(lbl)
        if confluence_labels:
            extras = " + ".join(confluence_labels)
            return top_level, f"{top_label} (konfluensi: {extras})"
        return top_level, top_label

    if total >= 0:  # condong bullish (termasuk NETRAL yg condong positif)
        candidates = []
        # Priority 1: swing support (price-action real, jarak longgar)
        if ns and 0 < (price - ns) <= _be_max_dist_swing:
            candidates.append((1, ns, f"Pullback ke support Rp {ns:,.0f}"))
        # Priority 2: EMA20 (dynamic support, trend-following)
        if ema20 < price and 0 < (price - ema20) <= _be_max_dist:
            candidates.append((2, round(ema20, 0), f"Pullback ke EMA20 Rp {ema20:,.0f}"))
        # Priority 3: Supertrend line (trailing dynamic)
        if st_bull and st_line < price and 0 < (price - st_line) <= _be_max_dist:
            candidates.append((3, round(st_line, 0), f"Pantul dari Supertrend Rp {st_line:,.0f}"))
        # Priority 4: BB Lower (mean-reversion, last resort)
        if bb_lower < price and 0 < (price - bb_lower) <= _be_max_dist:
            candidates.append((4, round(bb_lower, 0), f"Sentuh BB lower Rp {bb_lower:,.0f}"))
        lvl, lbl = _pick_best(candidates)
        if lvl is not None:
            best_entry, best_entry_reason = lvl, lbl
        else:
            best_entry_reason = "Entry di harga saat ini (belum ada pullback level)"
    else:  # condong bearish
        candidates = []
        # Priority 1: swing resistance (price-action real, jarak longgar)
        if nr and 0 < (nr - price) <= _be_max_dist_swing:
            candidates.append((1, nr, f"Tunggu bounce ke resistance Rp {nr:,.0f}"))
        # Priority 2: EMA20 (dynamic resistance)
        if ema20 > price and 0 < (ema20 - price) <= _be_max_dist:
            candidates.append((2, round(ema20, 0), f"Tunggu retest EMA20 Rp {ema20:,.0f}"))
        # Priority 3: BB Upper (mean-reversion, last resort)
        if bb_upper > price and 0 < (bb_upper - price) <= _be_max_dist:
            candidates.append((3, round(bb_upper, 0), f"Retest BB upper Rp {bb_upper:,.0f}"))
        lvl, lbl = _pick_best(candidates)
        if lvl is not None:
            # Bearish: entry zone = [current_price, resistance_level]
            # best_entry (lo) = price; best_entry_hi (hi) = resistance level
            best_entry      = price
            best_entry_hi   = lvl
            best_entry_reason = lbl
        else:
            best_entry_reason = "Entry di harga saat ini (tidak ada bounce level)"

    # ── v2.0: Swing Setup Engine ───────────────────────────────────────
    # Build context dict dari semua indikator yg sudah di-compute, lalu run
    # setup detectors. Kalau ditemukan setup berkualitas, override sinyal utama
    # dengan output setup-specific (entry/SL/TP/label).
    # ── v2.1: Trend Profile + Trendiness (per-emiten adaptive) ────────────
    # _tp_early sudah dihitung untuk Chandelier Exit; reuse di sini.
    _trend_profile = _tp_early if isinstance(_tp_early, dict) else {"state": "UNKNOWN", "label": "Unknown"}
    try:
        _trendiness = _calc_trendiness_score(df, lookback=126)
    except Exception:
        _trendiness = {"score": 50, "label": "MIXED", "avg_trend_len": None}

    _swing_ctx = {
        "code": code, "df": df, "price": price, "atr": atr_v,
        "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
        "rsi": rsi_v, "macd_hist": macd_hist, "adx": adx_v,
        "vol_ratio": vol_ratio, "avg_vol_20": avg_vol_20,
        "support": support, "resist": resist,
        "bb_upper": bb_upper, "bb_lower": bb_lower,
        "bb_width": bb_width, "bb_width_avg": bb_width_avg,
        "st_bull": st_bull, "st_line": st_line,
        "psar_bull": psar_bull,
        "mfi": mfi_v, "cmf": cmf_v,
        "divergence": divergence, "candles": candles,
        "strong_bull_candle": strong_bull_candle,
        "strong_bear_candle": strong_bear_candle,
        "mtf_data": mtf_data,
        "regime": _regime_str,
        "ichi": ichi,
        "mf_5d": mf_5d, "mf_20d": mf_20d,
        # v2.1: trend-following adaptive context
        "trend_profile": _trend_profile,
        "trendiness": _trendiness,
        "_st_series": st_trend,   # pre-computed, untuk _setup_supertrend_flip
    }
    swing_setup = None
    swing_build = None
    # v2.2: Setup engine jalan selama data quality OK (hard quality filter).
    # Counter-trend warnings (veto_reasons) TIDAK lagi memblokir setup engine —
    # user ingin BUY signal tetap muncul kalau setup match, meski masih downtrend.
    if quality_ok:
        try:
            swing_setup = detect_swing_setup(_swing_ctx)
            if swing_setup:
                swing_build = build_swing_signal(_swing_ctx, swing_setup,
                                                 support, resist)
        except Exception:
            swing_setup = None
            swing_build = None

    # Override sinyal utama kalau setup terdeteksi
    if swing_build:
        _sb = swing_build
        sig = _sb["label"]
        sl = _sb["sltp"]["sl"]
        tp1 = _sb["sltp"]["tp1"]
        tp2 = _sb["sltp"]["tp2"]
        rr = _sb["sltp"]["rr"]
        sl_method = _sb["sltp"]["sl_reason"]
        # Entry = midpoint zona kalau bullish, atau current price
        _sp = _sb["setup"]
        best_entry = _sp.get("entry_zone_lo", _sp.get("entry", price))
        best_entry_hi = _sp.get("entry_zone_hi", best_entry)
        best_entry_reason = f"{_sp['setup_name']} (Q={_sp['quality']})"

        # Normalize order (lo <= hi)
        if best_entry > best_entry_hi:
            best_entry, best_entry_hi = best_entry_hi, best_entry

        # ── Sanity validation: entry zone wajib di bawah TP1 (bullish) ────────
        _direction = _sp.get("direction", "bullish")
        if _direction == "bullish" and tp1 and best_entry_hi >= tp1:
            # Entry zone overlap dengan TP area — setup invalid semantically
            # Clamp entry_zone_hi ke 99% TP1 biar ada breathing room
            _new_hi = tp1 * 0.99
            if _new_hi > best_entry:
                best_entry_hi = round(_new_hi, 0)
                best_entry_reason += " (entry_hi clamped below TP1)"
            else:
                # Even clamped, entry would be at or above TP1 — drop setup
                # Collapse to single entry = min(current_price, best_entry)
                best_entry_hi = best_entry
        elif _direction == "bearish" and tp1 and best_entry <= tp1:
            # Bearish: TP below entry. Entry_zone_lo must be > tp1.
            _new_lo = tp1 * 1.01
            if _new_lo < best_entry_hi:
                best_entry = round(_new_lo, 0)
                best_entry_reason += " (entry_lo clamped above TP1)"
            else:
                best_entry = best_entry_hi

    # ── Universal sanity: applies ke SEMUA signal (swing_build + fallback) ──
    # Guarantees: best_entry (lo) <= best_entry_hi (hi), zone konsisten dgn TP/SL.
    if best_entry is not None and best_entry_hi is not None:
        # Normalize order (lo <= hi)
        if best_entry > best_entry_hi:
            best_entry, best_entry_hi = best_entry_hi, best_entry

        # Validate against TP1/SL (bullish vs bearish inferred from TP vs SL).
        # Bullish entry harus di dalam (SL, TP1): di bawah TP1 (ada room ke target)
        # DAN di atas SL (entry di atas stop — kalau tidak, stop sudah kena sebelum
        # entry tercapai). Bearish: mirror — entry di dalam (TP1, SL).
        if tp1 and sl:
            _is_bullish = tp1 > sl
            if _is_bullish and (best_entry_hi >= tp1 or best_entry <= sl):
                # Fallback: entry zone ≤ TP1 × 0.99, ≥ SL × 1.005
                _atr_fb = atr_v if atr_v else price * 0.02
                _fb_hi = min(price, tp1 * 0.99)
                _fb_lo = max(sl * 1.005, _fb_hi - 0.3 * _atr_fb)
                if _fb_lo < _fb_hi:
                    best_entry, best_entry_hi = round(_fb_lo, 0), round(_fb_hi, 0)
                else:
                    best_entry = best_entry_hi = round(_fb_hi, 0)
            elif (not _is_bullish) and (best_entry <= tp1 or best_entry_hi >= sl):
                _atr_fb = atr_v if atr_v else price * 0.02
                _fb_lo = max(price, tp1 * 1.01)
                _fb_hi = min(sl * 0.995, _fb_lo + 0.3 * _atr_fb)
                if _fb_hi > _fb_lo:
                    best_entry, best_entry_hi = round(_fb_lo, 0), round(_fb_hi, 0)
                else:
                    best_entry = best_entry_hi = round(_fb_lo, 0)

    # ── Pembulatan Fraksi Harga BEI/IDX ─────────────────────────────────
    if best_entry is not None:
        best_entry = round_idx_tick(best_entry, "floor")
    if best_entry_hi is not None:
        best_entry_hi = round_idx_tick(best_entry_hi, "ceil")
    if sl:
        sl = round_idx_tick(sl, "floor")
    if tp1:
        tp1 = round_idx_tick(tp1, "ceil")
    if tp2:
        tp2 = round_idx_tick(tp2, "ceil")
    if tp3:
        tp3 = round_idx_tick(tp3, "ceil")

    # ── v2.0: IDX-specific context (selalu compute, untuk info tambahan) ───
    _ara_arb = _detect_ara_arb(df)
    _rs = _calc_relative_strength(code)
    _gap_info = _detect_recent_gap(df, days=20, threshold=0.03)
    # Foreign flow label dari mf data yg sudah ada
    if mf_5d > 0 and mf_20d > 0:
        _ff_label = "🟢 Akumulasi"
    elif mf_5d < 0 and mf_20d < 0:
        _ff_label = "🔴 Distribusi"
    elif mf_5d > 0 and mf_20d < 0:
        _ff_label = "🔄 Reversal Inflow"
    elif mf_5d < 0 and mf_20d > 0:
        _ff_label = "🔄 Reversal Outflow"
    else:
        _ff_label = "⚪ Netral"

    # Warning tambahan dari IDX context
    if _ara_arb.get("note"):
        warnings.append(_ara_arb["note"])
    if _gap_info["has_gap"]:
        _recent_gap = _gap_info["gaps"][-1]
        if _recent_gap["bars_ago"] <= 5:
            warnings.append(
                f"Gap {_recent_gap['direction']} {_recent_gap['pct']}% "
                f"({_recent_gap['bars_ago']} bar lalu) — perhatikan fill"
            )

    result = {
        "code":code.upper(),"price":price,"prev_close":prev_close,"price_chg":price_chg,
        "price_chg_pct":price_chg_pct,"last_date":last_date,
        "signal":sig,"score":pct_score,"raw_score":round(total,3),
        "rsi":rsi_v,"macd":macd_v,"macd_hist":macd_hist,"macd_sig":macd_sig,
        "bb_pos":bb_pos,"bb_upper":bb_upper,"bb_lower":bb_lower,
        "ema20":ema20,"ema50":ema50,"ema100":ema100,"ema200":ema200,
        "ema_bull":ema_bull,"golden20_50":golden20_50,"above_ema200":above_ema200,
        "stoch_k":sk,"stoch_d":sd,"adx":adx_v,"pdi":pdi_v,"ndi":ndi_v,
        "mfi":mfi_v,"cmf":round(cmf_v,3),"st_bull":st_bull,"st_line":st_line,
        "psar":psar_v,"psar_bull":psar_bull,"obv_trend":obv_trend,"obv_confirm":obv_confirm,
        "vol_ratio":vol_ratio,"atr":atr_v,"tp1":tp1,"tp2":tp2,"tp3":tp3,"sl":sl,"rr":rr,
        "sl_method":sl_method,
        "trail_konservatif":trail_sl_konservatif,"trail_normal":trail_sl_normal,
        "trail_agresif":trail_sl_agresif,
        "srsi_k":srsi_k,"srsi_d":srsi_d,"ichi":ichi,"confluence":confluence,
        "confluence_breakdown":confluence_breakdown,
        # Filter S/R by current price — support harus < price, resist > price.
        # find_sr_levels identifikasi cluster historis tapi ga relate ke current price,
        # jadi level lama bisa "salah sisi" setelah breakout/breakdown.
        # Sort: support descending (terdekat dulu), resist ascending (terdekat dulu).
        "divergence":divergence,"candles":candles,
        "resist":sorted([r for r in resist if r and r > price])[:3],
        "support":sorted([s for s in support if s and s < price], reverse=True)[:3],
        "warnings":warnings,
        "best_entry":best_entry,"best_entry_hi":best_entry_hi,"best_entry_reason":best_entry_reason,
        # v1.6 risk data
        "risk_score":risk_score,"risk_level":risk_level,"risk_factors":risk_factors,
        "atr_pctile":atr_pctile,"bb_width":bb_width,"vol_regime":vol_regime,
        "liquidity_grade":liquidity_grade,"avg_turnover":avg_turnover,"avg_vol_20":avg_vol_20,
        "liquidity_ok":liquidity_ok,
        "candle_confirm":candle_confirm,"candle_confirm_label":candle_confirm_label,
        "strong_bull_candle":strong_bull_candle,"strong_bear_candle":strong_bear_candle,
        "mtf_penalty":mtf_penalty,"mtf_data":mtf_data,
        # v2.2: vetoed → False selalu (counter-trend tidak lagi block sinyal).
        # veto_reasons tetap dipakai field journal untuk back-compat, tapi isinya
        # sekarang adalah counter-trend warnings.
        "vetoed":False,"original_sig":original_sig,"veto_reasons":veto_reasons,
        "counter_trend_warnings":veto_reasons,
        "quality_ok":quality_ok,"quality_reasons":quality_reasons,
        "quality_hard_label":quality_hard_label,
        "quality_hard_reasons":quality_hard_reasons,
        "quality_soft_reasons":quality_soft_reasons,
        # Estimasi arus dana
        "mf_1d":mf_1d,"mf_5d":mf_5d,"mf_20d":mf_20d,"mf_streak":_mf_streak,
        # Pivot Points
        "pivot":pivot,
        # v2.0: Swing Setup Engine output
        "swing_setup": swing_setup,  # dict atau None
        "swing_build": swing_build,  # dict (label, sltp, size) atau None
        # v2.0: IDX-specific context
        "foreign_flow_label": _ff_label,
        "relative_strength": _rs,
        "ara_arb": _ara_arb,
        "recent_gap": _gap_info,
        # v2.1: Trend-following per-emiten
        "trend_profile": _trend_profile,
        "trendiness": _trendiness,
    }

    # ── v2.3: Entry Now validation ───────────────────────────────────────────
    # Kalau price > entry_zone_hi (missed pullback), hitung apakah entry di
    # current price masih aman secara teknikal (8 criteria).
    try:
        _ezhi = (swing_setup or {}).get("entry_zone_hi")
        if _ezhi and price > _ezhi:
            from core.entry_validator import validate_entry_now, calc_entry_now_levels
            _validation = validate_entry_now(result)
            _levels     = calc_entry_now_levels(result)
            result["entry_now"] = {
                "applicable": True,
                "valid":      _validation["valid"],
                "score":      _validation["score"],
                "total":      _validation["total"],
                "criteria":   _validation["criteria"],
                "failed":     _validation["failed"],
                **_levels,
            }
        else:
            result["entry_now"] = {"applicable": False}
    except Exception as _e:
        result["entry_now"] = {"applicable": False, "error": str(_e)[:100]}
    # ── v2.4: Override dengan broadcast_signals jika target_date dipanggil ────
    if target_date:
        try:
            from core.alerts import broadcast_signal_get
            _bsig = broadcast_signal_get(target_date, code)
            if _bsig:
                _blo = _bsig.get("entry_lo")
                _bhi = _bsig.get("entry_hi")
                _bsl = _bsig.get("sl")
                _btp1 = _bsig.get("tp1")
                _btp2 = _bsig.get("tp2")
                if _bsl is not None: result["sl"] = _bsl
                if _btp1 is not None: result["tp1"] = _btp1
                if _btp2 is not None: result["tp2"] = _btp2
                if _blo is not None: result["best_entry"] = _blo
                if _bhi is not None: result["best_entry_hi"] = _bhi
                _stype = _bsig.get("setup_type", "")
                _squal = _bsig.get("quality", 0)
                result["best_entry_reason"] = f"{_stype} (Broadcast Q={_squal})"
                _entry_mid = ((_blo or 0) + (_bhi or 0)) / 2 if (_blo and _bhi) else (_blo or _bhi or result["best_entry"])
                if result.get("sl") and result.get("tp1") and _entry_mid > result["sl"]:
                    result["rr"] = round((result["tp1"] - _entry_mid) / (_entry_mid - result["sl"]), 1)
                
                # Update swing_setup dict jika ada
                if not result.get("swing_setup"):
                    result["swing_setup"] = {}
                result["swing_setup"]["entry_zone_lo"] = _blo if _blo is not None else result["best_entry"]
                result["swing_setup"]["entry_zone_hi"] = _bhi if _bhi is not None else result["best_entry_hi"]
                result["swing_setup"]["setup_name"] = _stype or result["swing_setup"].get("setup_name", "")
                result["swing_setup"]["setup_type"] = _stype or result["swing_setup"].get("setup_type", "")
                result["swing_setup"]["quality"] = _squal or result["swing_setup"].get("quality", 0)
                result["broadcast_override"] = True
        except Exception as _e:
            pass

    return result

def mtf_signal(code):
    results={}
    for label,period,interval in [("Daily","6mo","1d"),("Weekly","1y","1wk"),("4H","60d","60m")]:
        df=get_df(code,period,interval)
        if df is None or len(df)<30: results[label]=None; continue
        close=df["Close"].squeeze()
        rsi_v=_safe_float(calc_rsi(close).iloc[-1]); _,_,mh=calc_macd(close); mh_v=_safe_float(mh.iloc[-1])
        ema20=_safe_float(close.ewm(span=20,adjust=False).mean().iloc[-1])
        ema50=_safe_float(close.ewm(span=50,adjust=False).mean().iloc[-1]); price=_safe_float(close.iloc[-1])
        bull=(rsi_v>50)+(mh_v>0)+(price>ema20)+(price>ema50)
        results[label]={"rsi":round(rsi_v,1),"macd_pos":mh_v>0,"above_ema":price>ema20,"bull_count":bull,"price":price}
    return results

def analyze_sr(code):
    df=get_df(code,"1y")
    if df is None or len(df)<30: return None
    close=df["Close"].squeeze(); high=df["High"].squeeze(); low=df["Low"].squeeze()
    volume=df["Volume"].squeeze(); price=_safe_float(close.iloc[-1])
    resist,support=find_sr_levels(df)
    nr=min([r for r in resist if r>price],default=None)
    ns=max([s for s in support if s<price],default=None)
    dr=round((nr-price)/price*100,2) if nr else None
    ds=round((price-ns)/price*100,2) if ns else None
    h52=round(_safe_float(high.iloc[-252:].max()) if len(df)>=252 else _safe_float(high.max()),0)
    l52=round(_safe_float(low.iloc[-252:].min()) if len(df)>=252 else _safe_float(low.min()),0)
    vol_ratio=round(_safe_float(volume.iloc[-1])/_safe_float(volume.iloc[-20:].mean()),2)
    price_pct=round((price-_safe_float(low.min()))/(_safe_float(high.max())-_safe_float(low.min()))*100,1)
    if nr and dr and dr<=2: zona="⚠️ Mendekati Resistance"
    elif ns and ds and ds<=2: zona="⚠️ Mendekati Support"
    elif price>=h52*0.98: zona="🏆 Area 52-Week High"
    elif price<=l52*1.02: zona="📉 Area 52-Week Low"
    else: zona="📊 Di Tengah Range"
    # Filter S/R by current price — support < price, resist > price.
    # Sort: support descending (terdekat dulu), resist ascending (terdekat dulu).
    _resist_f = sorted([r for r in resist if r and r > price])[:4]
    _support_f = sorted([s for s in support if s and s < price], reverse=True)[:4]
    return {"code":code.upper(),"price":price,"resist":_resist_f,"support":_support_f,
            "nr":nr,"ns":ns,"dr":dr,"ds":ds,"h52":h52,"l52":l52,
            "vol_ratio":vol_ratio,"price_pct":price_pct,"zona":zona}
