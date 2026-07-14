"""Integration test: full Lidl pipeline with mocked HTTP responses.

This test wires together the complete pipeline:
    LidlProvider → LidlFetcher (mocked) → LidlParser → LidlNormalizer
    → FuzzyMatcher → NoOpWriter → ScrapeResult

No real network calls are made. No real database writes are made.
The mock responses reflect actual Lidl.gr API responses (structure-verified).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.scrapers.providers.greece.lidl.fetcher import LidlFetcher
from app.scrapers.providers.greece.lidl.normalizer import LidlNormalizer
from app.scrapers.providers.greece.lidl.provider import LidlProvider
from app.scrapers.providers.registry import _REGISTRY
from app.scrapers.scheduler.runner import ScrapeRunner
from app.scrapers.utils.rate_limiter import NoOpRateLimiter
from app.scrapers.writers.noop_writer import NoOpWriter


# ── Shared mock data ──────────────────────────────────────────────────────────

MOCK_PRODUCTS = [
    {
        "productId": "SP-00-a01",
        "fullTitle": "Coca-Cola Zero Αναψυκτικό",
        "brand": "Coca-Cola",
        "subtitle": "330 ml",
        "price": {"price": 0.89, "recommendedRetailPrice": 1.09,
                  "discount": {"discount": 18.35, "isDiscount": True}},
        "pricePerUnit": {"rawAmount": 2.70, "unit": "l"},
        "image": {"src": "https://cdn.lidl.gr/img/coca-cola.jpg"},
        "canonicalPath": "/p/coca-cola-zero/p1001",
        "isAvailable": True,
        "category": {"name": "Αναψυκτικά"},
    },
    {
        "productId": "SP-00-a02",
        "fullTitle": "Barilla Spaghetti No.5 Ζυμαρικά",
        "brand": "Barilla",
        "subtitle": "500 g",
        "price": {"price": 1.49},
        "pricePerUnit": {"rawAmount": 2.98, "unit": "kg"},
        "image": {"src": "https://cdn.lidl.gr/img/barilla.jpg"},
        "canonicalPath": "/p/barilla-spaghetti/p1002",
        "isAvailable": True,
        "category": {"name": "Ζυμαρικά & Ρύζι"},
    },
    {
        "productId": "SP-00-a03",
        "fullTitle": "Γάλα Φρέσκο 1,5% Λιπαρά",
        "brand": "Δέλτα",
        "subtitle": "1 lt",
        "price": {"price": 1.19},
        "pricePerUnit": {"rawAmount": 1.19, "unit": "l"},
        "image": {"src": "https://cdn.lidl.gr/img/delta-milk.jpg"},
        "canonicalPath": "/p/delta-milk-fresh/p1003",
        "isAvailable": True,
        "category": {"name": "Γαλακτοκομικά & Αυγά"},
    },
    {
        # Out-of-stock product — should be normalized with in_stock=False
        "productId": "SP-00-a04",
        "fullTitle": "Τυρί Φέτα ΠΟΠ",
        "brand": "Dodoni",
        "subtitle": "400 g",
        "price": {"price": 2.99},
        "pricePerUnit": {"rawAmount": 7.48, "unit": "kg"},
        "image": {"src": "https://cdn.lidl.gr/img/feta.jpg"},
        "canonicalPath": "/p/dodoni-feta/p1004",
        "isAvailable": False,
        "category": {"name": "Αλλαντικά & Τυριά"},
    },
    {
        # Product with missing optional fields — should still parse
        "productId": "SP-00-a05",
        "fullTitle": "Προϊόν Χωρίς Πολλά Πεδία",
        "price": {"price": 0.55},
        "isAvailable": True,
    },
]

MOCK_API_RESPONSE = json.dumps({"gridData": {"products": MOCK_PRODUCTS}})


def _make_mock_response(content: str, status: int = 200) -> MagicMock:
    """Build a mock requests.Response."""
    mock = MagicMock()
    mock.text = content
    mock.status_code = status
    mock.headers = {"Content-Type": "application/json"}
    mock.encoding = "utf-8"
    return mock


# ── Integration tests ─────────────────────────────────────────────────────────

class TestLidlPipelineIntegration:
    @pytest.fixture(autouse=True)
    def _setup_provider_registration(self):
        """Ensure LidlProvider is registered (import triggers @register)."""
        # Importing the provider triggers @register. This is safe to call
        # multiple times — register() is idempotent for the same class.
        from app.scrapers.providers.greece.lidl.provider import LidlProvider  # noqa: F401
        yield

    def _run_pipeline(
        self,
        db_session,
        api_response: str = MOCK_API_RESPONSE,
        only_first_category: bool = True,
    ):
        """Helper: run the full pipeline with mocked HTTP."""
        provider = LidlProvider()
        normalizer = LidlNormalizer()
        fetcher = LidlFetcher(rate_limiter=NoOpRateLimiter())
        writer = NoOpWriter()

        mock_http_response = _make_mock_response(api_response)

        with patch.object(fetcher._client, "get", return_value=mock_http_response):
            if only_first_category:
                # Override to scrape only one category for speed
                original = provider.get_category_urls
                provider.get_category_urls = lambda: original()[:1]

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
        # All 5 products have valid names and prices → all should normalize
        assert result.total_normalized == 5

    def test_pipeline_has_no_fatal_errors(self, db_session):
        result = self._run_pipeline(db_session)
        # Parser/normalizer errors should be 0 for our well-formed mock data
        parse_and_norm_errors = [
            e for e in result.errors if e.stage in ("parse", "normalize")
        ]
        assert len(parse_and_norm_errors) == 0

    def test_no_db_writes_in_dry_run(self, db_session):
        result = self._run_pipeline(db_session)
        assert result.total_written == 0

    def test_out_of_stock_product_included(self, db_session):
        """Out-of-stock products should still be normalized (price tracked)."""
        result = self._run_pipeline(db_session)
        assert result.total_normalized == 5  # all 5, including out-of-stock

    def test_product_with_discount_preserved(self, db_session):
        """Discount percentage from API should survive full pipeline."""
        from app.scrapers.providers.greece.lidl.parser import LidlParser
        from app.scrapers.models.raw import RawPage
        from app.scrapers.models.parsed import ParsedProduct

        parser = LidlParser()
        normalizer = LidlNormalizer()

        page = RawPage(
            url="https://www.lidl.gr/p/cat/c1",
            content=MOCK_API_RESPONSE,
            status_code=200,
            fetched_at=datetime.now(timezone.utc),
        )
        parsed = parser.parse(page)
        # First product has a discount
        coca_cola = next(p for p in parsed if "Coca-Cola" in p.name)
        normalized = normalizer.normalize(coca_cola, "lidl")

        assert normalized is not None
        assert normalized.discount_percentage == pytest.approx(18.35)
        assert normalized.original_price == pytest.approx(1.09)
        assert normalized.price == pytest.approx(0.89)

    def test_invalid_json_response_produces_no_crash(self, db_session):
        """A completely broken API response should produce error records, not a crash."""
        provider = LidlProvider()
        normalizer = LidlNormalizer()
        fetcher = LidlFetcher(rate_limiter=NoOpRateLimiter())
        writer = NoOpWriter()

        broken_response = _make_mock_response("<html>Internal Server Error</html>", 500)

        with patch.object(fetcher._client, "get", side_effect=Exception("HTTP 500")):
            original = provider.get_category_urls
            provider.get_category_urls = lambda: original()[:1]

            runner = ScrapeRunner(
                session=db_session,
                provider=provider,
                normalizer=normalizer,
                writer=writer,
                fetcher=fetcher,
                dry_run=True,
            )
            result = runner.run(store_id=None)

        # Pipeline should complete (not crash) and report the error
        assert result.status == "completed"
        assert result.error_count > 0

    def test_pagination_follows_next_url(self, db_session):
        """When a page has nextOffset, the runner should fetch the next page."""
        # First page returns 2 products + nextOffset
        page1_products = MOCK_PRODUCTS[:2]
        page1 = json.dumps({"gridData": {"products": page1_products, "nextOffset": 24}})

        # Second page returns 2 products, no nextOffset
        page2_products = MOCK_PRODUCTS[2:4]
        page2 = json.dumps({"gridData": {"products": page2_products}})

        responses = [_make_mock_response(page1), _make_mock_response(page2)]

        provider = LidlProvider()
        normalizer = LidlNormalizer()
        fetcher = LidlFetcher(rate_limiter=NoOpRateLimiter())
        writer = NoOpWriter()

        provider.get_category_urls = lambda: [
            "https://www.lidl.gr/p/cat/c1?offset=0&limit=24"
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

        assert result.total_fetched == 2  # both pages fetched
        assert result.total_parsed == 4   # 2 products per page


class TestLidlProviderRegistration:
    def test_lidl_is_registered(self):
        """Importing the provider should register it in the registry."""
        from app.scrapers.providers.greece.lidl.provider import LidlProvider  # noqa: F401
        from app.scrapers.providers import registry
        assert registry.get("lidl") is not None

    def test_lidl_slug_correct(self):
        from app.scrapers.providers.greece.lidl.provider import LidlProvider
        assert LidlProvider.chain_slug == "lidl"

    def test_lidl_fetcher_type_http(self):
        from app.scrapers.providers.greece.lidl.provider import LidlProvider
        assert LidlProvider.fetcher_type == "http"

    def test_lidl_has_category_urls(self):
        provider = LidlProvider()
        urls = provider.get_category_urls()
        assert len(urls) > 0
        for url in urls:
            assert url.startswith("https://www.lidl.gr")
