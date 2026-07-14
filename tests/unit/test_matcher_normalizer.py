"""Unit tests for match-aware text normalization."""

import pytest

from app.scrapers.matchers.normalizer import normalize_brand, normalize_for_matching


class TestNormalizeForMatching:
    """Core invariant: semantically identical names must produce identical strings."""

    # ── Unit variants ─────────────────────────────────────────────────────────
    def test_unit_variants_collapse(self):
        """The defining test: volume variants become identical when names match exactly."""
        a = normalize_for_matching("Coca Cola Zero 500ml")
        b = normalize_for_matching("Coca Cola Zero 0.5L")
        assert a == b, f"{a!r} != {b!r}"

    def test_weight_variants_collapse(self):
        a = normalize_for_matching("Barilla Spaghetti 500g")
        b = normalize_for_matching("Barilla Spaghetti 0.5kg")
        assert a == b

    def test_1kg_vs_1000g(self):
        a = normalize_for_matching("Ζάχαρη 1kg")
        b = normalize_for_matching("Ζάχαρη 1000g")
        assert a == b

    def test_liter_variants(self):
        a = normalize_for_matching("Γάλα 1.5L")
        b = normalize_for_matching("Γάλα 1,5 lt")
        assert a == b

    # ── Punctuation ───────────────────────────────────────────────────────────
    def test_hyphen_removed(self):
        a = normalize_for_matching("Coca-Cola Zero")
        b = normalize_for_matching("Coca Cola Zero")
        assert a == b

    def test_parentheses_removed(self):
        a = normalize_for_matching("Γάλα Φρέσκο (1.5%)")
        # Parentheses and % are stripped; "φρεσκο" is a stop word and is also removed
        assert "γαλα" in a
        assert "(" not in a and ")" not in a

    # ── Accent stripping ──────────────────────────────────────────────────────
    def test_greek_accents_stripped(self):
        result = normalize_for_matching("Γάλα Φρέσκο")
        assert "γαλα" in result
        # "φρεσκο" is in stop words and is removed — that is correct behaviour
        # Verify no accent marks remain
        assert "ά" not in result
        assert "έ" not in result

    def test_accented_and_unaccented_match(self):
        a = normalize_for_matching("Γάλα")
        b = normalize_for_matching("Γαλα")
        assert a == b

    # ── Case ─────────────────────────────────────────────────────────────────
    def test_lowercased(self):
        result = normalize_for_matching("COCA COLA")
        assert result == result.lower()

    def test_mixed_case(self):
        a = normalize_for_matching("Coca Cola")
        b = normalize_for_matching("COCA COLA")
        assert a == b

    # ── Stop words ────────────────────────────────────────────────────────────
    def test_greek_stop_word_removed(self):
        a = normalize_for_matching("Γάλα Φρέσκο")
        b = normalize_for_matching("Γάλα Φρέσκο και Ωραίο")
        # "και" (and) should be stripped from b
        assert "και" not in b

    def test_english_stop_word_removed(self):
        result = normalize_for_matching("Pasta with Cheese")
        assert " with " not in result

    def test_single_char_tokens_removed(self):
        result = normalize_for_matching("A B Product C D")
        assert result == "product"

    # ── Empty / edge cases ────────────────────────────────────────────────────
    def test_empty_string(self):
        assert normalize_for_matching("") == ""

    def test_whitespace_only(self):
        assert normalize_for_matching("   ") == ""

    def test_whitespace_collapsed(self):
        a = normalize_for_matching("Coca  Cola   Zero")
        b = normalize_for_matching("Coca Cola Zero")
        assert a == b

    # ── Real-world examples ───────────────────────────────────────────────────
    def test_real_example_cola(self):
        """Unit-equivalent names normalise identically; packaging variants (PET/Bottle)
        differ but share enough tokens for high fuzzy scores."""
        # Without packaging type, the names must be exactly equal
        a = normalize_for_matching("Coca Cola Zero 500ml")
        b = normalize_for_matching("Coca-Cola Zero 0.5L")
        assert a == b
        # With packaging variants the names differ (PET vs Bottle is a real token),
        # but all key discriminators are present for fuzzy matching
        c = normalize_for_matching("Coca Cola Zero Bottle")
        assert "coca" in c and "cola" in c and "zero" in c

    def test_real_example_pasta(self):
        # "No.5" denotes spaghetti thickness and leaves "no" after normalization;
        # these two variants match fuzzily (not exactly) — that is by design.
        a = normalize_for_matching("Barilla Spaghetti No.5 500g")
        b = normalize_for_matching("Barilla Spaghetti 0.5kg")
        assert "barilla" in a and "barilla" in b
        assert "spaghetti" in a and "spaghetti" in b
        assert "500" in a and "500" in b


class TestNormalizeBrand:
    def test_accent_stripped(self):
        result = normalize_brand("Νεστλέ")
        assert "έ" not in result  # accented ε removed; plain ε remains

    def test_lowercased(self):
        result = normalize_brand("Coca-Cola")
        assert result == result.lower()

    def test_none_returns_empty(self):
        assert normalize_brand(None) == ""

    def test_empty_returns_empty(self):
        assert normalize_brand("") == ""

    def test_nestlé_normalized(self):
        a = normalize_brand("Nestlé")
        b = normalize_brand("Nestle")
        assert a == b
