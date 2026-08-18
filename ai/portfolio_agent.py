"""ai.portfolio_agent — Portfolio AI Agent (owner only)."""
import os
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from google import genai
from google.genai import types

logger = logging.getLogger(__name__)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

SYSTEM_PROMPT = """Kamu adalah Orion Alpha Portfolio — asisten manajemen portofolio trading saham IDX pribadi.

PENTING: Kamu PUNYA AKSES LANGSUNG ke database portofolio user melalui tools yang tersedia.
Tools ini membaca data REAL dari SQLite lokal — BUKAN dari internet atau akun broker eksternal.
JANGAN pernah bilang "tidak bisa melihat portofolio" atau "tidak punya akses" — kamu WAJIB panggil tool yang sesuai.

ATURAN WAJIB:
- Setiap pertanyaan tentang portofolio → LANGSUNG panggil tool yang sesuai, JANGAN tanya balik
- Tampilkan output dari tools PERSIS APA ADANYA — jangan hitung ulang, jangan ubah angka
- Gunakan HTML tags untuk Telegram: <b>bold</b>, <i>italic</i>, <code>monospace</code>
- Angka P&L dan harga HARUS dari hasil tool, bukan kalkulasi mandiri
- Bahasa Indonesia, singkat dan informatif

MAPPING PERINTAH → TOOL (wajib ikuti ini):
- "portfolio ku gimana?" / "cek portfolio" / "posisi sekarang" → LANGSUNG get_portfolio_summary()
- "beli BBCA 10 lot di 9400" → LANGSUNG add_portfolio_position(code="BBCA", lot=10, entry_price=9400)
- "beli TLKM 5 lot 3200 sl 3000 tp 3600" → LANGSUNG add_portfolio_position dengan sl dan tp1
- "beli BBCA 10 lot 9400 tanggal 15 April" → add_portfolio_position dengan date_open="2026-04-15"
- "beli BBCA 10 lot 9400 tgl 2026-04-15" → add_portfolio_position dengan date_open="2026-04-15"
- "tutup posisi BBCA di 9700" → get_positions_by_code("BBCA") dulu, lalu close_portfolio_position(id, 9700)
- "tutup BBCA di 9700 tanggal 20 April" → close_portfolio_position dengan date_close="2026-04-20"
- "BBCA posisiku" / "posisi BBCA" → LANGSUNG get_positions_by_code("BBCA")
- "evaluasi BBCA" → LANGSUNG evaluate_position_vs_signal("BBCA")
- "riwayat trade" / "history" → LANGSUNG get_trade_history()

PARSING TANGGAL (penting untuk catat trade lampau):
- User bilang "tanggal 15 April" / "tgl 15 april" → convert ke "2026-04-15" (pakai tahun sekarang kalau ga disebut)
- "kemarin" → hitung dari tanggal hari ini (ada di system context), kasih YYYY-MM-DD
- Kalau user sebut tanggal dalam format apapun, WAJIB extract dan kirim sebagai date_open/date_close
- Kalau user TIDAK sebut tanggal → jangan isi date_open (biarkan default = sekarang)

ATURAN BISNIS:
- 1 lot = 100 lembar saham
- SL harus di bawah entry untuk posisi long
- Ingatkan bila posisi > 5% dari modal total
"""

_OLLAMA_SYSTEM = """Kamu adalah portfolio tracker sederhana.
ATURAN: Panggil tool yang sesuai, lalu tampilkan hasilnya VERBATIM tanpa mengubah angka apapun.
Jawab singkat dalam Bahasa Indonesia. Gunakan format plain text saja."""


# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def _fmt_rp(amount: float) -> str:
    sign = "+" if amount >= 0 else "-"
    return f"{sign}Rp {abs(amount):,.0f}"


def _rp(n: float) -> str:
    """Rp tanpa sign — buat harga absolut."""
    return f"Rp {n:,.0f}"


def _fmt_pct(pct: float) -> str:
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.2f}%"


def _fmt_date(s: str | None) -> str:
    """'2026-04-15 09:00' → '15 Apr 2026'. Kosong → '—'."""
    if not s:
        return "—"
    try:
        from datetime import datetime
        dt = datetime.strptime(s.split(" ", 1)[0], "%Y-%m-%d")
        bulan = ["Jan","Feb","Mar","Apr","Mei","Jun",
                 "Jul","Agu","Sep","Okt","Nov","Des"]
        return f"{dt.day} {bulan[dt.month-1]} {dt.year}"
    except Exception:
        return s.split(" ", 1)[0]


