"""Match-aware text normalization pipeline.

Produces a canonical string from any product name so that lexically
different but semantically identical names score high under fuzzy comparison.

Full pipeline (applied in order):
  1. Unicode NFKD — decompose accented characters
  2. Lowercase
  3. Unit normalization — "0.5L" → "500ml", "1kg" → "1000g"
  4. Strip combining diacritics (removes accent marks from step 1)
  5. Punctuation → space  (hyphens, slashes, parentheses, etc.)
  6. Stop-word removal (Greek + English grocery stop words)
  7. Whitespace collapse

The result is a compact, order-sensitive token string ready for
RapidFuzz token_sort_ratio comparison.

Example transformations:
    "Coca-Cola Zero PET 500ml"        →  "coca cola zero pet 500ml"
    "Coca Cola Zero 0.5L"             →  "coca cola zero 500ml"
    "Γάλα Φρέσκο 1,5lt 1,5% λιπαρά" →  "γαλα φρεσκο 1500ml 1.5 λιπαρα"
    "Nestlé Γάλα Ελαφρύ 1.5 L"      →  "nestle γαλα ελαφρυ 1500ml"
"""

from __future__ import annotations

import re
import unicodedata

from app.scrapers.matchers.units import normalize_quantities_in_text

# ── Stop words ────────────────────────────────────────────────────────────────
# Words that add no discriminating power — removed before fuzzy comparison.
# Keep lists short: false positives (removing a real differentiator) cost more
# than false negatives (keeping a noise word).
_STOP_WORDS: frozenset[str] = frozenset(
    {
        # Greek grammatical words
        "και", "με", "το", "τα", "τον", "την", "της", "του", "των",
        "σε", "για", "από", "ή", "αλλά", "ότι", "που", "δε", "δεν",
        "στο", "στα", "στην", "στον", "κλπ",
        # Greek product descriptors that add no identity
        "νέο", "νεα", "νεος", "παραδοσιακο", "παραδοσιακη", "φρεσκο",
        "υγρο", "στερεο",
        # English grammatical words
        "and", "with", "the", "a", "an", "in", "of", "for", "or",
        "by", "to", "at", "is", "new", "style",
    }
)

# ── Patterns ──────────────────────────────────────────────────────────────────
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")

# Percentage expressions ("3,5%" → "3.5") — keep the number, drop the %
_PCT_RE = re.compile(r"(\d+)[.,](\d+)\s*%")


# ── Public API ────────────────────────────────────────────────────────────────

def normalize_for_matching(name: str) -> str:
    """Apply the full normalization pipeline to a product name.

    This is the single function that all matching strategies must call
    before comparing product names.  Running it on both sides of a
    comparison guarantees that unit variants, accent variants, and
    punctuation variants are treated as equivalent.

    Args:
        name: Raw or semi-normalized product name.

    Returns:
        Lowercase, accent-stripped, unit-normalized, stop-word-removed string.
    """
    if not name:
        return ""

    text = name

    # Step 1+2: Unicode NFKD decomposition + lowercase
    text = unicodedata.normalize("NFKD", text).lower()

    # Step 3: Normalize quantity expressions BEFORE stripping punctuation
    # (need "0.5" dot to parse float correctly)
    text = normalize_quantities_in_text(text)

    # Step 3b: Normalize percentage expressions "3,5%" → "3.5"
    text = _PCT_RE.sub(lambda m: f"{m.group(1)}.{m.group(2)}", text)

    # Step 4: Strip combining diacritics (accents)
    text = "".join(c for c in text if not unicodedata.combining(c))

    # Step 5: Punctuation → space
    text = _PUNCT_RE.sub(" ", text)

    # Step 6: Remove stop words (single-character tokens are also dropped)
    words = [w for w in text.split() if w not in _STOP_WORDS and len(w) > 1]
    text = " ".join(words)

    # Step 7: Collapse whitespace
    return _SPACE_RE.sub(" ", text).strip()


def normalize_brand(brand: str | None) -> str:
    """Normalize a brand name for comparison.

    Lighter than normalize_for_matching — only strips accents and lowercases.
    Brand names should NOT have stop words removed (e.g. "de" in "Tour de France").
    """
    if not brand:
        return ""
    nfkd = unicodedata.normalize("NFKD", brand.lower())
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return _SPACE_RE.sub(" ", _PUNCT_RE.sub(" ", stripped)).strip()
