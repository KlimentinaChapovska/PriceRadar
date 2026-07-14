"""File-system cache — survives process restarts, ideal for development.

Pages are stored as gzipped JSON files under `cache_dir`.
Key is hashed to avoid filesystem path-length issues.

Suitable for: local development (avoid re-downloading pages), debugging.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from app.logging import get_logger
from app.scrapers.cache.base import BaseCache

log = get_logger("scraper")


class DiskCache(BaseCache):
    """Persistent file-system cache backed by gzip-compressed JSON files."""

    def __init__(
        self,
        cache_dir: str | Path = "data/cache/scraper",
        default_ttl: int | None = 3600,
    ) -> None:
        self._dir = Path(cache_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._default_ttl = default_ttl

    def _path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode()).hexdigest()
        # Two-level shard directory to avoid too many files in one folder
        return self._dir / digest[:2] / f"{digest}.json.gz"

    def get(self, key: str) -> Any | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                payload = json.load(f)
            expires_at = payload.get("expires_at")
            if expires_at is not None and time.time() > expires_at:
                path.unlink(missing_ok=True)
                return None
            return payload["value"]
        except Exception as exc:
            log.warning("disk cache read error for key {k}: {exc}", k=key[:40], exc=exc)
            return None

    def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl = ttl if ttl is not None else self._default_ttl
        expires_at = (time.time() + ttl) if ttl is not None else None
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with gzip.open(path, "wt", encoding="utf-8") as f:
                json.dump({"value": value, "expires_at": expires_at}, f)
        except Exception as exc:
            log.warning("disk cache write error for key {k}: {exc}", k=key[:40], exc=exc)

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def has(self, key: str) -> bool:
        return self.get(key) is not None

    def clear(self) -> None:
        for f in self._dir.rglob("*.json.gz"):
            f.unlink(missing_ok=True)

    def size(self) -> int:
        return sum(1 for _ in self._dir.rglob("*.json.gz"))
