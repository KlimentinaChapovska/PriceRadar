"""Lidl Greece provider — reference implementation."""

from app.scrapers.providers.greece.lidl.fetcher import LidlFetcher
from app.scrapers.providers.greece.lidl.normalizer import LidlNormalizer
from app.scrapers.providers.greece.lidl.parser import LidlParser
from app.scrapers.providers.greece.lidl.provider import LidlProvider

__all__ = ["LidlProvider", "LidlFetcher", "LidlParser", "LidlNormalizer"]
