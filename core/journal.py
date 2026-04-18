"""core.journal — Signal Journal + Setup Memory (SQLite)

Fungsi:
- _journal_init_db(): init tabel signals + setup_memory
- journal_insert_signal(r): insert sinyal ke DB
- journal_evaluate_outcome(row, df_post): evaluasi win/loss dari harga post-entry
- setup_memory_save(r): simpan swing setup untuk re-entry alert
- setup_memory_check_reentry(): cek harga di zona entry
- setup_memory_mark_alerted(id), expire_old(), get_active(code), close(code),
  get_history(limit), evaluate()

Discord-dependent functions (log_signal_to_journal, _build_outcome_embed,
evaluate_pending_signals) tetap di bot.py.
"""
import sqlite3
from datetime import datetime, timedelta

from core.config import JOURNAL_DB_PATH, WIB
from core.data import _safe_float, get_df, get_price
from core.indicators import calc_supertrend
from core.market import _get_cached_regime

def _journal_init_db():
    """Inisialisasi database jika belum ada. Idempotent."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            code TEXT NOT NULL,
            signal TEXT NOT NULL,
            raw_score REAL,
            pct_score REAL,
            confluence INTEGER,
            regime TEXT,
            entry_price REAL,
            sl REAL,
            tp1 REAL,
            tp2 REAL,
            tp3 REAL,
            rr REAL,
            atr REAL,
            rsi REAL,
            adx REAL,
            vol_ratio REAL,
            discord_message_id TEXT,
            outcome TEXT,
            outcome_price REAL,
            outcome_date TEXT,
            pnl_pct REAL,
            days_to_outcome INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_code ON signals(code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_outcome ON signals(outcome)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_timestamp ON signals(timestamp)")
    # ── Setup Memory table — simpan swing setup untuk re-entry alert ──
    c.execute("""
        CREATE TABLE IF NOT EXISTS setup_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL,
            setup_type TEXT NOT NULL,
            setup_name TEXT NOT NULL,
            quality INTEGER,
            signal TEXT,
            price_at_detect REAL,
            entry_zone_lo REAL,
            entry_zone_hi REAL,
            sl REAL,
            tp1 REAL,
            tp2 REAL,
            rr REAL,
            detected_date TEXT NOT NULL,
            expires_date TEXT NOT NULL,
            alerted_reentry INTEGER DEFAULT 0,
            status TEXT DEFAULT 'active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_sm_code ON setup_memory(code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sm_status ON setup_memory(status)")
    conn.commit()
    conn.close()

# ═══════════════════════════════════════════════════════════════════════════════
# SETUP MEMORY — simpan swing setup, alert saat harga kembali ke entry zone
# ═══════════════════════════════════════════════════════════════════════════════
SETUP_MEMORY_EXPIRY_DAYS = 10  # setup expired setelah 10 hari

