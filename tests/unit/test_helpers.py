"""Tests for utility helper functions."""

from __future__ import annotations

import pytest

from app.utils.helpers import (
    calculate_fuel_cost,
    chunk,
    dedupe_by_key,
    flatten,
    format_discount,
    format_distance,
    format_price,
    normalize_product_name,
    slugify,
    truncate,
)


class TestNormalizeProductName:
    def test_lowercases(self):
        assert normalize_product_name("ΓΑΛΑ") == "γαλα"

    def test_strips_punctuation(self):
        assert normalize_product_name("Φρέσκο Γάλα 1.5L") == "φρεσκο γαλα 1 5l"

    def test_collapses_spaces(self):
        assert "  " not in normalize_product_name("a  b")


class TestSlugify:
    def test_basic(self):
        assert slugify("Hello World") == "hello-world"

    def test_removes_special_chars(self):
        result = slugify("dairy & eggs!")
        assert "&" not in result
        assert "!" not in result


class TestTruncate:
    def test_short_string_unchanged(self):
        assert truncate("hello", 10) == "hello"

    def test_long_string_truncated(self):
        result = truncate("a" * 100, 20)
        assert len(result) <= 20
        assert result.endswith("…")


class TestFormatPrice:
    def test_formats_with_symbol(self):
        assert format_price(2.5) == "€2.50"

    def test_none_returns_dash(self):
        assert format_price(None) == "—"

    def test_thousands_separator(self):
        result = format_price(1000.0)
        assert "1,000" in result


class TestFormatDiscount:
    def test_positive_discount(self):
        assert format_discount(15.0) == "-15%"

    def test_none_returns_empty(self):
        assert format_discount(None) == ""


class TestFormatDistance:
    def test_km(self):
        assert "km" in format_distance(5.0)

    def test_metres_for_short_distances(self):
        result = format_distance(0.5)
        assert "m" in result

    def test_none_returns_dash(self):
        assert format_distance(None) == "—"


class TestCalculateFuelCost:
    def test_basic_calculation(self):
        # 100km, €2.00/litre, 7L/100km → 7 * 2 = €14.00
        result = calculate_fuel_cost(100.0, 2.0, 7.0)
        assert result == pytest.approx(14.0)

    def test_zero_distance(self):
        assert calculate_fuel_cost(0.0, 2.0) == 0.0


class TestCollectionHelpers:
    def test_flatten(self):
        assert flatten([[1, 2], [3, 4]]) == [1, 2, 3, 4]

    def test_chunk(self):
        result = chunk([1, 2, 3, 4, 5], 2)
        assert result == [[1, 2], [3, 4], [5]]

    def test_dedupe_by_key(self):
        items = [{"id": 1, "v": "a"}, {"id": 1, "v": "b"}, {"id": 2, "v": "c"}]
        result = dedupe_by_key(items, "id")
        assert len(result) == 2
        assert result[0]["v"] == "a"
