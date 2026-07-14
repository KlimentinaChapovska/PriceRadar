"""HTTP client — thin wrapper around requests with retry and rate limiting.

Responsibilities:
  - Build default headers (User-Agent, Accept-Language)
  - Apply per-request timeout from settings
  - Raise on 4xx/5xx so callers can catch uniformly
  - Apply retry via decorator (see utils/retry.py)

This class owns the requests.Session lifecycle.  Fetchers receive an
HTTPClient instance via dependency injection so they can be tested with
a mock client.
"""

from __future__ import annotations

from typing import Any

import requests
from requests import Response, Session

from app.core.config import AppSettings, get_settings
from app.core.exceptions import ScraperBlockedError, ScraperTimeoutError
from app.logging import get_logger
from app.scrapers.utils.retry import retry

log = get_logger("scraper")


class HTTPClient:
    """A configured requests.Session with retry and default headers."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()
        self._session: Session = self._build_session()

    def _build_session(self) -> Session:
        session = Session()
        session.headers.update(
            {
                "User-Agent": self._settings.scraper_user_agent,
                "Accept-Language": "el-GR,el;q=0.9,en;q=0.8",
                "Accept": (
                    "text/html,application/xhtml+xml,"
                    "application/xml;q=0.9,*/*;q=0.8"
                ),
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
            }
        )
        return session

    @retry(
        max_attempts=3,
        backoff_factor=2.0,
        initial_delay=1.0,
        exceptions=(requests.Timeout, requests.ConnectionError),
    )
    def get(self, url: str, **kwargs: Any) -> Response:
        """Send a GET request and return the raw Response.

        Raises:
            ScraperTimeoutError: when the request exceeds the configured timeout.
            ScraperBlockedError: when the server returns 403 / 429.
            requests.HTTPError: for other 4xx/5xx status codes.
        """
        timeout = kwargs.pop("timeout", self._settings.scraper_timeout)
        try:
            response = self._session.get(url, timeout=timeout, **kwargs)
        except requests.Timeout as exc:
            raise ScraperTimeoutError(
                f"Request timed out after {timeout}s", detail=url
            ) from exc

        if response.status_code in (403, 429):
            raise ScraperBlockedError(
                f"Blocked by server (HTTP {response.status_code})", detail=url
            )

        response.raise_for_status()
        return response

    def get_json(self, url: str, **kwargs: Any) -> Any:
        """Convenience: GET and parse JSON body."""
        return self.get(url, **kwargs).json()

    def update_headers(self, headers: dict[str, str]) -> None:
        """Merge additional headers into the session."""
        self._session.headers.update(headers)

    def close(self) -> None:
        self._session.close()

    def __enter__(self) -> HTTPClient:
        return self

    def __exit__(self, *_) -> None:
        self.close()