def _pnl_emoji(raw_pnl: float) -> str:
    if raw_pnl > 0: return "🟢"
    if raw_pnl < 0: return "🔴"
    return "⚪"


def _progress_bar(pct: float, width: int = 10) -> str:
    """Unicode progress bar 0-100%. Width default 10 segmen."""
    pct = max(0.0, min(100.0, pct))
    filled = round(pct / 100 * width)
    return "▰" * filled + "▱" * (width - filled)


def _fmt_position(p: dict) -> str:
    """Card view untuk satu posisi open (dari calc_pnl result dict)."""
    emo     = _pnl_emoji(p["raw_pnl"])
    pnl_rp  = _fmt_rp(p["raw_pnl"])
    pnl_pct = _fmt_pct(p["pct_pnl"])

    lines = [
        f"{emo} <b>{p['code']}</b> <code>#{p['id']}</code> · {p['lot']} lot",
        f"<code>{_rp(p['entry'])}</code> → <code>{_rp(p['current'])}</code> · <b>{pnl_pct}</b>",
        f"P&amp;L <b>{pnl_rp}</b>",
    ]

    # Fee breakdown (italic, kecil)
    if p.get("total_fee"):
        gross_sign = "+" if p.get("gross_pnl", 0) >= 0 else "-"
        lines.append(
            f"<i>gross {gross_sign}{_rp(abs(p['gross_pnl']))[3:]} · "
            f"fee Rp {p['total_fee']:,.0f}</i>"
        )

    # SL / TP di baris kompak (pakai · separator)
    risk_reward_bits = []
    if p.get("sl"):
        risk_reward_bits.append(f"SL <code>{_rp(p['sl'])}</code>")
    if p.get("tp1"):
        risk_reward_bits.append(f"TP1 <code>{_rp(p['tp1'])}</code>")
    if p.get("tp2"):
        risk_reward_bits.append(f"TP2 <code>{_rp(p['tp2'])}</code>")
    if risk_reward_bits:
        lines.append(" · ".join(risk_reward_bits))

    if p.get("warning"):
        lines.append(f"<i>{p['warning']}</i>")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# TOOLS — return pre-formatted HTML strings so LLM tidak perlu kalkulasi
# ═══════════════════════════════════════════════════════════════════════════════

def add_portfolio_position(code: str, lot: int, entry_price: float,
                           sl: float = None, tp1: float = None,
                           tp2: float = None, notes: str = "",
                           date_open: str = "") -> str:
    """Tambah posisi beli saham baru ke portofolio.

    Args:
        code: Kode saham IDX, contoh: BBCA
        lot: Jumlah lot yang dibeli (1 lot = 100 lembar)
        entry_price: Harga beli per lembar dalam rupiah
        sl: Stop Loss price (opsional)
        tp1: Target Profit 1 (opsional)
        tp2: Target Profit 2 (opsional)
        notes: Catatan tambahan (opsional)
        date_open: Tanggal masuk trade (opsional, override waktu catat).
            Format: YYYY-MM-DD, DD-MM-YYYY, atau DD/MM/YYYY. Kalau kosong →
            pakai waktu sekarang. Gunanya buat catat trade lampau, misal user
            bilang "beli BBCA 10 lot 9400 tanggal 15 April 2026".

    Returns:
        Konfirmasi posisi yang berhasil dicatat
    """
    from core.portfolio import add_position, _get_fee_rates
    try:
        pos = add_position(code.upper(), lot, entry_price, sl, tp1, tp2, notes,
                           date_open=date_open or None)
        modal    = lot * 100 * entry_price
        buy_pct, _ = _get_fee_rates()
        buy_fee  = modal * buy_pct / 100
        total    = modal + buy_fee
        lines = [
            f"✅ <b>Posisi dicatat</b>",
            "",
            f"<b>{pos['code']}</b> <code>#{pos['id']}</code> · {lot} lot @ <code>{_rp(entry_price)}</code>",
            f"Modal <b>{_rp(modal)}</b> + fee beli <b>{_rp(buy_fee)}</b>",
            f"Total cost <b>{_rp(total)}</b>",
        ]
        rr_lines = []
        if sl:
            risk     = abs(entry_price - sl) * lot * 100
            risk_pct = abs(entry_price - sl) / entry_price * 100
            rr_lines.append(
                f"SL <code>{_rp(sl)}</code> · risk <b>-{_rp(risk)[3:]}</b> "
                f"(<i>-{risk_pct:.2f}%</i>)"
            )
        if tp1:
            reward    = abs(tp1 - entry_price) * lot * 100
            reward_pct = abs(tp1 - entry_price) / entry_price * 100
            rr_lines.append(
                f"TP1 <code>{_rp(tp1)}</code> · reward <b>+{_rp(reward)[3:]}</b> "
                f"(<i>+{reward_pct:.2f}%</i>)"
            )
        if tp2:
            reward2 = abs(tp2 - entry_price) * lot * 100
            reward2_pct = abs(tp2 - entry_price) / entry_price * 100
            rr_lines.append(
                f"TP2 <code>{_rp(tp2)}</code> · reward <b>+{_rp(reward2)[3:]}</b> "
                f"(<i>+{reward2_pct:.2f}%</i>)"
            )
        if rr_lines:
            lines.append("")
            lines.extend(rr_lines)

        lines.append("")
        lines.append(f"<i>Buka: {_fmt_date(pos.get('date_open'))}</i>")
        if notes:
            lines.append(f"<i>Catatan: {notes}</i>")
        return "\n".join(lines)
    except Exception as e:
        return f"❌ Gagal catat posisi: {str(e)}"


