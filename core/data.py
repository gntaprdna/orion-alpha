"""core.data — Data fetchers (yfinance, RSS news, macro data)

Fungsi pengambil data mentah dari sumber eksternal.
Dipakai oleh: indicators, signal, swing, fundamental, charts, journal.
"""
import logging
import time
import yfinance as yf
import pandas as pd
import numpy as np
import feedparser
from datetime import datetime, timedelta
from core.config import WIB, ALL_IDX_STOCKS

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# RESILIENCE — retry + backoff untuk yfinance calls
# ═══════════════════════════════════════════════════════════════════════════════
def _yf_retry(fn, *args, attempts: int = 3, backoff: float = 0.6, **kwargs):
    """Jalankan fn dengan retry + exponential backoff.
    Retry hanya pada exception (bukan empty result). Total wait ≤ ~2.4s."""
    last_err = None
    for i in range(attempts):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            last_err = e
            if i < attempts - 1:
                wait = backoff * (2 ** i)
                logger.warning(f"[yf-retry] {fn.__name__} attempt {i+1}/{attempts} gagal: {e}; retry in {wait:.1f}s")
                time.sleep(wait)
    logger.error(f"[yf-retry] {getattr(fn, '__name__', fn)} exhausted after {attempts}: {last_err}")
    raise last_err


# ═══════════════════════════════════════════════════════════════════════════════
# DATA FETCHER
# ═══════════════════════════════════════════════════════════════════════════════
def _safe_float(val):
    """Convert apapun dari pandas ke float — handle Series, ndarray, scalar."""
    if isinstance(val, pd.Series):
        return _safe_float(val.iloc[0]) if len(val) > 0 else 0.0
    if isinstance(val, np.ndarray):
        return float(val.flat[0]) if val.size > 0 else 0.0
    if isinstance(val, pd.DataFrame):
        return _safe_float(val.iloc[0, 0]) if val.size > 0 else 0.0
    return float(val)

def _flatten_yf(df):
    """Flatten yfinance MultiIndex columns & pastikan OHLCV = Series."""
    if df is None or df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    df = df.loc[:, ~df.columns.duplicated()]
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col in df.columns and isinstance(df[col], pd.DataFrame):
            df[col] = df[col].iloc[:, 0]
    return df

def get_df(code, period="1y", interval="1d"):
    try:
        ticker = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
        # yfinance tidak support "3y", convert ke start date
        if period == "3y":
            start = (datetime.now() - timedelta(days=3*365)).strftime("%Y-%m-%d")
            df = _yf_retry(yf.download, ticker, start=start,
                           interval=interval, progress=False, auto_adjust=True,
                           multi_level_index=False)
        else:
            df = _yf_retry(yf.download, ticker, period=period,
                           interval=interval, progress=False, auto_adjust=True,
                           multi_level_index=False)
        if df is None or df.empty: return None
        df = _flatten_yf(df)
        df.dropna(inplace=True)
        return df
    except Exception as e:
        logger.error(f"[get_df] {code}: {e}")
        return None

def get_price(code):
    ticker = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
    try:
        t = yf.Ticker(ticker)
        # yfinance quirk: period=5d bisa NaN hari terakhir, tapi period=1d OK
        # Gabungkan keduanya agar dapat prev_close (dari 5d) + harga terbaru (dari 1d)
        frames = []
        for p in ["5d", "1d"]:
            h = _yf_retry(t.history, period=p, interval="1d")
            if not h.empty:
                h = _flatten_yf(h)
                h = h.dropna(subset=["Close"])
                if not h.empty:
                    frames.append(h)
        if not frames: return None
        h = pd.concat(frames)
        h = h[~h.index.duplicated(keep='last')]
        h = h.sort_index()
        c0=_safe_float(h["Close"].iloc[-1]); c1=_safe_float(h["Close"].iloc[-2]) if len(h)>1 else c0
        chg=c0-c1
        vol_val = _safe_float(h["Volume"].iloc[-1]) if "Volume" in h.columns else 0
        return {"code":code.upper(),"price":c0,"prev":c1,"change":chg,
                "pct":chg/c1*100 if c1 else 0,"volume":int(vol_val)}
    except Exception as e:
        logger.error(f"[get_price] {code}: {e}")
        return None