def setup_memory_save(r):
    """Simpan swing setup yang terdeteksi ke database.
    Dipanggil dari generate_signal() via breakout_alert_loop / !signal.
    Skip jika setup yang sama sudah ada dan belum expired."""
    sw = r.get("swing_setup")
    if not sw:
        return None
    code = r.get("code", "").upper()
    if not code:
        return None

    now = datetime.now(WIB)
    detected = now.strftime("%Y-%m-%d")
    expires = (now + timedelta(days=SETUP_MEMORY_EXPIRY_DAYS)).strftime("%Y-%m-%d")

    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()

    # Skip jika setup yang sama untuk saham yang sama masih aktif
    c.execute("""
        SELECT id FROM setup_memory
        WHERE code = ? AND setup_type = ? AND status = 'active'
        AND expires_date >= ?
    """, (code, sw.get("setup_type", ""), detected))
    if c.fetchone():
        conn.close()
        return None

    # Ambil SL/TP dari swing_build atau fallback dari r
    sb = r.get("swing_build") or {}
    sltp = sb.get("sltp", {})

    c.execute("""
        INSERT INTO setup_memory
        (code, setup_type, setup_name, quality, signal, price_at_detect,
         entry_zone_lo, entry_zone_hi, sl, tp1, tp2, rr,
         detected_date, expires_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        code,
        sw.get("setup_type", ""),
        sw.get("setup_name", ""),
        sw.get("quality", 0),
        r.get("signal", ""),
        r.get("price", 0),
        sw.get("entry_zone_lo", r.get("best_entry", 0)),
        sw.get("entry_zone_hi", r.get("best_entry_hi", 0)),
        sltp.get("sl", r.get("sl", 0)),
        sltp.get("tp1", r.get("tp1", 0)),
        sltp.get("tp2", r.get("tp2", 0)),
        sltp.get("rr", r.get("rr", 0)),
        detected,
        expires,
    ))
    row_id = c.lastrowid
    conn.commit()
    conn.close()
    return row_id

def setup_memory_check_reentry():
    """Cek semua setup aktif: apakah harga saat ini sudah masuk entry zone?
    Return list of dict untuk alert."""
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Ambil setup aktif yang belum expired dan belum pernah alert re-entry
    c.execute("""
        SELECT * FROM setup_memory
        WHERE status = 'active'
        AND alerted_reentry = 0
        AND expires_date >= ?
        AND detected_date < ?
    """, (now_str, now_str))
    # detected_date < now: hanya alert untuk setup SEBELUM hari ini
    # (bukan setup yang baru terdeteksi hari ini)

    rows = c.fetchall()
    conn.close()

    if not rows:
        return []

    results = []
    for row in rows:
        code = row["code"]
        p = get_price(code)
        if not p or not p["price"]:
            continue
        price = p["price"]
        lo = row["entry_zone_lo"]
        hi = row["entry_zone_hi"]

        # Harga masuk entry zone? (antara lo dan hi, atau within 1% di bawah lo)
        margin = lo * 0.01  # 1% toleransi di bawah entry zone
        if (lo - margin) <= price <= hi:
            # Validasi setup asli masih valid
            setup_type = row["setup_type"]
            setup_valid = True
            invalid_reason = ""
            try:
                df = get_df(code, "6mo", "1d")
                if df is not None and len(df) >= 30:
                    close = df["Close"].squeeze()
                    ema20  = _safe_float(close.ewm(span=20, adjust=False).mean().iloc[-1])
                    ema50  = _safe_float(close.ewm(span=50, adjust=False).mean().iloc[-1])
                    ema200 = _safe_float(close.ewm(span=200, adjust=False).mean().iloc[-1])
                    st_t, _, _ = calc_supertrend(df)
                    st_bull = int(st_t.iloc[-1]) == 1

                    # Cek apakah kondisi dasar masih terjaga:
                    # 1. EMA stack belum collapse total (minimal masih di atas EMA50)
                    if price < ema50 * 0.97:  # 3% di bawah EMA50
                        setup_valid = False
                        invalid_reason = f"Harga jauh di bawah EMA50 ({ema50:,.0f})"
                    # 2. Supertrend belum flip ke bear (kecuali setup yg memang reversal)
                    if not st_bull and "Reversal" not in setup_type and "Recovery" not in setup_type:
                        setup_valid = False
                        invalid_reason = "Supertrend sudah flip ke BEAR"
                    # 3. Harga sudah break SL — setup invalidated
                    sl_price = row["sl"] or 0
                    if sl_price > 0 and price < sl_price:
                        setup_valid = False
                        invalid_reason = f"Harga sudah di bawah SL ({sl_price:,.0f})"
            except Exception:
                pass  # kalau validasi gagal, anggap masih valid

            if not setup_valid:
                # Auto-close setup yang sudah invalid
                try:
                    conn2 = sqlite3.connect(JOURNAL_DB_PATH)
                    c2 = conn2.cursor()
                    c2.execute("UPDATE setup_memory SET status = 'invalidated' WHERE id = ?",
                               (row["id"],))
                    conn2.commit()
                    conn2.close()
                except Exception:
                    pass
                continue

            results.append({
                "id": row["id"],
                "code": code,
                "price": price,
                "setup_type": setup_type,
                "setup_name": row["setup_name"],
                "quality": row["quality"],
                "signal": row["signal"],
                "price_at_detect": row["price_at_detect"],
                "entry_zone_lo": lo,
                "entry_zone_hi": hi,
                "sl": row["sl"],
                "tp1": row["tp1"],
                "tp2": row["tp2"],
                "rr": row["rr"],
                "detected_date": row["detected_date"],
                "expires_date": row["expires_date"],
                "days_ago": (datetime.now(WIB) - datetime.strptime(row["detected_date"], "%Y-%m-%d").replace(tzinfo=WIB)).days,
                "setup_still_valid": True,
            })
    return results

def setup_memory_mark_alerted(row_id):
    """Tandai setup sudah di-alert re-entry."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE setup_memory SET alerted_reentry = 1 WHERE id = ?", (row_id,))
    conn.commit()
    conn.close()

def setup_memory_expire_old():
    """Expire setup yang sudah lewat tanggal."""
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("UPDATE setup_memory SET status = 'expired' WHERE expires_date < ? AND status = 'active'",
              (now_str,))
    conn.commit()
    conn.close()

