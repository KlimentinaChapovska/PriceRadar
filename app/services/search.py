"""SearchService — finds products across chains and fetches price comparisons.

Search flow:
  1. Normalize query  (accent strip, lowercase, unit conversion)
  2. DB candidate fetch  — LIKE on name, normalized_name, and aliases
  3. Fuzzy re-rank  — RapidFuzz token_sort_ratio on candidates
  4. Return SearchResult list ordered by relevance score desc

Price comparison flow:
  1. Accept master_id
  2. JOIN prices → store_products → store_chains
  3. Return one PriceRow per (chain, store_product) combo
  4. Ordered cheapest-first

All DB access is read-only; no writes happen here.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Sequence

from sqlalchemy import or_, func
from sqlalchemy.orm import Session, joinedload

from app.db.models.product_alias import ProductAlias
from app.db.models.product_master import ProductMaster
from app.db.models.price import Price
from app.db.models.store_chain import StoreChain
from app.db.models.store_product import StoreProduct


# ── Data contracts ─────────────────────────────────────────────────────────────


@dataclass
class SearchResult:
    """One product master matched by the search query."""

    master: ProductMaster
    score: float          # 0–100, higher is more relevant
    match_source: str     # "exact" | "partial" | "alias" | "fuzzy"
    price_count: int = 0  # number of active price records available


@dataclass
class PriceRow:
    """One chain's current price for a product master."""

    chain_name: str
    chain_slug: str
    chain_logo_url: str | None
    listing_name: str
    product_url: str | None
    image_url: str | None
    current_price: float
    original_price: float | None
    discount_percentage: float | None
    price_per_unit: float | None
    in_stock: bool
    last_updated: datetime | None


# ── Service ────────────────────────────────────────────────────────────────────


