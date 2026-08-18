"""Unit tests — core.watchlist."""
import pytest
from core import watchlist as wl
from core.config import WATCHLIST_FLAT


@pytest.fixture
def uid():
    _uid = 999_000_020
    wl.clear_user(_uid)
    yield _uid
    wl.clear_user(_uid)


def test_add_and_list(uid):
    result = wl.add_codes(uid, ["BBCA", "MINA"])
    assert result == {"BBCA": "added", "MINA": "added"}
    codes = wl.list_codes(uid)
    assert sorted(c["code"] for c in codes) == ["BBCA", "MINA"]


def test_add_normalize_uppercase(uid):
    result = wl.add_codes(uid, ["bbca", "  mina  "])
    assert "BBCA" in result
    assert "MINA" in result
    codes = {c["code"] for c in wl.list_codes(uid)}
    assert codes == {"BBCA", "MINA"}


def test_add_duplicate_reports_exists(uid):
    wl.add_codes(uid, ["BBCA"])
    result = wl.add_codes(uid, ["BBCA"])
    assert result["BBCA"] == "exists"


def test_add_invalid_code(uid):
    result = wl.add_codes(uid, ["BB-CA", ""])
    assert "invalid" in result.values()


def test_remove_code(uid):
    wl.add_codes(uid, ["BBCA", "MINA"])
    assert wl.remove_code(uid, "BBCA") is True
    codes = {c["code"] for c in wl.list_codes(uid)}
    assert codes == {"MINA"}


def test_remove_missing_returns_false(uid):
    assert wl.remove_code(uid, "XXXX") is False


def test_clear_user(uid):
    wl.add_codes(uid, ["BBCA", "MINA", "TLKM"])
    n = wl.clear_user(uid)
    assert n == 3
    assert wl.count_codes(uid) == 0


def test_limit_enforced(uid, monkeypatch):
    monkeypatch.setattr(wl, "MAX_CODES_PER_USER", 3)
    result = wl.add_codes(uid, [f"ABC{i}" for i in range(5)])
    added = [c for c, s in result.items() if s == "added"]
    limit = [c for c, s in result.items() if s == "limit"]
    assert len(added) == 3
    assert len(limit) == 2


def test_get_personal_codes(uid):
    wl.add_codes(uid, ["BBCA", "MINA"])
    assert wl.get_personal_codes(uid) == {"BBCA", "MINA"}


def test_get_effective_codes_union_with_default(uid):
    wl.add_codes(uid, ["MINA", "AUTO"])
    eff = wl.get_effective_codes(uid)
    # Harus contain semua WATCHLIST_FLAT
    for c in WATCHLIST_FLAT:
        assert c in eff
    # Plus personal codes
    assert "MINA" in eff
    assert "AUTO" in eff


def test_get_all_active_codes_includes_personal(uid):
    wl.add_codes(uid, ["MINA"])
    try:
        all_codes = wl.get_all_active_codes()
        assert "MINA" in all_codes
        # Plus default
        for c in WATCHLIST_FLAT[:5]:
            assert c in all_codes
    finally:
        wl.clear_user(uid)


def test_get_users_watching_returns_set(uid):
    uid2 = 999_000_021
    wl.clear_user(uid2)
    try:
        wl.add_codes(uid, ["MINA"])
        wl.add_codes(uid2, ["MINA"])
        users = wl.get_users_watching("MINA")
        assert uid in users
        assert uid2 in users
    finally:
        wl.clear_user(uid2)


def test_add_preserves_other_users(uid):
    uid2 = 999_000_022
    wl.clear_user(uid2)
    try:
        wl.add_codes(uid, ["BBCA"])
        wl.add_codes(uid2, ["MINA"])
        # uid tidak melihat MINA (bukan di watchlistnya)
        assert "MINA" not in wl.get_personal_codes(uid)
        assert "MINA" in wl.get_personal_codes(uid2)
    finally:
        wl.clear_user(uid2)