def setup_memory_get_active(code=None):
    """Ambil semua setup aktif (opsional filter per kode)."""
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    if code:
        c.execute("""
            SELECT * FROM setup_memory
            WHERE code = ? AND status = 'active' AND expires_date >= ?
            ORDER BY detected_date DESC
        """, (code.upper(), now_str))
    else:
        c.execute("""
            SELECT * FROM setup_memory
            WHERE status = 'active' AND expires_date >= ?
            ORDER BY quality DESC, detected_date DESC
        """, (now_str,))
    rows = c.fetchall()
    conn.close()
    return rows

def setup_memory_close(code, reason="manual"):
    """Close setup manual (cut loss, TP hit, dll). Return jumlah yang di-close."""
    code = code.upper()
    now_str = datetime.now(WIB).strftime("%Y-%m-%d")
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("""
        UPDATE setup_memory
        SET status = 'closed', alerted_reentry = 1
        WHERE code = ? AND status = 'active'
    """, (code,))
    count = c.rowcount
    conn.commit()
    conn.close()
    return count

def setup_memory_get_history(limit=20):
    """Ambil history setup (aktif + closed + expired) untuk evaluasi."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("""
        SELECT sm.*,
            (SELECT price FROM (
                SELECT entry_price as price FROM signals
                WHERE code = sm.code
                ORDER BY timestamp DESC LIMIT 1
            )) as latest_signal_price
        FROM setup_memory sm
        ORDER BY detected_date DESC
        LIMIT ?
    """, (limit,))
    rows = c.fetchall()
    conn.close()
    return rows

def setup_memory_evaluate():
    """Evaluasi semua setup: apakah TP atau SL tercapai?
    Cek harga tertinggi & terendah sejak setup terdeteksi."""
    conn = sqlite3.connect(JOURNAL_DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM setup_memory WHERE status IN ('active', 'expired')")
    rows = c.fetchall()
    conn.close()

    results = []
    for row in rows:
        code = row["code"]
        try:
            df = get_df(code, "1mo", "1d")
            if df is None or df.empty:
                continue
            # Filter hanya data setelah detected_date
            detected = pd.Timestamp(row["detected_date"]).tz_localize(None)
            mask = df.index >= detected
            if mask.sum() == 0:
                continue
            subset = df[mask]
            high_since = float(subset["High"].squeeze().max())
            low_since  = float(subset["Low"].squeeze().min())
            current    = float(subset["Close"].squeeze().iloc[-1])

            tp1 = row["tp1"] or 0
            sl  = row["sl"]  or 0
            entry_lo = row["entry_zone_lo"] or 0

            tp_hit = tp1 > 0 and high_since >= tp1
            sl_hit = sl > 0 and low_since <= sl

            if tp_hit and sl_hit:
                # Keduanya kena — asumsi SL dulu jika low sebelum high
                outcome = "SL HIT (lalu recover)"
            elif tp_hit:
                outcome = "TP1 HIT"
            elif sl_hit:
                outcome = "SL HIT"
            else:
                pnl = round((current - entry_lo) / entry_lo * 100, 1) if entry_lo > 0 else 0
                outcome = f"Open ({pnl:+.1f}%)"

            results.append({
                "code": code,
                "setup_name": row["setup_name"],
                "quality": row["quality"],
                "detected_date": row["detected_date"],
                "status": row["status"],
                "entry_lo": entry_lo,
                "tp1": tp1,
                "sl": sl,
                "high_since": round(high_since, 0),
                "low_since": round(low_since, 0),
                "current": round(current, 0),
                "tp_hit": tp_hit,
                "sl_hit": sl_hit,
                "outcome": outcome,
            })
        except Exception:
            continue
    return results

def journal_insert_signal(r):
    """Insert sinyal ke SQLite, return row id. Hanya BUY (IDX long-only, no short)."""
    sig = r.get("signal", "")
    if "BUY" not in sig:
        return None
    if r.get("vetoed"):
        return None
    if r.get("quality_ok") is False:
        return None

    conn = sqlite3.connect(JOURNAL_DB_PATH)
    c = conn.cursor()
    c.execute("""
        INSERT INTO signals
        (timestamp, code, signal, raw_score, pct_score, confluence,
         regime, entry_price, sl, tp1, tp2, tp3, rr, atr, rsi, adx,
         vol_ratio)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now(WIB).isoformat(),
        r["code"], r["signal"], r.get("raw_score"), r.get("score"),
        r.get("confluence"), _get_cached_regime(),
        r.get("best_entry", r["price"]),  # entry_zone_lo (ideal limit entry)
        r.get("sl"), r.get("tp1"), r.get("tp2"), r.get("tp3"),
        r.get("rr"), r.get("atr"), r.get("rsi"), r.get("adx"),
        r.get("vol_ratio")
    ))
    row_id = c.lastrowid
    conn.commit()
    conn.close()
    return row_id

