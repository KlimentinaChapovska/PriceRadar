"""Integration test: full AB Vassilopoulos pipeline with mocked HTTP.

Wires together the complete pipeline:
    ABProvider → ABFetcher (mocked) → ABParser → ABNormalizer
    → FuzzyMatcher → NoOpWriter → ScrapeResult

No real network calls are made. No real database writes are made.
The mock responses reflect the AB Vassilopoulos API response structure.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.scrapers.providers.greece.ab.fetcher import ABFetcher
from app.scrapers.providers.greece.ab.normalizer import ABNormalizer
from app.scrapers.providers.greece.ab.provider import ABProvider
from app.scrapers.scheduler.runner import ScrapeRunner
from app.scrapers.utils.rate_limiter import NoOpRateLimiter
from app.scrapers.writers.noop_writer import NoOpWriter


# ── Shared mock data ───────────────────────────────────────────────────────────

MOCK_PRODUCTS = [
    {
        "sku": "AB001",
        "title": "Γάλα Φρέσκο 3,5% Λιπαρά",
        "brand": "ΔΕΛΤΑ",
        "price": "1,09",
        "price_was": "1,29",
        "ppu": "1,09 €/λτ",
        "thumb": "https://media.ab.gr/img/delta-milk.jpg",
        "url": "/p/delta-gala-fresko-1lt",
        "available": True,
        "qty": "1λτ",
        "category_name": "Γαλακτοκομικά",
    },
    {
        "sku": "AB002",
        "title": "Ζυμαρικά Spaghetti No.5",
        "brand": "Barilla",
        "price": "1,49",
        "ppu": "2,98 €/kg",
        "thumb": "https://media.ab.gr/img/barilla.jpg",
        "url": "/p/barilla-spaghetti-500g",
        "available": True,
        "qty": "500g",
        "category_name": "Ζυμαρικά & Ρύζι",
    },
    {
        "sku": "AB003",
        "title": "Coca-Cola Zero Αναψυκτικό",
        "brand": "Coca-Cola",
        "price": "0,89",
        "ppu": "2,70 €/λτ",
        "thumb": "https://media.ab.gr/img/coca-cola-zero.jpg",
        "url": "/p/coca-cola-zero-330ml",
        "available": True,
        "qty": "330ml",
        "category_name": "Αναψυκτικά",
    },
    {
        "sku": "AB004",
        "title": "Φέτα ΠΟΠ Δωδώνη",
        "brand": "Δωδώνη",
        "price": "2,99",
        "ppu": "7,48 €/kg",
        "thumb": "https://media.ab.gr/img/dodoni-feta.jpg",
        "url": "/p/dodoni-feta-400g",
        "available": False,   # out of stock
        "qty": "400g",
        "category_name": "Αλλαντικά & Τυριά",
    },
    {
        # Minimal product — only required fields
        "sku": "AB005",
        "title": "Προϊόν Χωρίς Πρόσθετα Πεδία",
        "price": "0,55",
        "available": True,
    },
]

MOCK_API_RESPONSE = json.dumps({
    "products": MOCK_PRODUCTS,
    "total_count": len(MOCK_PRODUCTS),
    "page": 1,
    "has_next_page": False,
})


def _make_mock_response(content: str, status: int = 200) -> MagicMock:
    mock = MagicMock()
    mock.text = content
    mock.status_code = status
    mock.headers = {"Content-Type": "application/json"}
    mock.encoding = "utf-8"
    return mock


# ── Integration tests ──────────────────────────────────────────────────────────


class TestABPipelineIntegration:
    @pytest.fixture(autouse=True)
    def _register_provider(self):
        from app.scrapers.providers.greece.ab.provider import ABProvider  # noqa: F401
        yield

    def _run_pipeline(
        self,
        db_session,
        api_response: str = MOCK_API_RESPONSE,
        only_first_category: bool = True,
    ):
        provider = ABProvider()
        normalizer = ABNormalizer()
        fetcher = ABFetcher(rate_limiter=NoOpRateLimiter())
        writer = NoOpWriter()

        mock_http = _make_mock_response(api_response)

        with patch.object(fetcher._client, "get", return_value=mock_http):
            if only_first_category:
                provider.get_category_urls = lambda: ABProvider().get_category_urls()[:1]

            runner = ScrapeRunner(
                session=db_session,
                provider=provider,
                normalizer=normalizer,
                writer=writer,
                fetcher=fetcher,
                dry_run=True,
            )
            return runner.run(store_id=None)

    def test_pipeline_completes(self, db_session):
        result = self._run_pipeline(db_session)
        assert result.status == "completed"

    def test_pipeline_fetches_one_page(self, db_session):
        result = self._run_pipeline(db_session)
        assert result.total_fetched == 1

    def test_pipeline_parses_all_products(self, db_session):
        result = self._run_pipeline(db_session)
        assert result.total_parsed == 5

    def test_pipeline_normalizes_all_valid_products(self, db_session):
        result = self._run_pipeline(db_session)
        assert result.total_normalized == 5

    def test_no_parse_or_normalize_errors(self, db_session):
        result = self._run_pipeline(db_session)
        bad = [e for e in result.errors if e.stage in ("parse", "normalize")]
        assert len(bad) == 0

    def test_no_db_writes_in_dry_run(self, db_session):
        result = self._run_pipeline(db_session)
        assert result.total_written == 0

    def test_out_of_stock_product_normalized(self, db_session):
        """Out-of-stock products should still be normalized (price tracked)."""
        result = self._run_pipeline(db_session)
        assert result.total_normalized == 5  # includes out-of-stock AB004

    def test_discount_derived_from_price_and_was_price(self, db_session):
        """AB doesn't return explicit discount_percent — it must be derived."""
        from app.scrapers.models.raw import RawPage
        from app.scrapers.providers.greece.ab.parser import ABParser

        parser = ABParser()
        normalizer = ABNormalizer()

        page = RawPage(
            url="https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?page=1",
            content=MOCK_API_RESPONSE,
            status_code=200,
            fetched_at=datetime.now(timezone.utc),
        )
        parsed = parser.parse(page)
        milk = next(p for p in parsed if "Γάλα" in p.name)
        normalized = normalizer.normalize(milk, "ab")

        assert normalized is not None
        assert normalized.price == pytest.approx(1.09)
        assert normalized.original_price == pytest.approx(1.29)
        assert normalized.discount_percentage is not None
        assert normalized.discount_percentage == pytest.approx(15.5, abs=1.0)

    def test_invalid_json_response_no_crash(self, db_session):
        provider = ABProvider()
        normalizer = ABNormalizer()
        fetcher = ABFetcher(rate_limiter=NoOpRateLimiter())
        writer = NoOpWriter()

        provider.get_category_urls = lambda: [
            "https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts?page=1"
        ]

        with patch.object(fetcher._client, "get", side_effect=Exception("HTTP 500")):
            runner = ScrapeRunner(
                session=db_session,
                provider=provider,
                normalizer=normalizer,
                writer=writer,
                fetcher=fetcher,
                dry_run=True,
            )
            result = runner.run(store_id=None)

        assert result.status == "completed"
        assert result.error_count > 0

    def test_pagination_follows_next_page(self, db_session):
        """When has_next_page=true, the runner should fetch the next page."""
        page1_products = MOCK_PRODUCTS[:2]
        page1 = json.dumps({
            "products": page1_products,
            "total_count": 4,
            "page": 1,
            "has_next_page": True,
            "next_page": 2,
        })

        page2_products = MOCK_PRODUCTS[2:4]
        page2 = json.dumps({
            "products": page2_products,
            "total_count": 4,
            "page": 2,
            "has_next_page": False,
        })

        responses = [_make_mock_response(page1), _make_mock_response(page2)]

        provider = ABProvider()
        normalizer = ABNormalizer()
        fetcher = ABFetcher(rate_limiter=NoOpRateLimiter())
        writer = NoOpWriter()

        provider.get_category_urls = lambda: [
            "https://www.ab.gr/api/2.0/page/custom-ajax/categoryproducts"
            "?format=json&page=1&cat_path=/c/galaktokomika-avga/"
        ]

        with patch.object(fetcher._client, "get", side_effect=responses):
            runner = ScrapeRunner(
                session=db_session,
                provider=provider,
                normalizer=normalizer,
                writer=writer,
                fetcher=fetcher,
                dry_run=True,
            )
            result = runner.run(store_id=None)

        assert result.total_fetched == 2   # both pages fetched
        assert result.total_parsed == 4    # 2 products per page


class TestABProviderRegistration:
    def test_ab_is_registered(self):
        from app.scrapers.providers.greece.ab.provider import ABProvider  # noqa: F401
        from app.scrapers.providers import registry
        assert registry.get("ab") is not None

    def test_ab_slug_correct(self):
        from app.scrapers.providers.greece.ab.provider import ABProvider
        assert ABProvider.chain_slug == "ab"

    def test_ab_fetcher_type_http(self):
        from app.scrapers.providers.greece.ab.provider import ABProvider
        assert ABProvider.fetcher_type == "http"

    def test_ab_has_category_urls(self):
        provider = ABProvider()
        urls = provider.get_category_urls()
        assert len(urls) > 0
        for url in urls:
            assert url.startswith("https://www.ab.gr")

    def test_ab_category_urls_have_correct_params(self):
        provider = ABProvider()
        urls = provider.get_category_urls()
        first = urls[0]
        assert "format=json" in first
        assert "page=1" in first
        assert "cat_path=" in first

    def test_ab_and_lidl_are_both_registered(self):
        from app.scrapers.providers import registry
        assert registry.get("lidl") is not None
        assert registry.get("ab") is not None
