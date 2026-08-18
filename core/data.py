"""core.data — Data fetchers (yfinance, RSS news, macro data)

Fungsi pengambil data mentah dari sumber eksternal.
Dipakai oleh: indicators, signal, swing, fundamental, charts, journal.
"""
import logging
import threading
import time
import yfinance as yf
from . import yf_proxy  # routes Yahoo via Cloudflare Worker (no-op unless YF_PROXY_BASE set)
import pandas as pd
import numpy as np
import feedparser
from datetime import datetime, timedelta
from core.config import WIB, ALL_IDX_STOCKS

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# THREAD SAFETY — yfinance internal state ga thread-safe.
# Concurrent calls (e.g. dashboard /api/scan dengan asyncio.gather) trigger
# "dictionary changed size during iteration" race + indicator values bocor antar
# stocks (1 stock's EMA muncul di semua stock lain).
# Solusi: serialize semua yfinance fetch via global lock. Indicator calc dan
# signal engine tetap thread-safe di luar lock.
# ═══════════════════════════════════════════════════════════════════════════════
_yf_lock = threading.Lock()


# ═══════════════════════════════════════════════════════════════════════════════
# DATA-LAYER TTL CACHE — wrap get_df + get_price to dedup concurrent yfinance hits
#
# Kenapa di sini (bukan cuma di core/cache.py): get_df/get_price = bottom of
# call tree. cached_signal/cached_swing dst. semua eventually call get_df —
# kalau cache di orchestrator level saja, /signal BBCA + /swing BBCA = 2 cache
# misses + 2 yfinance hit. Cache di get_df → 1 hit. Saves 5-10× yfinance calls.
# ═══════════════════════════════════════════════════════════════════════════════
_df_cache: dict[tuple[str, str, str], tuple[float, "pd.DataFrame"]] = {}
_price_cache: dict[str, tuple[float, dict]] = {}
_cache_lock = threading.Lock()

DF_CACHE_TTL    = 60     # seconds — daily data, dedup concurrent reads
PRICE_CACHE_TTL = 30     # seconds — slightly fresher for /price
DF_CACHE_MAX    = 400    # ~80 stocks × 5 period combos
PRICE_CACHE_MAX = 200

_data_cache_stats = {
    "df_hits":    0, "df_miss":    0,
    "price_hits": 0, "price_miss": 0,
}


def _cache_get(cache, key, ttl):
    """Get cached entry or None if miss/expired. Caller holds _cache_lock."""
    entry = cache.get(key)
    if entry is None:
        return None
    ts, val = entry
    if time.time() - ts > ttl:
        cache.pop(key, None)
        return None
    return val


def _cache_set(cache, key, value, max_size):
    """Set cached entry, evict oldest 25% when full. Caller holds _cache_lock."""
    cache[key] = (time.time(), value)
    if len(cache) > max_size:
        items = sorted(cache.items(), key=lambda kv: kv[1][0])
        drop_n = len(items) - int(max_size * 0.75)
        for k, _ in items[:drop_n]:
            cache.pop(k, None)


def get_data_cache_stats() -> dict:
    """Hit/miss counts + sizes untuk /cachestats display."""
    with _cache_lock:
        s = dict(_data_cache_stats)
        s["df_size"]    = len(_df_cache)
        s["price_size"] = len(_price_cache)
    df_total    = s["df_hits"]    + s["df_miss"]
    price_total = s["price_hits"] + s["price_miss"]
    s["df_hit_rate"]    = round(s["df_hits"]    / df_total    * 100, 1) if df_total    else 0.0
    s["price_hit_rate"] = round(s["price_hits"] / price_total * 100, 1) if price_total else 0.0
    return s


def clear_data_cache():
    """Force-clear data-layer cache. Untuk debugging atau market open reset."""
    with _cache_lock:
        _df_cache.clear()
        _price_cache.clear()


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


