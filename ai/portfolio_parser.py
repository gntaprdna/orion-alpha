"""ai.portfolio_parser — Fast-path regex parser for portfolio commands.

Parse common natural-language commands tanpa LLM:
    beli BBCA 10 lot 9400 sl 9200 tp 9700 tgl 15 April
    tutup BBCA di 9700 tgl 2026-04-20
    tutup #3 di 9700
    hapus #3
    portfolio / posisi / cek porto
    BBCA posisiku / posisi BBCA
    riwayat / history

Return (intent: str, kwargs: dict) or None (fallback to LLM).
"""
import re
from datetime import datetime
from core.config import WIB


# ── Normalisasi angka Indonesia (9.400 / 9,400 / 9400) ────────────────────────
def _parse_price(s: str) -> float:
    s = s.strip()
    # Kalau ada dot DAN comma: dot = thousands, comma = decimal (Indonesian)
    if "." in s and "," in s:
        return float(s.replace(".", "").replace(",", "."))
    # Multi dot = thousands (9.400.000)
    if s.count(".") > 1:
        return float(s.replace(".", ""))
    # Multi comma = thousands
    if s.count(",") > 1:
        return float(s.replace(",", ""))
    # Single dot: bisa decimal (9.5) atau thousands (9.400). Heuristik:
    # kalau setelah dot ada 3 digit atau lebih → thousands
    if s.count(".") == 1:
        after = s.split(".")[1]
        if len(after) >= 3:
            return float(s.replace(".", ""))
        return float(s)
    # Single comma: 9,5 (decimal) atau 9,400 (thousands)
    if s.count(",") == 1:
        after = s.split(",")[1]
        if len(after) >= 3:
            return float(s.replace(",", ""))
        return float(s.replace(",", "."))
    return float(s)


# ── Bulan Indonesia ────────────────────────────────────────────────────────────
_MONTH_ID = {
    "jan": 1, "januari": 1,
    "feb": 2, "februari": 2,
    "mar": 3, "maret": 3,
    "apr": 4, "april": 4,
    "mei": 5,
    "jun": 6, "juni": 6,
    "jul": 7, "juli": 7,
    "agu": 8, "agustus": 8, "aug": 8, "august": 8,
    "sep": 9, "september": 9,
    "okt": 10, "oktober": 10, "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "des": 12, "desember": 12, "dec": 12, "december": 12,
}


def _parse_date_flexible(raw: str) -> str | None:
    """Parse tanggal natural → 'YYYY-MM-DD'. Return None kalau ga match."""
    s = raw.strip().lower()
    if not s:
        return None

    # ISO: YYYY-MM-DD or YYYY/MM/DD
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", s)
    if m:
        y, mo, d = map(int, m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d}"

    # DMY: DD-MM-YYYY or DD/MM/YYYY or DD.MM.YYYY
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$", s)
    if m:
        d, mo, y = map(int, m.groups())
        return f"{y:04d}-{mo:02d}-{d:02d}"

    # Natural: "15 April" / "15 April 2026" / "15 apr"
    m = re.match(r"^(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?$", s)
    if m:
        d_str, month_str, y_str = m.groups()
        month = _MONTH_ID.get(month_str)
        if month:
            d = int(d_str)
            y = int(y_str) if y_str else datetime.now(WIB).year
            return f"{y:04d}-{month:02d}-{d:02d}"

    # "kemarin"
    if s == "kemarin":
        from datetime import timedelta
        d = datetime.now(WIB) - timedelta(days=1)
        return d.strftime("%Y-%m-%d")
    if s in ("hari ini", "sekarang"):
        return datetime.now(WIB).strftime("%Y-%m-%d")

    return None


# ── Extract flags dari string (sl X, tp Y, tgl DATE, dll) ─────────────────────
_RE_SL  = re.compile(r"(?:^|\s)sl\s+([\d.,]+)", re.IGNORECASE)
_RE_TP1 = re.compile(r"(?:^|\s)tp1?\s+([\d.,]+)", re.IGNORECASE)
_RE_TP2 = re.compile(r"(?:^|\s)tp2\s+([\d.,]+)", re.IGNORECASE)
_RE_TGL = re.compile(r"(?:^|\s)(?:tgl|tanggal|date)\s+(.+?)(?:\s+(?:sl|tp1?|tp2|catatan|notes)\s|$)", re.IGNORECASE)
_RE_NOTE = re.compile(r"(?:^|\s)(?:catatan|notes)\s+(.+)$", re.IGNORECASE)

_RE_BELI = re.compile(
    r"^\s*(?:beli|buy)\s+"
    r"(?P<code>[A-Z]{2,6})\s+"
    r"(?P<lot>\d+)\s*lot\s*"
    r"(?:di|@|pada|harga)?\s*"
    r"(?P<price>[\d.,]+)"
    r"(?P<rest>.*)$",
    re.IGNORECASE,
)

