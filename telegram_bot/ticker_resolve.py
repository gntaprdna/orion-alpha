"""telegram_bot.ticker_resolve — Fuzzy ticker matching.

Saat user ketik kode salah/parsial (`/signal Bca`), kasih saran top-N ticker
yang mendekati daripada lempar error generic.

Universe lookup: union dari ALL_IDX_STOCKS + WATCHLIST_FLAT + WATCHLIST_BROADCAST.
Penting karena stocks yang ditambah ke broadcast universe (BIPI, BNBR, BULL,
BUVA, CDIA, FORE, INET, KOTA, MDIA, MINA, OASA, PADI, WIIM, dll) belum tentu
masuk ALL_IDX_STOCKS legacy. Tanpa union, fuzzy match return empty → user
dapat false "Kode tidak dikenal" walaupun stock-nya valid + di-track bot.

Strategy (pure stdlib, no rapidfuzz dep):
  1. Exact match → return [exact]
  2. Prefix match → ranked by length proximity
  3. Substring match
  4. Bigram-overlap fallback for typos (mis. BBCA vs BCAA)
"""
import re

from core.config import ALL_IDX_STOCKS, WATCHLIST_FLAT, WATCHLIST_BROADCAST

_ALL = sorted(set(ALL_IDX_STOCKS) | set(WATCHLIST_FLAT) | set(WATCHLIST_BROADCAST))

# IDX ticker format: 3-5 huruf alphanumeric uppercase (e.g. BBCA, GOTO, AADI,
# COIN, RAJA). Strict regex untuk avoid false positives dari user input typo.
# Number-only atau 1-2 huruf rare di IDX (bukan typical retail stock).
_IDX_TICKER_RE = re.compile(r'^[A-Z][A-Z0-9]{2,4}$')


def is_valid_ticker_format(query: str) -> bool:
    """True kalau query terlihat seperti IDX ticker valid (3-5 char, mulai
    huruf, alphanumeric uppercase).

    Dipakai untuk hybrid pass-through: kalau fuzzy match empty TAPI input
    format valid, handler bisa pass langsung ke yfinance (let yfinance
    validate). Mencegah block valid tickers yang tidak ada di whitelist
    (~640+ ticker IDX di luar 162 yang di-track project).
    """
    if not query:
        return False
    return bool(_IDX_TICKER_RE.match(query.upper().strip()))


def _bigrams(s: str) -> set[str]:
    return {s[i:i + 2] for i in range(len(s) - 1)} if len(s) >= 2 else {s}


def _bigram_overlap(a: str, b: str) -> float:
    ba, bb = _bigrams(a), _bigrams(b)
    if not ba or not bb:
        return 0.0
    return len(ba & bb) / max(len(ba), len(bb))


def fuzzy_match(query: str, limit: int = 4) -> list[str]:
    """Return up to `limit` ticker suggestions for a fuzzy/partial query.

    Caller should treat single exact-match return as auto-accept (skip prompt).
    """
    if not query:
        return []
    q = query.upper().strip()
    if q in _ALL:
        return [q]

    # Prefix matches (most likely intent for partial typing)
    prefix = sorted([c for c in _ALL if c.startswith(q)],
                    key=lambda c: (len(c), c))

    # Substring matches not in prefix list
    contains = sorted(
        [c for c in _ALL if q in c and c not in prefix],
        key=lambda c: (len(c), c),
    )

    out = prefix + contains
    if out:
        return out[:limit]

    # Bigram fallback for typos
    scored = []
    for c in _ALL:
        sc = _bigram_overlap(q, c)
        if sc >= 0.4:
            scored.append((sc, c))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [c for _, c in scored[:limit]]


def resolve_or_suggest(query: str) -> tuple[str | None, list[str]]:
    """Return (resolved_code, suggestions).

    - resolved_code is set ONLY when query is exact match → caller proceeds.
    - Otherwise caller should show suggestions to user.
    - Empty suggestions = no plausible candidate, ticker likely invalid.
    """
    matches = fuzzy_match(query, limit=4)
    if matches and matches[0] == query.upper().strip():
        return matches[0], []
    return None, matches
