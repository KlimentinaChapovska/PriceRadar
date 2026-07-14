"""ScrapeRunner — executes the full scraping pipeline for one provider.

The runner is the orchestrator that connects every pipeline stage:

    Provider.get_category_urls()
        → Fetcher.fetch(url)                     [for each url]
        → Provider.parse_category_page(page)      [for each page]
        → Normalizer.normalize(product)           [for each parsed product]
        → Matcher.match(normalized)               [batch]
        → Writer.write(results)                   [batch]

The runner also:
  - Creates and updates the ScrapeJob DB row
  - Handles per-stage errors without aborting the whole run
  - Supports dry_run mode (no DB writes, no ScrapeJob row)
  - Exposes a ScrapeResult with full per-stage counters

This is the ONLY place that knows the full pipeline shape.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import AppSettings, get_settings
from app.logging import get_logger
from app.scrapers.base.fetcher import BaseFetcher
from app.scrapers.base.matcher import BaseMatcher
from app.scrapers.base.normalizer import BaseNormalizer
from app.scrapers.base.provider import BaseProvider
from app.scrapers.base.writer import BaseWriter
from app.scrapers.cache.base import BaseCache, NoOpCache
from app.scrapers.fetchers.factory import FetcherFactory
from app.scrapers.matchers.fuzzy import FuzzyMatcher
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import ScrapeError, ScrapeResult
from app.scrapers.utils.logging import log_job_end, log_job_start
from app.scrapers.utils.rate_limiter import RateLimiter

log = get_logger("scraper")


class ScrapeRunner:
    """Drives one end-to-end scrape run for a single provider.

    Usage:
        runner = ScrapeRunner(session, provider, normalizer, writer)
        result = runner.run()
        print(result.summary())
    """

    def __init__(
        self,
        session: Session,
        provider: BaseProvider,
        normalizer: BaseNormalizer,
        writer: BaseWriter,
        cache: BaseCache | None = None,
        rate_limiter: RateLimiter | None = None,
        matcher: BaseMatcher | None = None,
        fetcher: BaseFetcher | None = None,
        dry_run: bool = False,
        settings: AppSettings | None = None,
    ) -> None:
        self._session = session
        self._provider = provider
        self._normalizer = normalizer
        self._writer = writer
        self._matcher = matcher or FuzzyMatcher(session)
        self._fetcher = fetcher  # if set, skips FetcherFactory
        self._dry_run = dry_run
        self._settings = settings or get_settings()
        self._cache = cache or NoOpCache()
        self._rate_limiter = rate_limiter

    def run(self, store_id: int | None = None) -> ScrapeResult:
        """Execute the pipeline and return a ScrapeResult.

        Args:
            store_id: DB id of the Store row this run targets.
                      Required for writer; can be None in dry_run mode.
        """
        chain = self._provider.chain_slug
        result = ScrapeResult(chain_slug=chain, dry_run=self._dry_run)

        log_job_start(chain=chain, job_id=result.job_id, dry_run=self._dry_run)

        fetcher: BaseFetcher = self._fetcher or FetcherFactory.create(
            provider=self._provider,
            cache=self._cache,
            rate_limiter=self._rate_limiter,
            settings=self._settings,
        )

        try:
            with fetcher:
                self._run_pipeline(fetcher, result, store_id)
        except Exception as exc:
            result.status = "failed"
            result.add_error(
                url="",
                stage="runner",
                error_type=type(exc).__name__,
                message=str(exc),
            )
            log.error("run_failed", chain=chain, error=str(exc))

        result.finish()
        log_job_end(
            chain=chain,
            job_id=result.job_id,
            status=result.status,
            duration=result.duration_seconds,
        )

        if not self._dry_run:
            self._writer.finalize_job(result)

        return result

    # ── Internal pipeline ─────────────────────────────────────────────────────

    def _run_pipeline(
        self,
        fetcher: BaseFetcher,
        result: ScrapeResult,
        store_id: int | None,
    ) -> None:
        """Inner loop — runs without the outer exception handler so each
        stage's errors are caught individually and the run continues."""
        chain = self._provider.chain_slug

        # Stage 1 — Discover category URLs
        try:
            category_urls = self._provider.get_category_urls()
        except Exception as exc:
            raise RuntimeError(f"get_category_urls failed: {exc}") from exc

        all_normalized: list[NormalizedProduct] = []

        # Stage 2+3 — Fetch and parse each category page (with pagination)
        # Use a queue so _next_url pages discovered by parsers get processed too
        url_queue = list(category_urls)
        visited: set[str] = set()

        while url_queue:
            url = url_queue.pop(0)
            if url in visited:
                continue
            visited.add(url)

            try:
                page = fetcher.fetch(url)
                result.total_fetched += 1
            except Exception as exc:
                result.add_error(url=url, stage="fetch", error_type=type(exc).__name__, message=str(exc))
                continue

            if not page.ok:
                result.add_error(url=url, stage="fetch", error_type="HTTPError", message=f"status={page.status_code}")
                continue

            try:
                parsed_products = self._provider.parse_category_page(page)
            except Exception as exc:
                result.add_error(url=url, stage="parse", error_type=type(exc).__name__, message=str(exc))
                continue

            result.total_parsed += len(parsed_products)

            # Stage 4 — Normalize + collect pagination hints
            for parsed in parsed_products:
                # Pagination: parser embeds next page URL in extra
                next_url = parsed.extra.pop("_next_url", None)
                if next_url and next_url not in visited:
                    url_queue.append(next_url)

                try:
                    normalized = self._normalizer.normalize(parsed, chain)
                except Exception as exc:
                    result.add_error(url=url, stage="normalize", error_type=type(exc).__name__, message=str(exc))
                    continue

                if normalized is not None:
                    result.total_normalized += 1
                    all_normalized.append(normalized)

        # Stage 5 — Match (batch)
        match_results = []
        for normalized in all_normalized:
            try:
                mr = self._matcher.match(normalized)
                match_results.append(mr)
                if mr.match_method != "unmatched":
                    result.total_matched += 1
            except Exception as exc:
                result.add_error(url="", stage="match", error_type=type(exc).__name__, message=str(exc))

        # Stage 6 — Write (batch)
        if not self._dry_run and store_id is not None and match_results:
            try:
                written = self._writer.write(match_results, chain, store_id)
                result.total_written = written
            except Exception as exc:
                result.add_error(url="", stage="write", error_type=type(exc).__name__, message=str(exc))
        else:
            result.total_written = 0  # dry run

        result.status = "completed"
