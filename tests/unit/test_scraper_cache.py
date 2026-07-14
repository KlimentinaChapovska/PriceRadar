"""Unit tests for the cache layer."""

import time

import pytest

from app.scrapers.cache.base import NoOpCache
from app.scrapers.cache.memory import MemoryCache


class TestNoOpCache:
    def test_get_always_returns_none(self):
        cache = NoOpCache()
        cache.set("key", "value")
        assert cache.get("key") is None

    def test_has_always_false(self):
        cache = NoOpCache()
        cache.set("key", "value")
        assert cache.has("key") is False

    def test_size_always_zero(self):
        cache = NoOpCache()
        cache.set("key", "value")
        assert cache.size() == 0

    def test_get_or_set_calls_factory(self):
        cache = NoOpCache()
        result = cache.get_or_set("key", lambda: "computed")
        assert result == "computed"

    def test_get_or_set_does_not_cache(self):
        cache = NoOpCache()
        calls = []

        def factory():
            calls.append(1)
            return "value"

        cache.get_or_set("key", factory)
        cache.get_or_set("key", factory)
        assert len(calls) == 2  # factory called every time (no caching)


class TestMemoryCache:
    def test_set_and_get(self):
        cache = MemoryCache()
        cache.set("key", "value")
        assert cache.get("key") == "value"

    def test_has(self):
        cache = MemoryCache()
        assert cache.has("missing") is False
        cache.set("present", 42)
        assert cache.has("present") is True

    def test_delete(self):
        cache = MemoryCache()
        cache.set("key", "value")
        cache.delete("key")
        assert cache.get("key") is None

    def test_clear(self):
        cache = MemoryCache()
        cache.set("a", 1)
        cache.set("b", 2)
        cache.clear()
        assert cache.size() == 0

    def test_size(self):
        cache = MemoryCache()
        assert cache.size() == 0
        cache.set("a", 1)
        cache.set("b", 2)
        assert cache.size() == 2

    def test_ttl_expiry(self):
        cache = MemoryCache()
        cache.set("short", "value", ttl=0.05)  # 50 ms TTL
        assert cache.get("short") == "value"
        time.sleep(0.1)
        assert cache.get("short") is None  # expired

    def test_no_ttl_does_not_expire(self):
        cache = MemoryCache()
        cache.set("permanent", "value")
        time.sleep(0.05)
        assert cache.get("permanent") == "value"

    def test_get_or_set_caches_result(self):
        cache = MemoryCache()
        calls = []

        def factory():
            calls.append(1)
            return "computed"

        result1 = cache.get_or_set("key", factory)
        result2 = cache.get_or_set("key", factory)
        assert result1 == result2 == "computed"
        assert len(calls) == 1  # factory called only once

    def test_max_size_eviction(self):
        cache = MemoryCache(max_size=5)
        for i in range(10):
            cache.set(f"key{i}", i)
        # After eviction, size should be below max_size
        assert cache.size() <= 5

    def test_overwrite_existing_key(self):
        cache = MemoryCache()
        cache.set("key", "old")
        cache.set("key", "new")
        assert cache.get("key") == "new"
        assert cache.size() == 1  # no duplicates

    def test_stores_various_types(self):
        cache = MemoryCache()
        cache.set("int", 42)
        cache.set("list", [1, 2, 3])
        cache.set("dict", {"a": 1})
        assert cache.get("int") == 42
        assert cache.get("list") == [1, 2, 3]
        assert cache.get("dict") == {"a": 1}
