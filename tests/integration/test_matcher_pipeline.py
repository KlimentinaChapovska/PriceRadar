"""Integration tests for the full matching pipeline.

Tests use the in-memory SQLite DB (db_session fixture from conftest).
They insert real ProductMaster rows and verify that the ChainMatcher
resolves products correctly across all strategies.
"""

from __future__ import annotations

import pytest

from app.db.models.category import Category
from app.db.models.product_master import ProductMaster
from app.scrapers.matchers.pipeline import ChainMatcher
from app.scrapers.matchers.normalizer import normalize_for_matching
from app.scrapers.models.normalized import NormalizedProduct


# ── Fixtures ──────────────────────────────────────────────────────────────────


def _master(session, **kwargs) -> ProductMaster:
    """Insert and flush a ProductMaster row."""
    defaults = dict(
        name="Test Product",
        normalized_name=normalize_for_matching(kwargs.get("name", "Test Product")),
        brand=None,
        barcode=None,
        package_size=None,
        package_unit=None,
        is_active=True,
    )
    defaults.update(kwargs)
    if "normalized_name" not in kwargs:
        defaults["normalized_name"] = normalize_for_matching(defaults["name"])
    m = ProductMaster(**defaults)
    session.add(m)
    session.flush()
    return m


def _product(
    name: str,
    brand: str | None = None,
    barcode: str | None = None,
    package_size: float | None = None,
    package_unit: str | None = None,
    category_slug: str | None = None,
    in_stock: bool = True,
) -> NormalizedProduct:
    return NormalizedProduct(
        chain_slug="test",
        name=name,
        normalized_name=normalize_for_matching(name),
        brand=brand,
        barcode=barcode,
        price=1.0,
        package_size=package_size,
        package_unit=package_unit,
        category_slug=category_slug,
        in_stock=in_stock,
    )


# ── Barcode strategy ──────────────────────────────────────────────────────────


class TestBarcodeStrategy:
    def test_exact_barcode_match(self, db_session):
        _master(db_session, name="Coca-Cola Zero 500ml", barcode="5449000054227")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Anything", barcode="5449000054227"))
        assert result.match_method == "barcode"
        assert result.confidence == 1.0
        assert result.master_id is not None

    def test_no_match_when_barcode_absent(self, db_session):
        _master(db_session, name="Coca-Cola Zero 500ml", barcode="5449000054227")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Coca-Cola Zero 500ml", barcode=None))
        # Should fall through to exact/fuzzy, NOT barcode
        assert result.match_method != "barcode"

    def test_no_match_when_barcode_different(self, db_session):
        _master(db_session, name="Coca-Cola Zero 500ml", barcode="5449000054227")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Other Product", barcode="9999999999999"))
        assert result.master_id is None or result.match_method != "barcode"


# ── Exact name strategy ───────────────────────────────────────────────────────


class TestExactNameStrategy:
    def test_identical_names(self, db_session):
        _master(db_session, name="Barilla Spaghetti 500g")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Barilla Spaghetti 500g"))
        assert result.match_method == "exact"
        assert result.confidence == 1.0

    def test_unit_variant_matches_exactly(self, db_session):
        """0.5kg and 500g must match EXACTLY (not just fuzzily) after unit norm."""
        _master(db_session, name="Barilla Spaghetti 500g")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Barilla Spaghetti 0.5kg"))
        assert result.match_method == "exact"
        assert result.confidence == 1.0

    def test_500ml_vs_05L_exact(self, db_session):
        _master(db_session, name="Coca-Cola Zero 500ml")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Coca-Cola Zero 0.5L"))
        assert result.match_method == "exact"
        assert result.master_id is not None

    def test_hyphenated_vs_space_exact(self, db_session):
        _master(db_session, name="Coca-Cola Zero 500ml")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Coca Cola Zero 500ml"))
        assert result.match_method == "exact"

    def test_greek_accent_variant_exact(self, db_session):
        _master(db_session, name="Γάλα Φρέσκο 1L")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Γαλα Φρεσκο 1000ml"))
        assert result.match_method == "exact"

    def test_different_names_no_exact_match(self, db_session):
        _master(db_session, name="Barilla Spaghetti 500g")
        matcher = ChainMatcher(db_session)

        # Completely different product
        result = matcher.match(_product("Coca-Cola Zero 500ml"))
        assert result.match_method != "exact"


# ── Brand + size strategy ─────────────────────────────────────────────────────


class TestBrandSizeStrategy:
    def test_brand_plus_size_match(self, db_session):
        _master(
            db_session,
            name="Delta Fresh Milk",
            brand="Delta",
            package_size=1000.0,
            package_unit="ml",
        )
        matcher = ChainMatcher(db_session)

        # 1L → 1000ml (equivalent) — product has a different name
        result = matcher.match(
            _product(
                "Δέλτα Γάλα Φρέσκο 3,5%",
                brand="Delta",
                package_size=1.0,
                package_unit="l",
            )
        )
        assert result.match_method == "brand_size"
        assert result.confidence == pytest.approx(0.95)

    def test_no_match_different_size(self, db_session):
        _master(
            db_session,
            name="Delta Fresh Milk 1L",
            brand="Delta",
            package_size=1000.0,
            package_unit="ml",
        )
        matcher = ChainMatcher(db_session)

        result = matcher.match(
            _product(
                "Delta Fresh Milk 500ml",
                brand="Delta",
                package_size=500.0,
                package_unit="ml",
            )
        )
        # Should NOT match — different size
        assert result.match_method != "brand_size"

    def test_skips_when_no_brand(self, db_session):
        _master(
            db_session,
            name="No Brand Product",
            package_size=500.0,
            package_unit="ml",
        )
        matcher = ChainMatcher(db_session)

        result = matcher.match(
            _product("No Brand Product", brand=None, package_size=500.0, package_unit="ml")
        )
        # brand_size strategy should not fire; falls to fuzzy
        assert result.match_method != "brand_size"


