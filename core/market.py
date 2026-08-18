"""core.market — Market regime, confluence, cache, adaptive weights

Fungsi-fungsi market-wide:
- get_market_regime() — deteksi Bull/Bear/Sideways IHSG
- calc_confluence() — scoring 12 indikator
- get_vwap_intraday() — VWAP 5-menit hari ini
- get_eido_data() — EIDO overnight leading indicator
- _cache_load/_cache_save — persistent cache (regime + swing alerted)
- get_adaptive_weights() — bobot indikator per regime

Dipakai oleh: signal, swing, broadcast, discord loops.
"""
import json as _json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import yfinance as yf

from core.config import WIB, EIDO_OVERNIGHT_THRESHOLD
from core.data import _safe_float, _flatten_yf, get_price, _yf_lock, _yf_retry
from core.indicators import calc_adx
from core.paths import data_dir

def get_vwap_intraday(code):
    """VWAP dari data 5-menit hari ini — referensi harga institusi."""
    try:
        sym = f"{code.upper()}.JK"
        with _yf_lock:
            df = _yf_retry(yf.download, sym, period="1d", interval="5m",
                           progress=False, auto_adjust=True, multi_level_index=False)
        if df.empty: return None
        df = _flatten_yf(df)
        tp = (df["High"] + df["Low"] + df["Close"]) / 3
        vwap = (tp * df["Volume"]).cumsum() / df["Volume"].cumsum()
        return round(_safe_float(vwap.iloc[-1]), 0)
    except Exception:
        return None

def get_eido_data():
    """Ambil data EIDO (iShares MSCI Indonesia ETF, NYSE) sebagai leading indicator IHSG.
    EIDO close ~04:00 WIB, jadi data terbaru (overnight) bisa jadi early warning
    sentimen asing sebelum IHSG buka. Return dict atau None kalau gagal."""
    try:
        with _yf_lock:
            df = _yf_retry(yf.download, "EIDO", period="6mo", interval="1d",
                           progress=False, auto_adjust=True, multi_level_index=False)
        if df is None or df.empty or len(df) < 30:
            return None
        df = _flatten_yf(df)
        close = df["Close"].squeeze()
        price = _safe_float(close.iloc[-1])
        prev  = _safe_float(close.iloc[-2])
        price_5d  = _safe_float(close.iloc[-6])  if len(close) >= 6  else None
        price_20d = _safe_float(close.iloc[-21]) if len(close) >= 21 else None

        pct_1d  = round((price - prev) / prev * 100, 2) if prev else 0.0
        pct_5d  = round((price - price_5d) / price_5d * 100, 2) if price_5d else None
        pct_20d = round((price - price_20d) / price_20d * 100, 2) if price_20d else None

        ema20  = _safe_float(close.ewm(span=20,  adjust=False).mean().iloc[-1])
        ema50  = _safe_float(close.ewm(span=50,  adjust=False).mean().iloc[-1])
        ema200 = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])

        try:
            adx_s, _, _, _ = calc_adx(df)
            adx_v = round(_safe_float(adx_s.iloc[-1]), 2)
        except Exception:
            adx_v = 0.0

        # Last trading date — yfinance pakai tanggal NYT (New York Time)
        # untuk label bar harian. NYSE close 16:00 NYT = ~04:00 WIB keesokan harinya.
        # Jadi kita tampilkan dua-duanya biar user tidak bingung kenapa tanggalnya "kemarin".
        _idx = df.index[-1] if len(df.index) else None
        if _idx is not None:
            last_date_nyt = _idx.strftime("%d %b %Y")
            # Close NYSE 16:00 NYT ≈ 04:00 WIB keesokan harinya
            wib_close = (_idx + timedelta(days=1)).strftime("%d %b %Y")
        else:
            last_date_nyt = "?"
            wib_close = "?"

        # Trend count (0–3) — berapa EMA yang ditembus ke atas
        trend_count = int(price > ema20) + int(price > ema50) + int(price > ema200)
        if trend_count == 3:
            trend_label = "🟢 Bullish (di atas EMA20/50/200)"
        elif trend_count == 0:
            trend_label = "🔴 Bearish (di bawah semua EMA)"
        elif trend_count == 2:
            trend_label = "🟡 Mild Bullish"
        else:
            trend_label = "🟡 Mixed"

        return {
            "price": round(price, 2),
            "prev": round(prev, 2),
            "pct_1d": pct_1d,
            "pct_5d": pct_5d,
            "pct_20d": pct_20d,
            "ema20": round(ema20, 2),
            "ema50": round(ema50, 2),
            "ema200": round(ema200, 2),
            "above_ema20": price > ema20,
            "above_ema50": price > ema50,
            "above_ema200": price > ema200,
            "adx": adx_v,
            "trend_count": trend_count,
            "trend_label": trend_label,
            "last_date_nyt": last_date_nyt,
            "wib_close_date": wib_close,
        }
    except Exception as e:
        print(f"[EIDO] {e}")
        return None

