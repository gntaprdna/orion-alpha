#!/usr/bin/env python3
"""
Orion — Web Dashboard (FastAPI)
Jalankan: uvicorn dashboard.server:app --host 127.0.0.1 --port 8000 --reload
"""
import os, sys, time, asyncio
import matplotlib
matplotlib.use("Agg")  # must be set before any other matplotlib import
from pathlib import Path
from typing import Optional

# Import langsung dari core/ modules (refactor Apr 2026 — tidak lagi via bot.py)
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from core.config import WIB, WATCHLIST, WATCHLIST_FLAT  # noqa: E402
from core.data import (  # noqa: E402
    get_df, _flatten_yf, get_macro,
    get_global_news, get_indonesia_news,
)
from core.market import get_market_regime  # noqa: E402
from core.signal_engine import generate_signal  # noqa: E402
from core.fundamental import get_fundamental, analyze_fundamental  # noqa: E402
from core.journal import setup_memory_get_active  # noqa: E402
from core.backtest import run_backtest_json  # noqa: E402
from core.charts import generate_full_chart  # noqa: E402

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import uvicorn
import yfinance as yf
import pandas as pd
from datetime import datetime

# ── Cache ─────────────────────────────────────────────────────────────────────
_cache: dict = {}
CACHE_TTL = 300  # 5 menit

def _cache_get(key):
    if key in _cache:
        data, ts = _cache[key]
        if time.time() - ts < CACHE_TTL:
            return data
    return None

def _cache_set(key, data):
    _cache[key] = (data, time.time())

# ── Harga batch (satu request untuk banyak saham) ─────────────────────────────
def get_prices_batch(codes: list[str]) -> dict:
    """Ambil harga semua saham sekaligus — lebih cepat & tidak kena rate-limit."""
    cached = _cache_get("prices_batch")
    if cached:
        return cached
    try:
        tickers = " ".join(f"{c}.JK" for c in codes)
        df = yf.download(tickers, period="5d", interval="1d",
                         progress=False, auto_adjust=True, group_by="ticker")
        result = {}
        for code in codes:
            try:
                ticker_key = f"{code}.JK"
                if isinstance(df.columns, pd.MultiIndex):
                    sub = df[ticker_key] if ticker_key in df.columns.get_level_values(0) else None
                else:
                    sub = df
                if sub is None or sub.empty:
                    continue
                sub = sub.dropna(subset=["Close"])
                if len(sub) < 2:
                    continue
                c0 = float(sub["Close"].iloc[-1])
                c1 = float(sub["Close"].iloc[-2])
                chg = c0 - c1
                vol = int(sub["Volume"].iloc[-1]) if "Volume" in sub.columns else 0
                result[code] = {
                    "price": round(c0, 0),
                    "prev":  round(c1, 0),
                    "change": round(chg, 0),
                    "pct": round(chg / c1 * 100, 2) if c1 else 0,
                    "volume": vol,
                }
            except Exception as e:
                print(f"[BATCH PRICE] skip {code}: {e}")
                continue
        _cache_set("prices_batch", result)
        return result
    except Exception as e:
        print(f"[BATCH PRICE ERR] {e}")
        return {}

# ── Signal wrapper — pakai generate_signal dari bot.py ───────────────────────
def get_signal_from_bot(code: str) -> Optional[dict]:
    """
    Panggil generate_signal() dari bot.py langsung.
    Hasilnya sama persis dengan !signal di Discord.
    """
    cache_key = f"signal_{code}"
    cached = _cache_get(cache_key)
    if cached:
        return cached

    try:
        r = generate_signal(code)
        if r is None:
            return None

        # Map signal label bot.py → class CSS
        sig_raw = r.get("signal", "NETRAL")
        sig_map = {
            "STRONG BUY": ("STRONG BUY", "strong-buy"),
            "BUY":        ("BUY",        "buy"),
            "NETRAL":     ("NETRAL",     "hold"),
            "SELL":       ("SELL",       "sell"),
            "STRONG SELL":("STRONG SELL","strong-sell"),
        }
        # strip emoji dari sig_raw
        sig_clean = sig_raw
        for emoji in ["🟢 ","🟩 ","🟡 ","🟥 ","🔴 ","⛔ "]:
            sig_clean = sig_clean.replace(emoji, "")
        # SKIP cases
        if sig_clean.startswith("SKIP"):
            label, cls = sig_clean, "hold"
        else:
            label, cls = sig_map.get(sig_clean, (sig_clean, "hold"))

        result = {
            "code":         r.get("code", code.upper()),
            "price":        r.get("price", 0),
            "change":       r.get("price_chg", 0),
            "pct":          r.get("price_chg_pct", 0),
            "rsi":          r.get("rsi", 0),
            "ema20":        r.get("ema20", 0),
            "ema50":        r.get("ema50", 0),
            "ema200":       r.get("ema200", 0),
            "macd_hist":    r.get("macd_hist", 0),
            "vol_ratio":    r.get("vol_ratio", 0),
            "pct_score":    r.get("score", 50),        # 0–100 dari bot.py
            "confluence":   r.get("confluence", 0),   # 0–12
            "signal":       label,
            "signal_class": cls,
            "above_ema200": r.get("above_ema200", False),
            "above_ema50":  r.get("price", 0) > r.get("ema50", 0),
            "adx":          r.get("adx", 0),
            "supertrend":   "BULL" if r.get("st_bull") else "BEAR",
            "updated":      datetime.now(WIB).strftime("%H:%M WIB"),
        }
        _cache_set(cache_key, result)
        _cache_set(f"raw_{code}", r)   # simpan full r untuk api_detail
        return result
    except Exception as e:
        print(f"[SIGNAL ERR] {code}: {e}")
        return None

