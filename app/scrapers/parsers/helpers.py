"""Shared HTML / JSON parsing utilities used by concrete parsers.

All functions are pure and stateless — no imports from app.db or app.scrapers.models
so they can be unit-tested without database access.
"""

from __future__ import annotations

import json
import re
from typing import Any


# ── BeautifulSoup helpers ─────────────────────────────────────────────────────

def safe_text(element: Any, default: str = "") -> str:
    """Extract stripped text from a BeautifulSoup element.

    Returns default if element is None or has no text content.
    Works with both Tag and NavigableString.
    """
    if element is None:
        return default
    text = getattr(element, "get_text", lambda: str(element))()
    return text.strip() or default


def safe_attr(element: Any, attr: str, default: str = "") -> str:
    """Extract an HTML attribute value from a BeautifulSoup element.

    Returns default if element is None or the attribute is missing.
    """
    if element is None:
        return default
    value = element.get(attr, default)
    if isinstance(value, list):
        # Some attrs (class, srcset) return lists in BS4
        value = " ".join(value)
    return (value or default).strip()


# ── Price string helpers ───────────────────────────────────────────────────────

_CURRENCY_PATTERN = re.compile(r"[€$£¥₹\s]")
_WHITESPACE = re.compile(r"\s+")


def strip_currency(raw: str) -> str:
    """Remove currency symbols and excess whitespace.

    Examples:
        "€ 2,49"  → "2,49"
        "1.99 €"  → "1.99"
        "3,50€"   → "3,50"
    """
    cleaned = _CURRENCY_PATTERN.sub("", raw)
    return _WHITESPACE.sub("", cleaned).strip()


# ── JSON utilities ────────────────────────────────────────────────────────────

def parse_json_response(raw: str) -> Any:
    """Parse a JSON string, returning None on failure.

    Useful when scraping JSON API endpoints where the response may
    occasionally be malformed or an error page.
    """
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return None


def extract_json_ld(html: str) -> list[dict]:
    """Extract all JSON-LD <script> blocks from an HTML page.

    Many e-commerce sites embed product structured data as JSON-LD:
        <script type="application/ld+json">{"@type": "Product", ...}</script>

    Returns a list of parsed dicts (one per block).  Invalid blocks are skipped.
    """
    pattern = re.compile(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        re.DOTALL | re.IGNORECASE,
    )
    results: list[dict] = []
    for match in pattern.finditer(html):
        data = parse_json_response(match.group(1))
        if isinstance(data, dict):
            results.append(data)
        elif isinstance(data, list):
            results.extend(item for item in data if isinstance(item, dict))
    return results


# ── Pagination ────────────────────────────────────────────────────────────────

_NEXT_PATTERNS = [
    re.compile(r'<a[^>]+rel=["\']next["\'][^>]*href=["\']([^"\']+)["\']', re.IGNORECASE),
    re.compile(r'<link[^>]+rel=["\']next["\'][^>]*href=["\']([^"\']+)["\']', re.IGNORECASE),
    re.compile(r'href=["\']([^"\']+)["\'][^>]*rel=["\']next["\']', re.IGNORECASE),
]


def find_next_url(html: str) -> str | None:
    """Detect the URL of the next page from standard rel=next link patterns.

    Checks:
      1. <a rel="next" href="...">  (common in paginated listing pages)
      2. <link rel="next" href="...">  (SEO canonical pagination hint)

    Returns the raw href value (may be relative).  Returns None if not found.
    """
    for pattern in _NEXT_PATTERNS:
        m = pattern.search(html)
        if m:
            return m.group(1).strip()
    return None
