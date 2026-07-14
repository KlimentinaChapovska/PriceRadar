"""Unit tests for SearchService.

Uses in-memory SQLite (via the shared db_session fixture) so all DB
queries run against real SQLAlchemy.  No mocking of the ORM layer.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.db.models.product_alias import ProductAlias
from app.db.models.product_master import ProductMaster
from app.db.models.price import Price
from app.db.models.store import Store
from app.db.models.store_chain import StoreChain
from app.db.models.store_product import StoreProduct
from app.services.search import SearchService, _normalize


# ── Fixtures / helpers ─────────────────────────────────────────────────────────


def _master(session, name: str, brand: str | None = None, **kwargs) -> ProductMaster:
    m = ProductMaster(
        name=name,
        normalized_name=_normalize(name),
        brand=brand,
        is_active=True,
        **kwargs,
    )
    session.add(m)
    session.flush()
    return m


def _alias(session, master: ProductMaster, alias: str, lang: str = "en") -> ProductAlias:
    a = ProductAlias(master_id=master.id, alias=alias, language=lang)
    session.add(a)
    session.flush()
    return a


def _chain(session, slug: str, name: str) -> StoreChain:
    c = StoreChain(slug=slug, name=name, country="GR", is_active=True)
    session.add(c)
    session.flush()
    return c


def _store(session, chain: StoreChain, ext_id: str = "BRANCH001") -> Store:
    s = Store(chain_id=chain.id, external_id=ext_id, name=chain.name, is_active=True)
    session.add(s)
    session.flush()
    return s


def _store_product(session, master: ProductMaster, chain: StoreChain, ext_id: str) -> StoreProduct:
    sp = StoreProduct(
        master_id=master.id,
        chain_id=chain.id,
        external_id=ext_id,
        name=master.name,
        is_active=True,
        is_matched=True,
    )
    session.add(sp)
    session.flush()
    return sp


def _price(session, store_product: StoreProduct, store: Store, price: float, **kwargs) -> Price:
    p = Price(
        store_product_id=store_product.id,
        store_id=store.id,
        current_price=price,
        in_stock=True,
        last_updated=datetime.now(timezone.utc),
        **kwargs,
    )
    session.add(p)
    session.flush()
    return p


# ── Tests: _normalize helper ───────────────────────────────────────────────────


class TestNormalizeHelper:
    def test_lowercases(self):
        assert _normalize("ΓΑΛΑ") == "γαλα"

    def test_strips_accents(self):
        assert _normalize("γάλα") == "γαλα"

    def test_strips_latin_accents(self):
        assert _normalize("café") == "cafe"

    def test_preserves_spaces(self):
        result = _normalize("φέτα ΠΟΠ")
        assert " " in result

    def test_empty_string(self):
        assert _normalize("") == ""


# ── Tests: search ──────────────────────────────────────────────────────────────


class TestSearchServiceBasic:
    def test_empty_query_returns_nothing(self, db_session):
        service = SearchService(db_session)
        assert service.search("") == []
        assert service.search("  ") == []

    def test_exact_name_match(self, db_session):
        _master(db_session, "Γάλα Φρέσκο Delta 1lt")
        service = SearchService(db_session)
        results = service.search("Γάλα Φρέσκο Delta 1lt")
        assert len(results) == 1
        assert results[0].score == 100.0
        assert results[0].match_source == "exact"

    def test_partial_name_match(self, db_session):
        _master(db_session, "Ζυμαρικά Spaghetti No.5 500g")
        service = SearchService(db_session)
        results = service.search("spaghetti")
        assert len(results) >= 1
        assert results[0].match_source in ("partial", "exact")

    def test_case_insensitive_match(self, db_session):
        _master(db_session, "Γάλα Φρέσκο 1lt")
        service = SearchService(db_session)
        results = service.search("γαλα")
        assert len(results) >= 1

    def test_accent_insensitive_match(self, db_session):
        _master(db_session, "Φέτα ΠΟΠ Δωδώνη 400g")
        service = SearchService(db_session)
        results = service.search("φετα")
        assert len(results) >= 1

    def test_inactive_master_excluded(self, db_session):
        m = _master(db_session, "Inactive Product XYZ")
        m.is_active = False
        db_session.flush()
        service = SearchService(db_session)
        results = service.search("inactive product xyz")
        assert all(r.master.id != m.id for r in results)

    def test_no_match_returns_empty(self, db_session):
        _master(db_session, "Γάλα Φρέσκο")
        service = SearchService(db_session)
        results = service.search("xyzqwerty12345")
        assert results == []

    def test_results_sorted_by_score_desc(self, db_session):
        _master(db_session, "Καφές Espresso")
        _master(db_session, "Καφές Φίλτρου Arabica Premium 250g")
        service = SearchService(db_session)
        results = service.search("καφες")
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_limit_respected(self, db_session):
        for i in range(10):
            _master(db_session, f"Γάλα Φρέσκο Variant {i}")
        service = SearchService(db_session)
        results = service.search("γαλα", limit=3)
        assert len(results) <= 3


class TestSearchServiceAlias:
    def test_alias_match_found(self, db_session):
        m = _master(db_session, "Γάλα Φρέσκο 3.5% 1lt")
        _alias(db_session, m, "fresh milk", lang="en")
        service = SearchService(db_session)
        results = service.search("fresh milk")
        ids = [r.master.id for r in results]
        assert m.id in ids

    def test_alias_match_source(self, db_session):
        m = _master(db_session, "Ελαιόλαδο Εξαιρετικό Παρθένο")
        _alias(db_session, m, "olive oil", lang="en")
        service = SearchService(db_session)
        results = service.search("olive oil")
        matched = next((r for r in results if r.master.id == m.id), None)
        assert matched is not None
        assert matched.match_source in ("alias", "partial")


class TestSearchServicePriceCount:
    def test_price_count_zero_when_no_prices(self, db_session):
        _master(db_session, "Μπισκότα Petit Beurre")
        service = SearchService(db_session)
        results = service.search("μπισκοτα")
        assert results[0].price_count == 0

    def test_price_count_reflects_prices(self, db_session):
        m = _master(db_session, "Coca Cola Zero 330ml")
        chain1 = _chain(db_session, "lidl", "Lidl")
        chain2 = _chain(db_session, "ab", "AB Vassilopoulos")
        store1 = _store(db_session, chain1, "LDL_B001")
        store2 = _store(db_session, chain2, "AB_B001")
        sp1 = _store_product(db_session, m, chain1, "LDL001")
        sp2 = _store_product(db_session, m, chain2, "AB001")
        _price(db_session, sp1, store1, 0.89)
        _price(db_session, sp2, store2, 0.99)

        service = SearchService(db_session)
        results = service.search("coca cola zero")
        matched = next((r for r in results if r.master.id == m.id), None)
        assert matched is not None
        assert matched.price_count == 2

    def test_price_count_filtered_by_chain_slugs(self, db_session):
        m = _master(db_session, "Fanta Orange 330ml")
        chain1 = _chain(db_session, "lidl2", "Lidl 2")
        chain2 = _chain(db_session, "ab2", "AB 2")
        store1 = _store(db_session, chain1, "LDL_B002")
        store2 = _store(db_session, chain2, "AB_B002")
        sp1 = _store_product(db_session, m, chain1, "LDL002")
        sp2 = _store_product(db_session, m, chain2, "AB002")
        _price(db_session, sp1, store1, 0.79)
        _price(db_session, sp2, store2, 0.85)

        service = SearchService(db_session)
        results = service.search("fanta orange", chain_slugs=["lidl2"])
        matched = next((r for r in results if r.master.id == m.id), None)
        assert matched is not None
        assert matched.price_count == 1  # only Lidl price counted


# ── Tests: get_price_comparison ───────────────────────────────────────────────


class TestGetPriceComparison:
    def _setup_product_with_prices(self, db_session):
        m = _master(db_session, "Sprite 500ml", brand="Coca-Cola")
        chain_a = _chain(db_session, "ab_test", "AB Test")
        chain_l = _chain(db_session, "lidl_test", "Lidl Test")
        store_a = _store(db_session, chain_a, "AB_BR")
        store_l = _store(db_session, chain_l, "LDL_BR")
        sp_a = _store_product(db_session, m, chain_a, "AB_SPRITE")
        sp_l = _store_product(db_session, m, chain_l, "LDL_SPRITE")
        _price(db_session, sp_a, store_a, 1.09, original_price=1.29, discount_percentage=15.5)
        _price(db_session, sp_l, store_l, 1.19)
        return m

    def test_returns_price_rows(self, db_session):
        m = self._setup_product_with_prices(db_session)
        service = SearchService(db_session)
        rows = service.get_price_comparison(m.id)
        assert len(rows) == 2

    def test_cheapest_first(self, db_session):
        m = self._setup_product_with_prices(db_session)
        service = SearchService(db_session)
        rows = service.get_price_comparison(m.id)
        prices = [r.current_price for r in rows]
        assert prices == sorted(prices)

    def test_price_row_fields(self, db_session):
        m = self._setup_product_with_prices(db_session)
        service = SearchService(db_session)
        rows = service.get_price_comparison(m.id)
        row = next(r for r in rows if r.chain_slug == "ab_test")
        assert row.current_price == pytest.approx(1.09)
        assert row.original_price == pytest.approx(1.29)
        assert row.discount_percentage == pytest.approx(15.5)
        assert row.in_stock is True

    def test_inactive_chain_excluded(self, db_session):
        m = _master(db_session, "Test Product Inactive Chain")
        chain = _chain(db_session, "inactive_chain", "Inactive")
        store = _store(db_session, chain, "INACT_BR")
        chain.is_active = False
        db_session.flush()
        sp = _store_product(db_session, m, chain, "EXT001")
        _price(db_session, sp, store, 1.00)

        service = SearchService(db_session)
        rows = service.get_price_comparison(m.id)
        assert rows == []

    def test_unknown_master_returns_empty(self, db_session):
        service = SearchService(db_session)
        rows = service.get_price_comparison(99999)
        assert rows == []


# ── Tests: get_suggestions ────────────────────────────────────────────────────


class TestGetSuggestions:
    def test_returns_matching_names(self, db_session):
        _master(db_session, "Γάλα Φρέσκο Πλήρες 1lt")
        _master(db_session, "Γάλα Εβαπορέ Light 410g")
        service = SearchService(db_session)
        suggestions = service.get_suggestions("γαλα")
        assert len(suggestions) >= 1

    def test_short_query_returns_empty(self, db_session):
        service = SearchService(db_session)
        assert service.get_suggestions("α") == []
        assert service.get_suggestions("") == []

    def test_limit_respected(self, db_session):
        for i in range(15):
            _master(db_session, f"Γάλα Brand {i} 1lt")
        service = SearchService(db_session)
        suggestions = service.get_suggestions("γαλα brand", limit=5)
        assert len(suggestions) <= 5

    def test_no_duplicates(self, db_session):
        _master(db_session, "Καφές Espresso 250g")
        service = SearchService(db_session)
        suggestions = service.get_suggestions("καφε")
        assert len(suggestions) == len(set(suggestions))
