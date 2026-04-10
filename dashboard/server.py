#!/usr/bin/env python3
"""
SignalBot IDX — Web Dashboard (FastAPI)
Jalankan: uvicorn dashboard.server:app --host 127.0.0.1 --port 8000 --reload
"""
import os, sys, time, asyncio
from pathlib import Path
from typing import Optional

# Import fungsi langsung dari bot.py (aman karena bot.py pakai if __name__=="__main__")
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import bot as _bot  # noqa: E402 — import setelah sys.path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
import yfinance as yf
import pandas as pd
from datetime import datetime

WIB = _bot.WIB
WATCHLIST = _bot.WATCHLIST
WATCHLIST_FLAT = _bot.WATCHLIST_FLAT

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
            except:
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
        r = _bot.generate_signal(code)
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
        return result
    except Exception as e:
        print(f"[SIGNAL ERR] {code}: {e}")
        return None

# ── Macro & Regime — pakai fungsi bot.py langsung ────────────────────────────
def get_macro_data() -> dict:
    cached = _cache_get("macro")
    if cached:
        return cached
    data = _bot.get_macro()
    _cache_set("macro", data)
    return data

def get_regime_data() -> Optional[dict]:
    cached = _cache_get("regime")
    if cached:
        return cached
    data = _bot.get_market_regime()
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
app = FastAPI(title="SignalBot IDX Dashboard")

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
