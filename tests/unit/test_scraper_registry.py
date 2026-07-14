"""Unit tests for the provider registry."""

import pytest

from app.scrapers.base.provider import BaseProvider
from app.scrapers.providers import registry


def _make_provider(slug: str) -> type:
    """Create a minimal concrete BaseProvider subclass with the given slug."""

    class ConcreteProvider(BaseProvider):
        chain_slug = slug

        def get_category_urls(self) -> list[str]:
            return []

        def parse_category_page(self, page):
            return []

    ConcreteProvider.__name__ = f"Provider_{slug}"
    return ConcreteProvider


class TestProviderRegistry:
    def setup_method(self):
        """Clear the registry before each test to avoid cross-test pollution."""
        registry._REGISTRY.clear()

    def teardown_method(self):
        """Restore clean state after each test."""
        registry._REGISTRY.clear()

    def test_register_and_get(self):
        cls = _make_provider("test_chain")
        registry.register(cls)
        assert registry.get("test_chain") is cls

    def test_get_unknown_slug_returns_none(self):
        assert registry.get("does_not_exist") is None

    def test_all_slugs_sorted(self):
        registry.register(_make_provider("zeta"))
        registry.register(_make_provider("alpha"))
        assert registry.all_slugs() == ["alpha", "zeta"]

    def test_register_same_class_twice_is_idempotent(self):
        cls = _make_provider("idempotent")
        registry.register(cls)
        registry.register(cls)  # should not raise
        assert registry.get("idempotent") is cls

    def test_register_empty_slug_raises(self):
        class NoSlug(BaseProvider):
            chain_slug = ""

            def get_category_urls(self):
                return []

            def parse_category_page(self, page):
                return []

        with pytest.raises(ValueError, match="non-empty chain_slug"):
            registry.register(NoSlug)

    def test_register_conflicting_class_raises(self):
        cls_a = _make_provider("conflict")
        cls_b = _make_provider("conflict")
        cls_b.__name__ = "ConflictingProvider"
        registry.register(cls_a)
        with pytest.raises(ValueError, match="already registered"):
            registry.register(cls_b)

    def test_decorator_usage(self):
        @registry.register
        class MyProvider(BaseProvider):
            chain_slug = "decorated"

            def get_category_urls(self):
                return []

            def parse_category_page(self, page):
                return []

        assert registry.get("decorated") is MyProvider
