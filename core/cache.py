"""core.cache — In-memory TTL cache untuk fungsi analisis berat.

Fungsi yang di-cache:
  - generate_signal(code)     → TTL 5 menit
  - get_market_regime()       → TTL 10 menit
  - get_macro()               → TTL 10 menit
  - get_fundamental(code)     → TTL 30 menit
  - run_backtest_json(code, period) → TTL 60 menit

Kenapa cache ini penting:
  - Setiap panggilan = 1 request yfinance (delay ~1-3 detik, kena rate limit kalau sering)
  - /scan 60 saham = 60 request — dengan cache, saham yang sudah pernah dianalisis
    dalam 5 menit terakhir tidak perlu re-fetch
  - /signal BBCA dari 10 user berbeda dalam 1 menit = 1 request (bukan 10)

Usage:
  from core.cache import cached_signal, cached_regime, cached_macro
  from core.cache import cached_fundamental, cached_backtest
  from core.cache import invalidate_signal, cache_stats
"""
import threading
import time
import logging

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════════
# Simple thread-safe TTL cache (tanpa library tambahan)
# ═══════════════════════════════════════════════════════════════════════════════
class TTLCache:
    """Thread-safe in-memory cache dengan TTL per entry."""

    def __init__(self, maxsize: int = 256, ttl: int = 300):
        self._store: dict = {}       # key → (value, expire_at)
        self._maxsize = maxsize
        self._ttl     = ttl
        self._lock    = threading.Lock()
        self._hits    = 0

    def get(self, key):
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            value, expire_at = entry
            if time.monotonic() > expire_at:
                del self._store[key]
                return None
            return value

    def set(self, key, value):
        with self._lock:
            # Evict expired entries kalau sudah penuh
            if len(self._store) >= self._maxsize:
                now = time.monotonic()
                expired = [k for k, (_, exp) in self._store.items() if now > exp]
                for k in expired:
                    del self._store[k]
                # Kalau masih penuh, hapus entry yang paling cepat expire (LRU approx)
                if len(self._store) >= self._maxsize:
                    oldest = min(self._store, key=lambda k: self._store[k][1])
                    del self._store[oldest]
            self._store[key] = (value, time.monotonic() + self._ttl)

    def delete(self, key):
        with self._lock:
            self._store.pop(key, None)

    def clear(self):
        with self._lock:
            self._store.clear()

    def size(self) -> int:
        with self._lock:
            return len(self._store)

    def hit_count(self) -> int:
        return self._hits

    def __repr__(self):
        return f"TTLCache(size={self.size()}/{self._maxsize}, ttl={self._ttl}s)"


# ═══════════════════════════════════════════════════════════════════════════════
# Cache instances
# ═══════════════════════════════════════════════════════════════════════════════
_signal_cache     = TTLCache(maxsize=200, ttl=300)   # 5 menit
_regime_cache     = TTLCache(maxsize=4,   ttl=600)   # 10 menit
_macro_cache      = TTLCache(maxsize=4,   ttl=600)   # 10 menit
_fundamental_cache = TTLCache(maxsize=100, ttl=1800) # 30 menit
_backtest_cache   = TTLCache(maxsize=50,  ttl=3600)  # 60 menit

# Stats
_stats = {"hits": 0, "misses": 0}
_stats_lock = threading.Lock()


def _hit():
    with _stats_lock:
        _stats["hits"] += 1


def _miss():
    with _stats_lock:
        _stats["misses"] += 1


# ═══════════════════════════════════════════════════════════════════════════════
# Cached wrappers
# ═══════════════════════════════════════════════════════════════════════════════
def cached_signal(code: str, target_date: str | None = None) -> dict | None:
    """generate_signal dengan cache 5 menit."""
    from core.signal_engine import generate_signal
    key = f"{code.upper()}_{target_date}" if target_date else code.upper()
    result = _signal_cache.get(key)
    if result is not None:
        _hit()
        logger.debug(f"[CACHE] signal HIT: {key}")
        return result
    _miss()
    result = generate_signal(code.upper(), target_date=target_date)
    if result is not None:
        _signal_cache.set(key, result)
    return result