_RE_TUTUP = re.compile(
    r"^\s*(?:tutup|close|jual|sell)\s+"
    r"(?:posisi\s+)?"
    r"(?:(?:#|id\s+)?(?P<pos_id>\d+)|(?P<code>[A-Z]{2,6}))"
    r"(?:\s+\d+\s*lot)?"              # optional "X lot" qty — di-abaikan
    r"\s+"
    r"(?:di|@|pada|harga)?\s*"
    r"(?P<price>[\d.,]+)"
    r"(?P<rest>.*)$",
    re.IGNORECASE,
)

_RE_HAPUS = re.compile(
    r"^\s*(?:hapus|delete)\s+(?:#|id\s+)?(?P<pos_id>\d+)\s*$",
    re.IGNORECASE,
)

_RE_POSISI_CODE = re.compile(
    r"^\s*(?:posisi\s+(?P<c1>[A-Z]{2,6})|(?P<c2>[A-Z]{2,6})\s+posisi(?:ku)?)\s*$",
    re.IGNORECASE,
)

_RE_PORTFOLIO = re.compile(
    r"^\s*(?:"
    r"portfolio|portofolio|posisi|"
    r"cek\s+(?:portfolio|portofolio|porto|posisi)|"
    r"lihat\s+(?:portfolio|portofolio|posisi)"
    r")"
    r"(?:\s+(?:ku|saya|gimana|sekarang|\?))*\s*\??\s*$",
    re.IGNORECASE,
)

_RE_HISTORY = re.compile(
    r"^\s*(?:riwayat(?:\s+trade)?|history|closed|trade\s+terakhir)\s*\??\s*$",
    re.IGNORECASE,
)


def _extract_flags(rest: str) -> dict:
    """Parse optional flags: sl, tp1, tp2, tgl, catatan."""
    out = {}
    m = _RE_SL.search(rest)
    if m:
        try: out["sl"] = _parse_price(m.group(1))
        except ValueError: pass
    m = _RE_TP1.search(rest)
    if m:
        try: out["tp1"] = _parse_price(m.group(1))
        except ValueError: pass
    m = _RE_TP2.search(rest)
    if m:
        try: out["tp2"] = _parse_price(m.group(1))
        except ValueError: pass
    m = _RE_TGL.search(rest)
    if m:
        date_iso = _parse_date_flexible(m.group(1).strip())
        if date_iso:
            out["date"] = date_iso
    m = _RE_NOTE.search(rest)
    if m:
        out["notes"] = m.group(1).strip()
    return out


# ── Main entry point ──────────────────────────────────────────────────────────

def parse(message: str) -> tuple[str, dict] | None:
    """Parse message → (intent, kwargs) or None (fallback to LLM).

    Intent values:
        "beli"         → kwargs: code, lot, entry_price, sl?, tp1?, tp2?, date_open?, notes?
        "tutup_code"   → kwargs: code, exit_price, date_close?
        "tutup_id"     → kwargs: position_id, exit_price, date_close?
        "hapus"        → kwargs: position_id
        "summary"      → kwargs: {}
        "by_code"      → kwargs: code
        "history"      → kwargs: {}
    """
    if not message or not message.strip():
        return None
    msg = message.strip()

    # BELI
    m = _RE_BELI.match(msg)
    if m:
        try:
            code  = m.group("code").upper()
            lot   = int(m.group("lot"))
            price = _parse_price(m.group("price"))
            flags = _extract_flags(m.group("rest") or "")
        except (ValueError, AttributeError):
            return None
        kwargs = {"code": code, "lot": lot, "entry_price": price}
        for k in ("sl", "tp1", "tp2"):
            if k in flags:
                kwargs[k] = flags[k]
        if "date" in flags:
            kwargs["date_open"] = flags["date"]
        if "notes" in flags:
            kwargs["notes"] = flags["notes"]
        return "beli", kwargs

    # TUTUP
    m = _RE_TUTUP.match(msg)
    if m:
        try:
            price = _parse_price(m.group("price"))
            flags = _extract_flags(m.group("rest") or "")
        except (ValueError, AttributeError):
            return None
        kwargs = {"exit_price": price}
        if "date" in flags:
            kwargs["date_close"] = flags["date"]
        if m.group("pos_id"):
            kwargs["position_id"] = int(m.group("pos_id"))
            return "tutup_id", kwargs
        elif m.group("code"):
            kwargs["code"] = m.group("code").upper()
            return "tutup_code", kwargs

    # HAPUS
    m = _RE_HAPUS.match(msg)
    if m:
        return "hapus", {"position_id": int(m.group("pos_id"))}

    # SUMMARY (cek sebelum BY_CODE supaya "lihat posisi" ga jadi false-positive)
    if _RE_PORTFOLIO.match(msg):
        return "summary", {}

    # HISTORY
    if _RE_HISTORY.match(msg):
        return "history", {}

    # POSISI BY CODE — cek terakhir karena regex-nya gampang false-positive
    m = _RE_POSISI_CODE.match(msg)
    if m:
        code = (m.group("c1") or m.group("c2") or "").upper()
        # Blacklist common words yg bukan kode saham
        if code and code not in {"LIHAT", "CEK", "UPDATE", "LIHAT", "SEMUA"}:
            return "by_code", {"code": code}

    return None