def _eido_ihsg_flags(ihsg_reg: dict, eido: dict):
    """Return list of warning/flag strings based on EIDO ↔ IHSG comparison.
    Non-override: label regime tetap dari IHSG, flag ini tambahan saja.
    - Overnight flag: |EIDO pct_1d| >= EIDO_OVERNIGHT_THRESHOLD
    - Divergence flag: IHSG bullish tapi EIDO di bawah semua EMA (atau sebaliknya)
    """
    flags = []
    if not eido:
        return flags
    threshold_pct = EIDO_OVERNIGHT_THRESHOLD * 100  # 1.5
    p1 = eido.get("pct_1d") or 0.0
    # 1) Overnight move signifikan
    if p1 <= -threshold_pct:
        flags.append(f"🔻 EIDO overnight **{p1:+.2f}%** — waspadai gap down / tekanan jual asing")
    elif p1 >= threshold_pct:
        flags.append(f"🔺 EIDO overnight **{p1:+.2f}%** — potensi gap up / sentimen asing positif")

    # 2) Divergence vs IHSG regime
    ihsg_bull = ihsg_reg.get("above200") and ihsg_reg.get("above50")
    ihsg_bear = (not ihsg_reg.get("above200")) and (not ihsg_reg.get("above50"))
    eido_bull = eido.get("trend_count", 0) == 3
    eido_bear = eido.get("trend_count", 0) == 0
    if ihsg_bull and eido_bear:
        flags.append("⚠️ **Divergen**: IHSG uptrend tapi EIDO bearish — foreign sentimen melemah, waspadai koreksi")
    elif ihsg_bear and eido_bull:
        flags.append("💡 **Divergen positif**: IHSG masih lemah tapi EIDO sudah bullish — potensi reversal")

    return flags

def get_market_regime():
    """Deteksi kondisi pasar IHSG: Bull / Bear / Sideways / Koreksi."""
    try:
        with _yf_lock:
            df = _yf_retry(yf.download, "^JKSE", period="1y", interval="1d",
                           progress=False, auto_adjust=True, multi_level_index=False)
        if df.empty: return None
        df = _flatten_yf(df)
        close = df["Close"].squeeze()
        price   = _safe_float(close.iloc[-1])
        # Supplement harga terbaru dari get_price() — yf.download sering return
        # close hari sebelumnya. get_price() pakai Ticker.history() yang lebih akurat.
        _gp = get_price("IHSG")
        if _gp and _gp["price"] and not np.isnan(_gp["price"]):
            if np.isnan(price) or price == 0 or abs(_gp["price"] - price) > 1:
                price = _gp["price"]
        ema200  = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])
        ema50   = _safe_float(close.ewm(span=50,  adjust=False).mean().iloc[-1])
        adx_s, _, pdi_s, ndi_s = calc_adx(df)
        adx_v   = _safe_float(adx_s.iloc[-1])
        pdi_v   = _safe_float(pdi_s.iloc[-1])
        ndi_v   = _safe_float(ndi_s.iloc[-1])
        above200 = price > ema200
        above50  = price > ema50
        trending = adx_v > 20
        if above200 and above50 and trending and pdi_v > ndi_v:
            regime = "🟢 BULL MARKET"
            desc   = "Trend naik kuat. Fokus strategi BUY pada pullback ke EMA."
            color  = 0x00c853
        elif not above200 and not above50 and trending and ndi_v > pdi_v:
            regime = "🔴 BEAR MARKET"
            desc   = "Trend turun. Hindari BUY agresif. Prioritaskan cash/hedging."
            color  = 0xf44336
        elif above200 and not above50:
            regime = "🟠 KOREKSI DALAM UPTREND"
            desc   = "Uptrend jangka panjang masih intact, sedang koreksi. Waspadai."
            color  = 0xff9800
        elif not trending:
            regime = "🟡 SIDEWAYS / KONSOLIDASI"
            desc   = "ADX lemah — pasar konsolidasi. Sinyal teknikal rawan false signal."
            color  = 0xffc107
        else:
            regime = "🟡 MIXED"
            desc   = "Kondisi tidak jelas. Kurangi ukuran posisi, tunggu konfirmasi."
            color  = 0xffc107
        result = {
            "regime": regime, "desc": desc, "color": color,
            "ihsg": round(price, 2), "ema200": round(ema200, 2), "ema50": round(ema50, 2),
            "adx": round(adx_v, 2), "pdi": round(pdi_v, 2), "ndi": round(ndi_v, 2),
            "above200": above200, "above50": above50, "trending": trending,
        }
        # EIDO leading indicator (non-blocking — kalau gagal, regime tetap jalan)
        eido = get_eido_data()
        result["eido"] = eido
        result["eido_flags"] = _eido_ihsg_flags(result, eido) if eido else []
        return result
    except Exception as e:
        print(f"[REGIME] {e}"); return None

