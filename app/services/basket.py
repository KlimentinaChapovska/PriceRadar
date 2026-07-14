"""BasketService — basket CRUD and multi-chain price comparison engine.

Query strategy (avoids N+1):
  1. joinedload(Basket.items → BasketItem.master)  — items + masters in 2 SQL statements
  2. Single GROUP BY aggregation  — MIN(price) per (master_id, chain_id)
     for ALL basket products at once

All comparison arithmetic happens in Python over an in-memory price matrix.
No additional queries are issued during per-chain or mixed-basket calculation.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import NamedTuple

from sqlalchemy import func
from sqlalchemy.orm import joinedload, Session

from app.db.models.basket import Basket, BasketItem
from app.db.models.price import Price
from app.db.models.product_master import ProductMaster
from app.db.models.store_chain import StoreChain
from app.db.models.store_product import StoreProduct
from app.services.base import BaseService


# ── Result dataclasses ─────────────────────────────────────────────────────────


@dataclass
class ChainBasketResult:
    """Basket total and completeness for one supermarket chain."""

    chain_id: int
    chain_name: str
    chain_slug: str
    chain_logo_url: str | None
    total_price: float             # sum of (cheapest_price × qty) for available items
    available_count: int           # how many basket items this chain carries
    total_items: int               # total items in the basket
    missing_master_ids: list[int]  # master_ids this chain does not carry
    item_prices: dict[int, float]  # master_id → cheapest in-stock price

    @property
    def completeness_pct(self) -> float:
        if self.total_items == 0:
            return 0.0
        return self.available_count / self.total_items * 100.0

    @property
    def is_complete(self) -> bool:
        return self.available_count == self.total_items


@dataclass
class MixedBasketItem:
    """Best (cheapest across all chains) source for one basket item."""

    master_id: int
    price: float
    chain_id: int
    chain_slug: str
    chain_name: str


@dataclass
class MixedBasketResult:
    """Cheapest possible basket by sourcing each product from its cheapest chain."""

    total_price: float
    items: list[MixedBasketItem]
    covered_count: int   # items for which at least one chain has a price


@dataclass
class BasketComparison:
    """Full comparison result for a basket — one per compare() call."""

    basket: Basket
    items: list[BasketItem]
    chain_results: list[ChainBasketResult]     # sorted: completeness desc, price asc
    mixed: MixedBasketResult
    cheapest_single: ChainBasketResult | None   # lowest total among ≥50%-complete chains
    most_expensive_single: ChainBasketResult | None
    total_items: int
    saveable_amount: float     # most_expensive_single.total − mixed.total
    saveable_pct: float        # saveable_amount / most_expensive_single.total × 100


@dataclass
class SubstituteSuggestion:
    """A fuzzy-matched substitute for a missing basket item."""

    original_master_id: int
    suggested: ProductMaster
    score: float   # 0–100 RapidFuzz similarity
    price: float   # cheapest price in the requested chain


# ── Service ────────────────────────────────────────────────────────────────────


class BasketService(BaseService):
    """Smart basket CRUD and comparison engine."""

    # ── CRUD ───────────────────────────────────────────────────────────────────

    def get_baskets(self) -> list[Basket]:
        return (
            self._session.query(Basket)
            .filter(Basket.is_active.is_(True))
            .order_by(Basket.id.desc())
            .all()
        )

    def get_basket(self, basket_id: int) -> Basket | None:
        """Return a basket with all items and masters eagerly loaded."""
        return (
            self._session.query(Basket)
            .options(
                joinedload(Basket.items).joinedload(BasketItem.master)
            )
            .filter(Basket.id == basket_id, Basket.is_active.is_(True))
            .first()
        )

    def create_basket(self, name: str = "Καλάθι μου") -> Basket:
        basket = Basket(name=(name.strip() or "Καλάθι μου"))
        self._session.add(basket)
        self._session.flush()
        return basket

    def rename_basket(self, basket_id: int, name: str) -> Basket | None:
        basket = self._session.get(Basket, basket_id)
        if basket:
            basket.name = name.strip() or basket.name
            self._session.flush()
        return basket

    def delete_basket(self, basket_id: int) -> None:
        basket = self._session.get(Basket, basket_id)
        if basket:
            basket.is_active = False
            self._session.flush()

    # ── Item management ────────────────────────────────────────────────────────

    def add_item(
        self,
        basket_id: int,
        master_id: int,
        quantity: int = 1,
    ) -> BasketItem:
        """Add product to basket; increments quantity if already present."""
        existing = (
            self._session.query(BasketItem)
            .filter(
                BasketItem.basket_id == basket_id,
                BasketItem.master_id == master_id,
            )
            .first()
        )
        if existing:
            existing.quantity = min(existing.quantity + quantity, 99)
            self._session.flush()
            return existing

        item = BasketItem(
            basket_id=basket_id,
            master_id=master_id,
            quantity=max(1, min(quantity, 99)),
        )
        self._session.add(item)
        self._session.flush()
        return item

    def remove_item(self, basket_id: int, master_id: int) -> None:
        item = (
            self._session.query(BasketItem)
            .filter(
                BasketItem.basket_id == basket_id,
                BasketItem.master_id == master_id,
            )
            .first()
        )
        if item:
            self._session.delete(item)
            self._session.flush()

    def update_quantity(
        self,
        basket_id: int,
        master_id: int,
        quantity: int,
    ) -> BasketItem | None:
        """Set item quantity; removes item when quantity ≤ 0."""
        item = (
            self._session.query(BasketItem)
            .filter(
                BasketItem.basket_id == basket_id,
                BasketItem.master_id == master_id,
            )
            .first()
        )
        if not item:
            return None
        if quantity <= 0:
            self._session.delete(item)
            self._session.flush()
            return None
        item.quantity = min(quantity, 99)
        self._session.flush()
        return item

    # ── Comparison engine ──────────────────────────────────────────────────────

    def compare(self, basket_id: int) -> BasketComparison | None:
        """Run the full basket comparison.

        Issues exactly 2 DB queries regardless of basket size:
          Q1: basket + items + masters  (via joinedload)
          Q2: MIN(price) GROUP BY (master_id, chain_id)  for all items at once
        """
        basket = self.get_basket(basket_id)
        if basket is None:
            return None

        items = basket.items

        _empty = BasketComparison(
            basket=basket,
            items=[],
            chain_results=[],
            mixed=MixedBasketResult(total_price=0.0, items=[], covered_count=0),
            cheapest_single=None,
            most_expensive_single=None,
            total_items=0,
            saveable_amount=0.0,
            saveable_pct=0.0,
        )
        if not items:
            return _empty

        master_ids = [item.master_id for item in items]
        qty_map: dict[int, int] = {item.master_id: item.quantity for item in items}

        # ── Q2: single aggregation across all basket items ─────────────────────
        rows = (
            self._session.query(
                StoreProduct.master_id,
                StoreChain.id.label("chain_id"),
                StoreChain.slug.label("chain_slug"),
                StoreChain.name.label("chain_name"),
                StoreChain.logo_url.label("chain_logo"),
                func.min(Price.current_price).label("min_price"),
            )
            .join(Price, Price.store_product_id == StoreProduct.id)
            .join(StoreChain, StoreProduct.chain_id == StoreChain.id)
            .filter(
                StoreProduct.master_id.in_(master_ids),
                StoreChain.is_active.is_(True),
                Price.in_stock.is_(True),
            )
            .group_by(
                StoreProduct.master_id,
                StoreChain.id,
                StoreChain.slug,
                StoreChain.name,
                StoreChain.logo_url,
            )
            .all()
        )

        # ── Build price matrix ─────────────────────────────────────────────────
        # price_matrix[master_id][chain_id] = cheapest in-stock price
        price_matrix: dict[int, dict[int, float]] = defaultdict(dict)
        # chain_meta[chain_id] = (slug, name, logo_url)
        chain_meta: dict[int, tuple[str, str, str | None]] = {}

        for row in rows:
            price_matrix[row.master_id][row.chain_id] = row.min_price
            if row.chain_id not in chain_meta:
                chain_meta[row.chain_id] = (
                    row.chain_slug,
                    row.chain_name,
                    row.chain_logo,
                )

        # ── Per-chain totals ───────────────────────────────────────────────────
        chain_results: list[ChainBasketResult] = []

        for chain_id, (slug, name, logo) in chain_meta.items():
            total = 0.0
            item_prices: dict[int, float] = {}
            missing_ids: list[int] = []

            for item in items:
                price = price_matrix.get(item.master_id, {}).get(chain_id)
                if price is not None:
                    total += price * item.quantity
                    item_prices[item.master_id] = price
                else:
                    missing_ids.append(item.master_id)

            chain_results.append(
                ChainBasketResult(
                    chain_id=chain_id,
                    chain_name=name,
                    chain_slug=slug,
                    chain_logo_url=logo,
                    total_price=total,
                    available_count=len(items) - len(missing_ids),
                    total_items=len(items),
                    missing_master_ids=missing_ids,
                    item_prices=item_prices,
                )
            )

        # Sort: completeness desc, then price asc
        chain_results.sort(key=lambda r: (-r.available_count, r.total_price))

        # ── Mixed basket ───────────────────────────────────────────────────────
        mixed_items: list[MixedBasketItem] = []
        mixed_total = 0.0

        for item in items:
            chain_prices = price_matrix.get(item.master_id, {})
            if not chain_prices:
                continue
            best_chain_id = min(chain_prices, key=lambda cid: chain_prices[cid])
            best_price = chain_prices[best_chain_id]
            best_slug, best_name, _ = chain_meta[best_chain_id]

            mixed_items.append(
                MixedBasketItem(
                    master_id=item.master_id,
                    price=best_price,
                    chain_id=best_chain_id,
                    chain_slug=best_slug,
                    chain_name=best_name,
                )
            )
            mixed_total += best_price * item.quantity

        mixed = MixedBasketResult(
            total_price=round(mixed_total, 2),
            items=mixed_items,
            covered_count=len(mixed_items),
        )

        # ── Savings ────────────────────────────────────────────────────────────
        # Compare only chains with ≥50% basket coverage
        threshold = max(1, len(items) // 2)
        eligible = [r for r in chain_results if r.available_count >= threshold]

        cheapest = min(eligible, key=lambda r: r.total_price) if eligible else None
        most_exp = max(eligible, key=lambda r: r.total_price) if eligible else None

        if most_exp and most_exp.total_price > 0:
            saveable = most_exp.total_price - mixed_total
            saveable_pct = (saveable / most_exp.total_price) * 100.0
        else:
            saveable = 0.0
            saveable_pct = 0.0

        return BasketComparison(
            basket=basket,
            items=list(items),
            chain_results=chain_results,
            mixed=mixed,
            cheapest_single=cheapest,
            most_expensive_single=most_exp,
            total_items=len(items),
            saveable_amount=max(0.0, round(saveable, 2)),
            saveable_pct=max(0.0, round(saveable_pct, 1)),
        )

    # ── Substitutions ──────────────────────────────────────────────────────────

    def get_substitutes(
        self,
        missing_master_id: int,
        chain_id: int,
        limit: int = 3,
    ) -> list[SubstituteSuggestion]:
        """Suggest similar products available in the given chain.

        Uses the same normalize_for_matching() + RapidFuzz pipeline as the
        scraping engine — no AI required.  Single DB query for candidates.
        """
        try:
            from rapidfuzz import fuzz
        except ImportError:
            return []

        from app.scrapers.matchers.normalizer import normalize_for_matching

        missing = self._session.get(ProductMaster, missing_master_id)
        if not missing:
            return []

        query_norm = normalize_for_matching(missing.name)
        if not query_norm:
            return []

        # Load up to 500 in-stock products from this chain in one query
        candidates = (
            self._session.query(
                ProductMaster,
                func.min(Price.current_price).label("price"),
            )
            .join(StoreProduct, StoreProduct.master_id == ProductMaster.id)
            .join(Price, Price.store_product_id == StoreProduct.id)
            .filter(
                StoreProduct.chain_id == chain_id,
                Price.in_stock.is_(True),
                ProductMaster.id != missing_master_id,
                ProductMaster.is_active.is_(True),
            )
            .group_by(ProductMaster.id)
            .limit(500)
            .all()
        )

        scored: list[tuple[float, ProductMaster, float]] = []
        for master, price in candidates:
            cand_norm = normalize_for_matching(master.name)
            if not cand_norm:
                continue
            score = float(fuzz.token_sort_ratio(query_norm, cand_norm))
            if score >= 60:
                scored.append((score, master, price))

        scored.sort(key=lambda x: x[0], reverse=True)

        return [
            SubstituteSuggestion(
                original_master_id=missing_master_id,
                suggested=master,
                score=score,
                price=price,
            )
            for score, master, price in scored[:limit]
        ]
