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


def test_broadcast_mark_upserts_higher_quality():
    """Regression: same (date, code, setup_type) re-fire at higher quality
    must update the stored `quality` field. Pre-fix the silent
    IntegrityError-pass left quality stale at the first-fire value,
    causing spurious "🔼 UPGRADE" re-broadcasts later when quality
    dropped to `old + 15`.
    """
    d = "2099-01-03"
    _purge_date(d)
    try:
        # First fire at Q65
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 65)
        existing = alerts.broadcast_get_existing(d, "BBCA")
        assert existing is not None
        assert existing["quality"] == 65

        # Same setup re-fires at Q85 → upgrade alert sent → mark
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 85)
        existing = alerts.broadcast_get_existing(d, "BBCA")
        assert existing["quality"] == 85, (
            "broadcast_mark_sent must UPSERT quality on duplicate row, "
            "otherwise spurious upgrade alerts fire later"
        )

        # Same setup re-fires at Q75 (lower than current Q85) — DB must
        # NOT downgrade. Quality must stay at MAX = 85.
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 75)
        existing = alerts.broadcast_get_existing(d, "BBCA")
        assert existing["quality"] == 85, (
            "MAX(old, new) must be preserved — never downgrade quality"
        )
    finally:
        _purge_date(d)


def test_broadcast_get_existing_returns_max_across_setup_types():
    """broadcast_get_existing must return the highest-quality row across
    ALL setup_types for that (date, code) — used by dedup Opsi C to gate
    cross-setup upgrades."""
    d = "2099-01-04"
    _purge_date(d)
    try:
        alerts.broadcast_mark_sent(d, "BMRI", "Pullback-Uptrend", 65)
        alerts.broadcast_mark_sent(d, "BMRI", "EMA200-Bounce",   88)
        alerts.broadcast_mark_sent(d, "BMRI", "Pocket-Pivot",    72)
        existing = alerts.broadcast_get_existing(d, "BMRI")
        assert existing["quality"] == 88
        assert existing["setup_type"] == "EMA200-Bounce"
    finally:
        _purge_date(d)


def test_broadcast_per_user_dedup_independent():
    """Each user has independent dedup state — Alice's mark doesn't
    block Bob from receiving the same alert. Pre-v4 the dedup was
    global (date, code, setup_type) → first user to receive blocked
    re-broadcast for everyone else.
    """
    d = "2099-01-05"
    alice, bob = 555_001, 555_002

    def _purge():
        import sqlite3
        with sqlite3.connect(alerts.DB_PATH) as conn:
            conn.execute(
                "DELETE FROM broadcast_log WHERE sent_date=? AND user_id IN (?, ?)",
                (d, alice, bob),
            )

    _purge()
    try:
        # Alice receives at tick 1
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 75, user_id=alice)
        # Bob receives at tick 2 (joined late)
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 75, user_id=bob)

        a = alerts.broadcast_get_existing(d, "BBCA", user_id=alice)
        b = alerts.broadcast_get_existing(d, "BBCA", user_id=bob)
        assert a is not None and a["quality"] == 75
        assert b is not None and b["quality"] == 75

        # Bob's mark must NOT affect Alice's row (and vice versa)
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 50, user_id=bob)
        a2 = alerts.broadcast_get_existing(d, "BBCA", user_id=alice)
        assert a2["quality"] == 75, "Alice's quality must not be affected by Bob's mark"
    finally:
        _purge()


def test_broadcast_new_subscriber_gets_same_day_alert():
    """Timeline: Alice receives BBCA Pullback Q70 at 09:15. Bob upgrades
    to Starter at 10:00. At 10:15 broadcast tick, Bob must receive the
    same alert (existing-for-Bob is None) — Alice's dedup row does NOT
    block Bob's delivery.
    """
    d = "2099-01-06"
    alice, bob = 555_010, 555_011

    def _purge():
        import sqlite3
        with sqlite3.connect(alerts.DB_PATH) as conn:
            conn.execute(
                "DELETE FROM broadcast_log WHERE sent_date=? AND user_id IN (?, ?)",
                (d, alice, bob),
            )

    _purge()
    try:
        # 09:15 — Alice receives, gets marked
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 70, user_id=alice)

        # 10:15 — Bob's first time. Should be None → caller will send.
        bob_existing = alerts.broadcast_get_existing(d, "BBCA", user_id=bob)
        assert bob_existing is None, (
            "New subscriber must have None existing — must receive same-day "
            "alert even though Alice got it earlier"
        )

        # Bob receives, mark
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 70, user_id=bob)

        # 10:30 — Bob's 2nd tick. Should already have mark → caller will skip.
        bob_existing2 = alerts.broadcast_get_existing(d, "BBCA", user_id=bob)
        assert bob_existing2 is not None and bob_existing2["quality"] == 70
    finally:
        _purge()


