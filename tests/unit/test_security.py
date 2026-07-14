"""Tests for input validation and sanitization."""

from __future__ import annotations

import pytest

from app.core.exceptions import InvalidPriceError, ValidationError
from app.core.security import (
    sanitize_text,
    safe_float,
    safe_int,
    validate_price,
)


class TestSanitizeText:
    def test_strips_whitespace(self):
        assert sanitize_text("  hello  ") == "hello"

    def test_collapses_internal_spaces(self):
        assert sanitize_text("a   b") == "a b"

    def test_removes_control_characters(self):
        result = sanitize_text("hello\x00world")
        assert "\x00" not in result

    def test_truncates_to_max_length(self):
        result = sanitize_text("a" * 600, max_length=100)
        assert len(result) <= 100

    def test_rejects_non_string(self):
        with pytest.raises(ValidationError):
            sanitize_text(123)  # type: ignore


class TestValidatePrice:
    def test_valid_float(self):
        assert validate_price(2.49) == 2.49

    def test_valid_string_with_comma(self):
        assert validate_price("2,49") == 2.49

    def test_valid_string_with_euro_symbol(self):
        assert validate_price("€1.99") == 1.99

    def test_zero_raises(self):
        with pytest.raises(InvalidPriceError):
            validate_price(0.0)

    def test_negative_raises(self):
        with pytest.raises(InvalidPriceError):
            validate_price(-1.5)

    def test_none_raises(self):
        with pytest.raises(InvalidPriceError):
            validate_price(None)

    def test_non_numeric_string_raises(self):
        with pytest.raises(InvalidPriceError):
            validate_price("free")

    def test_rounds_to_two_decimal_places(self):
        assert validate_price(1.999) == 2.0


class TestSafeConversions:
    def test_safe_int_valid(self):
        assert safe_int("42") == 42

    def test_safe_int_invalid(self):
        assert safe_int("abc") == 0

    def test_safe_int_custom_default(self):
        assert safe_int(None, default=-1) == -1

    def test_safe_float_valid(self):
        assert safe_float("3.14") == pytest.approx(3.14)

    def test_safe_float_invalid(self):
        assert safe_float("nope") == 0.0