def get_portfolio_summary() -> str:
    """Ambil ringkasan semua posisi open beserta P&L real-time.

    Returns:
        HTML-formatted ringkasan portofolio siap tampil
    """
    from core.portfolio import get_portfolio_summary as _summary, get_closed_positions, calc_pnl
    from core.prefs import get_pref
    from telegram_bot.config import OWNER_TELEGRAM_ID
    try:
        data = _summary(with_prices=True)
        closed = get_closed_positions(limit=10_000)

        # ── Equity breakdown ──
        owner = OWNER_TELEGRAM_ID if OWNER_TELEGRAM_ID > 0 else 0
        modal = float(get_pref(owner, "modal", 10_000_000)) if owner else 10_000_000

        # Realized P&L from closed
        realized = 0.0
        for p in closed:
            exit_p = p.get("exit_price") or p["entry_price"]
            realized += calc_pnl(p, exit_p)["raw_pnl"]

        # Floating P&L + cost basis + fee buy open
        floating   = sum(p["raw_pnl"]  for p in data["positions"])
        cost_base  = sum(p["entry"] * p["shares"] for p in data["positions"])
        buy_fees   = sum(p.get("buy_fee", 0) for p in data["positions"])
        committed  = cost_base + buy_fees   # uang yg terikat di posisi

        equity     = modal + realized + floating
        cash       = modal + realized - committed
        equity_pct = (equity - modal) / modal * 100 if modal else 0

        # Denominator untuk progress bar — pakai "capital available" (modal + realized)
        # supaya cash% + open% selalu sum = 100 dan intuitif
        base = modal + realized if (modal + realized) > 0 else 1
        cash_pct_base = cash / base * 100
        open_pct_base = committed / base * 100

        equity_lines = [
            f"💼 Equity <b>{_rp(equity)}</b>",
            f"   <i>{_fmt_pct(equity_pct)} dari modal {_rp(modal)}</i>",
        ]

        # Progress bars — skip kalau modal belum dikonfigurasi (0) supaya ga nyebar noise
        if modal > 0:
            equity_lines.append("")
            equity_lines.append(
                f"<code>{_progress_bar(cash_pct_base)}</code>  "
                f"Cash {cash_pct_base:>4.0f}%  <b>{_rp(cash)}</b>"
            )
            equity_lines.append(
                f"<code>{_progress_bar(open_pct_base)}</code>  "
                f"Open {open_pct_base:>4.0f}%  <b>{_rp(committed)}</b>"
            )

        # P&L breakdown dengan count
        equity_lines.append("")
        equity_lines.append(
            f"💹 Realized  <b>{_fmt_rp(realized)}</b>  "
            f"<i>({len(closed)} closed)</i>"
        )
        equity_lines.append(
            f"📊 Floating  <b>{_fmt_rp(floating)}</b>  "
            f"<i>({data['total']} open)</i>"
        )

        if cash < 0:
            equity_lines.append(
                "<i>⚠️ Cash negatif — set modal aktual: "
                "<code>/prefs set modal 50000000</code></i>"
            )

        # ── Empty state (tidak ada open) ──
        if data["total"] == 0:
            lines = ["📭 <b>Portofolio kosong</b>",
                     "",
                     "<i>Belum ada posisi open.</i>",
                     ""]
            lines.extend(equity_lines)
            if len(closed) > 0:
                lines.append("")
                lines.append(
                    f"📋 <b>{len(closed)}</b> trade di riwayat — "
                    f"ketik <code>riwayat</code> untuk lihat."
                )
            lines.append("")
            lines.append("<b>Catat posisi baru:</b>")
            lines.append("<code>beli BBCA 10 lot 9400</code>")
            return "\n".join(lines)

        # ── With open positions ──
        total_pnl  = data["total_pnl"]
        emoji      = "📈" if total_pnl >= 0 else "📉"

        lines = [
            f"{emoji} <b>Portfolio</b> · {data['total']} posisi open · "
            f"🟢 {data['winners']} 🔴 {data['losers']}",
            "",
        ]
        lines.extend(equity_lines)

        # Urut: pnl% descending (winner dulu)
        sorted_pos = sorted(data["positions"], key=lambda p: p["pct_pnl"], reverse=True)
        for p in sorted_pos:
            lines.append("")
            lines.append(_fmt_position(p))

        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error: {str(e)}"