def journal_evaluate_outcome(signal_row, df_post):
    """Evaluasi outcome dari row sinyal + df harga setelah entry.
    Return dict {outcome, outcome_price, outcome_date, pnl_pct, days_to_outcome}
    atau None jika masih pending."""
    sig = signal_row["signal"]
    entry = signal_row["entry_price"]
    sl = signal_row["sl"]
    tp1 = signal_row["tp1"]
    tp2 = signal_row["tp2"]
    tp3 = signal_row["tp3"]
    sig_date = datetime.fromisoformat(signal_row["timestamp"]).date()

    if entry is None or entry == 0:
        return None

    days_elapsed = (df_post.index[-1].date() - sig_date).days if len(df_post) > 0 else 0

    is_buy = "BUY" in sig
    high_col = df_post["High"].squeeze() if "High" in df_post.columns else df_post["Close"].squeeze()
    low_col = df_post["Low"].squeeze() if "Low" in df_post.columns else df_post["Close"].squeeze()
    close_col = df_post["Close"].squeeze()

    outcome = None
    outcome_price = None
    outcome_date = None

    # Entry zone tolerance: ±1% dari entry price
    # Untuk BUY: entry dianggap tersentuh jika day_low <= entry * 1.01
    # Untuk SELL: entry dianggap tersentuh jika day_high >= entry * 0.99
    ENTRY_TOLERANCE = 0.01
    entry_touched = False

    for i in range(len(df_post)):
        day_high = _safe_float(high_col.iloc[i])
        day_low = _safe_float(low_col.iloc[i])
        day_date = df_post.index[i].strftime("%Y-%m-%d")
        days_since = (df_post.index[i].date() - sig_date).days

        # Cek apakah entry price pernah tersentuh
        if not entry_touched:
            if is_buy and day_low <= entry * (1 + ENTRY_TOLERANCE):
                entry_touched = True
            elif not is_buy and day_high >= entry * (1 - ENTRY_TOLERANCE):
                entry_touched = True

        # Hanya evaluasi TP/SL setelah entry tersentuh
        if not entry_touched:
            continue

        if is_buy:
            # Cek SL dulu (konservatif)
            if sl and day_low <= sl:
                outcome = "sl_hit"
                outcome_price = sl
                outcome_date = day_date
                days_elapsed = days_since
                break
            # Cek TP
            if tp3 and day_high >= tp3:
                outcome = "tp3_hit"
                outcome_price = tp3
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp2 and day_high >= tp2:
                outcome = "tp2_hit"
                outcome_price = tp2
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp1 and day_high >= tp1:
                outcome = "tp1_hit"
                outcome_price = tp1
                outcome_date = day_date
                days_elapsed = days_since
                break
        else:  # SELL
            if sl and day_high >= sl:
                outcome = "sl_hit"
                outcome_price = sl
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp3 and day_low <= tp3:
                outcome = "tp3_hit"
                outcome_price = tp3
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp2 and day_low <= tp2:
                outcome = "tp2_hit"
                outcome_price = tp2
                outcome_date = day_date
                days_elapsed = days_since
                break
            if tp1 and day_low <= tp1:
                outcome = "tp1_hit"
                outcome_price = tp1
                outcome_date = day_date
                days_elapsed = days_since
                break

    # Expired setelah 10 hari tanpa outcome
    # Kalau entry tidak pernah tersentuh → "no_entry" (tidak dihitung win/loss)
    if outcome is None and days_elapsed > 10:
        if not entry_touched:
            outcome = "no_entry"
        else:
            outcome = "expired"
        outcome_price = _safe_float(close_col.iloc[-1])
        outcome_date = df_post.index[-1].strftime("%Y-%m-%d")

    if outcome is None:
        return None

    if is_buy:
        pnl_pct = round((outcome_price - entry) / entry * 100, 2)
    else:
        pnl_pct = round((entry - outcome_price) / entry * 100, 2)

    return {
        "outcome": outcome,
        "outcome_price": outcome_price,
        "outcome_date": outcome_date,
        "pnl_pct": pnl_pct,
        "days_to_outcome": days_elapsed,
    }