class SearchService:
    """Provides product search and price comparison from the SQLAlchemy session."""

    # Maximum candidate rows fetched from DB before fuzzy re-ranking
    _DB_LIMIT = 100
    # Minimum fuzzy score to include a result (0–100)
    _MIN_FUZZY_SCORE = 55.0

    def __init__(self, session: Session) -> None:
        self._session = session

    # ── Public API ─────────────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        limit: int = 30,
        chain_slugs: list[str] | None = None,
    ) -> list[SearchResult]:
        """Search for products matching query.

        Args:
            query: Raw user input (Greek or English, any case).
            limit: Max results to return.
            chain_slugs: When given, only count prices for these chains
                         (does not restrict the product search itself).

        Returns:
            List of SearchResult, sorted by score desc.
        """
        if not query or not query.strip():
            return []

        query = query.strip()
        query_norm = _normalize(query)
        query_lower = query.lower()

        # Step 1 — DB candidate fetch
        candidates = self._fetch_candidates(query_lower, query_norm)
        if not candidates:
            return []

        # Step 2 — exact-match promotion + fuzzy scoring
        results = self._score_candidates(candidates, query, query_norm, query_lower)

        # Step 3 — attach price counts
        master_ids = [r.master.id for r in results]
        price_counts = self._count_prices(master_ids, chain_slugs)
        for r in results:
            r.price_count = price_counts.get(r.master.id, 0)

        return results[:limit]

    def get_price_comparison(self, master_id: int) -> list[PriceRow]:
        """Return all current prices for a ProductMaster, cheapest first."""
        rows = (
            self._session.query(Price, StoreProduct, StoreChain)
            .join(StoreProduct, Price.store_product_id == StoreProduct.id)
            .join(StoreChain, StoreProduct.chain_id == StoreChain.id)
            .filter(
                StoreProduct.master_id == master_id,
                StoreChain.is_active.is_(True),
            )
            .order_by(Price.current_price.asc())
            .all()
        )

        return [
            PriceRow(
                chain_name=chain.name,
                chain_slug=chain.slug,
                chain_logo_url=chain.logo_url,
                listing_name=sp.name,
                product_url=sp.product_url,
                image_url=sp.image_url,
                current_price=price.current_price,
                original_price=price.original_price,
                discount_percentage=price.discount_percentage,
                price_per_unit=price.price_per_unit,
                in_stock=price.in_stock,
                last_updated=price.last_updated,
            )
            for price, sp, chain in rows
        ]

    def get_suggestions(self, partial: str, limit: int = 8) -> list[str]:
        """Return up to `limit` name suggestions for partial query autocomplete."""
        if not partial or len(partial.strip()) < 2:
            return []

        q = partial.strip().lower()
        q_norm = _normalize(partial)

        rows = (
            self._session.query(ProductMaster.name)
            .filter(
                ProductMaster.is_active.is_(True),
                or_(
                    func.lower(ProductMaster.name).contains(q),
                    ProductMaster.normalized_name.contains(q_norm),
                ),
            )
            .limit(limit * 2)
            .all()
        )

        seen: set[str] = set()
        suggestions: list[str] = []
        for (name,) in rows:
            if name not in seen:
                seen.add(name)
                suggestions.append(name)
            if len(suggestions) >= limit:
                break
        return suggestions

    def get_popular_searches(self) -> list[str]:
        """Return a static list of common Greek grocery search terms."""
        return [
            "γάλα φρέσκο", "καφές", "ζυμαρικά", "τυρί φέτα", "μπύρα",
            "χυμός πορτοκάλι", "αναψυκτικό", "ελαιόλαδο", "ψωμί",
        ]

    # ── Private helpers ────────────────────────────────────────────────────────

    def _fetch_candidates(
        self,
        query_lower: str,
        query_norm: str,
    ) -> list[ProductMaster]:
        """Fetch candidate ProductMasters via DB LIKE on name + alias."""
        # Build like patterns
        name_pattern = f"%{query_lower}%"
        norm_pattern = f"%{query_norm}%"

        # Subquery: master_ids from alias table
        alias_subq = (
            self._session.query(ProductAlias.master_id)
            .filter(func.lower(ProductAlias.alias).contains(query_lower))
            .subquery()
        )

        return (
            self._session.query(ProductMaster)
            .filter(
                ProductMaster.is_active.is_(True),
                or_(
                    func.lower(ProductMaster.name).contains(query_lower),
                    ProductMaster.normalized_name.contains(query_norm),
                    ProductMaster.id.in_(alias_subq),
                ),
            )
            .limit(self._DB_LIMIT)
            .all()
        )

    def _score_candidates(
        self,
        candidates: list[ProductMaster],
        query: str,
        query_norm: str,
        query_lower: str,
    ) -> list[SearchResult]:
        """Apply exact/partial/fuzzy scoring to candidates and sort by score."""
        try:
            from rapidfuzz import fuzz
            use_fuzzy = True
        except ImportError:
            use_fuzzy = False

        results: list[SearchResult] = []

        for master in candidates:
            name_lower = master.name.lower()
            norm = master.normalized_name or _normalize(master.name)

            # ── Determine best score and source ───────────────────────────────
            if name_lower == query_lower or norm == query_norm:
                score, source = 100.0, "exact"
            elif name_lower.startswith(query_lower) or norm.startswith(query_norm):
                score, source = 95.0, "partial"
            elif query_lower in name_lower or query_norm in norm:
                score, source = 85.0, "partial"
            elif use_fuzzy:
                score = float(fuzz.token_sort_ratio(query_norm, norm))
                source = "fuzzy"
                if score < self._MIN_FUZZY_SCORE:
                    # Check aliases too before discarding
                    alias_score = self._score_aliases(master.id, query_lower, use_fuzzy, fuzz if use_fuzzy else None)
                    if alias_score >= self._MIN_FUZZY_SCORE:
                        score, source = alias_score, "alias"
                    else:
                        continue
            else:
                score, source = 60.0, "partial"

            results.append(SearchResult(master=master, score=score, match_source=source))

        return sorted(results, key=lambda r: r.score, reverse=True)

    def _score_aliases(
        self,
        master_id: int,
        query_lower: str,
        use_fuzzy: bool,
        fuzz,
    ) -> float:
        """Return the best alias score for a given master_id."""
        aliases = (
            self._session.query(ProductAlias.alias)
            .filter(ProductAlias.master_id == master_id)
            .all()
        )
        if not aliases:
            return 0.0

        best = 0.0
        for (alias,) in aliases:
            a_lower = alias.lower()
            if query_lower in a_lower or a_lower in query_lower:
                return 90.0
            if use_fuzzy:
                s = float(fuzz.token_sort_ratio(query_lower, a_lower))
                best = max(best, s)
        return best

    def _count_prices(
        self,
        master_ids: list[int],
        chain_slugs: list[str] | None,
    ) -> dict[int, int]:
        """Return a dict mapping master_id → number of available prices."""
        if not master_ids:
            return {}

        q = (
            self._session.query(
                StoreProduct.master_id,
                func.count(Price.id).label("cnt"),
            )
            .join(Price, Price.store_product_id == StoreProduct.id)
            .filter(StoreProduct.master_id.in_(master_ids))
        )

        if chain_slugs:
            chain_ids_subq = (
                self._session.query(StoreChain.id)
                .filter(StoreChain.slug.in_(chain_slugs))
                .subquery()
            )
            q = q.join(StoreChain, StoreProduct.chain_id == StoreChain.id).filter(
                StoreChain.id.in_(chain_ids_subq)
            )

        rows = q.group_by(StoreProduct.master_id).all()
        return {master_id: cnt for master_id, cnt in rows}


# ── Helpers ────────────────────────────────────────────────────────────────────


def _normalize(text: str) -> str:
    """Lightweight accent-strip + lowercase for DB search patterns.

    Less aggressive than normalize_for_matching (keeps all words),
    so LIKE-based partial search still works as expected.
    """
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c)).strip()