def calc_confluence_breakdown(r_data: dict, ichi: dict, srsi_k: float, srsi_d: float):
    """Return list of (label, passed) for the 12 confluence checks.
    Used both by calc_confluence (sum) and by signal_embed (checklist display)."""
    return [
        ("RSI < 50 (oversold zone)",      r_data["rsi"] < 50),
        ("MACD Hist > 0 (momentum bull)", r_data["macd_hist"] > 0),
        ("Harga > EMA200 (uptrend mayor)", r_data["price"] > r_data["ema200"]),
        ("Harga > EMA50 (uptrend menengah)", r_data["price"] > r_data["ema50"]),
        ("Supertrend BULL",               bool(r_data["st_bull"])),
        ("PSAR bullish",                  bool(r_data["psar_bull"])),
        ("CMF > 0 (uang masuk)",          r_data["cmf"] > 0),
        ("OBV konfirmasi tren",           bool(r_data["obv_confirm"])),
        ("ADX > 20 (trending)",           r_data["adx"] > 20),
        ("StochRSI K > D (cross bull)",   srsi_k > srsi_d),
        ("Harga di atas Cloud Ichimoku",  (ichi.get("above_cloud") is True) if ichi else False),
        ("Tenkan > Kijun (TK cross)",     (ichi.get("tk_bull") is True)     if ichi else False),
    ]

def calc_confluence(r_data: dict, ichi: dict, srsi_k: float, srsi_d: float) -> int:
    """Hitung jumlah indikator yang sepakat bullish (0–12)."""
    return sum(passed for _, passed in calc_confluence_breakdown(r_data, ichi, srsi_k, srsi_d))

# ── Breakout Alert State (reset harian) ──────────────────────────────────────
_SWING_ALERTED: dict = {}   # {code: {"date": str, "quality": int, "signal": str}}

# ── Persistent Cache — survive restart ────────────────────────────────────────
def _cache_file() -> Path:
    """Resolve cache.json path lazily — respects SIGNALBOT_DATA_DIR (test isolation)."""
    return data_dir() / "cache.json"

def _cache_load():
    """Load persistent cache dari file. Dipanggil saat startup."""
    global _SWING_ALERTED, _REGIME_CACHE
    try:
        cache_file = _cache_file()
        if not cache_file.exists():
            return
        with open(cache_file, "r") as f:
            data = _json.load(f)
        # Restore swing alerted — hanya data hari ini
        today = datetime.now(WIB).strftime("%Y-%m-%d")
        saved_alerted = data.get("swing_alerted", {})
        _SWING_ALERTED.update({
            k: v for k, v in saved_alerted.items()
            if v.get("date") == today
        })
        # Restore regime cache — hanya jika belum expired (30 menit)
        import time
        regime = data.get("regime_cache")
        if regime and (time.time() - regime.get("ts", 0)) < 1800:
            _REGIME_CACHE["regime"] = regime.get("regime")
            _REGIME_CACHE["data"]   = regime.get("data")
            _REGIME_CACHE["ts"]     = regime.get("ts", 0)
        print(f"[CACHE] Loaded: {len(_SWING_ALERTED)} alerted, regime={'yes' if _REGIME_CACHE.get('data') else 'no'}")
    except Exception as e:
        print(f"[CACHE] Load error: {e}")

