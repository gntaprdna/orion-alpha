"""core.portfolio — Portfolio tracker (SQLite).

Tabel: portfolio_positions
  - Catat posisi beli/jual manual
  - Hitung P&L real-time (net setelah fee beli & jual)
  - Monitor SL/TP proximity
"""
import logging
import os
import sqlite3
from datetime import datetime

from core.config import WIB
from core.migrations import run_migrations
from core.paths import db_path, open_db

logger = logging.getLogger(__name__)


_FEE_CACHE: dict = {"rates": None, "ts": 0.0}
_FEE_TTL = 60.0  # detik — owner jarang ubah fee, 1 menit lebih dari cukup


def _get_fee_rates() -> tuple[float, float]:
    """Return (buy_fee_pct, sell_fee_pct). Baca prefs owner, fallback 0.15%/0.15%.

    Hasil di-cache 60 detik supaya `get_portfolio_summary` (yang loop calc_pnl
    per posisi) ga buka prefs.db N× per request.
    """
    import time as _time
    now = _time.monotonic()
    cached = _FEE_CACHE["rates"]
    if cached is not None and (now - _FEE_CACHE["ts"]) < _FEE_TTL:
        return cached
    rates: tuple[float, float] = (0.15, 0.15)
    try:
        owner = int(os.getenv("OWNER_TELEGRAM_ID", "0") or "0")
        if owner > 0:
            from core.prefs import get_pref
            rates = (float(get_pref(owner, "buy_fee", 0.15)),
                     float(get_pref(owner, "sell_fee", 0.15)))
    except Exception:
        pass
    _FEE_CACHE["rates"] = rates
    _FEE_CACHE["ts"] = now
    return rates

DB_PATH = db_path("portfolio.db")


