"""Unit tests — ai.portfolio_parser."""
import pytest
from ai.portfolio_parser import parse, _parse_price, _parse_date_flexible


# ── Price parsing ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, expected", [
    ("9400",        9400.0),
    ("9.400",       9400.0),        # Indo dot-thousands (3+ digits after)
    ("9,400",       9400.0),        # Comma-thousands (3+ digits after)
    ("10.000.000",  10_000_000.0),  # multi dot → thousands
    ("9.5",         9.5),           # dot-decimal
    ("2,5",         2.5),           # Indo comma-decimal
    ("1.500,50",    1500.5),        # Indo full format
])
def test_parse_price_variants(raw, expected):
    assert _parse_price(raw) == expected


# ── Date parsing ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, expected", [
    ("2026-04-15",   "2026-04-15"),
    ("2026/04/15",   "2026-04-15"),
    ("15-04-2026",   "2026-04-15"),
    ("15/04/2026",   "2026-04-15"),
    ("15.04.2026",   "2026-04-15"),
    ("15 April 2026","2026-04-15"),
    ("15 april 2026","2026-04-15"),
    ("15 apr 2026",  "2026-04-15"),
    ("1 mei 2026",   "2026-05-01"),
])
def test_parse_date_explicit_year(raw, expected):
    assert _parse_date_flexible(raw) == expected


def test_parse_date_natural_without_year_uses_current():
    # "15 April" tanpa tahun → tahun sekarang (2026 per test env)
    r = _parse_date_flexible("15 April")
    assert r is not None
    assert r.startswith("2026-") or r.startswith("2025-")  # allow drift across year
    assert r.endswith("-04-15")


def test_parse_date_invalid_returns_none():
    assert _parse_date_flexible("tomorrow") is None
    assert _parse_date_flexible("asdf") is None
    assert _parse_date_flexible("") is None


# ── Parse intent: BELI ────────────────────────────────────────────────────────

def test_beli_basic():
    intent, kw = parse("beli BBCA 10 lot 9400")
    assert intent == "beli"
    assert kw == {"code": "BBCA", "lot": 10, "entry_price": 9400.0}


def test_beli_with_di_keyword():
    intent, kw = parse("beli BBCA 10 lot di 9400")
    assert intent == "beli"
    assert kw["entry_price"] == 9400.0


def test_beli_with_sl_tp():
    intent, kw = parse("beli BBCA 10 lot 9400 sl 9200 tp1 9700 tp2 9900")
    assert intent == "beli"
    assert kw["sl"] == 9200.0
    assert kw["tp1"] == 9700.0
    assert kw["tp2"] == 9900.0


def test_beli_with_natural_date():
    intent, kw = parse("beli BBCA 10 lot 9400 tgl 15 April 2026")
    assert intent == "beli"
    assert kw["date_open"] == "2026-04-15"


def test_beli_with_iso_date():
    intent, kw = parse("beli TLKM 5 lot 3200 tanggal 2026-04-10")
    assert intent == "beli"
    assert kw["date_open"] == "2026-04-10"


def test_beli_lowercase_code_normalized():
    intent, kw = parse("beli bbca 10 lot 9400")
    assert kw["code"] == "BBCA"


def test_beli_indo_thousands():
    intent, kw = parse("beli BBCA 10 lot 9.400")
    assert kw["entry_price"] == 9400.0


def test_beli_not_matched():
    assert parse("beli mobil merah") is None
    assert parse("halo") is None


# ── Parse intent: TUTUP ───────────────────────────────────────────────────────

def test_tutup_by_code():
    intent, kw = parse("tutup BBCA di 9700")
    assert intent == "tutup_code"
    assert kw == {"code": "BBCA", "exit_price": 9700.0}


def test_tutup_by_id():
    intent, kw = parse("tutup #3 di 9700")
    assert intent == "tutup_id"
    assert kw == {"position_id": 3, "exit_price": 9700.0}


def test_tutup_id_without_hash():
    intent, kw = parse("tutup id 5 di 9700")
    assert intent == "tutup_id"
    assert kw["position_id"] == 5


def test_tutup_with_date():
    intent, kw = parse("tutup BBCA di 9700 tgl 20 april 2026")
    assert intent == "tutup_code"
    assert kw["date_close"] == "2026-04-20"


def test_tutup_alt_words():
    intent, kw = parse("jual BBCA di 9700")
    assert intent == "tutup_code"
    intent, kw = parse("close BBCA di 9700")
    assert intent == "tutup_code"


def test_tutup_with_lot_qty_ignored():
    """Regression — 'tutup MINA 3 lot di 328' dulu parse price=3. Harus 328."""
    intent, kw = parse("tutup MINA 3 lot di 328")
    assert intent == "tutup_code"
    assert kw["code"] == "MINA"
    assert kw["exit_price"] == 328.0


def test_tutup_with_lot_qty_and_date():
    intent, kw = parse("tutup MINA 3 lot di 328 tgl 14 april 2026")
    assert intent == "tutup_code"
    assert kw["exit_price"] == 328.0
    assert kw["date_close"] == "2026-04-14"


def test_tutup_id_with_lot_qty():
    intent, kw = parse("tutup #5 10 lot di 9700")
    assert intent == "tutup_id"
    assert kw["position_id"] == 5
    assert kw["exit_price"] == 9700.0


# ── Parse intent: HAPUS ───────────────────────────────────────────────────────

def test_hapus_by_id():
    intent, kw = parse("hapus #3")
    assert intent == "hapus"
    assert kw == {"position_id": 3}
    intent, kw = parse("delete 5")
    assert kw == {"position_id": 5}


# ── Parse intent: SUMMARY ─────────────────────────────────────────────────────

@pytest.mark.parametrize("msg", [
    "portfolio",
    "Portfolio",
    "portofolio",
    "posisi",
    "cek porto",
    "cek portfolio",
    "lihat posisi",
    "portfolio ku",
    "portfolio gimana?",
    "portofolio saya",
])
def test_summary_variants(msg):
    result = parse(msg)
    assert result is not None
    assert result[0] == "summary"


# ── Parse intent: BY_CODE ─────────────────────────────────────────────────────

def test_by_code_variants():
    for msg in ("BBCA posisiku", "posisi BBCA", "BBCA posisi"):
        result = parse(msg)
        assert result is not None, f"ga match: {msg!r}"
        assert result[0] == "by_code"
        assert result[1]["code"] == "BBCA"


# ── Parse intent: HISTORY ─────────────────────────────────────────────────────

@pytest.mark.parametrize("msg", [
    "riwayat",
    "history",
    "riwayat trade",
    "trade terakhir",
])
def test_history_variants(msg):
    result = parse(msg)
    assert result is not None
    assert result[0] == "history"


# ── Fallback cases (should return None) ───────────────────────────────────────

@pytest.mark.parametrize("msg", [
    "gimana performa minggu ini?",
    "saham mana yg paling boncos?",
    "analisa BBCA dong",
    "apa kabar",
    "",
])
def test_fallback_to_llm(msg):
    assert parse(msg) is None