def _cache_save():
    """Simpan cache ke file. Atomic write via temp + os.replace supaya
    SIGKILL/crash di tengah ga corrupt cache.json."""
    try:
        cache_file = _cache_file()
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "swing_alerted": _SWING_ALERTED,
            "regime_cache": {
                "regime": _REGIME_CACHE.get("regime"),
                "data":   _REGIME_CACHE.get("data"),
                "ts":     _REGIME_CACHE.get("ts", 0),
            },
            "saved_at": datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB"),
        }
        tmp = cache_file.with_suffix(cache_file.suffix + ".tmp")
        with open(tmp, "w") as f:
            _json.dump(data, f, indent=2, default=str)
        os.replace(tmp, cache_file)
    except Exception as e:
        print(f"[CACHE] Save error: {e}")
# ═══════════════════════════════════════════════════════════════════════════════
# ADAPTIVE WEIGHTS — bobot berubah sesuai regime IHSG
# ═══════════════════════════════════════════════════════════════════════════════
_REGIME_CACHE = {"regime": None, "data": None, "ts": 0}

def _get_cached_regime():
    """Return regime string dari cache (30 menit), atau panggil get_market_regime()."""
    import time
    now = time.time()
    if _REGIME_CACHE["data"] is not None and (now - _REGIME_CACHE["ts"]) < 1800:
        return _REGIME_CACHE["regime"]
    result = get_market_regime()
    regime_str = result["regime"] if result else ""
    _REGIME_CACHE["regime"] = regime_str
    _REGIME_CACHE["data"] = result
    _REGIME_CACHE["ts"] = now
    _cache_save()
    return regime_str

def _get_cached_regime_data():
    """Return full dict dari get_market_regime() (cached 30 menit)."""
    _get_cached_regime()  # pastikan cache terisi
    return _REGIME_CACHE["data"]

_DEFAULT_WEIGHTS = {
    "rsi":0.12,"macd":0.12,"bb":0.08,"ema":0.16,"volume":0.12,
    "mfi":0.06,"cmf":0.06,"supertrend":0.09,"psar":0.04,"stoch":0.04,
    "adx_filter":0.05,"srsi":0.03,"ichi":0.03,
}

def get_adaptive_weights(regime: str) -> dict:
    """Return weights yang disesuaikan dengan market regime IHSG."""
    w = _DEFAULT_WEIGHTS.copy()
    r = regime.upper()
    if "BULL" in r:
        # Trend-following lebih diandalkan saat bull
        w["ema"]        = 0.20  # naik dari 0.16
        w["supertrend"] = 0.11  # naik dari 0.09
        w["rsi"]        = 0.08  # turun dari 0.12
        w["bb"]         = 0.06  # turun dari 0.08
        w["stoch"]      = 0.03  # turun dari 0.04
        w["macd"]       = 0.14  # naik dari 0.12
        w["volume"]     = 0.10  # turun dari 0.12
        w["psar"]       = 0.05  # naik dari 0.04
    elif "SIDEWAYS" in r or "KONSOLIDASI" in r:
        # Mean-reversion lebih diandalkan saat sideways
        w["rsi"]        = 0.16  # naik dari 0.12
        w["stoch"]      = 0.08  # naik dari 0.04
        w["bb"]         = 0.12  # naik dari 0.08
        w["srsi"]       = 0.05  # naik dari 0.03
        w["ema"]        = 0.08  # turun dari 0.16
        w["supertrend"] = 0.05  # turun dari 0.09
        w["macd"]       = 0.10  # turun dari 0.12
        w["psar"]       = 0.03  # turun dari 0.04
        w["volume"]     = 0.10  # turun dari 0.12
    elif "BEAR" in r:
        # Trend-following ketat, semua bobot trend naik
        w["ema"]        = 0.20  # naik dari 0.16
        w["supertrend"] = 0.12  # naik dari 0.09
        w["macd"]       = 0.14  # naik dari 0.12
        w["psar"]       = 0.06  # naik dari 0.04
        w["rsi"]        = 0.08  # turun dari 0.12
        w["bb"]         = 0.05  # turun dari 0.08
        w["stoch"]      = 0.03  # turun dari 0.04
        w["volume"]     = 0.09  # turun dari 0.12
        w["mfi"]        = 0.04  # turun dari 0.06
        w["srsi"]       = 0.02  # turun dari 0.03
    # KOREKSI / MIXED → gunakan default
    return w