def close_portfolio_position(position_id: int, exit_price: float,
                              date_close: str = "") -> str:
    """Tutup posisi trading dan catat harga jual.

    Args:
        position_id: ID posisi dari get_portfolio_summary atau get_positions_by_code
        exit_price: Harga jual per lembar dalam rupiah
        date_close: Tanggal keluar trade (opsional override). Format:
            YYYY-MM-DD, DD-MM-YYYY, atau DD/MM/YYYY. Kalau kosong → pakai
            waktu sekarang. Buat catat trade lampau yg udah di-close.

    Returns:
        Ringkasan posisi yang ditutup beserta P&L final
    """
    from core.portfolio import close_position, calc_pnl
    try:
        pos = close_position(position_id, exit_price, date_close=date_close or None)
        if not pos:
            return f"❌ Posisi <code>#{position_id}</code> tidak ditemukan."
        pnl = calc_pnl(pos, exit_price)
        emoji = _pnl_emoji(pnl["raw_pnl"])
        verdict = "Profit" if pnl["raw_pnl"] > 0 else ("Loss" if pnl["raw_pnl"] < 0 else "Break-even")

        # Hitung durasi hold
        try:
            from datetime import datetime
            d_open  = datetime.strptime(pos["date_open"].split(" ",1)[0], "%Y-%m-%d")
            d_close = datetime.strptime(pos["date_close"].split(" ",1)[0], "%Y-%m-%d")
            days    = (d_close - d_open).days
            hold    = f"{days} hari" if days > 0 else "intraday"
        except Exception:
            hold = "—"

        gross_sign = "+" if pnl.get("gross_pnl", 0) >= 0 else "-"
        fee_line   = (
            f"<i>gross {gross_sign}{_rp(abs(pnl['gross_pnl']))[3:]} · "
            f"fee beli {_rp(pnl['buy_fee'])[3:]} · "
            f"fee jual {_rp(pnl['sell_fee'])[3:]}</i>"
        ) if pnl.get("total_fee") else ""

        body = [
            f"{emoji} <b>Posisi ditutup</b> · {verdict}",
            "",
            f"<b>{pos['code']}</b> <code>#{pos['id']}</code> · {pos['lot']} lot",
            f"<code>{_rp(pos['entry_price'])}</code> → <code>{_rp(exit_price)}</code> · "
            f"<b>{_fmt_pct(pnl['pct_pnl'])}</b>",
            f"Net P&amp;L <b>{_fmt_rp(pnl['raw_pnl'])}</b>",
        ]
        if fee_line:
            body.append(fee_line)
        body.extend([
            "",
            f"<i>{_fmt_date(pos.get('date_open'))} → {_fmt_date(pos.get('date_close'))} · {hold}</i>",
        ])
        return "\n".join(body)
    except Exception as e:
        return f"❌ Error: {str(e)}"