def test_broadcast_legacy_row_blocks_same_day_users():
    """Migration safety: pre-v4 legacy rows (user_id=0) must fall through
    to block per-user queries on the same day. Without this, bot restart
    mid-day after v3→v4 migration would re-broadcast alerts to users who
    already received them earlier today.
    """
    d = "2099-01-07"
    alice = 555_020

    def _purge():
        import sqlite3
        with sqlite3.connect(alerts.DB_PATH) as conn:
            conn.execute("DELETE FROM broadcast_log WHERE sent_date=?", (d,))

    _purge()
    try:
        # Pre-v4 simulation: row was inserted with global dedup (user_id=0)
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 70, user_id=0)

        # Alice (real user) queries — no per-user row, but legacy row exists.
        # Fallback must return the legacy row so broadcast.py treats Alice
        # as "already alerted today" (her pre-restart broadcast counts).
        existing = alerts.broadcast_get_existing(d, "BBCA", user_id=alice)
        assert existing is not None, (
            "Legacy user_id=0 row must fall through to per-user queries. "
            "Otherwise migration-day causes duplicate broadcasts."
        )
        assert existing["quality"] == 70

        # Alice eventually receives a legitimate upgrade → per-user row written.
        # Next query must return per-user row (precedence over legacy fallback).
        alerts.broadcast_mark_sent(d, "BBCA", "Pullback-Uptrend", 88, user_id=alice)
        existing2 = alerts.broadcast_get_existing(d, "BBCA", user_id=alice)
        assert existing2["quality"] == 88, (
            "Per-user row must take precedence over legacy fallback"
        )
    finally:
        _purge()


def test_broadcast_legacy_fallback_isolated_by_date():
    """Legacy fallback only applies within the same (date, code) — does
    not leak across days. After cleanup_old (default keep_days=3) the
    legacy rows are purged entirely.
    """
    d_yesterday = "2099-01-08"
    d_today     = "2099-01-09"
    alice = 555_030

    def _purge():
        import sqlite3
        with sqlite3.connect(alerts.DB_PATH) as conn:
            conn.execute(
                "DELETE FROM broadcast_log WHERE sent_date IN (?, ?)",
                (d_yesterday, d_today),
            )

    _purge()
    try:
        # Legacy row exists for yesterday only
        alerts.broadcast_mark_sent(d_yesterday, "BBCA", "Pullback-Uptrend", 70, user_id=0)

        # Today: Alice has no row for today, no legacy for today either → None
        existing = alerts.broadcast_get_existing(d_today, "BBCA", user_id=alice)
        assert existing is None, "Legacy fallback must not leak across dates"

        # Yesterday: Alice fallback to legacy yesterday row → returns it
        existing_y = alerts.broadcast_get_existing(d_yesterday, "BBCA", user_id=alice)
        assert existing_y is not None and existing_y["quality"] == 70
    finally:
        _purge()


def test_broadcast_cleanup_old_uses_wib_cutoff():
    """Cutoff dihitung di Python pakai WIB. Sebelum fix, SQLite
    date('now') returns UTC date → off-by-1 saat 00:00-07:00 WIB.
    """
    from datetime import datetime, timedelta
    from core.config import WIB

    # Insert sentinels: WIB-today, WIB-3 days, WIB-4 days
    today_wib = datetime.now(WIB).date()
    d_today   = today_wib.isoformat()
    d_minus_3 = (today_wib - timedelta(days=3)).isoformat()
    d_minus_4 = (today_wib - timedelta(days=4)).isoformat()
    for d in (d_today, d_minus_3, d_minus_4):
        _purge_date(d)
    try:
        alerts.broadcast_mark_sent(d_today,   "AAA", "test", 10)
        alerts.broadcast_mark_sent(d_minus_3, "AAA", "test", 10)
        alerts.broadcast_mark_sent(d_minus_4, "AAA", "test", 10)

        # keep_days=3 → cutoff = WIB-today - 3 = d_minus_3.
        # Rows with sent_date < cutoff (strictly less) get deleted.
        alerts.broadcast_cleanup_old(keep_days=3)

        assert alerts.broadcast_get_existing(d_today,   "AAA") is not None
        assert alerts.broadcast_get_existing(d_minus_3, "AAA") is not None
        assert alerts.broadcast_get_existing(d_minus_4, "AAA") is None
    finally:
        for d in (d_today, d_minus_3, d_minus_4):
            _purge_date(d)
