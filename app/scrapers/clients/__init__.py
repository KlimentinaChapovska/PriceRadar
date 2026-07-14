"""Low-level HTTP/browser clients with retry, headers, and timeouts baked in."""

from app.scrapers.clients.http import HTTPClient
from app.scrapers.clients.playwright import PlaywrightClient

__all__ = ["HTTPClient", "PlaywrightClient"]