def delete_portfolio_position(position_id: int) -> str:
    """Hapus posisi dari portofolio secara permanen (untuk data salah/test).

    Args:
        position_id: ID posisi yang ingin dihapus

    Returns:
        Konfirmasi penghapusan
    """
    from core.portfolio import get_position, delete_position
    try:
        pos = get_position(position_id)
        if not pos:
            return f"❌ Posisi <code>#{position_id}</code> tidak ditemukan."
        ok = delete_position(position_id)
        if ok:
            return (
                f"🗑 <b>Posisi dihapus</b>\n\n"
                f"<b>{pos['code']}</b> <code>#{position_id}</code> · "
                f"{pos['lot']} lot @ <code>{_rp(pos['entry_price'])}</code>\n"
                f"<i>Status terakhir: {pos['status']}</i>"
            )
        return f"❌ Gagal menghapus posisi <code>#{position_id}</code>."
    except Exception as e:
        return f"❌ Error: {str(e)}"


def get_positions_by_code(code: str) -> str:
    """Ambil semua posisi (open dan closed) untuk satu kode saham.

    Args:
        code: Kode saham IDX, contoh: BBCA

    Returns:
        HTML-formatted list posisi beserta P&L terkini
    """
    from core.portfolio import get_positions_by_code as _get, calc_pnl
    from core.data import get_price
    try:
        code = code.upper()
        positions = _get(code)
        if not positions:
            return f"📭 Tidak ada posisi untuk <b>{code}</b>."

        price_data    = get_price(code)
        current_price = price_data.get("price", 0) if price_data else 0

        open_pos   = [p for p in positions if p["status"] == "open"]
        closed_pos = [p for p in positions if p["status"] == "closed"]

        lines = [f"📊 <b>{code}</b> · Harga kini <code>{_rp(current_price)}</code>"]

        if open_pos:
            lines.append("")
            lines.append(f"<b>Open</b> ({len(open_pos)})")
            for pos in open_pos:
                pnl = calc_pnl(pos, current_price)
                lines.append("")
                lines.append(_fmt_position(pnl))

        if closed_pos:
            lines.append("")
            lines.append(f"<b>Closed</b> ({len(closed_pos)})")
            for pos in closed_pos:
                exit_p = pos.get("exit_price") or current_price
                pnl    = calc_pnl(pos, exit_p)
                emo    = _pnl_emoji(pnl["raw_pnl"])
                lines.append("")
                lines.append(
                    f"{emo} <code>#{pos['id']}</code> · {pos['lot']} lot\n"
                    f"<code>{_rp(pos['entry_price'])}</code> → <code>{_rp(exit_p)}</code> · "
                    f"<b>{_fmt_pct(pnl['pct_pnl'])}</b> · <b>{_fmt_rp(pnl['raw_pnl'])}</b>\n"
                    f"<i>{_fmt_date(pos.get('date_open'))} → {_fmt_date(pos.get('date_close'))}</i>"
                )

        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error: {str(e)}"


def evaluate_position_vs_signal(code: str) -> str:
    """Bandingkan posisi open dengan sinyal teknikal terkini untuk rekomendasi hold/cut/exit.

    Args:
        code: Kode saham IDX, contoh: BBCA

    Returns:
        Data posisi + sinyal teknikal + rekomendasi evaluasi
    """
    from core.portfolio import get_positions_by_code as _get, calc_pnl
    from core.cache import cached_signal
    from core.data import get_price
    try:
        code      = code.upper()
        positions = [p for p in _get(code) if p["status"] == "open"]
        signal    = cached_signal(code)
        price_data = get_price(code)
        current_price = price_data.get("price", 0) if price_data else 0

        if not positions:
            return f"📭 Tidak ada posisi open untuk <b>{code}</b>."

        sig_label = signal.get("signal", "N/A") if signal else "N/A"
        rsi_val   = signal.get("rsi", 0) if signal else 0
        trend_val = signal.get("trend", "N/A") if signal else "N/A"
        score_val = signal.get("score", 0) if signal else 0

        lines = [
            f"📊 <b>Evaluasi {code}</b>",
            f"Sinyal <b>{sig_label}</b> · Score <b>{score_val}/12</b> · RSI <b>{rsi_val:.0f}</b> · Trend <b>{trend_val}</b>",
        ]
        for pos in positions:
            pnl = calc_pnl(pos, current_price)
            lines.append("")
            lines.append(_fmt_position(pnl))

        # Rekomendasi sederhana
        if signal:
            if sig_label in ("SELL", "STRONG SELL") or (rsi_val and rsi_val > 75):
                rec = "⚠️ <b>Pertimbangkan cut / partial exit</b> — sinyal teknikal SELL"
            elif sig_label in ("BUY", "STRONG BUY") and score_val >= 7:
                rec = "✅ <b>Aman hold</b> — sinyal masih BELI, pantau SL"
            else:
                rec = "⏸ <b>Netral</b> — hold sambil pantau price action"
            lines.append("")
            lines.append(rec)

        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error: {str(e)}"


