"""Matcher implementations — link NormalizedProduct to ProductMaster rows."""

from app.scrapers.matchers.fuzzy import FuzzyMatcher
from app.scrapers.matchers.pipeline import ChainMatcher
from app.scrapers.matchers.normalizer import normalize_for_matching, normalize_brand
from app.scrapers.matchers.units import to_base_units, are_equivalent, normalize_quantities_in_text

__all__ = [
    "FuzzyMatcher",
    "ChainMatcher",
    "normalize_for_matching",
    "normalize_brand",
    "to_base_units",
    "are_equivalent",
    "normalize_quantities_in_text",
]
