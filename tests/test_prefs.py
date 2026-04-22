"""Unit tests — core.prefs."""
import pytest
from core import prefs


@pytest.fixture
def uid():
    _uid = 999_000_010
    prefs.reset_prefs(_uid)
    yield _uid
    prefs.reset_prefs(_uid)


def test_get_default_when_never_set(uid):
    assert prefs.get_pref(uid, "risk_pct") == 2.0


def test_set_and_cast_int(uid):
    prefs.set_pref(uid, "modal", "5000000")
    v = prefs.get_pref(uid, "modal")
    assert isinstance(v, int)
    assert v == 5_000_000


def test_set_and_cast_float(uid):
    prefs.set_pref(uid, "risk_pct", "1.5")
    v = prefs.get_pref(uid, "risk_pct")
    assert isinstance(v, float)
    assert v == 1.5


def test_set_string_key(uid):
    prefs.set_pref(uid, "chart_period", "1y")
    assert prefs.get_pref(uid, "chart_period") == "1y"


def test_delete_reverts_to_default(uid):
    prefs.set_pref(uid, "risk_pct", "0.5")
    assert prefs.get_pref(uid, "risk_pct") == 0.5
    assert prefs.delete_pref(uid, "risk_pct") is True
    assert prefs.get_pref(uid, "risk_pct") == 2.0  # default


def test_all_prefs_merges_with_defaults(uid):
    prefs.set_pref(uid, "risk_pct", "1.0")
    merged = prefs.all_prefs(uid)
    assert merged["risk_pct"] == 1.0
    assert merged["modal"] == 10_000_000  # default


def test_reset_prefs_clears_user(uid):
    prefs.set_pref(uid, "risk_pct", "0.5")
    prefs.set_pref(uid, "modal", "5000000")
    n = prefs.reset_prefs(uid)
    assert n == 2


def test_invalid_numeric_value_falls_back_to_default(uid):
    prefs.set_pref(uid, "risk_pct", "notanumber")
    assert prefs.get_pref(uid, "risk_pct") == 2.0  # cast fallback
