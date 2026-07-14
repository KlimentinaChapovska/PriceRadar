"""ProviderManager — instantiates, validates, and exposes registered providers.

The manager sits between the CLI/scheduler and the provider registry.
It handles:
  - Resolving a chain slug to a provider instance
  - Validating the provider is ready to run
  - Listing available providers with their metadata

The manager does NOT run the scraping pipeline itself.
That is the responsibility of the Runner (scheduler/runner.py).
"""

from __future__ import annotations

from app.core.config import AppSettings, get_settings
from app.logging import get_logger
from app.scrapers.base.provider import BaseProvider
from app.scrapers.providers import registry

log = get_logger("scraper")


class ProviderManager:
    """Resolves provider slugs and vends configured provider instances."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()

    def get_provider(self, chain_slug: str) -> BaseProvider:
        """Instantiate the provider for chain_slug.

        Args:
            chain_slug: e.g. "sklavenitis", "lidl", "ab_vassilopoulos"

        Returns:
            Configured BaseProvider instance ready for use.

        Raises:
            ValueError: if no provider is registered for this slug.
        """
        provider_class = registry.get(chain_slug)
        if provider_class is None:
            available = registry.all_slugs()
            raise ValueError(
                f"No provider registered for chain_slug={chain_slug!r}. "
                f"Available: {available or ['(none yet)']}"
            )
        instance = provider_class(settings=self._settings)
        log.info("provider_resolved", chain=chain_slug, cls=provider_class.__name__)
        return instance

    def list_providers(self) -> list[dict]:
        """Return metadata for all registered providers.

        Used by the CLI `scrape list` command and the Streamlit admin page.
        """
        return [cls.describe() for cls in registry.all_providers()]

    def available_slugs(self) -> list[str]:
        """Return all registered chain slugs."""
        return registry.all_slugs()
