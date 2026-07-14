"""Playwright browser client for JavaScript-heavy supermarket websites.

Responsibilities:
  - Launch and manage a headless Chromium instance
  - Navigate pages and wait for network idle
  - Return raw HTML for the Parser

The client is created once per Provider run and reused across pages
to amortise browser startup cost (~1-2 seconds).

Usage::

    with PlaywrightClient(settings) as client:
        html = client.get_html("https://example.gr/products")
"""

from __future__ import annotations

from app.core.config import AppSettings, get_settings
from app.core.exceptions import ScraperBlockedError, ScraperTimeoutError
from app.logging import get_logger

log = get_logger("scraper")


class PlaywrightClient:
    """Synchronous Playwright wrapper.

    Playwright is an optional dependency — import errors are deferred to
    runtime so the rest of the app works without it installed.
    """

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()
        self._playwright = None
        self._browser = None
        self._page = None

    def _ensure_started(self) -> None:
        """Lazy-start the browser on first use."""
        if self._browser is not None:
            return
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "Playwright is not installed.  Run: playwright install chromium"
            ) from exc

        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=self._settings.scraper_headless,
            args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        )
        context = self._browser.new_context(
            user_agent=self._settings.scraper_user_agent,
            locale="el-GR",
            viewport={"width": 1280, "height": 900},
            extra_http_headers={"Accept-Language": "el-GR,el;q=0.9"},
        )
        self._page = context.new_page()
        log.debug("Playwright browser started (headless={h})", h=self._settings.scraper_headless)

    def get_html(
        self,
        url: str,
        wait_until: str = "networkidle",
        timeout_ms: int | None = None,
    ) -> str:
        """Navigate to `url` and return the full page HTML.

        Args:
            url:        Target URL.
            wait_until: Playwright event to wait for before returning HTML.
                        Options: "load", "domcontentloaded", "networkidle".
            timeout_ms: Override the default timeout (milliseconds).
        """
        self._ensure_started()
        assert self._page is not None

        timeout = timeout_ms or (self._settings.scraper_timeout * 1000)
        try:
            response = self._page.goto(url, wait_until=wait_until, timeout=timeout)
        except Exception as exc:
            if "timeout" in str(exc).lower():
                raise ScraperTimeoutError(
                    f"Playwright timed out after {timeout}ms", detail=url
                ) from exc
            raise

        if response is None:
            raise ScraperBlockedError("No response from page", detail=url)

        if response.status in (403, 429):
            raise ScraperBlockedError(
                f"Blocked (HTTP {response.status})", detail=url
            )

        html: str = self._page.content()
        log.debug("Playwright fetched {url} (status={s})", url=url, s=response.status)
        return html

    def evaluate(self, expression: str) -> object:
        """Evaluate a JS expression in the page context."""
        self._ensure_started()
        assert self._page is not None
        return self._page.evaluate(expression)

    def close(self) -> None:
        if self._browser:
            self._browser.close()
            self._browser = None
        if self._playwright:
            self._playwright.stop()
            self._playwright = None
        log.debug("Playwright browser closed.")

    def __enter__(self) -> PlaywrightClient:
        return self

    def __exit__(self, *_) -> None:
        self.close()