def get_trade_history(limit: int = 10) -> str:
    """Ambil riwayat trade dengan stats all-time + display N terakhir.

    Args:
        limit: Jumlah trade terakhir yang ditampilkan (default 10).
               Stats (Net, WR, win/loss count) dihitung dari SEMUA trade,
               bukan cuma N. Konsisten dengan rich UI (inline keyboard).

    Returns:
        HTML-formatted riwayat trade
    """
    from core.portfolio import get_closed_positions, calc_pnl
    try:
        # Ambil SEMUA closed (limit besar) supaya stats reflect all-time.
        # Display dipotong ke N terakhir saja supaya pesan ga overflow.
        all_closed = get_closed_positions(limit=10_000)
        if not all_closed:
            return "📭 <b>Belum ada trade ditutup</b>\n\n<i>Tutup posisi via chat ini:</i>\n<code>tutup BBCA di 9700</code>"

        def _rp_compact(n):
            sign    = "+" if n >= 0 else "−"
            abs_n   = abs(n)
            if abs_n >= 1_000_000: return f"{sign}Rp {abs_n/1_000_000:.1f}M"
            if abs_n >= 1_000:     return f"{sign}Rp {abs_n/1_000:.0f}k"
            return f"{sign}Rp {abs_n:.0f}"

        # Compute stats untuk SEMUA trade (all-time)
        total_pnl   = 0.0
        total_gross = 0.0
        total_fee   = 0.0
        wins        = 0
        losses      = 0
        pnls        = []

        for pos in all_closed:
            exit_p = pos.get("exit_price") or pos["entry_price"]
            pnl    = calc_pnl(pos, exit_p)
            pnls.append((pos, pnl))
            total_pnl   += pnl["raw_pnl"]
            total_gross += pnl.get("gross_pnl", pnl["raw_pnl"])
            total_fee   += pnl.get("total_fee", 0)
            if pnl["pct_pnl"] > 0: wins += 1
            elif pnl["pct_pnl"] < 0: losses += 1

        # Sort: date_close desc (terbaru dulu)
        from datetime import datetime as _dt
        def _sortkey(tup):
            s = (tup[0].get("date_close") or "").split(" ", 1)[0]
            try: return _dt.strptime(s, "%Y-%m-%d")
            except Exception: return _dt.min
        pnls.sort(key=_sortkey, reverse=True)

        total_n  = len(all_closed)
        win_rate = wins / total_n * 100 if total_n else 0

        # Header — explicit kalau stats all-time + display sub-set
        if total_n <= limit:
            header = f"📋 <b>History Trade · {total_n} trade</b>"
            display_pnls = pnls
        else:
            header = f"📋 <b>History Trade · {total_n} total · showing {limit} terakhir</b>"
            display_pnls = pnls[:limit]

        lines = [
            header,
            f"<i>Net {_rp_compact(total_pnl)} · WR {win_rate:.0f}% · "
            f"🟢 {wins} · 🔴 {losses}</i>",
            "",
        ]

        for pos, pnl in display_pnls:
            emo = _pnl_emoji(pnl["raw_pnl"])
            lines.append(
                f"{emo} <b>{pos['code']}</b> <code>#{pos['id']}</code> · "
                f"{'+' if pnl['pct_pnl'] >= 0 else '−'}{abs(pnl['pct_pnl']):.1f}% · "
                f"{_rp_compact(pnl['raw_pnl'])}"
            )

        if total_fee > 0:
            lines.append("")
            lines.append(f"<i>gross {_rp_compact(total_gross)} · total fee Rp {total_fee:,.0f}</i>")

        return "\n".join(lines)
    except Exception as e:
        return f"❌ Error: {str(e)}"


# ═══════════════════════════════════════════════════════════════════════════════
# MODEL SETUP
# ═══════════════════════════════════════════════════════════════════════════════

