"""TripService — location-aware basket comparison with fuel cost.

Algorithm (single DB query for all stores)
──────────────────────────────────────────
1. Collect chain_ids from basket_comparison.chain_results
2. SELECT * FROM stores WHERE chain_id IN (...) AND lat IS NOT NULL
3. Group stores by chain_id in Python
4. For each chain: find the nearest branch via Haversine
5. Compute round-trip fuel cost for each nearest branch
6. Build StoreTrip list; sort by effective_cost (basket + fuel)
7. Derive recommendation (cheapest basket vs cheapest effective)

Recommendation logic
────────────────────
- best_basket   = chain with lowest basket_total (from basket comparison)
- best_effective = chain with lowest effective_cost
- If they differ → closer store wins despite higher basket price
- savings = best_effective.effective_cost vs worst eligible effective_cost
"""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.db.models.store import Store
from app.db.models.store_chain import StoreChain
from app.services.base import BaseService
from app.services.basket import BasketComparison, ChainBasketResult
from app.services.routing import FuelSettings, RouteResult, RoutingService, haversine_km


# ── Data classes ───────────────────────────────────────────────────────────────


@dataclass
class StoreTrip:
    """One chain's basket + distance + fuel in a trip comparison."""

    chain_id: int
    chain_name: str
    chain_slug: str

    # Basket data (from Phase 7 comparison)
    basket_total: float
    available_count: int
    total_items: int

    # Nearest branch found
    nearest_store: Store | None
    distance_km: float | None        # one-way, road estimate
    distance_is_estimate: bool
    duration_minutes: int | None

    # Fuel economics
    round_trip_km: float | None
    fuel_cost_eur: float | None
    effective_cost: float | None     # basket_total + fuel_cost (None if no location)

    @property
    def completeness_pct(self) -> float:
        if self.total_items == 0:
            return 0.0
        return self.available_count / self.total_items * 100.0

    @property
    def has_location(self) -> bool:
        return self.distance_km is not None


@dataclass
class TripComparison:
    """Full trip comparison result for a basket + user location."""

    origin_lat: float
    origin_lng: float
    origin_label: str
    fuel_settings: FuelSettings
    trips: list[StoreTrip]           # sorted by effective_cost asc (None last)

    # Highlights
    best_basket: StoreTrip | None    # lowest basket_total
    best_effective: StoreTrip | None # lowest effective_cost

    # Recommendation
    basket_winner_is_also_best_effective: bool
    recommendation: str              # human-readable explanation


# ── Service ────────────────────────────────────────────────────────────────────


