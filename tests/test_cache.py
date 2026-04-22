"""Unit tests — TTLCache (core.cache)."""
import time
from core.cache import TTLCache


def test_set_get():
    c = TTLCache(maxsize=5, ttl=10)
    c.set("k1", "v1")
    assert c.get("k1") == "v1"


def test_missing_returns_none():
    c = TTLCache(maxsize=5, ttl=10)
    assert c.get("nope") is None


def test_ttl_expires_entry():
    c = TTLCache(maxsize=5, ttl=1)  # 1-sec TTL
    c.set("k", "v")
    time.sleep(1.1)
    assert c.get("k") is None


def test_eviction_when_full():
    c = TTLCache(maxsize=2, ttl=60)
    c.set("a", 1)
    c.set("b", 2)
    c.set("c", 3)  # one of prior must be evicted
    assert c.size() == 2


def test_clear():
    c = TTLCache(maxsize=5, ttl=60)
    c.set("x", 1)
    c.set("y", 2)
    c.clear()
    assert c.size() == 0


def test_hit_count_initialized():
    c = TTLCache(maxsize=5, ttl=60)
    # hit_count() must not raise — _hits initialized in __init__
    assert c.hit_count() == 0
