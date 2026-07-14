"""BaseWriter — abstract contract for persisting MatchResults to the database.

The writer is the only pipeline stage with side effects.  It:
  1. Upserts Price (current price row — one per store_product+store)
  2. Inserts PriceHistory (immutable audit row)
  3. Creates or updates StoreProduct if master_id is set
  4. Updates the ScrapeJob counters

The dry_run flag lets callers see what WOULD be written without touching
the database — used by `scrape --dry-run`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from app.scrapers.models.result import MatchResult, ScrapeResult


class BaseWriter(ABC):
    """Persists matched products to Price and PriceHistory tables."""

    def __init__(self, session: Session, dry_run: bool = False) -> None:
        self._session = session
        self._dry_run = dry_run

    @abstractmethod
    def write(
        self,
        results: list[MatchResult],
        chain_slug: str,
        store_id: int,
    ) -> int:
        """Persist a batch of match results.

        Args:
            results:    Matched products to persist.
            chain_slug: The chain being written (for logging / ScrapeJob).
            store_id:   The specific store branch this price applies to.

        Returns:
            Number of rows actually written (0 in dry-run mode).
        """

    @abstractmethod
    def finalize_job(self, result: ScrapeResult) -> None:
        """Update the ScrapeJob DB row with final counts and status."""