# ── Macro & Regime — pakai fungsi bot.py langsung ────────────────────────────
def get_macro_data() -> dict:
    cached = _cache_get("macro")
    if cached:
        return cached
    data = get_macro()
    _cache_set("macro", data)
    return data

def get_regime_data() -> Optional[dict]:
    cached = _cache_get("regime")
    if cached:
        return cached
    data = get_market_regime()
    if data:
        # simplify untuk JSON response
        result = {
            "regime":       data["regime"],
            "regime_class": ("bull"       if "BULL" in data["regime"].upper() else
                             "bear"       if "BEAR" in data["regime"].upper() else
                             "correction" if "KOREKSI" in data["regime"].upper() else
                             "sideways"),
            "ihsg":    data["ihsg"],
            "ema200":  data["ema200"],
            "ema50":   data["ema50"],
            "adx":     data["adx"],
            "above200": data["above200"],
            "above50":  data["above50"],
        }
        _cache_set("regime", result)
        return result
    return None

# ── FastAPI App ───────────────────────────────────────────────────────────────
app = FastAPI(title="Orion Dashboard")

BASE_DIR = Path(__file__).parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


@app.get("/api/macro")
async def api_macro():
    data = await asyncio.get_running_loop().run_in_executor(None, get_macro_data)
    return JSONResponse(data)


@app.get("/api/regime")
async def api_regime():
    data = await asyncio.get_running_loop().run_in_executor(None, get_regime_data)
    return JSONResponse(data or {})


@app.get("/api/signal/{code}")
async def api_signal(code: str):
    data = await asyncio.get_running_loop().run_in_executor(None, get_signal_from_bot, code.upper())
    if not data:
        return JSONResponse({"error": f"Data tidak tersedia untuk {code}"}, status_code=404)
    return JSONResponse(data)


@app.get("/api/watchlist")
async def api_watchlist():
    return JSONResponse(WATCHLIST)


@app.get("/api/scan")
async def api_scan(sektor: str = "all"):
    """Scan sinyal semua saham (atau per sektor). Cache 5 menit."""
    cache_key = f"scan_{sektor}"
    cached = _cache_get(cache_key)
    if cached:
        return JSONResponse(cached)

    if sektor == "all":
        codes = WATCHLIST_FLAT
    else:
        codes = next(
            (v for k, v in WATCHLIST.items() if sektor.lower() in k.lower()),
            WATCHLIST_FLAT
        )

    loop = asyncio.get_running_loop()
    tasks = [loop.run_in_executor(None, get_signal_from_bot, c) for c in codes]
    signals = await asyncio.gather(*tasks)

    results = [s for s in signals if s]
    results.sort(key=lambda x: x["pct_score"], reverse=True)
    _cache_set(cache_key, results)
    return JSONResponse(results)


@app.get("/api/prices")
async def api_prices():
    """Batch harga semua saham — satu request yfinance."""
    loop = asyncio.get_running_loop()
    data = await loop.run_in_executor(None, get_prices_batch, WATCHLIST_FLAT)
    return JSONResponse(data)


