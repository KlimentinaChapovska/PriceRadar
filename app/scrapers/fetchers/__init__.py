"""Fetcher implementations — HTTP and Playwright."""

from app.scrapers.fetchers.factory import FetcherFactory
from app.scrapers.fetchers.http_fetcher import HTTPFetcher
from app.scrapers.fetchers.playwright_fetcher import PlaywrightFetcher

__all__ = ["FetcherFactory", "HTTPFetcher", "PlaywrightFetcher"]
