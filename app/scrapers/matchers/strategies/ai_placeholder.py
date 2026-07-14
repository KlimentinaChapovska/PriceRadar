"""AIMatchStrategy — placeholder for future LLM-based product matching.

Current state: always returns None (never matches).

Design intent:
  When all rule-based strategies fail, send the product name + a list of
  candidate ProductMaster names to an LLM and ask:
    "Do any of these refer to the same product as X? Return the best match
    and your confidence."

  This handles edge cases like:
    - Heavy transliterations: "Μπύρα Fix" == "Beer Fix Hellas"
    - Abbreviations: "Φ.Α." == "Φυσικό Αέριο"
    - Repackaged items: "Sprite 6x330ml" → master for "Sprite 330ml"

To activate (Phase 6+):
  1. Implement an AI client in app/ai/
  2. Subclass AIMatchStrategy or pass the client to ChainMatcher:
         ChainMatcher(session, ai_client=your_client)
  3. Set self.can_use_ai = True

The ChainMatcher checks can_use_ai and skips this stage until it is True.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.logging import get_logger
from app.scrapers.matchers.strategies.base import BaseMatchStrategy
from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult

log = get_logger("scraper")


class AIMatchStrategy(BaseMatchStrategy):
    """LLM-assisted matching — stub.  Safe to include in the chain now."""

    name = "ai"
    can_use_ai: bool = False  # flipped True when an AI client is injected

    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        # Stub: fall through to the next strategy
        log.debug("ai_match_skipped", name=product.name, reason="not yet implemented")
        return None
