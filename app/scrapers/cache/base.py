"""Abstract cache interface.

All cache implementations must satisfy this contract.  The scraping
engine only depends on BaseCache — swapping MemoryCache for DiskCache
(or a future RedisCache) requires changing one line in settings.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseCache(ABC):
    """Key/value store with optional TTL support."""

    @abstractmethod
    def get(self, key: str) -> Any | None:
        """Return the cached value, or None if missing / expired."""

    @abstractmethod
    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        """Store a value.

        Args:
            key:   Cache key.
            value: Value to store (must be serializable by the implementation).
            ttl:   Seconds until expiry.  None = never expires.
        """

    @abstractmethod
    def delete(self, key: str) -> None:
        """Remove a key.  No-op if the key does not exist."""

    @abstractmethod
    def has(self, key: str) -> bool:
        """Return True if the key exists and has not expired."""

    @abstractmethod
    def clear(self) -> None:
        """Remove all entries."""

    @abstractmethod
    def size(self) -> int:
        """Return the number of stored entries."""

    # ── Convenience helpers ───────────────────────────────────────────────────

    def get_or_set(self, key: str, factory, ttl: int | None = None) -> Any:
        """Return cached value; if absent call factory(), cache and return it."""
        value = self.get(key)
        if value is None:
            value = factory()
            self.set(key, value, ttl=ttl)
        return value


class NoOpCache(BaseCache):
    """A cache that never stores anything — disables caching without code changes."""

    def get(self, key: str) -> None:
        return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        pass

    def delete(self, key: str) -> None:
        pass

    def has(self, key: str) -> bool:
        return False

    def clear(self) -> None:
        pass

    def size(self) -> int:
        return 0
