"""Pipeline data models — typed contracts between scraper stages."""

from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.parsed import ParsedCategory, ParsedProduct
from app.scrapers.models.raw import RawPage, RawResponse
from app.scrapers.models.result import MatchResult, ScrapeError, ScrapeResult

__all__ = [
    "MatchResult",
    "NormalizedProduct",
    "ParsedCategory",
    "ParsedProduct",
    "RawPage",
    "RawResponse",
    "ScrapeError",
    "ScrapeResult",
]
