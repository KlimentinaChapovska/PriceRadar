"""Product field normalization utilities.

Cleans and standardises ParsedProduct fields into the canonical form
expected by NormalizedProduct.  All functions are pure / stateless.
"""

from __future__ import annotations

import re

from app.utils.helpers import normalize_product_name, slugify

# ── Package unit detection ────────────────────────────────────────────────────

_UNIT_PATTERN = re.compile(
    r"(\d+(?:[.,]\d+)?)\s*"
    r"(kg|g|gr|γρ|ml|lt|l|λτ|τεμ|τμχ|pcs|τεμάχια|λίτρα|γραμμάρια)",
    re.IGNORECASE | re.UNICODE,
)

_UNIT_ALIASES: dict[str, str] = {
    # Greek aliases → canonical
    "γρ": "g",
    "γραμμάρια": "g",
    "λτ": "l",
    "λίτρα": "l",
    "τεμ": "pcs",
    "τμχ": "pcs",
    "τεμάχια": "pcs",
    # Variant spellings
    "gr": "g",
    "lt": "l",
}


def parse_package(raw: str | None) -> tuple[float | None, str | None]:
    """Extract (size, unit) from a raw unit string or product name fragment.

    Examples:
        "500ml"       → (500.0, "ml")
        "1,5 lt"      → (1.5, "l")
        "250 γρ"      → (250.0, "g")
        "6x330ml"     → (330.0, "ml")   (takes last match)
        None / ""     → (None, None)
    """
    if not raw:
        return None, None

    text = raw.strip()
    matches = list(_UNIT_PATTERN.finditer(text))
    if not matches:
        return None, None

    # Use the last match (handles "6x330ml" → 330 ml)
    m = matches[-1]
    size_str = m.group(1).replace(",", ".")
    unit_raw = m.group(2).lower()

    try:
        size = float(size_str)
    except ValueError:
        return None, None

    unit = _UNIT_ALIASES.get(unit_raw, unit_raw)
    return size, unit


# ── Category slug derivation ──────────────────────────────────────────────────

_CATEGORY_MAP: dict[str, str] = {
    # Greek → canonical slug
    "γαλακτοκομικά": "dairy",
    "κρέας": "meat",
    "αλλαντικά": "deli",
    "ψάρια": "fish",
    "θαλασσινά": "fish",
    "φρούτα": "produce",
    "λαχανικά": "produce",
    "αρτοποιία": "bakery",
    "ψωμί": "bakery",
    "αναψυκτικά": "beverages",
    "ποτά": "beverages",
    "καφές": "coffee",
    "τσάι": "tea",
    "χυμοί": "juices",
    "νερό": "water",
    "κατεψυγμένα": "frozen",
    "διατροφή": "health",
    "βιολογικά": "organic",
    "οικιακά": "household",
    "καθαριστικά": "cleaning",
    "προσωπική_φροντίδα": "personal_care",
    "pet": "pet",
    "baby": "baby",
    "snacks": "snacks",
    "γλυκά": "sweets",
    "αλεύρι": "pantry",
    "ζυμαρικά": "pantry",
    "ρύζι": "pantry",
    "λάδι": "pantry",
    "κονσέρβες": "canned",
    "είδη_σούπερ_μάρκετ": "general",
}


def derive_category_slug(raw: str | None) -> str | None:
    """Map a chain-specific category name to a canonical slug.

    Uses a keyword-match approach: checks if any known Greek category keyword
    appears in the raw string.

    Returns None when no match is found (the product will still be saved,
    just without a category assignment).
    """
    if not raw:
        return None

    normalised = raw.lower().replace(" ", "_")

    # Exact match first
    if normalised in _CATEGORY_MAP:
        return _CATEGORY_MAP[normalised]

    # Substring match
    for keyword, slug in _CATEGORY_MAP.items():
        if keyword in normalised:
            return slug

    # Fall back to slugifying the raw category as-is
    return slugify(raw) or None


# ── Name normalization ────────────────────────────────────────────────────────

def normalize_name(raw: str) -> str:
    """Apply canonical product name normalization.

    Delegates to app.utils.helpers.normalize_product_name which:
      - Lowercases
      - Removes accents
      - Strips punctuation
      - Collapses whitespace
    """
    return normalize_product_name(raw)


# ── Brand extraction ──────────────────────────────────────────────────────────

_BRAND_SEPARATOR = re.compile(r"\s*[|/–—]\s*")


def extract_brand(name: str, chain_slug: str) -> str | None:
    """Heuristically extract a brand from a product name string.

    Some chains embed the brand in the name separated by pipe or dash:
        "Coca Cola | Αναψυκτικό Zero 500ml"  → "Coca Cola"

    Returns None when no separator is found (brand stays unknown until
    matched against ProductMaster).
    """
    parts = _BRAND_SEPARATOR.split(name.strip(), maxsplit=1)
    if len(parts) >= 2:
        return parts[0].strip() or None
    return None
