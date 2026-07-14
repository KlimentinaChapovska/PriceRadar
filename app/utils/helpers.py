"""General-purpose utility functions used across the codebase."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timezone
from typing import Any


# ── String Utilities ──────────────────────────────────────────────────────────

_MULTI_SPACE = re.compile(r"\s+")
_NON_ALPHA = re.compile(r"[^\w\s]", re.UNICODE)


def normalize_product_name(name: str) -> str:
    """Lowercase, strip accents and punctuation — used for fuzzy matching."""
    nfkd = unicodedata.normalize("NFKD", name)
    # Keep only ASCII + Greek characters, strip combining diacritics
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    lower = stripped.lower()
    cleaned = _NON_ALPHA.sub(" ", lower)
    return _MULTI_SPACE.sub(" ", cleaned).strip()


def slugify(text: str) -> str:
    """Convert text to a URL-safe slug."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_bytes = normalized.encode("ascii", errors="ignore")
    ascii_str = ascii_bytes.decode("ascii")
    slug = re.sub(r"[^\w\s-]", "", ascii_str).strip().lower()
    return re.sub(r"[-\s]+", "-", slug)


def truncate(text: str, max_len: int = 60, suffix: str = "…") -> str:
    """Truncate text to max_len characters, appending suffix if cut."""
    if len(text) <= max_len:
        return text
    return text[: max_len - len(suffix)] + suffix


# ── Price Formatting ──────────────────────────────────────────────────────────

def format_price(amount: float | None, symbol: str = "€") -> str:
    """Format a price for display, e.g. '€2.49' — returns '—' for None."""
    if amount is None:
        return "—"
    return f"{symbol}{amount:,.2f}"


def format_price_diff(before: float, after: float) -> str:
    """Return a signed, formatted price change string."""
    diff = after - before
    sign = "+" if diff > 0 else ""
    return f"{sign}€{diff:,.2f}"


def format_discount(pct: float | None) -> str:
    """Format a discount percentage, e.g. '-15%'."""
    if pct is None:
        return ""
    return f"-{abs(pct):.0f}%"


# ── Date / Time ───────────────────────────────────────────────────────────────

def utcnow() -> datetime:
    """Return the current UTC datetime (timezone-aware)."""
    return datetime.now(timezone.utc)


def today() -> date:
    """Return today's date in UTC."""
    return utcnow().date()


def format_date(dt: date | datetime | None, fmt: str = "%d/%m/%Y") -> str:
    """Format a date for Greek display conventions."""
    if dt is None:
        return "—"
    if isinstance(dt, datetime):
        dt = dt.date()
    return dt.strftime(fmt)


def format_datetime(dt: datetime | None) -> str:
    if dt is None:
        return "—"
    return dt.strftime("%d/%m/%Y %H:%M")


# ── Distance & Fuel ───────────────────────────────────────────────────────────

def calculate_fuel_cost(
    distance_km: float,
    fuel_price_eur: float,
    consumption_l_per_100km: float = 7.0,
) -> float:
    """Return the fuel cost in EUR for a given distance."""
    litres = (distance_km / 100.0) * consumption_l_per_100km
    return round(litres * fuel_price_eur, 2)


def format_distance(km: float | None) -> str:
    if km is None:
        return "—"
    if km < 1.0:
        return f"{km * 1000:.0f} m"
    return f"{km:.1f} km"


# ── Collection Helpers ────────────────────────────────────────────────────────

def flatten(nested: list[list[Any]]) -> list[Any]:
    """Flatten one level of nesting."""
    return [item for sublist in nested for item in sublist]


def chunk(lst: list[Any], size: int) -> list[list[Any]]:
    """Split a list into chunks of given size."""
    return [lst[i : i + size] for i in range(0, len(lst), size)]


def dedupe_by_key(items: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """Remove duplicate dicts by a given key, keeping first occurrence."""
    seen: set[Any] = set()
    result = []
    for item in items:
        val = item.get(key)
        if val not in seen:
            seen.add(val)
            result.append(item)
    return result