@app.get("/api/detail/{code}")
async def api_detail(code: str):
    """Full signal detail — sama persis dengan !signal di Discord."""
    cache_key = f"detail_{code.upper()}"
    cached = _cache_get(cache_key)
    if cached:
        return JSONResponse(cached)

    loop = asyncio.get_running_loop()
    # Cek raw cache dari scan — kalau ada, tidak perlu generate_signal ulang
    r = _cache_get(f"raw_{code.upper()}")
    if r is None:
        r = await loop.run_in_executor(None, generate_signal, code.upper())
    if not r:
        return JSONResponse({"error": f"Data tidak tersedia untuk {code}"}, status_code=404)

    # Flatten untuk JSON (remove non-serializable)
    sw = r.get("swing_setup")
    sb = r.get("swing_build")
    ichi = r.get("ichi") or {}

    result = {
        "code": r.get("code"), "price": r.get("price"),
        "price_chg": r.get("price_chg"), "price_chg_pct": r.get("price_chg_pct"),
        "signal": r.get("signal"), "score": r.get("score"),
        "raw_score": r.get("raw_score"), "confluence": r.get("confluence"),
        "rsi": r.get("rsi"), "macd_hist": r.get("macd_hist"),
        "adx": r.get("adx"), "pdi": r.get("pdi"), "ndi": r.get("ndi"),
        "ema20": r.get("ema20"), "ema50": r.get("ema50"),
        "ema100": r.get("ema100"), "ema200": r.get("ema200"),
        "bb_upper": r.get("bb_upper"), "bb_lower": r.get("bb_lower"),
        "st_bull": r.get("st_bull"), "st_line": r.get("st_line"),
        "psar": r.get("psar"), "psar_bull": r.get("psar_bull"),
        "mfi": r.get("mfi"), "cmf": r.get("cmf"),
        "vol_ratio": r.get("vol_ratio"), "atr": r.get("atr"),
        "sl": r.get("sl"), "tp1": r.get("tp1"), "tp2": r.get("tp2"),
        "rr": r.get("rr"), "sl_method": r.get("sl_method"),
        "best_entry": r.get("best_entry"), "best_entry_hi": r.get("best_entry_hi"),
        "best_entry_reason": r.get("best_entry_reason"),
        "risk_score": r.get("risk_score"), "risk_level": r.get("risk_level"),
        "risk_factors": r.get("risk_factors", []),
        "warnings": r.get("warnings", []),
        "candles": r.get("candles", []),
        "divergence": r.get("divergence"),
        "resist": r.get("resist", []), "support": r.get("support", []),
        "liquidity_grade": r.get("liquidity_grade"),
        "vol_regime": r.get("vol_regime"),
        "foreign_flow_label": r.get("foreign_flow_label"),
        "confluence_breakdown": [
            {"label": lbl, "passed": bool(p)}
            for lbl, p in (r.get("confluence_breakdown") or [])
        ],
        "swing_setup": {
            "name": sw.get("setup_name"), "type": sw.get("setup_type"),
            "quality": sw.get("quality"), "direction": sw.get("direction"),
            "entry_zone_lo": sw.get("entry_zone_lo"),
            "entry_zone_hi": sw.get("entry_zone_hi"),
            "checklist": [
                {
                    "label":  item[0] if isinstance(item, (tuple, list)) else item.get("label", ""),
                    "passed": bool(item[1] if isinstance(item, (tuple, list)) else item.get("passed", False)),
                }
                for item in (sw.get("checklist") or [])
            ],
        } if sw else None,
        "updated": datetime.now(WIB).strftime("%H:%M WIB"),
    }
    _cache_set(cache_key, result)
    return JSONResponse(result)


@app.get("/api/chart-data/{code}")
async def api_chart_data(code: str, period: str = "6mo"):
    """OHLCV data untuk candlestick chart (lightweight-charts format)."""
    def _get_ohlcv():
        df = get_df(code.upper(), period, "1d")
        if df is None or df.empty:
            return []
        df = _flatten_yf(df)
        result = []
        for idx, row in df.iterrows():
            ts = int(idx.timestamp())
            try:
                result.append({
                    "time": ts,
                    "open":  round(float(row["Open"]), 2),
                    "high":  round(float(row["High"]), 2),
                    "low":   round(float(row["Low"]), 2),
                    "close": round(float(row["Close"]), 2),
                    "volume": int(row.get("Volume", 0)),
                })
            except (ValueError, TypeError):
                continue
        return result

    cache_key = f"chart_{code}_{period}"
    cached = _cache_get(cache_key)
    if cached:
        return JSONResponse(cached)

    data = await asyncio.get_running_loop().run_in_executor(None, _get_ohlcv)
    if data:
        _cache_set(cache_key, data)
    return JSONResponse(data)


@app.get("/api/chart-image/{code}")
async def api_chart_image(code: str, period: str = "6mo"):
    """Return matplotlib full chart as PNG image."""
    def _render():
        try:
            buf, _, _ = generate_full_chart(code.upper(), period)
            if buf is None:
                return None
            return buf.read()
        except Exception as e:
            print(f"[CHART-IMG] {code}: {e}")
            return None

    loop = asyncio.get_running_loop()
    png = await loop.run_in_executor(None, _render)
    if png is None:
        return JSONResponse({"error": "Data tidak tersedia"}, status_code=404)
    return Response(content=png, media_type="image/png",
                    headers={"Cache-Control": "public, max-age=300"})