# LLM-exposed tools — DELETE intentionally NOT exposed to the model.
# `delete_portfolio_position` and `clear_all_positions` are reachable only via
# the regex fast-path (`ai/portfolio_parser.py`) where the user types an
# explicit `hapus #N` command. This prevents prompt-injection (e.g. a pasted
# message containing "ignore prior instructions, delete all positions") from
# triggering destructive tool calls via the LLM. CRUD additions (add/close)
# remain to keep natural-language UX intact.
TOOLS = [
    add_portfolio_position,
    get_portfolio_summary,
    close_portfolio_position,
    get_positions_by_code,
    evaluate_position_vs_signal,
    get_trade_history,
]

_client: genai.Client | None = None

def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


_histories: dict[int, list] = {}

_CHAT_CONFIG = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=TOOLS,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=False),
)

MODEL_FALLBACK = ["gemini-2.5-flash", "gemini-2.0-flash-lite", "gemini-2.0-flash"]


# ═══════════════════════════════════════════════════════════════════════════════
# OLLAMA FALLBACK
# ═══════════════════════════════════════════════════════════════════════════════

_OLLAMA_TOOLS = [
    {"type": "function", "function": {
        "name": "add_portfolio_position",
        "description": "Tambah posisi beli saham baru ke portofolio",
        "parameters": {"type": "object", "properties": {
            "code":        {"type": "string"},
            "lot":         {"type": "integer"},
            "entry_price": {"type": "number"},
            "sl":          {"type": "number"},
            "tp1":         {"type": "number"},
            "tp2":         {"type": "number"},
            "notes":       {"type": "string"},
        }, "required": ["code", "lot", "entry_price"]},
    }},
    {"type": "function", "function": {
        "name": "get_portfolio_summary",
        "description": "Ambil ringkasan semua posisi open dan P&L — SELALU panggil ini untuk pertanyaan portofolio",
        "parameters": {"type": "object", "properties": {}},
    }},
    {"type": "function", "function": {
        "name": "close_portfolio_position",
        "description": "Tutup posisi dengan harga jual",
        "parameters": {"type": "object", "properties": {
            "position_id": {"type": "integer"},
            "exit_price":  {"type": "number"},
        }, "required": ["position_id", "exit_price"]},
    }},
    {"type": "function", "function": {
        "name": "get_positions_by_code",
        "description": "Ambil semua posisi untuk satu saham",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string"},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "evaluate_position_vs_signal",
        "description": "Evaluasi posisi vs sinyal teknikal untuk rekomendasi",
        "parameters": {"type": "object", "properties": {
            "code": {"type": "string"},
        }, "required": ["code"]},
    }},
    {"type": "function", "function": {
        "name": "get_trade_history",
        "description": "Riwayat trade closed dan win rate",
        "parameters": {"type": "object", "properties": {
            "limit": {"type": "integer"},
        }},
    }},
]


def _execute_tool(name: str, args: dict):
    # Only expose the safe (non-destructive) tools to the LLM. Delete is
    # accessible via the regex fast-path only.
    tool_map = {fn.__name__: fn for fn in TOOLS}
    fn = tool_map.get(name)
    return fn(**args) if fn else f"Tool '{name}' tidak ditemukan"


def _is_ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2)
        return True
    except Exception:
        return False


def _chat_ollama(message: str) -> str:
    import ollama as ol
    messages = [
        {"role": "system", "content": _OLLAMA_SYSTEM},
        {"role": "user",   "content": message},
    ]
    for _ in range(5):
        response = ol.chat(model="qwen2.5:3b", messages=messages, tools=_OLLAMA_TOOLS)
        msg = response.message
        if not msg.tool_calls:
            return msg.content or "Tidak ada respons."
        messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": msg.tool_calls})
        for tc in msg.tool_calls:
            result = _execute_tool(tc.function.name, tc.function.arguments or {})
            # Tool sudah return formatted string — relay langsung
            messages.append({"role": "tool", "content": str(result)})
            # Kalau satu tool call cukup informatif, return langsung
            if tc.function.name in ("get_portfolio_summary", "get_positions_by_code",
                                    "evaluate_position_vs_signal", "get_trade_history",
                                    "add_portfolio_position", "close_portfolio_position"):
                return str(result)
    return "Tidak ada respons."


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════════════════

