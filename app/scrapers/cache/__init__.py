"""Cache layer — pluggable page and response caching."""

from app.scrapers.cache.base import BaseCache
from app.scrapers.cache.disk import DiskCache
from app.scrapers.cache.memory import MemoryCache

__all__ = ["BaseCache", "DiskCache", "MemoryCache"]