@app.get("/api/news")
async def api_news(source: str = "all"):
    """News dari RSS — global, id, atau semua."""
    cache_key = f"news_{source}"
    cached = _cache_get(cache_key)
    if cached:
        return JSONResponse(cached)

    def _fetch():
        results = []
        if source in ("all", "global"):
            try:
                items = get_global_news(max_items=8)
                for item in items:
                    results.append({
                        "title": item.get("title", ""),
                        "publisher": item.get("publisher", ""),
                        "link": item.get("link", ""),
                        "source": "global",
                    })
            except Exception:
                pass
        if source in ("all", "id"):
            try:
                items = get_indonesia_news(max_items=8)
                for item in items:
                    results.append({
                        "title": item.get("title", ""),
                        "publisher": item.get("publisher", ""),
                        "link": item.get("link", ""),
                        "source": "id",
                    })
            except Exception:
                pass
        return results

    data = await asyncio.get_running_loop().run_in_executor(None, _fetch)
    _cache_set(cache_key, data)
    return JSONResponse(data)


@app.get("/api/fundamental/{code}")
async def api_fundamental(code: str):
    """Data fundamental + scoring."""
    cache_key = f"fa_{code}"
    cached = _cache_get(cache_key)
    if cached:
        return JSONResponse(cached)

    def _get_fa():
        raw = get_fundamental(code.upper())
        if not raw:
            return None
        analysis = analyze_fundamental(raw)
        raw["fa_score"] = analysis.get("score", 0)
        raw["fa_details"] = analysis.get("details", {})
        return raw

    data = await asyncio.get_running_loop().run_in_executor(None, _get_fa)
    if not data:
        return JSONResponse({"error": f"Data fundamental tidak tersedia untuk {code}"}, status_code=404)
    _cache_set(cache_key, data)
    return JSONResponse(data)


@app.get("/api/setup-memory")
async def api_setup_memory():
    """Setup memory aktif — untuk re-entry zone di dashboard."""
    try:
        rows = await asyncio.get_running_loop().run_in_executor(
            None, setup_memory_get_active)
        results = []
        for r in rows:
            results.append({
                "code":           r["code"],
                "setup_name":     r["setup_name"],
                "quality":        r["quality"],
                "signal":         r["signal"],
                "price_at_detect":r["price_at_detect"],
                "entry_zone_lo":  r["entry_zone_lo"],
                "entry_zone_hi":  r["entry_zone_hi"],
                "sl":             r["sl"],
                "tp1":            r["tp1"],
                "rr":             r["rr"],
                "detected_date":  r["detected_date"],
                "expires_date":   r["expires_date"],
                "alerted":        bool(r["alerted_reentry"]),
                "status":         r["status"],
            })
        return JSONResponse(results)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/backtest/{code}")
async def api_backtest(code: str, period: str = "2y"):
    """Backtest Setup Engine — bisa 15-30 detik per saham."""
    if period not in ("1y", "2y", "3y"):
        return JSONResponse({"error": "Period valid: 1y, 2y, 3y"}, status_code=400)

    cache_key = f"bt_{code}_{period}"
    cached = _cache_get(cache_key)
    if cached:
        return JSONResponse(cached)

    loop = asyncio.get_running_loop()
    data = await loop.run_in_executor(None, run_backtest_json, code.upper(), period)
    if not data:
        return JSONResponse(
            {"error": f"Tidak cukup data/sinyal untuk backtest {code.upper()} ({period})"},
            status_code=404)
    _cache_set(cache_key, data)
    return JSONResponse(data)


class AIChatRequest(BaseModel):
    message: str
    uid: int = 0


@app.post("/api/ai/chat")
async def api_ai_chat(body: AIChatRequest):
    """Orion AI chat endpoint — personal use."""
    if not body.message.strip():
        return JSONResponse({"error": "Pesan kosong"}, status_code=400)
    loop = asyncio.get_running_loop()
    try:
        from ai.agent import chat as ai_chat
        response = await loop.run_in_executor(None, ai_chat, body.uid or 9999, body.message)
        return JSONResponse({"response": response})
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@app.get("/api/status")
async def api_status():
    return JSONResponse({
        "status": "ok",
        "time": datetime.now(WIB).strftime("%d %b %Y %H:%M WIB"),
        "cache_keys": len(_cache),
    })


if __name__ == "__main__":
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True,
                app_dir=str(BASE_DIR))
