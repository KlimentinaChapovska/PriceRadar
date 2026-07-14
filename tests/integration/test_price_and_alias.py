"""Integration tests for Price, PriceHistory, ProductAlias, ScrapeJob."""

from __future__ import annotations

import pytest

from app.db.models import (
    Price, PriceHistory, ProductAlias, ProductMaster,
    ScrapeJob, Store, StoreChain, StoreProduct,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _setup(db_session):
    """Return (chain, store, master, store_product) ready for price tests."""
    chain = StoreChain(slug="ab-test", name="AB Test", country="GR")
    db_session.add(chain)
    db_session.flush()

    store = Store(chain_id=chain.id, name="AB Test Αθήνα")
    db_session.add(store)
    db_session.flush()

    master = ProductMaster(name="Τυρί Φέτα 200g", is_active=True)
    db_session.add(master)
    db_session.flush()

    sp = StoreProduct(master_id=master.id, chain_id=chain.id, name="Feta Cheese 200g AB")
    db_session.add(sp)
    db_session.flush()

    return chain, store, master, sp


# ── Price ─────────────────────────────────────────────────────────────────────

class TestPriceModel:
    def test_create_price(self, db_session):
        chain, store, master, sp = _setup(db_session)

        price = Price(
            store_product_id=sp.id,
            store_id=store.id,
            current_price=2.49,
            currency="EUR",
            in_stock=True,
        )
        db_session.add(price)
        db_session.flush()

        fetched = db_session.get(Price, price.id)
        assert fetched is not None
        assert fetched.current_price == 2.49
        assert fetched.currency == "EUR"
        assert fetched.in_stock is True

    def test_promotion_fields(self, db_session):
        chain, store, master, sp = _setup(db_session)

        price = Price(
            store_product_id=sp.id,
            store_id=store.id,
            current_price=1.99,
            original_price=2.49,
            discount_percentage=20.0,
            in_stock=True,
        )
        db_session.add(price)
        db_session.flush()

        assert price.original_price == 2.49
        assert price.discount_percentage == 20.0

    def test_unique_per_store_product_store(self, db_session):
        from sqlalchemy.exc import IntegrityError
        chain, store, master, sp = _setup(db_session)

        p1 = Price(store_product_id=sp.id, store_id=store.id, current_price=2.49)
        db_session.add(p1)
        db_session.flush()

        p2 = Price(store_product_id=sp.id, store_id=store.id, current_price=2.99)
        db_session.add(p2)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_negative_price_rejected(self, db_session):
        from sqlalchemy.exc import IntegrityError
        chain, store, master, sp = _setup(db_session)

        bad = Price(store_product_id=sp.id, store_id=store.id, current_price=-1.0)
        db_session.add(bad)
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_relationship_navigation(self, db_session):
        chain, store, master, sp = _setup(db_session)
        price = Price(store_product_id=sp.id, store_id=store.id, current_price=2.49)
        db_session.add(price)
        db_session.flush()

        assert price.store_product.name == "Feta Cheese 200g AB"
        assert price.store.name == "AB Test Αθήνα"
        assert price.store_product.master.name == "Τυρί Φέτα 200g"


# ── ProductAlias ──────────────────────────────────────────────────────────────

class TestProductAlias:
    def test_create_alias(self, db_session):
        master = ProductMaster(name="Τυρί Φέτα")
        db_session.add(master)
        db_session.flush()

        alias = ProductAlias(master_id=master.id, language="en", alias="feta cheese")
        db_session.add(alias)
        db_session.flush()

        fetched = db_session.get(ProductAlias, alias.id)
        assert fetched.language == "en"
        assert fetched.master.name == "Τυρί Φέτα"

    def test_multilingual_aliases(self, db_session):
        master = ProductMaster(name="Τυρί")
        db_session.add(master)
        db_session.flush()

        db_session.add_all([
            ProductAlias(master_id=master.id, language="el", alias="τυρί"),
            ProductAlias(master_id=master.id, language="en", alias="cheese"),
            ProductAlias(master_id=master.id, language="mk", alias="сирење"),
        ])
        db_session.flush()

        langs = {a.language for a in master.aliases}
        assert langs == {"el", "en", "mk"}

    def test_duplicate_rejected(self, db_session):
        from sqlalchemy.exc import IntegrityError
        master = ProductMaster(name="Μπύρα")
        db_session.add(master)
        db_session.flush()

        db_session.add(ProductAlias(master_id=master.id, language="en", alias="beer"))
        db_session.flush()
        db_session.add(ProductAlias(master_id=master.id, language="en", alias="beer"))
        with pytest.raises(IntegrityError):
            db_session.flush()


# ── ScrapeJob ─────────────────────────────────────────────────────────────────

class TestScrapeJob:
    def test_create_running_job(self, db_session):
        from app.utils.helpers import utcnow

        chain = StoreChain(slug="lidl-job-test", name="Lidl", country="GR")
        db_session.add(chain)
        db_session.flush()

        job = ScrapeJob(
            chain_id=chain.id,
            provider="playwright",
            started_at=utcnow(),
            status="running",
        )
        db_session.add(job)
        db_session.flush()

        fetched = db_session.get(ScrapeJob, job.id)
        assert fetched is not None
        assert fetched.status == "running"
        assert fetched.products_found == 0
        assert fetched.chain.slug == "lidl-job-test"

    def test_complete_job(self, db_session):
        from app.utils.helpers import utcnow

        chain = StoreChain(slug="skl-job-test", name="Sklavenitis", country="GR")
        db_session.add(chain)
        db_session.flush()

        started = utcnow()
        job = ScrapeJob(
            chain_id=chain.id,
            provider="requests",
            started_at=started,
            status="completed",
            products_found=1423,
            products_updated=87,
            errors_count=2,
            duration_seconds=45.3,
        )
        db_session.add(job)
        db_session.flush()

        assert job.products_found == 1423
        assert job.status == "completed"
        assert job.duration_seconds == pytest.approx(45.3)

    def test_invalid_status_rejected(self, db_session):
        from sqlalchemy.exc import IntegrityError
        from app.utils.helpers import utcnow

        job = ScrapeJob(
            provider="requests",
            started_at=utcnow(),
            status="unknown_status",
        )
        db_session.add(job)
        with pytest.raises(IntegrityError):
            db_session.flush()
