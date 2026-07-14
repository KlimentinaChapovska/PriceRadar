"""BaseMatchStrategy — abstract contract for one matching stage.

Each strategy is a stateless function wrapped in a class.
It receives the NormalizedProduct and the SQLAlchemy session,
and either returns a MatchResult or None (= this strategy could not match).

The ChainMatcher runs strategies in declaration order and stops at the
first non-None result.  New strategies (including AI) plug in here.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from sqlalchemy.orm import Session

from app.scrapers.models.normalized import NormalizedProduct
from app.scrapers.models.result import MatchResult


class BaseMatchStrategy(ABC):
    """One stage in the matching pipeline."""

    #: Name used in logging and MatchResult.match_method
    name: str = "base"

    #: Set to True once an AI client is injected (checked by ChainMatcher)
    can_use_ai: bool = False

    @abstractmethod
    def match(
        self,
        product: NormalizedProduct,
        session: Session,
    ) -> MatchResult | None:
        """Attempt to find a matching ProductMaster for this product.

        Returns:
            MatchResult — a match was found (stop the chain).
            None        — this strategy could not match (continue to next).
        """