def cached_regime() -> dict | None:
    """get_market_regime dengan cache 10 menit."""
    from core.market import get_market_regime
    key = "regime"
    result = _regime_cache.get(key)
    if result is not None:
        _hit()
        logger.debug("[CACHE] regime HIT")
        return result
    _miss()
    result = get_market_regime()
    if result is not None:
        _regime_cache.set(key, result)
    return result


def cached_macro() -> dict | None:
    """get_macro dengan cache 10 menit."""
    from core.data import get_macro
    key = "macro"
    result = _macro_cache.get(key)
    if result is not None:
        _hit()
        logger.debug("[CACHE] macro HIT")
        return result
    _miss()
    result = get_macro()
    if result is not None:
        _macro_cache.set(key, result)
    return result


def cached_fundamental(code: str) -> dict | None:
    """get_fundamental dengan cache 30 menit."""
    from core.fundamental import get_fundamental
    key = code.upper()
    result = _fundamental_cache.get(key)
    if result is not None:
        _hit()
        logger.debug(f"[CACHE] fundamental HIT: {key}")
        return result
    _miss()
    result = get_fundamental(key)
    if result is not None:
        _fundamental_cache.set(key, result)
    return result


def cached_backtest(code: str, period: str = "2y") -> dict | None:
    """run_backtest_json dengan cache 60 menit."""
    from core.backtest import run_backtest_json
    key = f"{code.upper()}:{period}"
    result = _backtest_cache.get(key)
    if result is not None:
        _hit()
        logger.debug(f"[CACHE] backtest HIT: {key}")
        return result
    _miss()
    result = run_backtest_json(code.upper(), period)
    if result is not None:
        _backtest_cache.set(key, result)
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# Invalidation helpers
# ═══════════════════════════════════════════════════════════════════════════════
def invalidate_signal(code: str = None):
    """Hapus cache signal. Tanpa argumen = hapus semua."""
    if code:
        _signal_cache.delete(code.upper())
    else:
        _signal_cache.clear()


def invalidate_all():
    """Hapus semua cache (untuk force refresh)."""
    _signal_cache.clear()
    _regime_cache.clear()
    _macro_cache.clear()
    _fundamental_cache.clear()
    _backtest_cache.clear()


# ═══════════════════════════════════════════════════════════════════════════════
# Monitoring
# ═══════════════════════════════════════════════════════════════════════════════
def cache_stats() -> dict:
    """Return cache hit/miss stats dan ukuran masing-masing cache.

    Berisi 2 layer:
      - Orchestrator-level (signal/regime/macro/fundamental/backtest)
      - Data-level (df/price — yfinance fetch dedup)
    """
    with _stats_lock:
        hits   = _stats["hits"]
        misses = _stats["misses"]
    total     = hits + misses
    hit_rate  = round(hits / total * 100, 1) if total else 0
    result = {
        "hits":        hits,
        "misses":      misses,
        "hit_rate_pct": hit_rate,
        "signal":      _signal_cache.size(),
        "regime":      _regime_cache.size(),
        "macro":       _macro_cache.size(),
        "fundamental": _fundamental_cache.size(),
        "backtest":    _backtest_cache.size(),
    }
    # Data-layer cache stats — hindari hard-fail kalau data.py belum import
    try:
        from core.data import get_data_cache_stats
        data = get_data_cache_stats()
        result["data_df_hits"]      = data["df_hits"]
        result["data_df_miss"]      = data["df_miss"]
        result["data_df_hit_rate"]  = data["df_hit_rate"]
        result["data_df_size"]      = data["df_size"]
        result["data_price_hits"]   = data["price_hits"]
        result["data_price_miss"]   = data["price_miss"]
        result["data_price_hit_rate"] = data["price_hit_rate"]
        result["data_price_size"]   = data["price_size"]
    except Exception:
        pass
    return result
