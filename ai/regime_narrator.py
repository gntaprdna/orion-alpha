"""ai.regime_narrator — Qwen 2.5 3B generator untuk interpretasi /regime IHSG.

Input: regime dict + IHSG signal dict + macro dict.
Output: 2-3 kalimat narasi actionable (plain text).

Design:
- Qwen 3B primary, graceful skip kalau Ollama offline (return "").
- TTL cache 10 menit — generation butuh 10-30 detik di CPU, ga feasible per-request.
  Data regime juga ga berubah cepat, cache fit natural.
- Plain text output, caller escape ke MarkdownV2 sendiri.
- Prompt tuned untuk 3B: short, explicit, structured JSON input, few-shot.
- Low temperature (0.4) supaya output konsisten dan ga melenceng.
"""
import json
import logging
import threading
import time

logger = logging.getLogger(__name__)

OLLAMA_MODEL = "qwen2.5:3b"
OLLAMA_HOST  = "http://localhost:11434"
CACHE_TTL    = 600  # 10 menit


# Simple TTL cache — key "regime_narrative" → (text, expire_at).
# Narasi regime konteks single-user (global market state), jadi 1 entry cukup.
_cache_lock = threading.Lock()
_cache: dict = {}  # key → (value, expire_at)

# Concurrency guard — avoid duplicate Qwen generation saat multiple /regime datang barengan.
# Ollama serialize request, jadi 5 user barengan = 5x 30s tanpa guard. Dengan guard: 1x.
# Setiap key punya threading.Event — concurrent caller wait Event sampai
# generator selesai, lalu baca dari cache (instead of returning empty string).
_inflight_lock = threading.Lock()
_inflight: dict[str, threading.Event] = {}

# Max wait untuk concurrent caller (detik). Generation typically 10-30s di CPU,
# kalau lebih dari ini berarti Ollama hang — return empty supaya user ga kelamaan.
_INFLIGHT_WAIT = 35.0


def _cache_get(key: str):
    with _cache_lock:
        entry = _cache.get(key)
        if entry is None:
            return None
        value, expire_at = entry
        if time.monotonic() > expire_at:
            del _cache[key]
            return None
        return value


def _cache_set(key: str, value: str):
    with _cache_lock:
        _cache[key] = (value, time.monotonic() + CACHE_TTL)


SYSTEM_PROMPT = """Kamu analis quant saham IDX yang lugas dan data-driven.

Tugas: tulis interpretasi market IHSG 2-3 kalimat singkat dalam Bahasa Indonesia, berdasarkan data JSON.

ATURAN:
- Plain text, no markdown/HTML, no bullet points
- Max 3 kalimat, total <= 280 karakter
- Referensi angka spesifik dari data (price, RSI, MACD hist, level EMA)
- Kalimat terakhir WAJIB actionable (wait/cash/focus-setup) - konkret, bukan basa-basi
- Jangan tambahin disclaimer "DYOR" atau sejenisnya (caller udah handle)
- Jangan tulis heading atau prefix "Interpretasi:" - langsung content
- Bahasa natural, mix istilah teknikal English yg umum (RSI, MACD, breakout, support)

CONTOH output (untuk referensi style):
"IHSG 7,378 bearish jangka pendek - price di bawah semua EMA dengan RSI 45. MACD masih bullish (hist +47) sinyal dead cat bounce berpotensi, tapi USDIDR menguat +0.75% jadi headwind. Prioritaskan cash, tunggu close konfirmasi di atas EMA20 sebelum ambil posisi swing baru."
"""