class TripService(BaseService):
    """Computes location-aware trip comparison from a BasketComparison."""

    def __init__(
        self,
        session: Session,
        routing: RoutingService | None = None,
    ) -> None:
        super().__init__(session)
        self._routing = routing or RoutingService()

    def compare(
        self,
        origin_lat: float,
        origin_lng: float,
        basket_comparison: BasketComparison,
        fuel_settings: FuelSettings | None = None,
        origin_label: str = "Τοποθεσία σας",
    ) -> TripComparison:
        """Build a TripComparison from a pre-computed BasketComparison.

        Issues ONE database query: all stores for all chains in the basket.
        Everything else is Python arithmetic.
        """
        settings = fuel_settings or FuelSettings()
        chain_results = basket_comparison.chain_results

        if not chain_results:
            return TripComparison(
                origin_lat=origin_lat,
                origin_lng=origin_lng,
                origin_label=origin_label,
                fuel_settings=settings,
                trips=[],
                best_basket=None,
                best_effective=None,
                basket_winner_is_also_best_effective=True,
                recommendation="Δεν υπάρχουν αποτελέσματα σύγκρισης.",
            )

        chain_ids = [r.chain_id for r in chain_results]

        # ── Single query: all geocoded stores for these chains ─────────────────
        all_stores = (
            self._session.query(Store)
            .filter(
                Store.chain_id.in_(chain_ids),
                Store.latitude.is_not(None),
                Store.longitude.is_not(None),
                Store.is_active.is_(True),
            )
            .all()
        )

        # Group stores by chain_id
        stores_by_chain: dict[int, list[Store]] = {}
        for store in all_stores:
            stores_by_chain.setdefault(store.chain_id, []).append(store)

        # ── Build StoreTrip per chain ─────────────────────────────────────────
        basket_map: dict[int, ChainBasketResult] = {
            r.chain_id: r for r in chain_results
        }

        trips: list[StoreTrip] = []

        for chain_id, basket_r in basket_map.items():
            nearest, route = self._find_nearest(
                origin_lat, origin_lng, stores_by_chain.get(chain_id, [])
            )

            if route is not None:
                rt_km = route.distance_km * 2.0
                from app.services.routing import fuel_cost_eur, effective_trip_cost
                f_cost = fuel_cost_eur(
                    rt_km,
                    settings.consumption_l_per_100km,
                    settings.price_eur_per_litre,
                )
                eff = effective_trip_cost(basket_r.total_price, f_cost)
            else:
                rt_km = f_cost = eff = None

            trips.append(
                StoreTrip(
                    chain_id=chain_id,
                    chain_name=basket_r.chain_name,
                    chain_slug=basket_r.chain_slug,
                    basket_total=basket_r.total_price,
                    available_count=basket_r.available_count,
                    total_items=basket_r.total_items,
                    nearest_store=nearest,
                    distance_km=route.distance_km if route else None,
                    distance_is_estimate=route.is_estimate if route else False,
                    duration_minutes=route.duration_minutes if route else None,
                    round_trip_km=rt_km,
                    fuel_cost_eur=f_cost,
                    effective_cost=eff,
                )
            )

        # ── Sort: trips with effective_cost first (asc), then by basket_total ─
        trips.sort(
            key=lambda t: (
                t.effective_cost is None,
                t.effective_cost if t.effective_cost is not None else 0.0,
            )
        )

        # ── Highlights ────────────────────────────────────────────────────────
        best_basket = min(trips, key=lambda t: t.basket_total) if trips else None
        located_trips = [t for t in trips if t.effective_cost is not None]
        best_eff = located_trips[0] if located_trips else None

        same = (
            best_basket is not None
            and best_eff is not None
            and best_basket.chain_id == best_eff.chain_id
        )

        recommendation = _build_recommendation(best_basket, best_eff, same)

        return TripComparison(
            origin_lat=origin_lat,
            origin_lng=origin_lng,
            origin_label=origin_label,
            fuel_settings=settings,
            trips=trips,
            best_basket=best_basket,
            best_effective=best_eff,
            basket_winner_is_also_best_effective=same,
            recommendation=recommendation,
        )

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _find_nearest(
        self,
        origin_lat: float,
        origin_lng: float,
        stores: list[Store],
    ) -> tuple[Store | None, RouteResult | None]:
        """Return (nearest_store, route) — pure Haversine, no extra DB calls."""
        if not stores:
            return None, None

        best_store: Store | None = None
        best_dist: float = float("inf")

        for store in stores:
            d = haversine_km(origin_lat, origin_lng, store.latitude, store.longitude)
            if d < best_dist:
                best_dist = d
                best_store = store

        if best_store is None:
            return None, None

        route = self._routing.compute_route(
            origin_lat, origin_lng,
            best_store.latitude, best_store.longitude,
        )
        return best_store, route


# ── Recommendation ─────────────────────────────────────────────────────────────


def _build_recommendation(
    best_basket: StoreTrip | None,
    best_effective: StoreTrip | None,
    same: bool,
) -> str:
    if best_basket is None:
        return "Δεν βρέθηκαν καταστήματα για σύγκριση."

    if best_effective is None:
        return (
            f"Φθηνότερο καλάθι: {best_basket.chain_name} "
            f"(€{best_basket.basket_total:.2f}). "
            "Αποστάσεις μη διαθέσιμες — δεν βρέθηκαν συντεταγμένες καταστημάτων."
        )

    if same:
        return (
            f"✅ {best_effective.chain_name} είναι και η φθηνότερη επιλογή "
            f"για το καλάθι (€{best_effective.basket_total:.2f}) "
            f"και συνολικά με καύσιμα (€{best_effective.effective_cost:.2f})."
        )

    # Different winners — explain the trade-off
    basket_gap = best_effective.basket_total - best_basket.basket_total
    eff_saving = best_basket.effective_cost - best_effective.effective_cost

    if eff_saving is None:
        return (
            f"Φθηνότερο καλάθι: {best_basket.chain_name} "
            f"(€{best_basket.basket_total:.2f})."
        )

    return (
        f"💡 {best_effective.chain_name} είναι η καλύτερη συνολική επιλογή "
        f"(€{best_effective.effective_cost:.2f} αποτελεσματικό κόστος) "
        f"παρά το ότι το καλάθι κοστίζει €{basket_gap:.2f} περισσότερο "
        f"από το {best_basket.chain_name}. "
        f"Εξοικονομείτε €{abs(eff_saving):.2f} επιλέγοντας το κοντινότερο κατάστημα."
    )
