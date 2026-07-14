"""Price string normalization utilities.

Converts raw price strings found on Greek supermarket sites into floats.

Greek supermarkets use comma as the decimal separator:
    "2,49 €"  → 2.49
    "1.299,00" → 1299.00   (thousands separator is dot)
    "€1.99"   → 1.99       (dot decimal, some chains use this)
    "0,99€"   → 0.99
"""

from __future__ import annotations

import re

from app.scrapers.parsers.helpers import strip_currency

_CLEAN = re.compile(r"[^\d.,]")


def parse_price(raw: str | None) -> float | None:
    """Parse a raw price string into a float.

    Handles:
        - Greek comma-decimal format: "2,49"  → 2.49
        - Dot-thousands comma-decimal: "1.299,00" → 1299.0
        - Dot-decimal (some chains): "1.99" → 1.99
        - Currency symbols: "€", "€ ", trailing spaces

    Returns None if the string is empty, None, or cannot be parsed.
    Returns None if the resulting float is <= 0.
    """
    if not raw:
        return None

    # Remove currency symbols and leading/trailing whitespace
    text = strip_currency(raw).strip()
    if not text:
        return None

    # Reject negatives before stripping sign characters
    if text.startswith("-"):
        return None

    # Remove all chars except digits, dot, comma
    text = _CLEAN.sub("", text)
    if not text:
        return None

    # Greek format: "1.299,00" → thousands=dot, decimal=comma
    if "," in text and "." in text:
        # Assume dot is thousands sep, comma is decimal sep
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        # Only comma present → decimal separator
        text = text.replace(",", ".")
    # else: only dots → standard float, no change needed

    try:
        value = float(text)
    except ValueError:
        return None

    return value if value > 0 else None


def parse_discount(raw: str | None) -> float | None:
    """Parse a discount/percentage string into a float in range [0, 100].

    Examples:
        "-20%"  → 20.0
        "20%"   → 20.0
        "0.25"  → 25.0   (interpreted as fraction if < 1)

    Returns None if unparseable or out of range.
    """
    if not raw:
        return None

    text = raw.strip().lstrip("-").replace("%", "").replace(",", ".").strip()
    try:
        value = float(text)
    except ValueError:
        return None

    # Treat values < 1 as fractions (0.20 → 20%)
    if 0 < value < 1:
        value *= 100

    if not (0 < value <= 100):
        return None

    return round(value, 2)


def derive_discount(price: float, original_price: float) -> float | None:
    """Calculate discount percentage from current and original price.

    Returns None if original_price <= price (no actual discount) or if
    original_price is zero.
    """
    if original_price <= 0 or price >= original_price:
        return None
    pct = (original_price - price) / original_price * 100
    return round(pct, 2)
