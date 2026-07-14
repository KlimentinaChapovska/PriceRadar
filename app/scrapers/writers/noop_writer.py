"""NoOpWriter — a writer that discards all output.

Used for dry-run mode: the pipeline runs in full (fetch, parse, normalize,
match) but nothing is persisted.  Useful for:
  - scrape --dry-run
  - unit tests that don't need a database
  - validating a new provider before going live
"""

from __future__ import annotations

from app.logging import get_logger
from app.scrapers.base.writer import BaseWriter
from app.scrapers.models.result import MatchResult, ScrapeResult

log = get_logger("scraper")


class NoOpWriter(BaseWriter):
    """Silently discards all write operations."""

    def __init__(self, dry_run: bool = True) -> None:
        # BaseWriter requires a session, but NoOpWriter never uses it
        super().__init__(session=None, dry_run=True)  # type: ignore[arg-type]

    def write(
        self,
        results: list[MatchResult],
        chain_slug: str,
        store_id: int,
    ) -> int:
        log.debug(
            "noop_writer_skip",
            chain=chain_slug,
            count=len(results),
            reason="dry_run",
        )
        return 0

    def finalize_job(self, result: ScrapeResult) -> None:
        log.debug("noop_writer_finalize_skip", chain=result.chain_slug)
