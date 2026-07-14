"""Unit tests for LidlNormalizer."""

from __future__ import annotations

import pytest

from app.scrapers.models.parsed import ParsedProduct
from app.scrapers.providers.greece.lidl.normalizer import LidlNormalizer

CHAIN = "lidl"


def _parsed(
    name: str = "Coca-Cola Zero Αναψυκτικό",
    price_raw: str = "0.89",
    was_price_raw: str | None = None,
    brand_raw: str | None = "Coca-Cola",
    unit_raw: str | None = "330 ml",
    price_per_unit_raw: str | None = "2.70 €/l",
    category_raw: str | None = "Αναψυκτικά",
    image_url: str | None = "https://cdn.lidl.gr/img/test.jpg",
    product_url: str | None = "https://www.lidl.gr/p/coca-cola/p1",
    in_stock: bool = True,
    external_id: str | None = "SP-00-abc1",
    extra: dict | None = None,
) -> ParsedProduct:
    return ParsedProduct(
        external_id=external_id,
        name=name,
        brand_raw=brand_raw,
        price_raw=price_raw,
        was_price_raw=was_price_raw,
        price_per_unit_raw=price_per_unit_raw,
        unit_raw=unit_raw,
        category_raw=category_raw,
        image_url=image_url,
        product_url=product_url,
        in_stock=in_stock,
        extra=extra or {},
    )


class TestLidlNormalizerBasic:
    def setup_method(self):
        self.norm = LidlNormalizer()

    def test_returns_normalized_product(self):
        result = self.norm.normalize(_parsed(), CHAIN)
        assert result is not None

    def test_chain_slug_set(self):
        result = self.norm.normalize(_parsed(), CHAIN)
        assert result.chain_slug == "lidl"

    def test_name_passthrough(self):
        result = self.norm.normalize(_parsed(name="Barilla Ζυμαρικά"), CHAIN)
        assert result.name == "Barilla Ζυμαρικά"

    def test_normalized_name_is_lowercase_no_accents(self):
        result = self.norm.normalize(_parsed(name="Ζυμαρικά Spaghetti"), CHAIN)
        # normalized_name should not contain uppercase Greek
        assert result.normalized_name == result.normalized_name.lower()
        assert "σπ" not in result.normalized_name  # Greek chars normalized

    def test_price_parsed_from_string(self):
        result = self.norm.normalize(_parsed(price_raw="1.49"), CHAIN)
        assert result.price == pytest.approx(1.49)

    def test_brand_passthrough(self):
        result = self.norm.normalize(_parsed(brand_raw="Nestlé"), CHAIN)
        assert result.brand == "Nestlé"

    def test_brand_none_when_empty(self):
        result = self.norm.normalize(_parsed(brand_raw=""), CHAIN)
        assert result.brand is None

    def test_brand_none_when_missing(self):
        result = self.norm.normalize(_parsed(brand_raw=None), CHAIN)
        assert result.brand is None

    def test_image_url_passthrough(self):
        result = self.norm.normalize(_parsed(image_url="https://cdn.lidl.gr/img.jpg"), CHAIN)
        assert result.image_url == "https://cdn.lidl.gr/img.jpg"

    def test_product_url_passthrough(self):
        result = self.norm.normalize(_parsed(product_url="https://www.lidl.gr/p/product/p1"), CHAIN)
        assert result.product_url == "https://www.lidl.gr/p/product/p1"

    def test_in_stock_true(self):
        result = self.norm.normalize(_parsed(in_stock=True), CHAIN)
        assert result.in_stock is True

    def test_in_stock_false(self):
        result = self.norm.normalize(_parsed(in_stock=False), CHAIN)
        assert result.in_stock is False

    def test_external_id_passthrough(self):
        result = self.norm.normalize(_parsed(external_id="SP-00-xyz"), CHAIN)
        assert result.external_id == "SP-00-xyz"


