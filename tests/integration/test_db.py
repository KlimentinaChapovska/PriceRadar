"""Integration tests for core database models (Phase 2.5 schema)."""

from __future__ import annotations

from app.db.models import Category, ProductMaster, Store, StoreChain, StoreProduct


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_chain(db_session, slug="lidl", name="Lidl", country="GR"):
    chain = StoreChain(slug=slug, name=name, country=country)
    db_session.add(chain)
    db_session.flush()
    return chain


def _make_store(db_session, chain):
    store = Store(chain_id=chain.id, name=f"{chain.name} Αθήνα")
    db_session.add(store)
    db_session.flush()
    return store


def _make_master(db_session, name="Γάλα 1L"):
    master = ProductMaster(name=name, is_active=True)
    db_session.add(master)
    db_session.flush()
    return master


# ── Category ──────────────────────────────────────────────────────────────────

class TestCategoryModel:
    def test_create_and_retrieve(self, db_session):
        cat = Category(name="Dairy", slug="dairy", name_el="Γαλακτοκομικά")
        db_session.add(cat)
        db_session.flush()

        fetched = db_session.get(Category, cat.id)
        assert fetched is not None
        assert fetched.slug == "dairy"

    def test_parent_child_relationship(self, db_session):
        parent = Category(name="Food", slug="food")
        db_session.add(parent)
        db_session.flush()

        child = Category(name="Dairy", slug="dairy2", parent_id=parent.id)
        db_session.add(child)
        db_session.flush()

        assert child.parent_id == parent.id
        assert child.parent.name == "Food"


# ── StoreChain ────────────────────────────────────────────────────────────────

class TestStoreChain:
    def test_create(self, db_session):
        chain = _make_chain(db_session, slug="ab", name="ΑΒ Βασιλόπουλος")
        fetched = db_session.get(StoreChain, chain.id)
        assert fetched is not None
        assert fetched.slug == "ab"
        assert fetched.is_active is True

    def test_unique_slug(self, db_session):
        from sqlalchemy.exc import IntegrityError
        _make_chain(db_session, slug="metro")
        db_session.add(StoreChain(slug="metro", name="METRO 2", country="GR"))
        with pytest.raises(IntegrityError):
            db_session.flush()

    def test_stores_relationship(self, db_session):
        chain = _make_chain(db_session, slug="sklavenitis2", name="Σκλαβενίτης")
        store = _make_store(db_session, chain)
        db_session.flush()

        assert len(chain.stores) == 1
        assert chain.stores[0].id == store.id


# ── Store ─────────────────────────────────────────────────────────────────────

class TestStoreModel:
    def test_create(self, db_session):
        chain = _make_chain(db_session, slug="mymarket", name="My Market")
        store = Store(
            chain_id=chain.id,
            name="My Market Κηφισιά",
            city="Κηφισιά",
            latitude=38.073,
            longitude=23.810,
        )
        db_session.add(store)
        db_session.flush()

        fetched = db_session.get(Store, store.id)
        assert fetched is not None
        assert fetched.chain_id == chain.id
        assert fetched.is_active is True

    def test_chain_navigation(self, db_session):
        chain = _make_chain(db_session, slug="masoutis2", name="Μασούτης")
        store = _make_store(db_session, chain)
        assert store.chain.name == "Μασούτης"


# ── ProductMaster ─────────────────────────────────────────────────────────────

class TestProductMaster:
    def test_create(self, db_session):
        master = _make_master(db_session, "Coca-Cola Zero 500ml")
        fetched = db_session.get(ProductMaster, master.id)
        assert fetched is not None
        assert fetched.name == "Coca-Cola Zero 500ml"
        assert fetched.is_active is True

    def test_with_category(self, db_session):
        cat = Category(name="Beverages", slug="beverages")
        db_session.add(cat)
        db_session.flush()

        master = ProductMaster(name="Νερό 1.5L", category_id=cat.id)
        db_session.add(master)
        db_session.flush()

        assert master.category.name == "Beverages"

    def test_unique_barcode(self, db_session):
        from sqlalchemy.exc import IntegrityError
        db_session.add(ProductMaster(name="Product A", barcode="5201234567890"))
        db_session.flush()
        db_session.add(ProductMaster(name="Product B", barcode="5201234567890"))
        with pytest.raises(IntegrityError):
            db_session.flush()


# ── StoreProduct ──────────────────────────────────────────────────────────────

class TestStoreProduct:
    def test_create(self, db_session):
        chain = _make_chain(db_session, slug="lidl2", name="Lidl")
        master = _make_master(db_session, "Φρέσκο Γάλα 1L")

        sp = StoreProduct(
            master_id=master.id,
            chain_id=chain.id,
            name="Frische Milch 1L Lidl",
            external_id="LDL-12345",
            is_matched=True,
        )
        db_session.add(sp)
        db_session.flush()

        fetched = db_session.get(StoreProduct, sp.id)
        assert fetched is not None
        assert fetched.is_matched is True
        assert fetched.master.name == "Φρέσκο Γάλα 1L"
        assert fetched.chain.slug == "lidl2"

    def test_different_chains_same_master(self, db_session):
        chain_a = _make_chain(db_session, slug="ab2", name="AB")
        chain_b = _make_chain(db_session, slug="skl2", name="Sklavenitis")
        master = _make_master(db_session, "Coca-Cola Zero 500ml")

        sp_a = StoreProduct(master_id=master.id, chain_id=chain_a.id, name="Coca Cola Zero 0.5L AB")
        sp_b = StoreProduct(master_id=master.id, chain_id=chain_b.id, name="Coca-Cola Zero PET 500ml")
        db_session.add_all([sp_a, sp_b])
        db_session.flush()

        assert len(master.store_products) == 2


import pytest
