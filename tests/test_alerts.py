"""Unit tests — core.alerts pure functions + CRUD."""
import pytest
from core import alerts


@pytest.fixture
def uid():
    """Isolated test user — clean slate before each test."""
    _uid = 999_000_001
    alerts.clear_user_alerts(_uid)
    yield _uid
    alerts.clear_user_alerts(_uid)


# ── check_price_trigger (pure function) ───────────────────────────────────────

def test_trigger_above_hits_when_price_exceeds():
    a = {"operator": ">", "threshold": 9500}
    assert alerts.check_price_trigger(a, 9501) is True
    assert alerts.check_price_trigger(a, 9500) is False  # strictly greater
    assert alerts.check_price_trigger(a, 9499) is False


def test_trigger_below_hits_when_price_lower():
    a = {"operator": "<", "threshold": 3000}
    assert alerts.check_price_trigger(a, 2999) is True
    assert alerts.check_price_trigger(a, 3000) is False
    assert alerts.check_price_trigger(a, 3001) is False


def test_trigger_invalid_operator_returns_false():
    a = {"operator": "==", "threshold": 100}
    assert alerts.check_price_trigger(a, 100) is False


# ── CRUD ──────────────────────────────────────────────────────────────────────

def test_add_and_list_alert(uid):
    aid = alerts.add_alert(uid, "bbca", ">", 9500, "entry plan")
    lst = alerts.list_alerts(uid)
    assert len(lst) == 1
    a = lst[0]
    assert a["id"] == aid
    assert a["code"] == "BBCA"   # uppercase normalization
    assert a["note"] == "entry plan"


def test_add_alert_rejects_invalid_operator(uid):
    with pytest.raises(ValueError):
        alerts.add_alert(uid, "BBCA", "==", 9500)


def test_add_alert_rejects_zero_threshold(uid):
    with pytest.raises(ValueError):
        alerts.add_alert(uid, "BBCA", ">", 0)


def test_delete_alert_only_owner(uid):
    aid = alerts.add_alert(uid, "BBCA", ">", 9500)
    other_uid = 999_000_002
    # Other user tidak bisa hapus alert orang lain
    assert alerts.delete_alert(other_uid, aid) is False
    # Pemilik bisa
    assert alerts.delete_alert(uid, aid) is True
    assert alerts.count_active_alerts(uid) == 0


def test_clear_user_alerts_only_affects_that_user(uid):
    alerts.add_alert(uid, "BBCA", ">", 9500)
    alerts.add_alert(uid, "TLKM", "<", 3000)
    other_uid = 999_000_003
    alerts.add_alert(other_uid, "BBRI", ">", 5500)
    try:
        n = alerts.clear_user_alerts(uid)
        assert n == 2
        assert alerts.count_active_alerts(uid) == 0
        assert alerts.count_active_alerts(other_uid) == 1
    finally:
        alerts.clear_user_alerts(other_uid)


# ── Broadcast log ─────────────────────────────────────────────────────────────

def _purge_date(date: str):
    import sqlite3
    with sqlite3.connect(alerts.DB_PATH) as conn:
        conn.execute("DELETE FROM broadcast_log WHERE sent_date=?", (date,))


def test_broadcast_log_marks_and_checks():
    d = "2099-01-01"
    _purge_date(d)
    try:
        assert alerts.broadcast_already_sent(d, "BBCA", "pullback") is False
        alerts.broadcast_mark_sent(d, "BBCA", "pullback")
        assert alerts.broadcast_already_sent(d, "BBCA", "pullback") is True
        # Different setup_type untuk kode yg sama masih dibolehin
        assert alerts.broadcast_already_sent(d, "BBCA", "breakout") is False
    finally:
        _purge_date(d)


def test_broadcast_mark_idempotent():
    d = "2099-01-02"
    _purge_date(d)
    try:
        alerts.broadcast_mark_sent(d, "TLKM", "pullback")
        alerts.broadcast_mark_sent(d, "TLKM", "pullback")  # no error
        assert alerts.broadcast_already_sent(d, "TLKM", "pullback") is True
    finally:
        _purge_date(d)