def get_idx_tick_size(price: float) -> int:
    """Mengembalikan ukuran fraksi harga BEI/IDX (tick size) berdasarkan rentang harga.

    Aturan Fraksi Harga BEI:
    - < Rp 200            : Rp 1
    - Rp 200 – < Rp 500   : Rp 2
    - Rp 500 – < Rp 2.000 : Rp 5
    - Rp 2.000 – < Rp 5.000: Rp 10
    - ≥ Rp 5.000          : Rp 25
    """
    p = float(price) if price is not None else 0.0
    if p < 200:
        return 1
    elif p < 500:
        return 2
    elif p < 2000:
        return 5
    elif p < 5000:
        return 10
    else:
        return 25


def round_idx_tick(price: float | None, mode: str = "round") -> float | None:
    """Membulatkan harga sesuai fraksi resmi BEI/IDX.

    Args:
        price: Nilai harga yang akan dibulatkan.
        mode:
          - 'round': pembulatan terdekat (default).
          - 'floor': pembulatan ke bawah (misal untuk SL atau batas bawah entry).
          - 'ceil': pembulatan ke atas (misal untuk TP atau batas atas entry).

    Returns:
        Harga yang disesuaikan dengan fraksi harga BEI.
    """
    if price is None or (isinstance(price, float) and np.isnan(price)) or price <= 0:
        return price
    import math
    tick = get_idx_tick_size(price)
    if mode == "floor":
        return float(math.floor(price / tick) * tick)
    elif mode == "ceil":
        return float(math.ceil(price / tick) * tick)
    else:
        return float(round(price / tick) * tick)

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

