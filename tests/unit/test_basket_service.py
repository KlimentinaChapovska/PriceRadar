"""Unit tests for BasketService.

All tests use in-memory SQLite via the shared db_session fixture.
No mocking of the ORM layer — queries run against real SQLAlchemy.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.db.models.basket import Basket, BasketItem
from app.db.models.price import Price
from app.db.models.product_master import ProductMaster
from app.db.models.store import Store
from app.db.models.store_chain import StoreChain
from app.db.models.store_product import StoreProduct
from app.services.basket import BasketService, BasketComparison


# ── Fixtures ───────────────────────────────────────────────────────────────────


def _master(session, name: str, brand: str | None = None) -> ProductMaster:
    import unicodedata
    nfkd = unicodedata.normalize("NFKD", name.lower())
    norm = "".join(c for c in nfkd if not unicodedata.combining(c)).strip()
    m = ProductMaster(name=name, normalized_name=norm, brand=brand, is_active=True)
    session.add(m)
    session.flush()
    return m


def _chain(session, slug: str, name: str) -> StoreChain:
    c = StoreChain(slug=slug, name=name, country="GR", is_active=True)
    session.add(c)
    session.flush()
    return c


def _store(session, chain: StoreChain, ext_id: str = "BR001") -> Store:
    s = Store(chain_id=chain.id, external_id=ext_id, name=chain.name, is_active=True)
    session.add(s)
    session.flush()
    return s


def _sp(session, master: ProductMaster, chain: StoreChain, ext_id: str) -> StoreProduct:
    sp = StoreProduct(
        master_id=master.id, chain_id=chain.id,
        external_id=ext_id, name=master.name,
        is_active=True, is_matched=True,
    )
    session.add(sp)
    session.flush()
    return sp


def _price(
    session,
    sp: StoreProduct,
    store: Store,
    price: float,
    in_stock: bool = True,
    original: float | None = None,
) -> Price:
    p = Price(
        store_product_id=sp.id,
        store_id=store.id,
        current_price=price,
        original_price=original,
        in_stock=in_stock,
        last_updated=datetime.now(timezone.utc),
    )
    session.add(p)
    session.flush()
    return p


def _basket(session, name: str = "Test basket") -> Basket:
    b = Basket(name=name)
    session.add(b)
    session.flush()
    return b


def _item(session, basket: Basket, master: ProductMaster, qty: int = 1) -> BasketItem:
    bi = BasketItem(basket_id=basket.id, master_id=master.id, quantity=qty)
    session.add(bi)
    session.flush()
    return bi


# ── CRUD tests ─────────────────────────────────────────────────────────────────


class TestBasketCrud:
    def test_create_basket(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket("Εβδομαδιαία αγορά")
        assert b.id is not None
        assert b.name == "Εβδομαδιαία αγορά"
        assert b.is_active is True

    def test_create_basket_default_name(self, db_session):
        b = BasketService(db_session).create_basket()
        assert b.name == "Καλάθι μου"

    def test_create_basket_strips_name(self, db_session):
        b = BasketService(db_session).create_basket("  Οικογένεια  ")
        assert b.name == "Οικογένεια"

    def test_get_baskets_returns_active_only(self, db_session):
        svc = BasketService(db_session)
        b1 = svc.create_basket("Active")
        b2 = svc.create_basket("Will delete")
        svc.delete_basket(b2.id)
        baskets = svc.get_baskets()
        ids = [b.id for b in baskets]
        assert b1.id in ids
        assert b2.id not in ids

    def test_rename_basket(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket("Παλιό")
        renamed = svc.rename_basket(b.id, "Νέο")
        assert renamed.name == "Νέο"

    def test_rename_basket_unknown_id(self, db_session):
        result = BasketService(db_session).rename_basket(99999, "X")
        assert result is None

    def test_delete_basket_soft_deletes(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        svc.delete_basket(b.id)
        found = db_session.get(Basket, b.id)
        assert found is not None     # row still exists
        assert found.is_active is False

    def test_get_basket_returns_none_for_deleted(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        svc.delete_basket(b.id)
        assert svc.get_basket(b.id) is None


# ── Item management ────────────────────────────────────────────────────────────


class TestBasketItems:
    def test_add_item(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Γάλα Φρέσκο")
        item = svc.add_item(b.id, m.id)
        assert item.basket_id == b.id
        assert item.master_id == m.id
        assert item.quantity == 1

    def test_add_item_increments_if_exists(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Καφές")
        svc.add_item(b.id, m.id, quantity=2)
        item = svc.add_item(b.id, m.id, quantity=3)
        assert item.quantity == 5

    def test_add_item_caps_at_99(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Ζυμαρικά")
        svc.add_item(b.id, m.id, quantity=98)
        item = svc.add_item(b.id, m.id, quantity=10)
        assert item.quantity == 99

    def test_remove_item(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Τυρί Φέτα")
        svc.add_item(b.id, m.id)
        svc.remove_item(b.id, m.id)
        basket = svc.get_basket(b.id)
        assert len(basket.items) == 0

    def test_remove_item_not_in_basket(self, db_session):
        """Should not raise when item doesn't exist."""
        svc = BasketService(db_session)
        b = svc.create_basket()
        svc.remove_item(b.id, 99999)  # must not raise

    def test_update_quantity(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Μπύρα")
        svc.add_item(b.id, m.id, quantity=1)
        item = svc.update_quantity(b.id, m.id, 6)
        assert item.quantity == 6

    def test_update_quantity_zero_removes_item(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Χυμός")
        svc.add_item(b.id, m.id)
        result = svc.update_quantity(b.id, m.id, 0)
        assert result is None
        basket = svc.get_basket(b.id)
        assert len(basket.items) == 0

    def test_update_quantity_caps_at_99(self, db_session):
        svc = BasketService(db_session)
        b = svc.create_basket()
        m = _master(db_session, "Αλεύρι")
        svc.add_item(b.id, m.id)
        item = svc.update_quantity(b.id, m.id, 200)
        assert item.quantity == 99


# ── Comparison engine ──────────────────────────────────────────────────────────


class TestBasketComparison:
    """Full comparison tests with real price data in SQLite."""

    def _setup_two_chain_basket(self, db_session):
        """Create 2 products × 2 chains, return (basket, masters, chains)."""
        m1 = _master(db_session, "Γάλα Φρέσκο 1lt")
        m2 = _master(db_session, "Ζυμαρικά Spaghetti 500g")

        c_lidl = _chain(db_session, "lidl_c", "Lidl")
        c_ab   = _chain(db_session, "ab_c",   "AB")

        s_lidl = _store(db_session, c_lidl, "LIDL_B1")
        s_ab   = _store(db_session, c_ab,   "AB_B1")

        sp1_l = _sp(db_session, m1, c_lidl, "L_MILK")
        sp2_l = _sp(db_session, m2, c_lidl, "L_PASTA")
        sp1_a = _sp(db_session, m1, c_ab,   "A_MILK")
        sp2_a = _sp(db_session, m2, c_ab,   "A_PASTA")

        _price(db_session, sp1_l, s_lidl, 1.09)
        _price(db_session, sp2_l, s_lidl, 1.49)
        _price(db_session, sp1_a, s_ab,   1.19)
        _price(db_session, sp2_a, s_ab,   1.39)

        b = _basket(db_session, "Test")
        _item(db_session, b, m1, qty=2)
        _item(db_session, b, m2, qty=1)

        return b, [m1, m2], [c_lidl, c_ab]

    def test_compare_returns_all_chains(self, db_session):
        b, _, chains = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        chain_slugs = {r.chain_slug for r in comparison.chain_results}
        assert "lidl_c" in chain_slugs
        assert "ab_c" in chain_slugs

    def test_compare_chain_totals_correct(self, db_session):
        """Lidl: 2×1.09 + 1×1.49 = 3.67  |  AB: 2×1.19 + 1×1.39 = 3.77"""
        b, _, _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)

        by_slug = {r.chain_slug: r for r in comparison.chain_results}
        assert by_slug["lidl_c"].total_price == pytest.approx(3.67, abs=0.01)
        assert by_slug["ab_c"].total_price   == pytest.approx(3.77, abs=0.01)

    def test_compare_full_completeness(self, db_session):
        b, _, _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        for result in comparison.chain_results:
            assert result.completeness_pct == 100.0
            assert result.missing_master_ids == []

    def test_compare_cheapest_single(self, db_session):
        """Cheapest single-chain basket is Lidl (€3.67 < AB €3.77)."""
        b, _, _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        assert comparison.cheapest_single is not None
        assert comparison.cheapest_single.chain_slug == "lidl_c"

    def test_compare_most_expensive_single(self, db_session):
        b, _, _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        assert comparison.most_expensive_single.chain_slug == "ab_c"

    def test_compare_mixed_basket_cheapest(self, db_session):
        """Mixed: milk from Lidl (1.09) + pasta from AB (1.39) → 2×1.09 + 1×1.39 = 3.57"""
        b, _, _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        assert comparison.mixed.total_price == pytest.approx(3.57, abs=0.01)
        assert comparison.mixed.covered_count == 2

    def test_compare_mixed_picks_cheapest_per_item(self, db_session):
        b, [m1, m2], _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        item_map = {mi.master_id: mi for mi in comparison.mixed.items}
        # milk: Lidl 1.09 < AB 1.19
        assert item_map[m1.id].price == pytest.approx(1.09, abs=0.01)
        assert item_map[m1.id].chain_slug == "lidl_c"
        # pasta: AB 1.39 < Lidl 1.49
        assert item_map[m2.id].price == pytest.approx(1.39, abs=0.01)
        assert item_map[m2.id].chain_slug == "ab_c"

    def test_compare_savings(self, db_session):
        """Savings = most_expensive (AB 3.77) − mixed (3.57) = 0.20"""
        b, _, _ = self._setup_two_chain_basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        assert comparison.saveable_amount == pytest.approx(0.20, abs=0.02)
        assert comparison.saveable_pct > 0

    def test_compare_empty_basket_returns_empty(self, db_session):
        b = _basket(db_session)
        comparison = BasketService(db_session).compare(b.id)
        assert comparison is not None
        assert comparison.chain_results == []
        assert comparison.mixed.total_price == 0.0

    def test_compare_unknown_basket_returns_none(self, db_session):
        assert BasketService(db_session).compare(99999) is None


class TestMissingProducts:
    def test_missing_product_listed(self, db_session):
        """When AB doesn't carry milk, it should appear in missing_master_ids."""
        m1 = _master(db_session, "Γάλα Φρέσκο")
        m2 = _master(db_session, "Ψωμί Σίτου")

        c_lidl = _chain(db_session, "lidl_m", "Lidl")
        c_ab   = _chain(db_session, "ab_m",   "AB")
        s_lidl = _store(db_session, c_lidl, "L_BR")
        s_ab   = _store(db_session, c_ab,   "A_BR")

        # Lidl has both; AB has only pasta
        sp1_l = _sp(db_session, m1, c_lidl, "L_MILK2")
        sp2_l = _sp(db_session, m2, c_lidl, "L_BREAD")
        sp2_a = _sp(db_session, m2, c_ab,   "A_BREAD")

        _price(db_session, sp1_l, s_lidl, 1.09)
        _price(db_session, sp2_l, s_lidl, 1.20)
        _price(db_session, sp2_a, s_ab,   1.15)

        b = _basket(db_session)
        _item(db_session, b, m1)
        _item(db_session, b, m2)

        comparison = BasketService(db_session).compare(b.id)
        by_slug = {r.chain_slug: r for r in comparison.chain_results}

        assert by_slug["lidl_m"].available_count == 2
        assert by_slug["lidl_m"].missing_master_ids == []

        assert by_slug["ab_m"].available_count == 1
        assert m1.id in by_slug["ab_m"].missing_master_ids

    def test_completeness_percentage(self, db_session):
        m1 = _master(db_session, "Prod A")
        m2 = _master(db_session, "Prod B")
        m3 = _master(db_session, "Prod C")
        m4 = _master(db_session, "Prod D")

        c = _chain(db_session, "chain_pct", "ChainPct")
        s = _store(db_session, c, "BRN")

        # Chain has only 3 of 4 products
        for m in [m1, m2, m3]:
            sp = _sp(db_session, m, c, f"EXT_{m.id}")
            _price(db_session, sp, s, 1.00)

        b = _basket(db_session)
        for m in [m1, m2, m3, m4]:
            _item(db_session, b, m)

        comparison = BasketService(db_session).compare(b.id)
        chain_r = comparison.chain_results[0]
        assert chain_r.completeness_pct == pytest.approx(75.0)

    def test_out_of_stock_counts_as_missing(self, db_session):
        """An out-of-stock price row should not be counted as available."""
        m = _master(db_session, "Εξαντλημένο Προϊόν")
        c = _chain(db_session, "chain_oos", "OOS Chain")
        s = _store(db_session, c, "OOS_BR")
        sp = _sp(db_session, m, c, "OOS_SKU")
        _price(db_session, sp, s, 1.99, in_stock=False)

        b = _basket(db_session)
        _item(db_session, b, m)

        comparison = BasketService(db_session).compare(b.id)
        # No chain result (no in-stock price)
        assert comparison.chain_results == []
        assert comparison.mixed.covered_count == 0


class TestCheapestMixedBasket:
    def test_three_chains_mixed(self, db_session):
        """Mixed basket picks from the cheapest of 3 chains per item."""
        m1 = _master(db_session, "Milk 3c")
        m2 = _master(db_session, "Pasta 3c")

        chains = [_chain(db_session, f"c{i}", f"Chain{i}") for i in range(3)]
        stores  = [_store(db_session, c, f"BR{i}") for i, c in enumerate(chains)]

        # m1 prices: chain0=2.00, chain1=1.50, chain2=1.80
        # m2 prices: chain0=1.00, chain1=1.20, chain2=0.90
        prices = {
            (m1, chains[0]): 2.00, (m1, chains[1]): 1.50, (m1, chains[2]): 1.80,
            (m2, chains[0]): 1.00, (m2, chains[1]): 1.20, (m2, chains[2]): 0.90,
        }
        for i, ((m, c), p) in enumerate(prices.items()):
            sp = _sp(db_session, m, c, f"EXT{i}")
            _price(db_session, sp, stores[chains.index(c)], p)

        b = _basket(db_session)
        _item(db_session, b, m1)  # qty=1
        _item(db_session, b, m2)  # qty=1

        comparison = BasketService(db_session).compare(b.id)
        # Best: m1 from chain1 (1.50) + m2 from chain2 (0.90) = 2.40
        assert comparison.mixed.total_price == pytest.approx(2.40, abs=0.01)

    def test_mixed_basket_with_quantity(self, db_session):
        """Quantity multiplier is applied to mixed basket prices."""
        m = _master(db_session, "Μπύρα Qty")
        c1 = _chain(db_session, "bq_c1", "Chain1Q")
        c2 = _chain(db_session, "bq_c2", "Chain2Q")
        s1 = _store(db_session, c1, "BQ_B1")
        s2 = _store(db_session, c2, "BQ_B2")
        sp1 = _sp(db_session, m, c1, "BQ1")
        sp2 = _sp(db_session, m, c2, "BQ2")
        _price(db_session, sp1, s1, 0.90)
        _price(db_session, sp2, s2, 1.10)

        b = _basket(db_session)
        _item(db_session, b, m, qty=6)  # 6-pack

        comparison = BasketService(db_session).compare(b.id)
        # Mixed should use cheapest = 0.90 × 6 = 5.40
        assert comparison.mixed.total_price == pytest.approx(5.40, abs=0.01)


class TestSavings:
    def test_no_savings_when_one_chain(self, db_session):
        m = _master(db_session, "Single Chain Prod")
        c = _chain(db_session, "single_c", "Only Chain")
        s = _store(db_session, c, "SC_BR")
        sp = _sp(db_session, m, c, "SC_EXT")
        _price(db_session, sp, s, 2.50)

        b = _basket(db_session)
        _item(db_session, b, m)

        comparison = BasketService(db_session).compare(b.id)
        # Cheapest = most expensive = mixed → no savings
        assert comparison.saveable_amount == pytest.approx(0.0, abs=0.01)

    def test_savings_positive_with_two_chains(self, db_session):
        m = _master(db_session, "Savings Prod")
        c1 = _chain(db_session, "sv_c1", "Cheap Store")
        c2 = _chain(db_session, "sv_c2", "Expensive Store")
        s1, s2 = _store(db_session, c1, "SV_B1"), _store(db_session, c2, "SV_B2")
        sp1 = _sp(db_session, m, c1, "SV1")
        sp2 = _sp(db_session, m, c2, "SV2")
        _price(db_session, sp1, s1, 1.00)
        _price(db_session, sp2, s2, 2.00)

        b = _basket(db_session)
        _item(db_session, b, m)

        comparison = BasketService(db_session).compare(b.id)
        assert comparison.saveable_amount == pytest.approx(1.00, abs=0.01)
        assert comparison.saveable_pct    == pytest.approx(50.0, abs=0.1)