def get_macro():
    """Ambil data makro: IHSG, USD/IDR, Gold, Oil"""
    data = {}
    tickers = {"IHSG": "^JKSE", "USDIDR": "USDIDR=X", "GOLD": "GC=F", "OIL": "BZ=F"}
    for k, t in tickers.items():
        try:
            ticker_obj = yf.Ticker(t)

            # Coba ambil harga real-time via fast_info dulu
            fi = ticker_obj.fast_info
            current = _safe_float(getattr(fi, "last_price", None))
            prev    = _safe_float(getattr(fi, "previous_close", None))

            # Fallback ke history kalau fast_info kosong
            if not current:
                h = _yf_retry(ticker_obj.history, period="5d", interval="1d")
                if h.empty:
                    data[k] = None
                    continue
                h = _flatten_yf(h)
                h = h.dropna(subset=["Close"])
                current = _safe_float(h["Close"].iloc[-1])
                prev    = _safe_float(h["Close"].iloc[-2]) if len(h) > 1 else current

            if not prev:
                prev = current

            data[k] = {
                "price":  current,
                "pct":    (current - prev) / prev * 100 if prev else 0,
                "change": current - prev,
            }
        except Exception as e:
            print(f"[MACRO] {k}: {e}")
            data[k] = None
    return data

# ── RSS Feed Sources ──────────────────────────────────────────────────────────
RSS_GLOBAL = [
    ("Reuters",         "https://feeds.reuters.com/reuters/businessNews"),
    ("Reuters Markets", "https://feeds.reuters.com/reuters/UKmarkets"),
    ("Investing.com",   "https://www.investing.com/rss/news.rss"),
]
RSS_INDONESIA = [
    ("CNBC Indonesia",  "https://www.cnbcindonesia.com/investment/rss"),
    ("Bisnis.com",      "https://feeds.bisnis.com/bsnews/feed/rss"),
    ("Kontan",          "https://investasi.kontan.co.id/rss/investasi"),
]


def _fetch_rss(url, publisher, keyword=None, max_items=5):
    """Parse satu RSS feed, opsional filter keyword di judul/summary."""
    try:
        feed = feedparser.parse(url)
        result = []
        for entry in feed.entries:
            title = (entry.get("title") or "").strip()
            link  = (entry.get("link")  or "").strip()
            if not title:
                continue
            if keyword:
                haystack = (title + " " + (entry.get("summary") or "")).upper()
                if keyword.upper() not in haystack:
                    continue
            result.append({"title": title, "publisher": publisher, "link": link})
            if len(result) >= max_items:
                break
        return result
    except Exception as e:
        print(f"[RSS] {publisher}: {e}")
        return []

def _parse_yf_news_item(item):
    content = item.get("content", {})
    if content:
        title = (content.get("title") or "").strip()
        publisher = ((content.get("provider") or {}).get("displayName") or "").strip()
        url_obj = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
        link = (url_obj.get("url") if isinstance(url_obj, dict) else "").strip()
    else:
        title = (item.get("title") or "").strip()
        publisher = (item.get("publisher") or "").strip()
        link = (item.get("link") or "").strip()
    return title, publisher, link

def get_global_news(max_items=5):
    """Ambil berita pasar global: yfinance (primary) + RSS global (supplement)."""
    seen, result = set(), []

    # 1. yfinance — S&P500, DJI, Nikkei
    for sym in ["^GSPC", "^DJI", "^N225"]:
        try:
            for item in (yf.Ticker(sym).news or []):
                title, publisher, link = _parse_yf_news_item(item)
                if title and title not in seen:
                    seen.add(title)
                    result.append({"title": title, "publisher": publisher, "link": link})
                if len(result) >= max_items:
                    return result
        except Exception as e:
            print(f"[NEWS-YF-GLOBAL] {sym}: {e}")

    # 2. RSS global — suplemen jika yfinance kurang
    for publisher, url in RSS_GLOBAL:
        for item in _fetch_rss(url, publisher, max_items=max_items):
            if item["title"] not in seen:
                seen.add(item["title"])
                result.append(item)
            if len(result) >= max_items:
                return result

    return result

def get_emiten_news(code, max_items=3):
    """Ambil berita emiten: yfinance (primary) + RSS Indonesia keyword search (supplement)."""
    seen, result = set(), []

    # 1. yfinance
    sym = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
    try:
        for item in (yf.Ticker(sym).news or [])[:max_items]:
            title, publisher, link = _parse_yf_news_item(item)
            if title and title not in seen:
                seen.add(title)
                result.append({"title": title, "publisher": publisher, "link": link})
    except Exception as e:
        print(f"[NEWS-YF-EMITEN] {code}: {e}")

    # 2. RSS Indonesia — cari keyword kode saham
    if len(result) < max_items:
        for publisher, url in RSS_INDONESIA:
            for item in _fetch_rss(url, publisher, keyword=code, max_items=max_items):
                if item["title"] not in seen:
                    seen.add(item["title"])
                    result.append(item)
                if len(result) >= max_items:
                    return result

    return result[:max_items]