def _patch_ihsg_last_candle(df: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Workaround yfinance: ^JKSE history endpoint lag ~1 hari trading.
    Hari terakhir ada di Ticker.fast_info tapi belum di history series.

    Logic:
      - Cek fast_info.previous_close: kalau == df.last.Close, berarti
        fast_info.last_price merepresentasikan candle SELANJUTNYA setelah
        df.last_date → append.
      - Target date = next trading day setelah df.last_date (skip Sat/Sun).
      - Volume = rolling avg 20 hari (^JKSE ga report volume index di fast_info,
        pakai avg supaya vol_ratio≈1.0 neutral, OBV/CMF/MFI ga skewed).

    Defensive — kalau fast_info error/mismatch, return df as-is.
    """
    if interval != "1d" or df is None or df.empty:
        return df
    try:
        with _yf_lock:
            fi = yf.Ticker("^JKSE").fast_info
        last_price = _safe_float(getattr(fi, "last_price", None))
        day_open   = _safe_float(getattr(fi, "open", None))
        day_high   = _safe_float(getattr(fi, "day_high", None))
        day_low    = _safe_float(getattr(fi, "day_low", None))
        prev_close = _safe_float(getattr(fi, "previous_close", None))
        if not (last_price and day_open and day_high and day_low and prev_close):
            return df

        # Sanity: harga fast_info harus dalam range day_low..day_high
        if not (day_low <= last_price <= day_high):
            return df

        # Verify fast_info.previous_close match df.last.Close.
        # Kalau ga match, fast_info dan df desync → ga safe append.
        df_last_close = _safe_float(df["Close"].iloc[-1])
        if abs(prev_close - df_last_close) > max(1.0, df_last_close * 0.001):
            return df

        # Target date = next trading day setelah df.last_date
        last_idx = df.index[-1]
        last_date = last_idx.date() if hasattr(last_idx, "date") else last_idx
        target = last_date + timedelta(days=1)
        while target.weekday() >= 5:  # skip Sat/Sun
            target += timedelta(days=1)

        # Volume proxy: rolling avg 20 hari supaya vol_ratio≈1.0 (neutral)
        # dan indikator volume-based (OBV/CMF/MFI) ga distorted.
        vol_proxy = int(df["Volume"].tail(20).mean()) if "Volume" in df.columns else 0

        # Construct candle baru — index timezone-naive sama kayak history df
        new_idx = pd.Timestamp(target)
        new_row = pd.DataFrame(
            {"Open": [day_open], "High": [day_high], "Low": [day_low],
             "Close": [last_price], "Volume": [vol_proxy]},
            index=[new_idx],
        )
        for col in df.columns:
            if col not in new_row.columns:
                new_row[col] = 0
        new_row = new_row[df.columns]
        df = pd.concat([df, new_row])
        return df
    except Exception as e:
        logger.warning(f"[ihsg-patch] gagal append last candle: {e}")
        return df


def get_df(code, period="1y", interval="1d"):
    # Cache check — return copy supaya caller bisa mutate freely tanpa
    # ngerusak cached value.
    cache_key = (code.upper(), period, interval)
    with _cache_lock:
        cached = _cache_get(_df_cache, cache_key, DF_CACHE_TTL)
        if cached is not None:
            _data_cache_stats["df_hits"] += 1
        else:
            _data_cache_stats["df_miss"] += 1
    if cached is not None:
        return cached.copy()

    is_ihsg = code.upper() in ("IHSG", "^JKSE")
    ticker = "^JKSE" if is_ihsg else f"{code.upper()}.JK"
    try:
        # Serialize yfinance fetch — library ga thread-safe, concurrent calls
        # trigger "dict changed size" race + data bocor antar stocks.
        with _yf_lock:
            if period == "3y":
                # yfinance tidak support "3y", convert ke start date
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
        if is_ihsg:
            df = _patch_ihsg_last_candle(df, interval)
        # Cache the populated df. Cache stores reference, get_df returns
        # .copy() pada hit — aman dari mutation downstream.
        if df is not None and not df.empty:
            with _cache_lock:
                _cache_set(_df_cache, cache_key, df, DF_CACHE_MAX)
        return df
    except Exception as e:
        logger.error(f"[get_df] {code}: {e}")
        return None

def get_price(code):
    # Cache check — dict immutable enough, return shallow copy supaya
    # caller mutation ga kontaminasi cache.
    cache_key = code.upper()
    with _cache_lock:
        cached = _cache_get(_price_cache, cache_key, PRICE_CACHE_TTL)
        if cached is not None:
            _data_cache_stats["price_hits"] += 1
        else:
            _data_cache_stats["price_miss"] += 1
    if cached is not None:
        return dict(cached)

    ticker = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
    try:
        with _yf_lock:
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
        result = {"code":code.upper(),"price":c0,"prev":c1,"change":chg,
                "pct":chg/c1*100 if c1 else 0,"volume":int(vol_val)}
        with _cache_lock:
            _cache_set(_price_cache, cache_key, result, PRICE_CACHE_MAX)
        return result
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

            # Coba ambil harga real-time via fast_info dulu — wrap di _yf_retry
            # supaya transient network blip ga langsung jatuh ke fallback yg
            # jauh lebih lambat (download 5d history).
            try:
                fi = _yf_retry(lambda: ticker_obj.fast_info, attempts=2, backoff=0.4)
            except Exception:
                fi = None
            current = _safe_float(getattr(fi, "last_price", None)) if fi else 0.0
            prev    = _safe_float(getattr(fi, "previous_close", None)) if fi else 0.0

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
    # All URLs verified working via feedparser (cek `scripts/verify_rss.py`
    # kalau ada — atau test ad-hoc: feedparser.parse(url).entries length).
    # Dead URLs (CNBC investment/rss lama, Bisnis.com semua variant, Kontan
    # investasi/investasi lama) udah di-replace dengan URL baru di bawah.
    ("CNBC Indonesia",  "https://www.cnbcindonesia.com/market/rss"),     # 100+ entries
    ("Kontan",          "https://investasi.kontan.co.id/rss"),           # 25 entries
    ("Detik Finance",   "https://finance.detik.com/rss"),                # 100 entries
    ("Tempo Bisnis",    "https://rss.tempo.co/bisnis"),                  # 50 entries
    ("IDX Channel",     "https://www.idxchannel.com/rss"),               # 10 entries
    ("Antara Ekonomi",  "https://www.antaranews.com/rss/ekonomi.xml"),   # 20 entries
]


def _fetch_rss(url, publisher, keyword=None, keywords=None, max_items=5):
    """Parse satu RSS feed, opsional filter keyword di judul/summary.

    Args:
        url: RSS URL
        publisher: nama publisher untuk attribution
        keyword: single keyword (legacy, backward compat)
        keywords: list of keywords (any match wins — untuk alias matching
                  per ticker, e.g. ["BBCA", "Bank BCA", "Bank Central Asia"])
        max_items: max berita yang di-return
    """
    # Merge legacy keyword param into keywords list
    if keyword and not keywords:
        keywords = [keyword]
    keywords_upper = [k.upper().strip() for k in (keywords or []) if k and k.strip()]

    try:
        feed = feedparser.parse(url)
        result = []
        for entry in feed.entries:
            title = (entry.get("title") or "").strip()
            link  = (entry.get("link")  or "").strip()
            if not title:
                continue
            if keywords_upper:
                haystack = (title + " " + (entry.get("summary") or "")).upper()
                if not any(k in haystack for k in keywords_upper):
                    continue
            result.append({"title": title, "publisher": publisher, "link": link})
            if len(result) >= max_items:
                break
        return result
    except Exception as e:
        print(f"[RSS] {publisher}: {e}")
        return []


# ── Stock alias cache — auto-derive company names dari yfinance ─────────────
import functools


# Manual short brand aliases untuk top IDX stocks. yfinance Ticker.info kasih
# full legal name (e.g. "Bank Central Asia Tbk") tapi news RSS biasanya pakai
# brand short ("BCA"). Hand-curated supaya recall tinggi tanpa false positive
# yang akan terjadi kalau heuristic extract first-word.
_KNOWN_SHORT_ALIASES: dict[str, list[str]] = {
    # Banking
    "BBCA": ["BCA"],
    "BBRI": ["BRI", "Bank Rakyat"],
    "BMRI": ["Mandiri", "Bank Mandiri"],
    "BBNI": ["BNI", "Bank Negara Indonesia"],
    "BNGA": ["CIMB", "CIMB Niaga"],
    "BBTN": ["BTN", "Bank Tabungan Negara"],
    # Telco
    "TLKM": ["Telkom", "Telkomsel"],
    "EXCL": ["XL", "XL Axiata"],
    "ISAT": ["Indosat", "Ooredoo"],
    # Consumer / Conglomerate
    "ASII": ["Astra"],
    "UNVR": ["Unilever"],
    "ICBP": ["Indofood CBP"],
    "INDF": ["Indofood"],
    "GGRM": ["Gudang Garam"],
    "HMSP": ["HM Sampoerna", "Sampoerna"],
    "MYOR": ["Mayora"],
    "KLBF": ["Kalbe", "Kalbe Farma"],
    # Energy / Mining
    "ADRO": ["Adaro"],
    "PTBA": ["Bukit Asam"],
    "ITMG": ["Indo Tambangraya"],
    "ANTM": ["Antam", "Aneka Tambang"],
    "INCO": ["Vale", "Vale Indonesia"],
    "MEDC": ["Medco"],
    "PGAS": ["PGN", "Perusahaan Gas Negara"],
    "BREN": ["Barito Renewables", "Barito"],
    "AMMN": ["Amman Mineral", "Amman"],
    "BUMI": ["Bumi Resources", "Bumi"],
    # Tech / E-commerce
    "GOTO": ["GoTo", "Gojek", "Tokopedia"],
    "EMTK": ["Emtek"],
    "BUKA": ["Bukalapak"],
    # Infra / Property
    "JSMR": ["Jasa Marga"],
    "WIKA": ["Wijaya Karya"],
    "WSKT": ["Waskita Karya", "Waskita"],
    "PTPP": ["PP", "PP Properti"],
    "BSDE": ["BSD", "Bumi Serpong Damai"],
    "CTRA": ["Ciputra"],
    # Retail / Other
    "ACES": ["Ace Hardware"],
    "MAPI": ["Mitra Adiperkasa"],
    "ERAA": ["Erajaya"],
    "RAJA": ["Rukun Raharja"],
    "CUAN": ["Petrindo Jaya Kreasi"],
}


@functools.lru_cache(maxsize=300)
def _get_stock_aliases(code: str) -> tuple[str, ...]:
    """Return search aliases untuk stock — ticker + brand + company names.

    Sources urut prioritas:
      1. Ticker code itself (always)
      2. Manual short brand aliases dari _KNOWN_SHORT_ALIASES (kalau ada)
      3. shortName + longName dari yfinance Ticker.info + cleaned versions

    News RSS biasanya pakai brand short ("BCA") bukan legal name ("Bank
    Central Asia Tbk") atau ticker ("BBCA"). Manual aliases lebih reliable
    untuk recall tinggi.

    Cached lru_cache (max 300 stocks) — yfinance .info call cuma 1x per code
    per process lifetime. Re-fetch saat bot restart.
    """
    code = code.upper().strip()
    aliases: list[str] = [code]

    # 1. Manual short brand aliases (high-quality, hand-curated)
    for alias in _KNOWN_SHORT_ALIASES.get(code, []):
        if alias not in aliases:
            aliases.append(alias)

    # 2. yfinance legal names (auto, lower priority — kadang ga match news style)
    try:
        with _yf_lock:
            info = yf.Ticker(f"{code}.JK").info or {}
    except Exception:
        return tuple(aliases)

    for key in ("shortName", "longName"):
        name = (info.get(key) or "").strip()
        if not name or name in aliases:
            continue
        aliases.append(name)
        # Cleaned version (strip common suffixes/prefixes umum di IDX listings)
        cleaned = name
        for suffix in (" Tbk", " Tbk.", " (Persero) Tbk", " (Persero) Tbk."):
            cleaned = cleaned.replace(suffix, "")
        cleaned = cleaned.replace("PT ", "").strip()
        if cleaned and cleaned not in aliases:
            aliases.append(cleaned)

    return tuple(aliases)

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
    """Ambil berita emiten: yfinance (primary) + RSS Indonesia keyword search (supplement).

    RSS search pakai stock aliases dari yfinance Ticker.info — e.g. BBCA
    cari mention "BBCA", "Bank BCA", "Bank Central Asia". News RSS biasanya
    ga tulis ticker code mentah, jadi alias matching critical untuk recall.
    """
    seen, result = set(), []

    # 1. yfinance ticker.news
    sym = "^JKSE" if code.upper() in ("IHSG","^JKSE") else f"{code.upper()}.JK"
    try:
        for item in (yf.Ticker(sym).news or [])[:max_items]:
            title, publisher, link = _parse_yf_news_item(item)
            if title and title not in seen:
                seen.add(title)
                result.append({"title": title, "publisher": publisher, "link": link})
    except Exception as e:
        print(f"[NEWS-YF-EMITEN] {code}: {e}")

    # 2. RSS Indonesia — cari aliases (ticker + company names)
    if len(result) < max_items:
        aliases = list(_get_stock_aliases(code))
        for publisher, url in RSS_INDONESIA:
            for item in _fetch_rss(url, publisher, keywords=aliases, max_items=max_items):
                if item["title"] not in seen:
                    seen.add(item["title"])
                    result.append(item)
                if len(result) >= max_items:
                    return result

    return result[:max_items]

def get_indonesia_news(max_items=5):
    """Ambil berita pasar modal Indonesia dari RSS lokal.

    Distribute fair across sources — cap per-source supaya output diverse.
    Kalau salah satu source return 0 (dead RSS feed), naturally fallback ke
    source berikutnya.
    """
    seen, result = set(), []
    n_sources = len(RSS_INDONESIA) or 1
    # Per-source cap — min 2 per source supaya tetap fetch konten relevant,
    # max ceiling supaya diverse di output yang dirilis ke caller
    per_source_cap = max(2, (max_items // n_sources) + 1)
    for publisher, url in RSS_INDONESIA:
        for item in _fetch_rss(url, publisher, max_items=per_source_cap):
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

