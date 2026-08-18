"""api_server.py — Orion Alpha Public API

Endpoint untuk ORIS Agent (dan integrasi eksternal lain).
Jalankan standalone: python api_server.py
Atau dijalankan bersama run_all.py (otomatis).

Endpoints:
  GET /health              → health check
  GET /api/swing?code=BBCA → swing setup analysis

Production deploy:
  - WAJIB set ORIS_API_KEY di env (server fail-closed kalau kosong di prod)
  - Set FLASK_ENV=development cuma untuk local dev (skip auth)
  - Pakai gunicorn untuk serving prod, jangan app.run() (Flask dev server).
"""
import os
import re
import sys
import time
import logging
from collections import defaultdict, deque
from pathlib import Path
from functools import wraps
from threading import Lock

from flask import Flask, jsonify, request

# Tambahkan root ke path supaya core/ bisa di-import
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from core.swing import analyze_swing, detect_swing_setup, build_swing_signal
from core.signal_engine import generate_signal
from core.data import get_df, _safe_float
from core.indicators import calc_adx, find_sr_levels, calc_rsi, calc_macd
from core.market import get_market_regime

logging.basicConfig(
    format="%(asctime)s [API] %(levelname)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024  # 16 KB — ga ada body besar di sini

# ── Environment detection ────────────────────────────────────────────────────
_FLASK_ENV = os.getenv("FLASK_ENV", "production").strip().lower()
_IS_DEV = _FLASK_ENV in ("development", "dev", "local")

# ── API Key auth ──────────────────────────────────────────────────────────────
API_KEY = os.getenv("ORIS_API_KEY", "").strip()

if not API_KEY and not _IS_DEV:
    # Fail-closed: jangan boot kalau prod tanpa key. Lebih baik crash visible
    # daripada silent open endpoint.
    logger.error(
        "ORIS_API_KEY belum di-set dan FLASK_ENV != 'development'. "
        "Set ORIS_API_KEY (openssl rand -hex 32) atau FLASK_ENV=development."
    )
    raise SystemExit(1)


def require_api_key(f):
    """Decorator: validasi X-API-Key header. Skip auth hanya kalau FLASK_ENV=development."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if _IS_DEV and not API_KEY:
            return f(*args, **kwargs)
        key = (request.headers.get("X-API-Key") or "").strip()
        # Constant-time-ish compare (str eq is fine for short tokens, but be explicit)
        if not key or key != API_KEY:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


# ── CORS — restrict ke allowed origins (set ORIS_CORS_ORIGINS=https://a,https://b) ──
_CORS_ORIGINS = {
    o.strip() for o in os.getenv("ORIS_CORS_ORIGINS", "").split(",") if o.strip()
}


@app.after_request
def _apply_cors(resp):
    origin = request.headers.get("Origin", "")
    if origin and origin in _CORS_ORIGINS:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Vary"] = "Origin"
        resp.headers["Access-Control-Allow-Headers"] = "X-API-Key, Content-Type"
        resp.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return resp


# ── Rate limiting — simple in-memory sliding window per IP ───────────────────
_RATE_LIMIT_PER_MIN = int(os.getenv("ORIS_RATE_LIMIT_PER_MIN", "30"))
_rate_lock = Lock()
_rate_buckets: dict[str, deque] = defaultdict(deque)


def _rate_limit_check(ip: str) -> bool:
    """Return True kalau di bawah limit. Sliding window 60 detik."""
    now = time.monotonic()
    cutoff = now - 60.0
    with _rate_lock:
        bucket = _rate_buckets[ip]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= _RATE_LIMIT_PER_MIN:
            return False
        bucket.append(now)
        return True


# ── Input validation ─────────────────────────────────────────────────────────
_CODE_RE = re.compile(r"^[A-Z0-9]{2,8}$")


def _valid_code(raw: str) -> str | None:
    """Sanitize stock code. Return uppercase code atau None kalau invalid."""
    code = (raw or "").upper().strip()
    return code if _CODE_RE.match(code) else None


# ── Helpers ───────────────────────────────────────────────────────────────────
def _serialize_checklist(checklist):
    """Convert checklist tuples [(label, passed, detail), ...] ke list of dicts."""
    result = []
    for item in (checklist or []):
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            result.append({
                "label":  str(item[0]),
                "passed": bool(item[1]),
                "detail": str(item[2]) if len(item) > 2 else "",
            })
    return result


# ── Routes ────────────────────────────────────────────────────────────────────
@app.route("/")
def root():
    return jsonify({"status": "ok", "service": "Orion Alpha + ORIS API"}), 200


@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "Orion Alpha API"}), 200


@app.before_request
def _enforce_rate_limit():
    # Health-check ga di-throttle supaya monitoring tetap mulus.
    if request.path in ("/", "/health"):
        return None
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "0.0.0.0").split(",")[0].strip()
    if not _rate_limit_check(ip):
        return jsonify({"error": "Rate limit exceeded"}), 429
    return None


@app.route("/api/swing")
@require_api_key
def api_swing():
    """
    GET /api/swing?code=BBCA

    Return swing setup terbaik untuk saham IDX.
    Response JSON:
    {
      "code": "BBCA",
      "price": 8200,
      "found": true,
      "setup": {
        "setup_type": "Pullback-Uptrend",
        "setup_name": "Pullback in Uptrend",
        "direction": "bullish",
        "quality": 87,
        "entry": 8200,
        "sl": 7950,
        "tp1": 8600,
        "tp2": 9000,
        "rr": "2.15",
        "holding_days": [5, 15],
        "checklist": [...],
        "label": "🟢 STRONG BUY"
      },
      "error": null
    }
    """
    code = _valid_code(request.args.get("code", ""))
    if not code:
        return jsonify({
            "error": "Parameter 'code' invalid. Format: 2-8 huruf/angka, contoh BBCA."
        }), 400

    logger.info(f"[/api/swing] Request: {code}")

    try:
        # ── Ambil data df (6 bulan harian) ───────────────────────────────
        df = get_df(code, "6mo", "1d")
        if df is None or len(df) < 60:
            return jsonify({
                "code": code, "found": False,
                "error": f"Data tidak cukup untuk {code}. Cek kode saham.",
            }), 200

        close = df["Close"].squeeze()
        price = _safe_float(close.iloc[-1])

        # ── Hitung indikator untuk ctx ────────────────────────────────────
        adx_s, atr_s, pdi_s, ndi_s = calc_adx(df)
        resist, support = find_sr_levels(df)

        from core.indicators import (
            calc_rsi, calc_macd, calc_bb, calc_supertrend,
            calc_cmf, calc_obv, detect_candle_pattern,
        )
        from core.market import get_market_regime

        rsi_v   = _safe_float(calc_rsi(close).iloc[-1])
        _, _, macd_h = calc_macd(close)
        macd_hist = _safe_float(macd_h.iloc[-1])
        adx_v   = _safe_float(adx_s.iloc[-1])
        atr_v   = _safe_float(atr_s.iloc[-1])
        ema20   = _safe_float(close.ewm(span=20,  adjust=False).mean().iloc[-1])
        ema50   = _safe_float(close.ewm(span=50,  adjust=False).mean().iloc[-1])
        ema100  = _safe_float(close.ewm(span=100, adjust=False).mean().iloc[-1])
        ema200  = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])
        bb_u, bb_l, bb_m = calc_bb(close)
        bb_width     = round((_safe_float(bb_u.iloc[-1]) - _safe_float(bb_l.iloc[-1])) / max(_safe_float(bb_m.iloc[-1]), 1) * 100, 2)
        bb_width_avg = round(((bb_u - bb_l) / bb_m.replace(0, 1) * 100).iloc[-20:].mean(), 2)
        vol       = df["Volume"].squeeze()
        vol_avg   = _safe_float(vol.iloc[-20:].mean())
        vol_ratio = round(_safe_float(vol.iloc[-1]) / vol_avg, 2) if vol_avg else 1.0
        cmf_v     = _safe_float(calc_cmf(df).iloc[-1])
        mfi_v     = 50.0  # fallback jika MFI tidak tersedia

        try:
            from core.indicators import calc_mfi
            mfi_v = _safe_float(calc_mfi(df).iloc[-1])
        except Exception:
            pass

        st_trend, st_sup, st_res = calc_supertrend(df)
        st_bull = int(st_trend.iloc[-1]) == 1

        candles  = detect_candle_pattern(df)
        strong_bull = any(c in ["Hammer", "Engulfing Bullish", "Morning Star"] for c in candles)
        divergence  = ""

        try:
            regime = get_market_regime()
        except Exception:
            regime = "NEUTRAL"

        ctx = {
            "df": df, "price": price, "atr": atr_v, "adx": adx_v,
            "rsi": rsi_v, "macd_hist": macd_hist,
            "ema20": ema20, "ema50": ema50, "ema100": ema100, "ema200": ema200,
            "bb_width": bb_width, "bb_width_avg": bb_width_avg,
            "vol_ratio": vol_ratio, "cmf": cmf_v, "mfi": mfi_v,
            "resist": resist, "support": support,
            "st_bull": st_bull, "divergence": divergence,
            "strong_bull_candle": strong_bull,
            "regime": regime, "mtf_data": {},
            "ichi": {}, "trendiness": {}, "trend_profile": {},
        }

        # ── Deteksi swing setup ───────────────────────────────────────────
        setup = detect_swing_setup(ctx)

        if setup is None:
            return jsonify({
                "code": code, "price": price, "found": False,
                "message": f"Tidak ada swing setup yang valid untuk {code} saat ini.",
                "error": None,
            }), 200

        # ── Build signal (SL/TP/size) ─────────────────────────────────────
        signal = build_swing_signal(ctx, setup, support, resist)
        sltp   = signal.get("sltp", {}) if signal else {}
        label  = signal.get("label", "—") if signal else "—"

        return jsonify({
            "code":  code,
            "price": round(price, 0),
            "found": True,
            "setup": {
                "setup_type":  setup.get("setup_type"),
                "setup_name":  setup.get("setup_name"),
                "direction":   setup.get("direction"),
                "quality":     setup.get("quality"),
                "entry":       round(setup.get("entry", price), 0),
                "entry_zone_lo": setup.get("entry_zone_lo"),
                "entry_zone_hi": setup.get("entry_zone_hi"),
                "sl":  round(sltp.get("sl", 0), 0),
                "tp1": round(sltp.get("tp1", 0), 0),
                "tp2": round(sltp.get("tp2", 0), 0) if sltp.get("tp2") else None,
                "rr":  str(sltp.get("rr", "—")),
                "holding_days": list(setup.get("holding_days", [5, 15])),
                "counter_trend": setup.get("counter_trend", False),
                "checklist": _serialize_checklist(setup.get("checklist", [])),
                "label": label,
            },
            "error": None,
        }), 200

    except Exception as e:
        # Don't reflect internal exception text to client — log it server-side.
        logger.error(f"[/api/swing] Error {code}: {e}", exc_info=True)
        return jsonify({
            "code": code, "found": False,
            "error": "Internal error. Coba lagi atau hubungi admin.",
        }), 500


# ── Entry ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.getenv("API_PORT", 8080))
    if _IS_DEV:
        logger.info(f"Orion Alpha API Server (DEV) starting on port {port}...")
        app.run(host="0.0.0.0", port=port, debug=False)
    else:
        # In production, prefer running via gunicorn (e.g. `gunicorn api_server:app`).
        # The line below is a fallback if the user invokes `python api_server.py`
        # directly in production — Flask's dev server is single-threaded and not
        # production-grade.
        logger.warning(
            "Running Flask dev server in production mode. "
            "For real deploys use gunicorn: `gunicorn -w 2 -b 0.0.0.0:%d api_server:app`",
            port,
        )
        app.run(host="0.0.0.0", port=port, debug=False)
