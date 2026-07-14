"""Unit tests for ABNormalizer.

Verifies that ABParser output (comma-decimal price strings, flat brand fields,
etc.) is correctly mapped to NormalizedProduct values.
"""

from __future__ import annotations

import pytest

from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.providers.greece.ab.normalizer import ABNormalizer, _extract_ppu


# ── Helpers ────────────────────────────────────────────────────────────────────


def _parsed(
    name: str = "Γάλα Φρέσκο 3,5%",
    price_raw: str = "1,09",
    was_price_raw: str | None = None,
    ppu_raw: str | None = None,
    unit_raw: str | None = "1λτ",
    brand_raw: str | None = "ΔΕΛΤΑ",
    category_raw: str | None = "Γαλακτοκομικά",
    image_url: str | None = "https://media.ab.gr/img/delta-milk.jpg",
    product_url: str | None = "https://www.ab.gr/p/delta-milk",
    in_stock: bool = True,
    external_id: str | None = "AB0011234",
) -> ParsedProduct:
    return ParsedProduct(
        name=name,
        price_raw=price_raw,
        was_price_raw=was_price_raw,
        price_per_unit_raw=ppu_raw,
        unit_raw=unit_raw,
        brand_raw=brand_raw,
        category_raw=category_raw,
        image_url=image_url,
        product_url=product_url,
        in_stock=in_stock,
        external_id=external_id,
    )


# ── Core field mapping ─────────────────────────────────────────────────────────


class TestABNormalizerCore:
    def setup_method(self):
        self.n = ABNormalizer()

    def test_name_passthrough(self):
        result = self.n.normalize(_parsed(name="Φέτα ΠΟΠ Δωδώνη"), "ab")
        assert result is not None
        assert result.name == "Φέτα ΠΟΠ Δωδώνη"

    def test_chain_slug(self):
        result = self.n.normalize(_parsed(), "ab")
        assert result.chain_slug == "ab"

    def test_external_id_passthrough(self):
        result = self.n.normalize(_parsed(external_id="AB9998887"), "ab")
        assert result.external_id == "AB9998887"

    def test_image_url_passthrough(self):
        result = self.n.normalize(_parsed(image_url="https://media.ab.gr/img/x.jpg"), "ab")
        assert result.image_url == "https://media.ab.gr/img/x.jpg"

    def test_product_url_passthrough(self):
        result = self.n.normalize(_parsed(product_url="https://www.ab.gr/p/feta-dodoni"), "ab")
        assert result.product_url == "https://www.ab.gr/p/feta-dodoni"

    def test_in_stock_true(self):
        result = self.n.normalize(_parsed(in_stock=True), "ab")
        assert result.in_stock is True

    def test_in_stock_false(self):
        result = self.n.normalize(_parsed(in_stock=False), "ab")
        assert result.in_stock is False

    def test_brand_passthrough(self):
        result = self.n.normalize(_parsed(brand_raw="ΔΩΔΩΝΗ"), "ab")
        assert result.brand == "ΔΩΔΩΝΗ"

    def test_brand_none_when_empty(self):
        result = self.n.normalize(_parsed(brand_raw=""), "ab")
        assert result.brand is None

    def test_brand_none_when_absent(self):
        result = self.n.normalize(_parsed(brand_raw=None), "ab")
        assert result.brand is None


# ── Price parsing ──────────────────────────────────────────────────────────────


class TestABNormalizerPrice:
    def setup_method(self):
        self.n = ABNormalizer()

    def test_comma_decimal_price(self):
        result = self.n.normalize(_parsed(price_raw="1,09"), "ab")
        assert result.price == pytest.approx(1.09)

    def test_dot_decimal_price(self):
        result = self.n.normalize(_parsed(price_raw="1.09"), "ab")
        assert result.price == pytest.approx(1.09)

    def test_euro_prefix_handled(self):
        result = self.n.normalize(_parsed(price_raw="€2,99"), "ab")
        assert result.price == pytest.approx(2.99)

    def test_empty_price_returns_none(self):
        result = self.n.normalize(_parsed(price_raw=""), "ab")
        assert result is None

    def test_unparseable_price_returns_none(self):
        result = self.n.normalize(_parsed(price_raw="N/A"), "ab")
        assert result is None

    def test_was_price_when_on_sale(self):
        result = self.n.normalize(_parsed(price_raw="1,09", was_price_raw="1,29"), "ab")
        assert result.original_price == pytest.approx(1.29)

    def test_was_price_none_when_not_on_sale(self):
        result = self.n.normalize(_parsed(was_price_raw=None), "ab")
        assert result.original_price is None

    def test_discount_derived_from_prices(self):
        result = self.n.normalize(_parsed(price_raw="1,09", was_price_raw="1,29"), "ab")
        assert result.discount_percentage is not None
        assert result.discount_percentage == pytest.approx(15.5, abs=1.0)

    def test_no_discount_when_no_original_price(self):
        result = self.n.normalize(_parsed(was_price_raw=None), "ab")
        assert result.discount_percentage is None


