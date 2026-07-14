"""Unit conversion utilities for product matching.

Converts between equivalent quantity expressions so that:
    500ml == 0.5L == 50cl == 0.5 l
    1kg   == 1000g == 1000 g

All volumes are reduced to millilitres.
All weights are reduced to grams.
Counts stay as-is (pieces don't have sub-units).

These conversions are used in two places:
  1. Text normalization — quantity mentions in product names are rewritten
     to their base-unit form before fuzzy comparison.
  2. BrandSizeStrategy — package_size values from different chains are
     compared in canonical form before deciding they refer to the same product.
"""

from __future__ import annotations

import re
from typing import Literal

# ── Unit categorisation ───────────────────────────────────────────────────────

UnitKind = Literal["volume", "weight", "count", "unknown"]

# Maps raw unit strings → (kind, factor_to_base)
# Base unit for volume = ml, for weight = g
_UNIT_TABLE: dict[str, tuple[UnitKind, float]] = {
    # Volume
    "ml":    ("volume", 1.0),
    "cl":    ("volume", 10.0),
    "dl":    ("volume", 100.0),
    "l":     ("volume", 1000.0),
    "lt":    ("volume", 1000.0),
    "ltr":   ("volume", 1000.0),
    "litre": ("volume", 1000.0),
    "liter": ("volume", 1000.0),
    # Greek volume aliases
    "λτ":    ("volume", 1000.0),
    "λιτρα": ("volume", 1000.0),
    # Weight
    "g":     ("weight", 1.0),
    "gr":    ("weight", 1.0),
    "γρ":    ("weight", 1.0),
    "γραμ":  ("weight", 1.0),
    "kg":    ("weight", 1000.0),
    # Count
    "pcs":    ("count", 1.0),
    "τεμ":    ("count", 1.0),
    "τμχ":    ("count", 1.0),
    "τεμαχ":  ("count", 1.0),
    "pack":   ("count", 1.0),
    "συσκ":   ("count", 1.0),
}

# Canonical base-unit string for display (used in normalised name tokens)
_BASE_UNIT: dict[UnitKind, str] = {
    "volume": "ml",
    "weight": "g",
    "count":  "pcs",
}

# Pattern: optional leading space, number (int or decimal, dot or comma),
# optional space, then unit — anchored loosely so it works mid-string
_QUANTITY_RE = re.compile(
    r"(?<!\w)"                            # not preceded by word char
    r"(\d+(?:[.,]\d+)?)"                  # number: 1 / 1.5 / 1,5
    r"\s*"                                # optional space
    r"(ml|cl|dl|ltr?|litre|liter|λτ|λιτρα|l"  # volume units (l last — shortest)
    r"|kg|g|gr|γρ|γραμ"                  # weight units
    r"|pcs|τεμ|τμχ|τεμαχ|pack|συσκ)"    # count units
    r"(?!\w)",                            # not followed by word char
    re.IGNORECASE | re.UNICODE,
)


# ── Public API ────────────────────────────────────────────────────────────────

def to_base_units(size: float, unit: str) -> tuple[float | None, UnitKind]:
    """Convert (size, unit) to base-unit value.

    Returns (base_value, kind) where:
      - base_value is the size in ml (volume) or g (weight) or pcs (count)
      - kind identifies which physical quantity this is

    Returns (None, "unknown") for unrecognised units.

    Examples:
        to_base_units(0.5, "L")   → (500.0, "volume")
        to_base_units(1.5, "kg")  → (1500.0, "weight")
        to_base_units(330, "ml")  → (330.0, "volume")
    """
    normalised_unit = unit.lower().strip()
    entry = _UNIT_TABLE.get(normalised_unit)
    if entry is None:
        return None, "unknown"
    kind, factor = entry
    return round(size * factor, 4), kind


def canonical_unit(kind: UnitKind) -> str:
    """Return the base-unit label for a quantity kind."""
    return _BASE_UNIT.get(kind, "")


def are_equivalent(
    size_a: float | None,
    unit_a: str | None,
    size_b: float | None,
    unit_b: str | None,
    tolerance: float = 0.01,
) -> bool:
    """Return True when two (size, unit) pairs represent the same quantity.

    Examples:
        are_equivalent(500, "ml", 0.5, "L")    → True
        are_equivalent(1, "kg", 1000, "g")      → True
        are_equivalent(500, "ml", 500, "g")     → False  (different kinds)
        are_equivalent(None, "ml", 500, "ml")   → False
    """
    if size_a is None or size_b is None or unit_a is None or unit_b is None:
        return False
    base_a, kind_a = to_base_units(size_a, unit_a)
    base_b, kind_b = to_base_units(size_b, unit_b)
    if base_a is None or base_b is None:
        return False
    if kind_a != kind_b:
        return False
    return abs(base_a - base_b) / max(base_a, base_b, 1) <= tolerance


def normalize_quantities_in_text(text: str) -> str:
    """Replace all quantity mentions in text with their canonical base-unit form.

    This makes "0.5L" and "500ml" both appear as "500ml" in the normalized
    string, enabling exact or fuzzy matching across unit variants.

    Examples:
        "Coca-Cola 0.5L"       → "Coca-Cola 500ml"
        "Nestlé Γάλα 1,5 lt"  → "Nestlé Γάλα 1500ml"
        "Barilla 500g"         → "Barilla 500g"    (already in base)
        "Rice 1 kg"            → "Rice 1000g"
    """
    def _replace(m: re.Match) -> str:
        raw_num = m.group(1).replace(",", ".")
        raw_unit = m.group(2).lower()

        try:
            size = float(raw_num)
        except ValueError:
            return m.group(0)  # leave unchanged

        base_value, kind = to_base_units(size, raw_unit)
        if base_value is None:
            return m.group(0)

        # Format: integer if whole number, else up to 3 decimals (no trailing zeros)
        if base_value == int(base_value):
            formatted = str(int(base_value))
        else:
            formatted = f"{base_value:.3f}".rstrip("0")

        return f"{formatted}{_BASE_UNIT[kind]}"

    return _QUANTITY_RE.sub(_replace, text)