def _migrate_v1(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            code        TEXT NOT NULL,
            lot         INTEGER NOT NULL,
            entry_price REAL NOT NULL,
            sl          REAL,
            tp1         REAL,
            tp2         REAL,
            status      TEXT DEFAULT 'open',
            exit_price  REAL,
            date_open   TEXT NOT NULL,
            date_close  TEXT,
            notes       TEXT,
            created_at  TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_status ON positions(status)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_code   ON positions(code)")


run_migrations(DB_PATH, [
    (1, "initial_positions_table", _migrate_v1),
])


def _conn():
    return open_db(DB_PATH)


# ── CRUD ──────────────────────────────────────────────────────────────────────

def _normalize_trade_date(raw: str | None) -> str:
    """Normalize user-supplied date ke 'YYYY-MM-DD HH:MM'.

    Accepts:
      - None / "" / "now"  → datetime.now(WIB)
      - 'YYYY-MM-DD'       → add default time 09:00
      - 'YYYY-MM-DD HH:MM' → as-is
      - 'DD-MM-YYYY'       → convert
      - 'DD/MM/YYYY'       → convert

    Raises ValueError kalau format ga dikenal.
    """
    if not raw or raw.strip().lower() in ("now", "sekarang", "hari ini"):
        return datetime.now(WIB).strftime("%Y-%m-%d %H:%M")

    s = raw.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%d-%m-%Y %H:%M", "%d-%m-%Y",
                "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            dt = datetime.strptime(s, fmt)
            # Kalau format-nya ga punya jam, default 09:00 (jam buka bursa)
            if "%H" not in fmt:
                dt = dt.replace(hour=9, minute=0)
            return dt.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            continue
    raise ValueError(f"Format tanggal ga dikenal: {raw!r}. Pakai YYYY-MM-DD atau DD-MM-YYYY.")


def add_position(code: str, lot: int, entry_price: float,
                 sl: float = None, tp1: float = None, tp2: float = None,
                 notes: str = "", date_open: str = None) -> dict:
    """Tambah posisi baru.

    Args:
        code, lot, entry_price: Wajib.
        sl, tp1, tp2, notes: Opsional.
        date_open: Override tanggal masuk trade. Format 'YYYY-MM-DD' atau
            'YYYY-MM-DD HH:MM' atau 'DD-MM-YYYY'. Kosong/None → pakai
            datetime.now(WIB). Gunanya buat catat trade lampau.
    """
    code = code.upper().strip()
    date_open_str = _normalize_trade_date(date_open)
    with _conn() as conn:
        cur = conn.execute(
            """INSERT INTO positions (code, lot, entry_price, sl, tp1, tp2, date_open, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (code, lot, entry_price, sl, tp1, tp2, date_open_str, notes)
        )
        row_id = cur.lastrowid
    pos = get_position(row_id)
    _sync_after_write(row_id, "upsert")
    return pos


def get_position(pos_id: int) -> dict | None:
    with _conn() as conn:
        row = conn.execute("SELECT * FROM positions WHERE id=?", (pos_id,)).fetchone()
    return dict(row) if row else None


def get_open_positions() -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM positions WHERE status='open' ORDER BY date_open DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def close_position(pos_id: int, exit_price: float, date_close: str = None) -> dict | None:
    """Close position. date_close opsional override (format ikut _normalize_trade_date)."""
    date_close_str = _normalize_trade_date(date_close)
    with _conn() as conn:
        conn.execute(
            "UPDATE positions SET status='closed', exit_price=?, date_close=? WHERE id=?",
            (exit_price, date_close_str, pos_id)
        )
    pos = get_position(pos_id)
    _sync_after_write(pos_id, "upsert")
    return pos


def delete_position(pos_id: int) -> bool:
    """Hapus posisi permanen dari DB. Kembalikan True jika berhasil."""
    with _conn() as conn:
        cur = conn.execute("DELETE FROM positions WHERE id=?", (pos_id,))
        ok = cur.rowcount > 0
    if ok:
        _sync_after_write(pos_id, "delete")
    return ok


def clear_all_positions(mirror: bool = False) -> int:
    """Hapus semua posisi lokal. Kembalikan jumlah baris yang dihapus.

    `mirror=False` (default) hanya menghapus SQLite lokal — Supabase + Notion
    tetap utuh sebagai trade journal cadangan. Pakai `mirror=True` kalau memang
    mau ikut wipe cloud (irreversible). Ini sengaja opt-in karena
    `clear_all_positions` sering dipakai untuk reset cepat / testing, dan
    tidak ada konfirmasi natural di interface bot.
    """
    with _conn() as conn:
        ids = [r[0] for r in conn.execute("SELECT id FROM positions").fetchall()]
        cur = conn.execute("DELETE FROM positions")
        n = cur.rowcount
    if mirror:
        for pid in ids:
            _sync_after_write(pid, "delete")
    return n


# ── Cloud mirror hook ─────────────────────────────────────────────────────────
def _sync_after_write(position_id: int, op: str):
    """Fire async push to Supabase. Imports are local to avoid hard dep on
    supabase client at module import time — bot must boot even if sync deps
    or env vars are missing. Failures are logged, not raised — local writes
    must succeed even if cloud mirror is broken."""
    try:
        from core import sync as _sync
        if op == "upsert":
            _sync.push_position_async(position_id)
        elif op == "delete":
            _sync.delete_position_async(position_id)
    except Exception:
        logger.exception("[portfolio] cloud sync hook failed for #%s op=%s", position_id, op)


def get_closed_positions(limit: int = 20) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM positions WHERE status='closed' ORDER BY date_close DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_positions_by_code(code: str) -> list[dict]:
    with _conn() as conn:
        rows = conn.execute(
            "SELECT * FROM positions WHERE code=? ORDER BY date_open DESC",
            (code.upper(),)
        ).fetchall()
    return [dict(r) for r in rows]


# ── P&L Calculator ────────────────────────────────────────────────────────────

def calc_pnl(pos: dict, current_price: float,
             buy_fee_pct: float = None, sell_fee_pct: float = None) -> dict:
    """Hitung P&L untuk satu posisi (NET setelah fee beli & jual).

    Fee default dari prefs owner (0.15%/0.15%), bisa override via param.
    Untuk posisi open: estimasi sell fee pakai current_price.
    """
    entry  = pos["entry_price"]
    lot    = pos["lot"]
    shares = lot * 100  # 1 lot = 100 lembar

    if buy_fee_pct is None or sell_fee_pct is None:
        _bfee, _sfee = _get_fee_rates()
        if buy_fee_pct  is None: buy_fee_pct  = _bfee
        if sell_fee_pct is None: sell_fee_pct = _sfee

    if pos["status"] == "closed":
        price = pos["exit_price"] or entry
    else:
        price = current_price

    # Fees (dalam rupiah)
    buy_fee_rp  = entry * shares * buy_fee_pct  / 100
    sell_fee_rp = price * shares * sell_fee_pct / 100
    total_fee   = buy_fee_rp + sell_fee_rp

    gross_pnl = (price - entry) * shares
    raw_pnl   = gross_pnl - total_fee                                   # NET
    pct_pnl   = raw_pnl / (entry * shares) * 100 if entry and shares else 0

    sl_dist  = ((pos["sl"]  - entry) / entry * 100) if pos.get("sl")  else None
    tp1_dist = ((pos["tp1"] - entry) / entry * 100) if pos.get("tp1") else None
    cur_dist = (price - entry) / entry * 100

    # SL/TP proximity warning — posisi long (entry < tp1, entry > sl)
    warning = None
    if pos["status"] == "open":
        sl   = pos.get("sl")
        tp1  = pos.get("tp1")

        # SL: warn saat harga sudah mendekati SL (80%+ perjalanan dari entry ke SL)
        if sl and sl < entry:
            sl_range = entry - sl
            if sl_range > 0:
                # fraction_to_sl: 0 saat di entry, 1 saat tembus SL
                fraction_to_sl = (entry - price) / sl_range
                if fraction_to_sl >= 1.0:
                    warning = "🚨 Harga sudah tembus SL!"
                elif fraction_to_sl >= 0.8:
                    warning = "⚠️ Harga mendekati SL"

        # TP: warn saat harga sudah mendekati TP1 (90%+ perjalanan dari entry ke TP1)
        if tp1 and tp1 > entry and warning is None:
            tp_range = tp1 - entry
            if tp_range > 0:
                fraction_to_tp = (price - entry) / tp_range
                if fraction_to_tp >= 1.0:
                    warning = "🎯 Harga sudah tembus TP1!"
                elif fraction_to_tp >= 0.9:
                    warning = "🎯 Hampir TP1"

    return {
        "id":           pos["id"],
        "code":         pos["code"],
        "lot":          lot,
        "shares":       shares,
        "entry":        entry,
        "current":      price,
        "raw_pnl":      round(raw_pnl, 0),      # NET setelah fee
        "gross_pnl":    round(gross_pnl, 0),    # sebelum fee
        "buy_fee":      round(buy_fee_rp, 0),
        "sell_fee":     round(sell_fee_rp, 0),
        "total_fee":    round(total_fee, 0),
        "pct_pnl":      round(pct_pnl, 2),
        "sl":           pos.get("sl"),
        "tp1":          pos.get("tp1"),
        "tp2":          pos.get("tp2"),
        "sl_dist_pct":  round(sl_dist, 2) if sl_dist else None,
        "tp1_dist_pct": round(tp1_dist, 2) if tp1_dist else None,
        "cur_dist_pct": round(cur_dist, 2),
        "warning":      warning,
        "status":       pos["status"],
        "date_open":    pos["date_open"],
    }


def get_portfolio_summary(with_prices: bool = True) -> dict:
    """Rangkuman seluruh portofolio open."""
    positions = get_open_positions()
    if not positions:
        return {"total": 0, "positions": [], "total_pnl": 0}

    results = []
    total_pnl = 0.0

    for pos in positions:
        if with_prices:
            from core.data import get_price
            p = get_price(pos["code"])
            price = p.get("price", pos["entry_price"]) if p else pos["entry_price"]
        else:
            price = pos["entry_price"]

        pnl = calc_pnl(pos, price)
        results.append(pnl)
        total_pnl += pnl["raw_pnl"]

    return {
        "total": len(results),
        "positions": results,
        "total_pnl": round(total_pnl, 0),
        "winners": sum(1 for p in results if p["pct_pnl"] > 0),
        "losers":  sum(1 for p in results if p["pct_pnl"] < 0),
    }


def check_sl_tp_alerts() -> list[dict]:
    """Cek semua posisi open — return list posisi yang kena warning SL/TP."""
    positions = get_open_positions()
    alerts = []
    for pos in positions:
        from core.data import get_price
        p = get_price(pos["code"])
        if not p:
            continue
        price = p.get("price", 0)
        pnl = calc_pnl(pos, price)
        if pnl.get("warning"):
            alerts.append(pnl)
    return alerts