# ── RapidFuzz strategy ────────────────────────────────────────────────────────


class TestRapidFuzzStrategy:
    def test_high_similarity_match(self, db_session):
        # "Barilla Spaghetti 500g" vs query with extra word "No" (grade indicator)
        # token_sort_ratio scores ~93 → confident fuzzy match
        _master(db_session, name="Barilla Spaghetti 500g")
        matcher = ChainMatcher(db_session)

        result = matcher.match(_product("Barilla Spaghetti No.5 500g"))
        assert result.master_id is not None
        assert result.match_method == "fuzzy"
        assert result.confidence >= 0.78

    def test_word_reordering_handled(self, db_session):
        _master(db_session, name="Coca-Cola Zero 500ml")
        matcher = ChainMatcher(db_session)

        # token_sort_ratio handles word reordering
        result = matcher.match(_product("Zero Coca-Cola 500ml"))
        assert result.master_id is not None
        assert result.match_method in ("exact", "fuzzy")

    def test_low_similarity_returns_unmatched(self, db_session):
        _master(db_session, name="Barilla Spaghetti 500g")
        matcher = ChainMatcher(db_session)

        # Completely different product
        result = matcher.match(_product("Heineken Beer 330ml"))
        assert result.match_method == "unmatched"
        assert result.master_id is None

    def test_empty_db_returns_unmatched(self, db_session):
        # No ProductMasters in DB
        matcher = ChainMatcher(db_session)
        result = matcher.match(_product("Coca-Cola Zero 500ml"))
        assert result.match_method == "unmatched"


# ── Auto-create strategy ──────────────────────────────────────────────────────


class TestCreateNewMasterStrategy:
    def test_creates_master_when_enabled(self, db_session):
        matcher = ChainMatcher(db_session, auto_create=True)

        result = matcher.match(_product("Brand New Unique Product 500ml", in_stock=True))
        assert result.match_method == "created"
        assert result.master_id is not None

        # Verify it's actually in the DB
        from app.db.models.product_master import ProductMaster
        master = db_session.get(ProductMaster, result.master_id)
        assert master is not None
        assert "Brand New Unique Product" in master.name

    def test_does_not_create_out_of_stock(self, db_session):
        matcher = ChainMatcher(db_session, auto_create=True)

        result = matcher.match(
            _product("Out Of Stock Mystery Product", in_stock=False)
        )
        # Should return unmatched, not create a master
        assert result.match_method == "unmatched"
        assert result.master_id is None

    def test_does_not_create_when_disabled(self, db_session):
        matcher = ChainMatcher(db_session, auto_create=False)  # default

        result = matcher.match(_product("Unique Product No Master", in_stock=True))
        assert result.match_method == "unmatched"

    def test_second_scrape_finds_created_master(self, db_session):
        """Products created in one scrape should match in the next."""
        matcher = ChainMatcher(db_session, auto_create=True)

        # First scrape: creates the master
        result1 = matcher.match(_product("Unique Widget 500ml", in_stock=True))
        assert result1.match_method == "created"
        first_master_id = result1.master_id

        # Second scrape: same product, slightly different name
        result2 = matcher.match(_product("Unique Widget 500ml"))
        assert result2.master_id == first_master_id
        assert result2.match_method in ("exact", "fuzzy", "brand_size")


# ── Duplicate detection ───────────────────────────────────────────────────────


class TestDuplicateDetection:
    def test_no_duplicate_masters_created(self, db_session):
        """Two scrapers returning the same product must point to one master."""
        matcher = ChainMatcher(db_session, auto_create=True)

        product_a = _product("Barilla Spaghetti 500g", brand="Barilla")
        product_b = _product("Barilla Spaghetti 0.5kg", brand="Barilla")

        result_a = matcher.match(product_a)
        result_b = matcher.match(product_b)

        assert result_a.master_id == result_b.master_id, (
            "Two unit-equivalent products produced different masters — "
            f"master_a={result_a.master_id}, master_b={result_b.master_id}"
        )

    def test_unit_variants_do_not_fork(self, db_session):
        """500ml and 0.5L must resolve to exactly one ProductMaster."""
        matcher = ChainMatcher(db_session, auto_create=True)

        r1 = matcher.match(_product("Coca-Cola Zero 500ml"))
        r2 = matcher.match(_product("Coca-Cola Zero 0.5L"))

        assert r1.master_id is not None
        assert r1.master_id == r2.master_id

    def test_different_products_get_different_masters(self, db_session):
        matcher = ChainMatcher(db_session, auto_create=True)

        r1 = matcher.match(_product("Barilla Spaghetti 500g"))
        r2 = matcher.match(_product("Heineken Beer 330ml"))

        assert r1.master_id != r2.master_id


# ── Batch matching ────────────────────────────────────────────────────────────


class TestBatchMatching:
    def test_match_many_returns_all(self, db_session):
        _master(db_session, name="Barilla Spaghetti 500g")
        _master(db_session, name="Coca-Cola Zero 500ml")

        matcher = ChainMatcher(db_session)
        products = [
            _product("Barilla Spaghetti 0.5kg"),
            _product("Coca Cola Zero 0.5L"),
            _product("Unknown Product XYZ"),
        ]
        results = matcher.match_many(products)

        assert len(results) == 3
        assert results[0].match_method in ("exact", "brand_size", "fuzzy")
        assert results[1].match_method in ("exact", "brand_size", "fuzzy")
        assert results[2].match_method == "unmatched"