def _ollama_ready() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen(f"{OLLAMA_HOST}/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _build_context(regime: dict, sig: dict, macro: dict) -> dict:
    """Ekstrak field relevan dari dict-dict yang masuk jadi context compact buat Qwen."""
    ctx = {}

    # Regime
    if regime:
        ctx["regime"] = regime.get("regime", "?")
        ctx["regime_desc"] = (regime.get("desc") or "")[:100]

    # IHSG signal (TA)
    if sig:
        price = sig.get("price", 0) or 0
        ema20 = sig.get("ema20", 0) or 0
        ema50 = sig.get("ema50", 0) or 0
        ema200 = sig.get("ema200", 0) or 0
        ctx["ihsg"] = {
            "price": round(price, 0),
            "rsi": round(sig.get("rsi", 0) or 0, 1),
            "macd_hist": round(sig.get("macd_hist", 0) or 0, 1),
            "adx": round(sig.get("adx", 0) or 0, 1),
            "change_pct": round(sig.get("price_chg_pct", 0) or 0, 2),
            "ema_stack": (
                "price>ema20>ema50>ema200" if price > ema20 > ema50 > ema200 else
                "price>ema50>ema200" if price > ema50 > ema200 else
                "price>ema200" if price > ema200 else
                "price<ema20<ema50<ema200" if price < ema20 < ema50 < ema200 else
                "price<ema200" if price < ema200 else
                "mixed"
            ),
        }

    # Macro
    if macro:
        for k in ("USDIDR", "GOLD", "OIL"):
            d = macro.get(k)
            if d:
                ctx[k.lower()] = {"price": round(d.get("price", 0) or 0, 2),
                                  "change_pct": round(d.get("pct", 0) or 0, 2)}

    # EIDO flags kalau ada
    eido = regime.get("eido_flags") if regime else None
    if eido:
        ctx["eido_flags"] = eido[:2]

    return ctx


def get_cached_narrative(regime: dict, sig: dict, macro: dict) -> str:
    """Fast-path — return cached narrative kalau ada, else empty string.
    Tidak trigger Qwen generation. Dipakai caller yang ga mau block.
    """
    if not regime:
        return ""
    ctx = _build_context(regime, sig, macro)
    cache_key = str(hash(json.dumps(ctx, sort_keys=True, default=str)))
    return _cache_get(cache_key) or ""


def generate_regime_narrative(regime: dict, sig: dict, macro: dict) -> str:
    """Generate 2-3 kalimat interpretasi regime + IHSG TA + macro.

    Args:
        regime: dict dari cached_regime()
        sig:    dict dari cached_signal('IHSG') - boleh None
        macro:  dict dari cached_macro() - boleh None

    Returns:
        Plain text string (<=280 char). Empty string kalau Ollama offline/error.
        Caller escape ke MarkdownV2 sendiri.
    """
    if not regime:
        return ""

    # Cache key = hash dari context supaya auto-invalidate kalau data berubah substansial
    ctx = _build_context(regime, sig, macro)
    cache_key = str(hash(json.dumps(ctx, sort_keys=True, default=str)))
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    # Concurrency guard — kalau generation untuk key ini lagi jalan,
    # wait sampai first caller selesai lalu pakai cache-nya (bukan return empty).
    with _inflight_lock:
        existing = _inflight.get(cache_key)
        if existing is not None:
            event = existing
            owns = False
        else:
            event = threading.Event()
            _inflight[cache_key] = event
            owns = True

    if not owns:
        # Wait first caller; if first caller sukses, cache udah terisi.
        event.wait(timeout=_INFLIGHT_WAIT)
        return _cache_get(cache_key) or ""

    if not _ollama_ready():
        logger.info("[regime-narrator] Ollama offline, skip narrative")
        with _inflight_lock:
            _inflight.pop(cache_key, None)
        event.set()
        return ""

    try:
        user_prompt = (
            f"Data market IDX saat ini:\n\n"
            f"{json.dumps(ctx, ensure_ascii=False, indent=2)}\n\n"
            f"Tulis interpretasi 2-3 kalimat sekarang:"
        )

        import ollama as ol
        response = ol.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_prompt},
            ],
            options={"temperature": 0.4, "num_predict": 180, "top_p": 0.9},
        )
        text = (response.message.content or "").strip()

        # Strip common wrappers yang kadang muncul
        for wrap in ("```", '"""', "'''"):
            text = text.strip(wrap).strip()
        # Strip heading kalau model lupa aturan
        for prefix in ("Interpretasi:", "interpretasi:", "Analisis:", "Output:"):
            if text.startswith(prefix):
                text = text[len(prefix):].strip()

        # Hard cap 280 char — safety net kalau model verbose
        if len(text) > 280:
            text = text[:277].rstrip() + "..."

        if text:
            _cache_set(cache_key, text)
        return text
    except Exception as e:
        logger.warning(f"[regime-narrator] Qwen error: {e}")
        return ""
    finally:
        with _inflight_lock:
            _inflight.pop(cache_key, None)
        # Wake up any concurrent caller waiting on this key (sukses or fail).
        event.set()
