"""core.broadcast_eval — win-rate of broadcast setups, entry-filled only.

Source of truth = alerts.broadcast_signals (1 row per unique broadcast setup,
with entry/SL/TP levels, retained long-term). For each, replay forward daily
OHLC and classify:

  unfilled : harga ga pernah masuk entry zone dalam `fill_window` hari → bukan trade
  win      : abis kefill, TP1 kena sebelum SL (atau timeout exit di atas entry)
  loss     : abis kefill, SL kena sebelum TP1 (atau timeout exit di bawah entry)
  pending  : belum cukup bar ke depan buat resolve (alert masih baru)

WR = win / (win + loss), cuma yang kefill. Same-bar SL+TP → loss (konservatif).
Timeout (ga sentuh TP1/SL sampai holding habis) → exit di close, win kalau di
atas entry-mid. Fill window default 5 hari bursa; entry-mid = ref harga gain.
"""
from __future__ import annotations

import logging
from datetime import date

from core.data import get_df

logger = logging.getLogger(__name__)

DEFAULT_FILL_WINDOW = 5
_DEFAULT_HOLD = 22


def evaluate_signal(code: str, sent_date: str, entry_lo, entry_hi, sl, tp1,
                    holding_days=None, fill_window: int = DEFAULT_FILL_WINDOW,
                    df=None) -> dict:
    """Replay forward OHLC → {status, gain_pct, exit_price, fill_offset, ...}.

    df: optional pre-fetched daily DataFrame (caller cache). Fetched if None.
    """
    entry_hi = _num(entry_hi)
    sl = _num(sl)
    tp1 = _num(tp1)
    if not (entry_hi and sl and tp1):
        return {"status": "nolevels"}
    entry_lo = _num(entry_lo) or entry_hi
    entry_mid = (entry_lo + entry_hi) / 2

    if df is None:
        df = get_df(code, period="2y", interval="1d")
    if df is None or len(df) == 0:
        return {"status": "nodata"}

    try:
        sd = date.fromisoformat(sent_date[:10])
    except Exception:
        return {"status": "nodata"}

    # Bars strictly after the broadcast date
    dates = [ts.date() for ts in df.index]
    start = next((i for i, d in enumerate(dates) if d > sd), None)
    if start is None:
        return {"status": "pending"}  # belum ada bar setelah tanggal kirim
    lows = [float(x) for x in df["Low"].to_numpy()[start:]]
    highs = [float(x) for x in df["High"].to_numpy()[start:]]
    closes = [float(x) for x in df["Close"].to_numpy()[start:]]
    n = len(lows)
    hold = int(holding_days) if holding_days else _DEFAULT_HOLD

    # 1) Fill: low masuk entry zone dalam fill_window hari?
    fill_i = next((j for j in range(min(fill_window, n)) if lows[j] <= entry_hi), None)
    if fill_i is None:
        if n < fill_window:
            return {"status": "pending"}   # window fill belum lewat
        return {"status": "unfilled"}

    # 2) Outcome dari fill bar, dalam window holding
    end = min(fill_i + hold, n - 1)
    for k in range(fill_i, end + 1):
        if lows[k] <= sl:   # cek SL dulu (konservatif kalau sebar kena dua-duanya)
            return _result("loss", sl, entry_mid, fill_i, hit="SL")
        if highs[k] >= tp1:
            return _result("win", tp1, entry_mid, fill_i, hit="TP1")

    # 3) Timeout — exit di close terakhir window (kalau window udah lewat)
    if n < fill_i + hold + 1:
        return {"status": "pending"}       # holding belum lewat
    exit_px = closes[end]
    status = "win" if exit_px > entry_mid else "loss"
    return _result(status, exit_px, entry_mid, fill_i, hit="timeout")


def _result(status, exit_px, entry_mid, fill_i, hit):
    return {
        "status": status,
        "exit_price": round(exit_px, 2),
        "gain_pct": round((exit_px - entry_mid) / entry_mid * 100, 2),
        "fill_offset": fill_i,
        "hit": hit,
    }


def _num(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def evaluate_rows(since_date: str | None = None, min_quality: int = 0,
                  fill_window: int = DEFAULT_FILL_WINDOW) -> list[dict]:
    """Per-signal eval: each broadcast_signals row merged with its outcome
    ({...row, status, gain_pct, exit_price, hit}). Caches one get_df per code."""
    from core import alerts
    rows = [r for r in alerts.broadcast_signals_all(since_date)
            if int(r.get("quality") or 0) >= min_quality]
    df_cache: dict[str, object] = {}
    out_rows: list[dict] = []
    for r in rows:
        code = r["code"]
        if code not in df_cache:
            df_cache[code] = get_df(code, period="2y", interval="1d")
        res = evaluate_signal(
            code, r["sent_date"], r.get("entry_lo"), r.get("entry_hi"),
            r.get("sl"), r.get("tp1"), r.get("holding_days"),
            fill_window=fill_window, df=df_cache[code],
        )
        out_rows.append({**r, **res})
    return out_rows


def evaluate_recorded(since_date: str | None = None, min_quality: int = 0,
                      fill_window: int = DEFAULT_FILL_WINDOW) -> dict:
    """Aggregate WR over alerts.broadcast_signals. Caches one get_df per code."""
    rows = evaluate_rows(since_date, min_quality, fill_window)

    counts = {"win": 0, "loss": 0, "unfilled": 0, "pending": 0, "nodata": 0, "nolevels": 0}
    per_setup: dict[str, dict] = {}

    for r in rows:
        st = r["status"]
        counts[st] = counts.get(st, 0) + 1
        st_name = r.get("setup_type") or "?"
        ps = per_setup.setdefault(st_name, {"win": 0, "loss": 0, "unfilled": 0, "pending": 0})
        if st in ps:
            ps[st] += 1

    filled = counts["win"] + counts["loss"]
    wr = round(counts["win"] / filled * 100, 1) if filled else None
    # per-setup WR
    setup_wr = {}
    for name, c in per_setup.items():
        f = c["win"] + c["loss"]
        setup_wr[name] = {**c, "wr": round(c["win"] / f * 100, 1) if f else None, "filled": f}

    return {
        "total": len(rows),
        "counts": counts,
        "filled": filled,
        "wr": wr,
        "fill_rate": round(filled / (filled + counts["unfilled"]) * 100, 1)
                     if (filled + counts["unfilled"]) else None,
        "per_setup": setup_wr,
        "fill_window": fill_window,
    }
