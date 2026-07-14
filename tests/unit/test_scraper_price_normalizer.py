"""Unit tests for price normalization utilities."""

import pytest

from app.scrapers.normalizers.price import derive_discount, parse_discount, parse_price


class TestParsePrice:
    def test_comma_decimal(self):
        assert parse_price("2,49") == pytest.approx(2.49)

    def test_comma_decimal_with_euro(self):
        assert parse_price("2,49 €") == pytest.approx(2.49)

    def test_euro_prefix(self):
        assert parse_price("€1.99") == pytest.approx(1.99)

    def test_dot_decimal(self):
        assert parse_price("1.99") == pytest.approx(1.99)

    def test_thousands_dot_decimal_comma(self):
        # "1.299,00" → 1299.0
        assert parse_price("1.299,00") == pytest.approx(1299.0)

    def test_trailing_euro(self):
        assert parse_price("0,99€") == pytest.approx(0.99)

    def test_zero_returns_none(self):
        assert parse_price("0,00") is None

    def test_negative_returns_none(self):
        assert parse_price("-1,50") is None

    def test_empty_string_returns_none(self):
        assert parse_price("") is None

    def test_none_returns_none(self):
        assert parse_price(None) is None

    def test_letters_only_returns_none(self):
        assert parse_price("N/A") is None

    def test_whitespace_only_returns_none(self):
        assert parse_price("   ") is None

    def test_integer_price(self):
        assert parse_price("3") == pytest.approx(3.0)

    def test_integer_with_euro(self):
        assert parse_price("3 €") == pytest.approx(3.0)


class TestParseDiscount:
    def test_percentage_string(self):
        assert parse_discount("20%") == pytest.approx(20.0)

    def test_negative_percentage(self):
        assert parse_discount("-20%") == pytest.approx(20.0)

    def test_fraction_interpreted_as_percent(self):
        assert parse_discount("0.20") == pytest.approx(20.0)

    def test_out_of_range_returns_none(self):
        assert parse_discount("150%") is None

    def test_zero_returns_none(self):
        assert parse_discount("0%") is None

    def test_empty_returns_none(self):
        assert parse_discount("") is None

    def test_none_returns_none(self):
        assert parse_discount(None) is None


class TestDeriveDiscount:
    def test_standard_discount(self):
        result = derive_discount(price=1.99, original_price=2.49)
        assert result == pytest.approx(20.08, rel=0.01)

    def test_no_discount_same_price(self):
        assert derive_discount(price=2.49, original_price=2.49) is None

    def test_price_higher_than_original(self):
        assert derive_discount(price=3.00, original_price=2.49) is None

    def test_zero_original_price(self):
        assert derive_discount(price=1.99, original_price=0.0) is None

    def test_full_discount(self):
        result = derive_discount(price=0.01, original_price=1.0)
        assert result == pytest.approx(99.0, rel=0.01)