# ── Price per unit ─────────────────────────────────────────────────────────────


class TestABNormalizerPPU:
    def setup_method(self):
        self.n = ABNormalizer()

    def test_ppu_greek_comma_decimal(self):
        result = self.n.normalize(_parsed(ppu_raw="1,09 €/λτ"), "ab")
        assert result.price_per_unit == pytest.approx(1.09)

    def test_ppu_dot_decimal(self):
        result = self.n.normalize(_parsed(ppu_raw="4.98 €/kg"), "ab")
        assert result.price_per_unit == pytest.approx(4.98)

    def test_ppu_none_when_absent(self):
        result = self.n.normalize(_parsed(ppu_raw=None), "ab")
        assert result.price_per_unit is None


class TestExtractPPU:
    def test_comma_decimal(self):
        assert _extract_ppu("1,09 €/λτ") == pytest.approx(1.09)

    def test_dot_decimal(self):
        assert _extract_ppu("4.98 €/kg") == pytest.approx(4.98)

    def test_no_unit(self):
        assert _extract_ppu("2,50") == pytest.approx(2.50)

    def test_none_input(self):
        assert _extract_ppu(None) is None

    def test_non_numeric_input(self):
        assert _extract_ppu("N/A") is None


# ── Package size / unit ────────────────────────────────────────────────────────


class TestABNormalizerPackage:
    def setup_method(self):
        self.n = ABNormalizer()

    def test_liter_from_qty(self):
        result = self.n.normalize(_parsed(unit_raw="1λτ"), "ab")
        assert result.package_size == pytest.approx(1.0)
        assert result.package_unit == "l"

    def test_ml_from_qty(self):
        result = self.n.normalize(_parsed(unit_raw="330ml"), "ab")
        assert result.package_size == pytest.approx(330.0)
        assert result.package_unit == "ml"

    def test_grams_from_qty(self):
        result = self.n.normalize(_parsed(unit_raw="400g"), "ab")
        assert result.package_size == pytest.approx(400.0)
        assert result.package_unit == "g"

    def test_kg_from_qty(self):
        result = self.n.normalize(_parsed(unit_raw="1,5kg"), "ab")
        assert result.package_size == pytest.approx(1.5)
        assert result.package_unit == "kg"

    def test_fallback_to_name_when_qty_absent(self):
        result = self.n.normalize(
            _parsed(name="Ζυμαρικά Spaghetti 500g", unit_raw=None),
            "ab",
        )
        assert result.package_size == pytest.approx(500.0)
        assert result.package_unit == "g"

    def test_none_when_no_size_info(self):
        result = self.n.normalize(
            _parsed(name="Κάτι Χωρίς Μέγεθος", unit_raw=None),
            "ab",
        )
        assert result.package_size is None
        assert result.package_unit is None


# ── Category ──────────────────────────────────────────────────────────────────


class TestABNormalizerCategory:
    def setup_method(self):
        self.n = ABNormalizer()

    def test_dairy_category(self):
        result = self.n.normalize(_parsed(category_raw="Γαλακτοκομικά"), "ab")
        assert result.category_slug == "dairy"

    def test_frozen_category(self):
        result = self.n.normalize(_parsed(category_raw="Κατεψυγμένα"), "ab")
        assert result.category_slug == "frozen"

    def test_beverages_category(self):
        result = self.n.normalize(_parsed(category_raw="Αναψυκτικά"), "ab")
        assert result.category_slug == "beverages"

    def test_unknown_category_returns_slugified_when_ascii(self):
        # Greek-only strings produce no ASCII slug → None
        # Mixed or ASCII category names produce a slug
        result = self.n.normalize(_parsed(category_raw="Promo Category"), "ab")
        assert result.category_slug == "promo-category"

    def test_unknown_greek_only_category_returns_none(self):
        # Greek letters don't convert to ASCII; slugify returns ""
        result = self.n.normalize(_parsed(category_raw="Άγνωστη Κατηγορία"), "ab")
        assert result.category_slug is None

    def test_none_category(self):
        result = self.n.normalize(_parsed(category_raw=None), "ab")
        assert result.category_slug is None


# ── Skip conditions ────────────────────────────────────────────────────────────


class TestABNormalizerSkip:
    def setup_method(self):
        self.n = ABNormalizer()

    def test_skip_empty_name(self):
        result = self.n.normalize(_parsed(name=""), "ab")
        assert result is None

    def test_skip_whitespace_name(self):
        result = self.n.normalize(_parsed(name="   "), "ab")
        assert result is None

    def test_skip_unparseable_price(self):
        result = self.n.normalize(_parsed(price_raw="SOLD OUT"), "ab")
        assert result is None

    def test_out_of_stock_not_skipped(self):
        result = self.n.normalize(_parsed(in_stock=False), "ab")
        assert result is not None
        assert result.in_stock is False