def get_indonesia_news(max_items=5):
    """Ambil berita pasar modal Indonesia dari RSS lokal."""
    seen, result = set(), []
    for publisher, url in RSS_INDONESIA:
        for item in _fetch_rss(url, publisher, max_items=max_items):
            if item["title"] not in seen:
                seen.add(item["title"])
                result.append(item)
            if len(result) >= max_items:
                return result
    return result

def fmt_news(news_list):
    if not news_list:
        return "_Tidak ada berita tersedia_"
    lines = []
    for n in news_list:
        title = n["title"][:80] + ("…" if len(n["title"]) > 80 else "")
        pub = f" _({n['publisher']})_" if n.get("publisher") else ""
        if n.get("link"):
            lines.append(f"📰 [{title}]({n['link']}){pub}")
        else:
            lines.append(f"📰 {title}{pub}")
    return "\n".join(lines)


# ── Batch Pre-Filter untuk scan seluruh IDX (swing trading) ──────────────────
def idx_prefilter_bullish_volume(stock_list=None, period="3mo", vol_min=1.3):
    """Batch download & pre-filter swing trading: return list of codes yg lolos.
    Sangat cepat (~5-10 detik untuk 150+ saham) karena pakai yf.download batch.

    Filter longgar — hanya buang saham yang jelas tidak aktif:
    1. Volume ≥ 1.3x avg 20 hari (satu-satunya hard gate — ada minat beli)
    2. RSI 25-82 (buang extreme oversold/overbought saja)
    3. MACD histogram positif ATAU baru naik (momentum tidak turun)
    Note: EMA20 distance & price>EMA20 dihapus — setup breakout (Donchian,
    52W-High, VCP, Flat-Base) justru terjadi saat harga jauh di atas EMA20.
    """
    codes = stock_list or ALL_IDX_STOCKS
    jk_tickers = [f"{c}.JK" for c in codes]
    try:
        df = _yf_retry(yf.download, jk_tickers, period=period, interval="1d",
                       progress=False, auto_adjust=True,
                       group_by="ticker", threads=True, attempts=2)
    except Exception as e:
        logger.error(f"[IDX_PREFILTER] Download error after retry: {e}")
        return []

    hits = []
    for code in codes:
        tk = f"{code}.JK"
        try:
            close = df[(tk, "Close")].dropna()
            volume = df[(tk, "Volume")].dropna()
            if len(close) < 26:      # butuh minimal 26 bar untuk MACD
                continue
            price = float(close.iloc[-1])
            if price <= 0 or np.isnan(price):
                continue

            # ── EMA20 (untuk dist info saja, bukan filter) ──
            ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
            dist_ema20_pct = (price - ema20) / ema20 * 100

            # ── RSI(14) ──
            _d = close.diff()
            _g = _d.clip(lower=0)
            _l = (-_d).clip(upper=0)
            _ag = _g.ewm(com=13, min_periods=14).mean()
            _al = _l.ewm(com=13, min_periods=14).mean()
            _rs = _ag / _al.replace(0, np.nan)
            rsi = float((100 - (100 / (1 + _rs))).iloc[-1])

            # 1) RSI 25-82 — buang extreme saja
            if not (25 <= rsi <= 82):
                continue

            # ── Volume ──
            vol_now = float(volume.iloc[-1])
            vol_avg = float(volume.iloc[-20:].mean()) if len(volume) >= 20 else float(volume.mean())
            vol_ratio = round(vol_now / vol_avg, 2) if vol_avg > 0 else 0

            # 2) Volume ≥ threshold — satu-satunya hard gate
            if vol_ratio < vol_min:
                continue

            # ── MACD histogram ──
            ema12 = close.ewm(span=12, adjust=False).mean()
            ema26 = close.ewm(span=26, adjust=False).mean()
            macd_line = ema12 - ema26
            macd_signal = macd_line.ewm(span=9, adjust=False).mean()
            macd_hist = float((macd_line - macd_signal).iloc[-1])
            macd_hist_prev = float((macd_line - macd_signal).iloc[-2])

            # 3) MACD histogram positif ATAU baru naik
            macd_ok = macd_hist > 0 or (macd_hist > macd_hist_prev)
            if not macd_ok:
                continue

            # ── Lolos semua filter ──
            chg_1d = round((price / float(close.iloc[-2]) - 1) * 100, 2) if len(close) > 1 else 0
            hits.append({
                "code": code,
                "price": price,
                "vol_ratio": vol_ratio,
                "chg_1d": chg_1d,
                "rsi": round(rsi, 1),
                "dist_ema20": round(dist_ema20_pct, 1),
                "macd_hist": round(macd_hist, 2),
                "macd_rising": macd_hist > macd_hist_prev,
            })
        except Exception:
            continue

    # Sort: RSI terendah (paling banyak ruang naik) lalu volume tertinggi
    hits.sort(key=lambda x: (-x["vol_ratio"], x["rsi"]))
    return hits

