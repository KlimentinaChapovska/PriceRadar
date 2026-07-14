"""Abstract base classes for every pipeline stage."""

from app.scrapers.base.fetcher import BaseFetcher
from app.scrapers.base.matcher import BaseMatcher
from app.scrapers.base.normalizer import BaseNormalizer
from app.scrapers.base.parser import BaseParser
from app.scrapers.base.provider import BaseProvider
from app.scrapers.base.writer import BaseWriter

__all__ = [
    "BaseFetcher",
    "BaseMatcher",
    "BaseNormalizer",
    "BaseParser",
    "BaseProvider",
    "BaseWriter",
]
