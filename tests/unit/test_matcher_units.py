"""Unit tests for unit conversion utilities."""

import pytest

from app.scrapers.matchers.units import (
    are_equivalent,
    normalize_quantities_in_text,
    to_base_units,
)


class TestToBaseUnits:
    # ── Volume ────────────────────────────────────────────────────────────────
    def test_ml_stays_ml(self):
        val, kind = to_base_units(500, "ml")
        assert val == pytest.approx(500.0)
        assert kind == "volume"

    def test_l_to_ml(self):
        val, kind = to_base_units(0.5, "l")
        assert val == pytest.approx(500.0)
        assert kind == "volume"

    def test_L_uppercase(self):
        val, kind = to_base_units(1.5, "L")
        assert val == pytest.approx(1500.0)

    def test_lt_to_ml(self):
        val, kind = to_base_units(1, "lt")
        assert val == pytest.approx(1000.0)
        assert kind == "volume"

    def test_cl_to_ml(self):
        val, kind = to_base_units(33, "cl")
        assert val == pytest.approx(330.0)

    def test_dl_to_ml(self):
        val, kind = to_base_units(5, "dl")
        assert val == pytest.approx(500.0)

    def test_greek_lt(self):
        val, kind = to_base_units(2, "λτ")
        assert val == pytest.approx(2000.0)
        assert kind == "volume"

    # ── Weight ────────────────────────────────────────────────────────────────
    def test_g_stays_g(self):
        val, kind = to_base_units(500, "g")
        assert val == pytest.approx(500.0)
        assert kind == "weight"

    def test_kg_to_g(self):
        val, kind = to_base_units(1, "kg")
        assert val == pytest.approx(1000.0)
        assert kind == "weight"

    def test_gr_to_g(self):
        val, kind = to_base_units(250, "gr")
        assert val == pytest.approx(250.0)
        assert kind == "weight"

    def test_greek_grams(self):
        val, kind = to_base_units(200, "γρ")
        assert val == pytest.approx(200.0)
        assert kind == "weight"

    # ── Count ─────────────────────────────────────────────────────────────────
    def test_pcs(self):
        val, kind = to_base_units(6, "pcs")
        assert val == pytest.approx(6.0)
        assert kind == "count"

    def test_greek_tem(self):
        val, kind = to_base_units(12, "τεμ")
        assert val == pytest.approx(12.0)
        assert kind == "count"

    # ── Unknown ───────────────────────────────────────────────────────────────
    def test_unknown_unit(self):
        val, kind = to_base_units(1, "xyz")
        assert val is None
        assert kind == "unknown"


class TestAreEquivalent:
    def test_same_ml(self):
        assert are_equivalent(500, "ml", 500, "ml") is True

    def test_ml_and_l(self):
        assert are_equivalent(500, "ml", 0.5, "l") is True

    def test_l_and_ml_reversed(self):
        assert are_equivalent(1.5, "L", 1500, "ml") is True

    def test_kg_and_g(self):
        assert are_equivalent(1, "kg", 1000, "g") is True

    def test_different_sizes(self):
        assert are_equivalent(500, "ml", 330, "ml") is False

    def test_different_kinds(self):
        assert are_equivalent(500, "ml", 500, "g") is False

    def test_none_size_a(self):
        assert are_equivalent(None, "ml", 500, "ml") is False

    def test_none_size_b(self):
        assert are_equivalent(500, "ml", None, "ml") is False

    def test_none_unit_a(self):
        assert are_equivalent(500, None, 500, "ml") is False

    def test_cl_and_ml(self):
        assert are_equivalent(33, "cl", 330, "ml") is True

    def test_close_enough_within_tolerance(self):
        # 999g vs 1kg — within 1% tolerance
        assert are_equivalent(999, "g", 1, "kg") is True

    def test_too_far_apart(self):
        assert are_equivalent(400, "ml", 500, "ml") is False


class TestNormalizeQuantitiesInText:
    def test_ml_unchanged(self):
        assert normalize_quantities_in_text("Coca-Cola 500ml") == "Coca-Cola 500ml"

    def test_l_to_ml(self):
        assert normalize_quantities_in_text("Coca-Cola 0.5L") == "Coca-Cola 500ml"

    def test_lt_to_ml(self):
        assert normalize_quantities_in_text("Γάλα 1lt") == "Γάλα 1000ml"

    def test_l_with_space(self):
        result = normalize_quantities_in_text("Νερό 1.5 l")
        assert result == "Νερό 1500ml"

    def test_comma_decimal(self):
        result = normalize_quantities_in_text("Γάλα 1,5 lt")
        assert result == "Γάλα 1500ml"

    def test_kg_to_g(self):
        result = normalize_quantities_in_text("Barilla 1kg")
        assert result == "Barilla 1000g"

    def test_g_unchanged(self):
        assert normalize_quantities_in_text("Pasta 500g") == "Pasta 500g"

    def test_multiple_quantities(self):
        # Pack of 6 × 330ml cans
        result = normalize_quantities_in_text("Coca-Cola 6x330ml")
        assert "330ml" in result

    def test_no_quantity_unchanged(self):
        result = normalize_quantities_in_text("Coca-Cola Zero")
        assert result == "Coca-Cola Zero"

    def test_fractional_result_no_trailing_zeros(self):
        # 0.33L → 330ml (not 330.000ml)
        result = normalize_quantities_in_text("Beer 0.33L")
        assert result == "Beer 330ml"

    def test_case_insensitive_unit(self):
        result_upper = normalize_quantities_in_text("Water 500ML")
        result_lower = normalize_quantities_in_text("Water 500ml")
        assert result_upper == result_lower
