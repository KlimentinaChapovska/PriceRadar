"""Provider registry — maps chain slugs to BaseProvider subclasses.

The registry is a simple dict-based lookup.  Providers self-register by
calling `register()`.  The ProviderManager uses the registry to
instantiate providers on demand.

Design choice: explicit registration (not metaclass auto-discovery) keeps
import order predictable and avoids hidden side-effects when new scraper
files are added to the providers/ directory.
"""

from __future__ import annotations

from typing import Type

from app.scrapers.base.provider import BaseProvider

# slug → provider class (not instance)
_REGISTRY: dict[str, Type[BaseProvider]] = {}


def register(provider_class: Type[BaseProvider]) -> Type[BaseProvider]:
    """Register a provider class under its chain_slug.

    Usage (at bottom of each provider module):
        from app.scrapers.providers.registry import register

        @register
        class SklavenitisScraper(BaseProvider):
            chain_slug = "sklavenitis"
            ...

    Raises:
        ValueError: if chain_slug is empty or already registered by a
                    different class.
    """
    slug = provider_class.chain_slug
    if not slug:
        raise ValueError(
            f"{provider_class.__name__} must define a non-empty chain_slug "
            "before calling register()"
        )
    existing = _REGISTRY.get(slug)
    if existing and existing is not provider_class:
        raise ValueError(
            f"chain_slug {slug!r} is already registered by {existing.__name__}. "
            f"Cannot also register {provider_class.__name__}."
        )
    _REGISTRY[slug] = provider_class
    return provider_class


def get(slug: str) -> Type[BaseProvider] | None:
    """Return the provider class for a chain slug, or None."""
    return _REGISTRY.get(slug)


def all_slugs() -> list[str]:
    """Return all registered chain slugs."""
    return sorted(_REGISTRY.keys())


def all_providers() -> list[Type[BaseProvider]]:
    """Return all registered provider classes."""
    return [_REGISTRY[slug] for slug in all_slugs()]
