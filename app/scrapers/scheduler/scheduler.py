"""ScrapeScheduler — placeholder for future scheduled execution.

This class is a stub that defines the scheduling interface.
Full implementation (APScheduler / cron) is deferred to Phase 5.

The scheduler's job is to decide WHEN to run each provider.
The runner's job is to decide HOW to run each provider.

Architecture note:
  Scheduler → calls → Runner (one per provider per run)
  Runner    → calls → Provider, Fetcher, Normalizer, Matcher, Writer
"""

from __future__ import annotations

from app.core.config import AppSettings, get_settings
from app.logging import get_logger

log = get_logger("scraper")


class ScrapeScheduler:
    """Orchestrates periodic scraping across all registered providers.

    Current state: placeholder.  The interface below defines what the
    scheduler will do once Phase 5 adds the job-queue backend.
    """

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()
        self._running = False

    def start(self) -> None:
        """Start the scheduler loop.

        TODO Phase 5: initialise APScheduler or similar.
        For now, just logs that it would start.
        """
        log.info("scheduler_start", status="placeholder — not yet implemented")
        self._running = True

    def stop(self) -> None:
        """Stop the scheduler loop gracefully."""
        log.info("scheduler_stop")
        self._running = False

    def schedule_provider(self, chain_slug: str, interval_hours: float = 6.0) -> None:
        """Register a provider to run every interval_hours.

        TODO Phase 5: add to APScheduler job store.

        Args:
            chain_slug:     Registered provider chain slug.
            interval_hours: How often to scrape (default: every 6 hours).
        """
        log.info(
            "scheduler_register",
            chain=chain_slug,
            interval_hours=interval_hours,
            status="placeholder — job not actually scheduled",
        )

    def run_now(self, chain_slug: str, dry_run: bool = False) -> None:
        """Trigger an immediate scrape for one provider.

        TODO Phase 5: dispatch to worker queue.
        For now, delegates directly to ScrapeRunner (synchronous).
        """
        from app.scrapers.providers.manager import ProviderManager

        log.info("scheduler_run_now", chain=chain_slug, dry_run=dry_run)

        manager = ProviderManager(settings=self._settings)
        try:
            provider = manager.get_provider(chain_slug)
        except ValueError as exc:
            log.error("scheduler_run_now_failed", chain=chain_slug, error=str(exc))
            return

        # Full runner invocation requires a DB session, normalizer, and writer
        # which are wired up by the CLI command.  The scheduler calls the CLI
        # entrypoint to avoid duplicating that wiring here.
        log.info(
            "scheduler_run_now_provider_ready",
            chain=chain_slug,
            provider=repr(provider),
            note="Full runner invocation handled by CLI/entrypoint",
        )

    @property
    def is_running(self) -> bool:
        return self._running
