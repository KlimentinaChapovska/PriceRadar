"""Input validation and sanitization utilities.

All data that enters CartPilot from external sources (scrapers, user forms,
APIs) must pass through these helpers before reaching business logic.
"""

from __future__ import annotations

import html
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from app.core.constants import MAX_VALID_PRICE, MIN_VALID_PRICE
from app.core.exceptions import InvalidPriceError, ValidationError


# ── Text Sanitization ─────────────────────────────────────────────────────────

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EXCESSIVE_WHITESPACE = re.compile(r"\s{2,}")


def sanitize_text(value: str, max_length: int = 500) -> str:
    """Strip control characters, collapse whitespace, escape HTML entities."""
    if not isinstance(value, str):
        raise ValidationError("Expected a string value")
    # Normalize unicode to NFC form (consistent Greek character representation)
    normalized = unicodedata.normalize("NFC", value)
    # Remove control characters
    cleaned = _CONTROL_CHARS.sub("", normalized)
    # Collapse multiple whitespace
    cleaned = _EXCESSIVE_WHITESPACE.sub(" ", cleaned).strip()
    # HTML-escape to prevent XSS when rendered
    cleaned = html.escape(cleaned, quote=True)
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned


def sanitize_product_name(name: str) -> str:
    return sanitize_text(name, max_length=300)


def sanitize_search_query(query: str) -> str:
    """Sanitize a user search query — keep it short and safe."""
    return sanitize_text(query, max_length=200)


# ── Price Validation ──────────────────────────────────────────────────────────

def validate_price(value: float | str | None) -> float:
    """Parse and validate a price value.

    Accepts numeric strings (e.g. "1,45" or "1.45") and returns a clean float.
    Raises InvalidPriceError for out-of-range or unparseable values.
    """
    if value is None:
        raise InvalidPriceError(0.0)

    if isinstance(value, str):
        # Normalize Greek decimal comma → period
        cleaned = value.strip().replace(",", ".").replace("€", "").replace(" ", "")
        try:
            value = float(Decimal(cleaned))
        except (InvalidOperation, ValueError):
            raise InvalidPriceError(0.0)

    if not isinstance(value, (int, float)):
        raise InvalidPriceError(0.0)

    price = float(value)
    if not (MIN_VALID_PRICE <= price <= MAX_VALID_PRICE):
        raise InvalidPriceError(price)

    return round(price, 2)


# ── URL Validation ────────────────────────────────────────────────────────────

_URL_PATTERN = re.compile(
    r"^https?://"
    r"(?:[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+)$",
    re.IGNORECASE,
)

_ALLOWED_DOMAINS: set[str] = {
    "ab.gr",
    "sklavenitis.gr",
    "mymarket.gr",
    "metro.gr",
    "lidl.gr",
    "masoutis.gr",
    "kritikos.gr",
}


def validate_scraper_url(url: str) -> str:
    """Ensure a URL is well-formed and belongs to an allowed domain."""
    url = url.strip()
    if not _URL_PATTERN.match(url):
        raise ValidationError("Invalid URL format", detail=url[:100])

    from urllib.parse import urlparse
    parsed = urlparse(url)
    hostname = parsed.hostname or ""
    # Strip www. prefix for comparison
    bare = hostname.removeprefix("www.")
    if bare not in _ALLOWED_DOMAINS:
        raise ValidationError(
            "URL domain is not in the allowed supermarket list",
            detail=hostname,
        )
    return url


# ── Numeric Helpers ───────────────────────────────────────────────────────────

def clamp(value: float, min_val: float, max_val: float) -> float:
    """Clamp a float between min and max — never raises."""
    return max(min_val, min(max_val, value))


def safe_int(value: object, default: int = 0) -> int:
    """Parse an integer without raising — returns default on failure."""
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def safe_float(value: object, default: float = 0.0) -> float:
    """Parse a float without raising — returns default on failure."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