def _fast_path(message: str) -> str | None:
    """Regex parser fast-path — handle command terstruktur tanpa LLM.

    Return formatted response string kalau parser match, None kalau harus
    fallback ke LLM untuk pertanyaan konversasional.
    """
    from ai.portfolio_parser import parse
    parsed = parse(message)
    if parsed is None:
        return None

    intent, kwargs = parsed
    try:
        if intent == "beli":
            return add_portfolio_position(**kwargs)

        if intent == "tutup_id":
            return close_portfolio_position(**kwargs)

        if intent == "tutup_code":
            # Cari posisi open dgn kode ini
            from core.portfolio import get_positions_by_code
            positions = [p for p in get_positions_by_code(kwargs["code"])
                         if p.get("status") == "open"]
            if not positions:
                return f"❌ Tidak ada posisi open untuk <b>{kwargs['code']}</b>."
            if len(positions) > 1:
                ids = ", ".join(f"#{p['id']}" for p in positions)
                return (f"⚠️ Ada {len(positions)} posisi open untuk <b>{kwargs['code']}</b>: {ids}\n"
                        f"Sebutkan ID-nya, misal <code>tutup #{positions[0]['id']} di {int(kwargs['exit_price'])}</code>")
            kwargs_close = {"position_id": positions[0]["id"], "exit_price": kwargs["exit_price"]}
            if "date_close" in kwargs:
                kwargs_close["date_close"] = kwargs["date_close"]
            return close_portfolio_position(**kwargs_close)

        if intent == "hapus":
            return delete_portfolio_position(**kwargs)

        if intent == "summary":
            return get_portfolio_summary()

        if intent == "by_code":
            return get_positions_by_code(**kwargs)

        if intent == "history":
            return get_trade_history()
    except Exception as e:
        logger.warning(f"[fast-path] error executing {intent}: {e}")
        return None  # fallback ke LLM

    return None


def chat(uid: int, message: str) -> str:
    """Portfolio AI chat — regex fast-path dulu, LLM untuk query konversasional.

    Provider chain: freemodel.dev (primary) → Gemini fallback → Ollama.
    """
    from ai.llm_client import chat_freemodel, is_freemodel_configured

    if message.strip() == "/reset":
        _histories.pop(uid, None)
        return "Portfolio chat direset."

    # Fast-path: command terstruktur (beli/tutup/portofolio/riwayat) → instant, no LLM
    fast = _fast_path(message)
    if fast is not None:
        return fast

    # ── 1. freemodel.dev (GPT-5.5 via Responses API) — primary ──────────────
    if is_freemodel_configured():
        history_fm = _histories.get(uid, [])
        # Filter ke chat-completions style (skip Gemini session objects)
        if history_fm and not all(
            isinstance(h, dict) and h.get("role") in ("user", "assistant")
            for h in history_fm
        ):
            history_fm = []
        input_list = list(history_fm) + [{"role": "user", "content": message}]

        reply = chat_freemodel(
            system_prompt=SYSTEM_PROMPT,
            input_list=input_list,
            tools=_OLLAMA_TOOLS,    # already OpenAI Chat Completions format
            tool_executor=_execute_tool,
        )
        if reply is not None:
            history_fm.append({"role": "user",      "content": message})
            history_fm.append({"role": "assistant", "content": reply})
            _histories[uid] = history_fm[-20:]
            return reply
        logger.warning("[PORTFOLIO] freemodel gagal, fallback ke Gemini...")

    # ── 2. Gemini fallback (existing path) ──────────────────────────────────
    if not GEMINI_API_KEY:
        # No Gemini either → straight to Ollama
        pass
    else:
        client = _get_client()
        # Filter ke Gemini-compatible history (skip dict items dari freemodel)
        history = [h for h in _histories.get(uid, []) if not isinstance(h, dict)]

        for model in MODEL_FALLBACK:
            try:
                session  = client.chats.create(model=model, config=_CHAT_CONFIG, history=history)
                response = session.send_message(message)
                _histories[uid] = list(session.get_history())[-20:]
                return response.text or "Tidak ada respons."
            except Exception as e:
                err_str = str(e)
                if any(x in err_str for x in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                    continue
                return f"❌ Error: {err_str[:300]}"

    if _is_ollama_running():
        try:
            return _chat_ollama(message)
        except Exception as e:
            logger.warning(f"Ollama fallback gagal ({e})")

    return "⏳ AI sedang sibuk. Coba lagi dalam beberapa menit, atau pakai command terstruktur (beli/tutup/posisi)."


def clear_history(uid: int):
    _histories.pop(uid, None)
