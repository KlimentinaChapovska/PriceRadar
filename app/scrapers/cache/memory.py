"""In-memory cache — fast, no disk I/O, does not survive process restart.

Suitable for: development, test mocking, same-process repeated scrapes.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from app.scrapers.cache.base import BaseCache


class _Entry:
    __slots__ = ("value", "expires_at")

    def __init__(self, value: Any, expires_at: float | None) -> None:
        self.value = value
        self.expires_at = expires_at

    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return time.monotonic() > self.expires_at


class MemoryCache(BaseCache):
    """Thread-safe in-memory key/value cache with TTL support."""

    def __init__(self, max_size: int = 10_000) -> None:
        self._store: dict[str, _Entry] = {}
        self._lock = threading.RLock()
        self._max_size = max_size

    def get(self, key: str) -> Any | None:
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if entry.is_expired():
                del self._store[key]
                return None
            return entry.value

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        expires_at = (time.monotonic() + ttl) if ttl is not None else None
        with self._lock:
            # Simple eviction: if full, clear oldest 10% of entries
            if len(self._store) >= self._max_size and key not in self._store:
                cutoff = max(1, self._max_size // 10)
                to_remove = list(self._store.keys())[:cutoff]
                for k in to_remove:
                    del self._store[k]
            self._store[key] = _Entry(value, expires_at)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def has(self, key: str) -> bool:
        return self.get(key) is not None

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def size(self) -> int:
        with self._lock:
            return len(self._store)