class TestLidlNormalizerPricing:
    def setup_method(self):
        self.norm = LidlNormalizer()

    def test_original_price_when_on_promotion(self):
        result = self.norm.normalize(_parsed(price_raw="0.89", was_price_raw="1.09"), CHAIN)
        assert result.original_price == pytest.approx(1.09)

    def test_original_price_none_when_no_promotion(self):
        result = self.norm.normalize(_parsed(was_price_raw=None), CHAIN)
        assert result.original_price is None

    def test_discount_from_api_value(self):
        result = self.norm.normalize(
            _parsed(price_raw="0.89", was_price_raw="1.09", extra={"discount_percent": 18.35}),
            CHAIN,
        )
        assert result.discount_percentage == pytest.approx(18.35)

    def test_discount_derived_when_no_api_value(self):
        result = self.norm.normalize(
            _parsed(price_raw="0.89", was_price_raw="1.09", extra={}),
            CHAIN,
        )
        assert result.discount_percentage is not None
        assert result.discount_percentage > 0

    def test_price_per_unit_extracted(self):
        result = self.norm.normalize(_parsed(price_per_unit_raw="2.70 €/l"), CHAIN)
        assert result.price_per_unit == pytest.approx(2.70)

    def test_price_per_unit_none_when_absent(self):
        result = self.norm.normalize(_parsed(price_per_unit_raw=None), CHAIN)
        assert result.price_per_unit is None


class TestLidlNormalizerPackaging:
    def setup_method(self):
        self.norm = LidlNormalizer()

    def test_package_from_unit_raw(self):
        result = self.norm.normalize(_parsed(unit_raw="330 ml"), CHAIN)
        assert result.package_size == pytest.approx(330.0)
        assert result.package_unit == "ml"

    def test_package_from_name_when_unit_raw_missing(self):
        result = self.norm.normalize(
            _parsed(name="Νερό Evian 500ml", unit_raw=None), CHAIN
        )
        assert result.package_size == pytest.approx(500.0)
        assert result.package_unit == "ml"

    def test_package_none_when_not_detectable(self):
        result = self.norm.normalize(_parsed(name="Generic Product", unit_raw=None), CHAIN)
        assert result.package_size is None
        assert result.package_unit is None

    def test_package_kg(self):
        result = self.norm.normalize(_parsed(unit_raw="1 kg"), CHAIN)
        assert result.package_size == pytest.approx(1.0)
        assert result.package_unit == "kg"


class TestLidlNormalizerCategory:
    def setup_method(self):
        self.norm = LidlNormalizer()

    def test_known_category_maps_to_slug(self):
        result = self.norm.normalize(_parsed(category_raw="Κατεψυγμένα"), CHAIN)
        assert result.category_slug == "frozen"

    def test_beverages_category(self):
        result = self.norm.normalize(_parsed(category_raw="Αναψυκτικά"), CHAIN)
        assert result.category_slug == "beverages"

    def test_none_category_raw(self):
        result = self.norm.normalize(_parsed(category_raw=None), CHAIN)
        assert result.category_slug is None


class TestLidlNormalizerSkipping:
    def setup_method(self):
        self.norm = LidlNormalizer()

    def test_empty_name_returns_none(self):
        result = self.norm.normalize(_parsed(name=""), CHAIN)
        assert result is None

    def test_whitespace_name_returns_none(self):
        result = self.norm.normalize(_parsed(name="   "), CHAIN)
        assert result is None

    def test_zero_price_returns_none(self):
        result = self.norm.normalize(_parsed(price_raw="0.00"), CHAIN)
        assert result is None

    def test_unparseable_price_returns_none(self):
        result = self.norm.normalize(_parsed(price_raw="N/A"), CHAIN)
        assert result is None

    def test_empty_price_returns_none(self):
        result = self.norm.normalize(_parsed(price_raw=""), CHAIN)
        assert result is None
