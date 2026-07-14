"""Unit tests for product field normalization utilities."""

import pytest

from app.scrapers.normalizers.product import (
    derive_category_slug,
    extract_brand,
    parse_package,
)


class TestParsePackage:
    def test_ml(self):
        assert parse_package("500ml") == (500.0, "ml")

    def test_liter_abbreviation(self):
        size, unit = parse_package("1,5 lt")
        assert size == pytest.approx(1.5)
        assert unit == "l"

    def test_greek_grams(self):
        size, unit = parse_package("250 γρ")
        assert size == pytest.approx(250.0)
        assert unit == "g"

    def test_kg(self):
        assert parse_package("1kg") == (1.0, "kg")

    def test_multipacks_uses_last_match(self):
        # "6x330ml" should extract 330 ml
        size, unit = parse_package("6x330ml")
        assert size == pytest.approx(330.0)
        assert unit == "ml"

    def test_no_unit_returns_none(self):
        assert parse_package("Coca Cola") == (None, None)

    def test_empty_string(self):
        assert parse_package("") == (None, None)

    def test_none(self):
        assert parse_package(None) == (None, None)

    def test_grams(self):
        size, unit = parse_package("200g")
        assert size == pytest.approx(200.0)
        assert unit == "g"

    def test_liter_full(self):
        size, unit = parse_package("2 l")
        assert size == pytest.approx(2.0)
        assert unit == "l"


class TestDeriveCategorySlug:
    def test_greek_dairy(self):
        assert derive_category_slug("Γαλακτοκομικά") == "dairy"

    def test_greek_meat(self):
        assert derive_category_slug("Κρέας") == "meat"

    def test_greek_produce(self):
        assert derive_category_slug("Φρούτα & Λαχανικά") == "produce"

    def test_beverages(self):
        assert derive_category_slug("Αναψυκτικά") == "beverages"

    def test_frozen(self):
        assert derive_category_slug("Κατεψυγμένα") == "frozen"

    def test_unknown_slugifies(self):
        # Unknown categories should still produce a slug (not None)
        result = derive_category_slug("Exotic Category")
        assert result is not None
        assert isinstance(result, str)

    def test_none_returns_none(self):
        assert derive_category_slug(None) is None

    def test_empty_returns_none(self):
        assert derive_category_slug("") is None


class TestExtractBrand:
    def test_pipe_separator(self):
        assert extract_brand("Coca Cola | Αναψυκτικό Zero 500ml", "lidl") == "Coca Cola"

    def test_dash_separator(self):
        assert extract_brand("Fanta – Orange 330ml", "ab_vassilopoulos") == "Fanta"

    def test_no_separator_returns_none(self):
        assert extract_brand("Αναψυκτικό Zero 500ml", "sklavenitis") is None

    def test_slash_separator(self):
        result = extract_brand("Nestlé/Nescafé Classic 200g", "lidl")
        assert result == "Nestlé"
