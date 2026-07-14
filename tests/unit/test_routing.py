"""Unit tests for routing, fuel, and trip comparison services.

All pure-math tests run without a database.
Trip comparison tests use in-memory SQLite via db_session fixture.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.services.routing import (
    FuelSettings,
    HaversineBackend,
    RouteResult,
    RoutingService,
    effective_trip_cost,
    fuel_cost_eur,
    haversine_km,
    round_trip_km,
)
from app.services.trip import TripService, _build_recommendation, StoreTrip


# ── Haversine distance ─────────────────────────────────────────────────────────


class TestHaversineKm:
    def test_same_point_is_zero(self):
        assert haversine_km(37.9838, 23.7275, 37.9838, 23.7275) == pytest.approx(0.0, abs=1e-6)

    def test_one_degree_latitude_approx_111km(self):
        # One degree of latitude ≈ 111.194 km
        d = haversine_km(0.0, 0.0, 1.0, 0.0)
        assert d == pytest.approx(111.194, abs=0.5)

    def test_one_degree_longitude_at_equator_approx_111km(self):
        d = haversine_km(0.0, 0.0, 0.0, 1.0)
        assert d == pytest.approx(111.195, abs=0.5)

    def test_symmetry(self):
        """haversine(A→B) == haversine(B→A)"""
        assert haversine_km(37.9838, 23.7275, 40.6401, 22.9444) == pytest.approx(
            haversine_km(40.6401, 22.9444, 37.9838, 23.7275), abs=1e-6
        )

    def test_athens_to_thessaloniki_approx_303km(self):
        # Athens center → Thessaloniki center, straight line ≈ 303 km
        d = haversine_km(37.9838, 23.7275, 40.6401, 22.9444)
        assert 295 < d < 315

    def test_short_distance_is_positive(self):
        # Two points ~1 km apart
        d = haversine_km(37.9838, 23.7275, 37.9928, 23.7275)
        assert d > 0

    def test_returns_float(self):
        result = haversine_km(0.0, 0.0, 1.0, 1.0)
        assert isinstance(result, float)


# ── Round-trip ─────────────────────────────────────────────────────────────────


class TestRoundTrip:
    def test_doubles_distance(self):
        assert round_trip_km(10.0) == pytest.approx(20.0)

    def test_zero(self):
        assert round_trip_km(0.0) == 0.0

    def test_fractional(self):
        assert round_trip_km(3.75) == pytest.approx(7.5)


# ── Fuel cost ──────────────────────────────────────────────────────────────────


class TestFuelCost:
    def test_basic_calculation(self):
        # 100 km, 7 l/100km, €1.85/l → 7 × 1.85 = €12.95
        assert fuel_cost_eur(100.0, 7.0, 1.85) == pytest.approx(12.95, abs=0.01)

    def test_zero_distance(self):
        assert fuel_cost_eur(0.0, 7.0, 1.85) == pytest.approx(0.0)

    def test_round_trip_20km(self):
        # 20 km, 7 l/100km, €1.85/l → 0.2 × 7 × 1.85 = 1.40 × 1.85 = 2.59
        # litres = 20 × 7/100 = 1.4;  cost = 1.4 × 1.85 = 2.59
        assert fuel_cost_eur(20.0, 7.0, 1.85) == pytest.approx(2.59, abs=0.01)

    def test_high_consumption_diesel(self):
        # 50 km, 12 l/100km, €1.60/l → 6 × 1.60 = 9.60
        assert fuel_cost_eur(50.0, 12.0, 1.60) == pytest.approx(9.60, abs=0.01)

    def test_returns_two_decimal_places(self):
        result = fuel_cost_eur(7.777, 7.0, 1.85)
        assert result == round(result, 2)


# ── Effective trip cost ────────────────────────────────────────────────────────


class TestEffectiveTripCost:
    def test_basket_plus_fuel(self):
        assert effective_trip_cost(30.00, 2.50) == pytest.approx(32.50)

    def test_zero_fuel(self):
        assert effective_trip_cost(25.00, 0.00) == pytest.approx(25.00)

    def test_rounding(self):
        result = effective_trip_cost(10.001, 5.999)
        assert result == pytest.approx(16.00, abs=0.01)


# ── HaversineBackend ───────────────────────────────────────────────────────────


class TestHaversineBackend:
    def test_returns_route_result(self):
        backend = HaversineBackend()
        result = backend.compute(37.9838, 23.7275, 37.9928, 23.7275)
        assert isinstance(result, RouteResult)

    def test_is_estimate_flag(self):
        result = HaversineBackend().compute(0.0, 0.0, 1.0, 0.0)
        assert result.is_estimate is True

    def test_provider_name(self):
        result = HaversineBackend().compute(0.0, 0.0, 1.0, 0.0)
        assert result.provider == "haversine"

    def test_applies_road_factor(self):
        # Straight line ≈ 111 km; with 1.3× factor ≈ 144 km
        result = HaversineBackend().compute(0.0, 0.0, 1.0, 0.0)
        straight = haversine_km(0.0, 0.0, 1.0, 0.0)
        assert result.distance_km == pytest.approx(straight * 1.3, abs=0.5)

    def test_same_point_zero_distance(self):
        result = HaversineBackend().compute(37.9838, 23.7275, 37.9838, 23.7275)
        assert result.distance_km == pytest.approx(0.0, abs=0.01)

    def test_duration_is_positive(self):
        result = HaversineBackend().compute(37.9838, 23.7275, 40.6401, 22.9444)
        assert result.duration_minutes >= 1


# ── RoutingService ─────────────────────────────────────────────────────────────


class TestRoutingService:
    def test_default_backend_is_haversine(self):
        svc = RoutingService()
        result = svc.compute_route(0.0, 0.0, 1.0, 0.0)
        assert result.provider == "haversine"

    def test_custom_backend_used(self):
        mock_backend = MagicMock()
        mock_backend.compute.return_value = RouteResult(
            distance_km=10.0, duration_minutes=20, is_estimate=False, provider="mock"
        )
        svc = RoutingService(backend=mock_backend)
        result = svc.compute_route(0.0, 0.0, 1.0, 0.0)
        mock_backend.compute.assert_called_once()
        assert result.provider == "mock"

    def test_compute_trip_fuel_round_trip(self):
        svc = RoutingService()
        settings = FuelSettings(price_eur_per_litre=1.85, consumption_l_per_100km=7.0)
        # one_way = 10 km → round_trip = 20 km → 20 × 7/100 × 1.85 = 2.59
        cost = svc.compute_trip_fuel(10.0, settings)
        assert cost == pytest.approx(2.59, abs=0.01)

    def test_pluggable_backend_protocol(self):
        """Any object with compute() should satisfy RoutingBackend."""
        from app.services.routing import RoutingBackend
        assert isinstance(HaversineBackend(), RoutingBackend)


# ── FuelSettings ───────────────────────────────────────────────────────────────


class TestFuelSettings:
    def test_defaults(self):
        s = FuelSettings()
        assert s.price_eur_per_litre == pytest.approx(1.85)
        assert s.consumption_l_per_100km == pytest.approx(7.0)
        assert s.fuel_type == "unleaded_95"

    def test_label_known_type(self):
        assert "95" in FuelSettings(fuel_type="unleaded_95").label()

    def test_label_diesel(self):
        assert "Diesel" in FuelSettings(fuel_type="diesel").label()


# ── TripService (with DB) ──────────────────────────────────────────────────────


# helpers — reuse pattern from other test modules
def _mk_master(session, name):
    from app.db.models.product_master import ProductMaster
    import unicodedata
    nfkd = unicodedata.normalize("NFKD", name.lower())
    norm = "".join(c for c in nfkd if not unicodedata.combining(c))
    m = ProductMaster(name=name, normalized_name=norm, is_active=True)
    session.add(m); session.flush(); return m

def _mk_chain(session, slug, name):
    from app.db.models.store_chain import StoreChain
    c = StoreChain(slug=slug, name=name, country="GR", is_active=True)
    session.add(c); session.flush(); return c

def _mk_store(session, chain, lat, lng, ext="BR1"):
    from app.db.models.store import Store
    s = Store(
        chain_id=chain.id, external_id=ext, name=chain.name,
        latitude=lat, longitude=lng, is_active=True
    )
    session.add(s); session.flush(); return s

def _mk_sp(session, master, chain, ext):
    from app.db.models.store_product import StoreProduct
    sp = StoreProduct(
        master_id=master.id, chain_id=chain.id, external_id=ext,
        name=master.name, is_active=True, is_matched=True
    )
    session.add(sp); session.flush(); return sp

def _mk_price(session, sp, store, price):
    from app.db.models.price import Price
    p = Price(
        store_product_id=sp.id, store_id=store.id,
        current_price=price, in_stock=True,
        last_updated=datetime.now(timezone.utc),
    )
    session.add(p); session.flush(); return p

def _mk_basket(session, name="Trip test"):
    from app.db.models.basket import Basket
    b = Basket(name=name); session.add(b); session.flush(); return b

def _mk_item(session, basket, master, qty=1):
    from app.db.models.basket import BasketItem
    bi = BasketItem(basket_id=basket.id, master_id=master.id, quantity=qty)
    session.add(bi); session.flush(); return bi


class TestTripService:
    def _setup(self, db_session):
        """2 chains × 1 product × 1 price, each chain has one nearby store."""
        m = _mk_master(db_session, "Γάλα")
        c1 = _mk_chain(db_session, "ts_lidl", "Lidl")
        c2 = _mk_chain(db_session, "ts_ab",   "AB")

        # Lidl is 5 km away (rough), AB is 1 km away
        s1 = _mk_store(db_session, c1, lat=37.9388, lng=23.7275)  # further south
        s2 = _mk_store(db_session, c2, lat=37.9798, lng=23.7275)  # closer

        sp1 = _mk_sp(db_session, m, c1, "TS_L")
        sp2 = _mk_sp(db_session, m, c2, "TS_A")
        _mk_price(db_session, sp1, s1, 1.09)
        _mk_price(db_session, sp2, s2, 1.19)

        basket = _mk_basket(db_session)
        _mk_item(db_session, basket, m)
        return basket, c1, c2, s1, s2

    def _get_basket_comparison(self, db_session, basket):
        from app.services.basket import BasketService
        return BasketService(db_session).compare(basket.id)

    def test_trip_returns_both_chains(self, db_session):
        basket, c1, c2, s1, s2 = self._setup(db_session)
        comp = self._get_basket_comparison(db_session, basket)
        trip_comp = TripService(db_session).compare(
            origin_lat=37.9838, origin_lng=23.7275,
            basket_comparison=comp,
        )
        slugs = {t.chain_slug for t in trip_comp.trips}
        assert "ts_lidl" in slugs
        assert "ts_ab" in slugs

    def test_nearest_store_picked(self, db_session):
        """AB is closer (lat 37.9798 vs Lidl at 37.9388) to origin 37.9838."""
        basket, c1, c2, s1, s2 = self._setup(db_session)
        comp = self._get_basket_comparison(db_session, basket)
        trip_comp = TripService(db_session).compare(
            origin_lat=37.9838, origin_lng=23.7275,
            basket_comparison=comp,
        )
        ab_trip = next(t for t in trip_comp.trips if t.chain_slug == "ts_ab")
        lidl_trip = next(t for t in trip_comp.trips if t.chain_slug == "ts_lidl")
        assert ab_trip.distance_km < lidl_trip.distance_km

    def test_effective_cost_is_basket_plus_fuel(self, db_session):
        basket, *_ = self._setup(db_session)
        comp = self._get_basket_comparison(db_session, basket)
        settings = FuelSettings(price_eur_per_litre=1.85, consumption_l_per_100km=7.0)
        trip_comp = TripService(db_session).compare(
            37.9838, 23.7275, comp, settings
        )
        for trip in trip_comp.trips:
            if trip.effective_cost is not None:
                expected = trip.basket_total + trip.fuel_cost_eur
                assert trip.effective_cost == pytest.approx(expected, abs=0.01)

    def test_sorted_by_effective_cost(self, db_session):
        basket, *_ = self._setup(db_session)
        comp = self._get_basket_comparison(db_session, basket)
        trip_comp = TripService(db_session).compare(37.9838, 23.7275, comp)
        costs = [t.effective_cost for t in trip_comp.trips if t.effective_cost]
        assert costs == sorted(costs)

    def test_empty_basket_returns_no_trips(self, db_session):
        basket = _mk_basket(db_session, "empty")
        comp = _get_empty_comparison(db_session, basket)
        trip_comp = TripService(db_session).compare(37.9838, 23.7275, comp)
        assert trip_comp.trips == []

    def test_chain_without_store_location_excluded_from_effective(self, db_session):
        m = _mk_master(db_session, "Prod no loc")
        c = _mk_chain(db_session, "ts_nocoord", "NoCoord")
        # Store without coordinates
        from app.db.models.store import Store
        s = Store(chain_id=c.id, external_id="NC", name=c.name, is_active=True)
        db_session.add(s); db_session.flush()
        sp = _mk_sp(db_session, m, c, "NC_SP")
        _mk_price(db_session, sp, s, 2.00)
        b = _mk_basket(db_session); _mk_item(db_session, b, m)

        from app.services.basket import BasketService
        comp = BasketService(db_session).compare(b.id)
        trip_comp = TripService(db_session).compare(37.9838, 23.7275, comp)
        for trip in trip_comp.trips:
            assert trip.effective_cost is None

    def test_fuel_cost_uses_round_trip(self, db_session):
        """Fuel cost should be for distance × 2, not one-way."""
        basket, c1, c2, s1, s2 = self._setup(db_session)
        comp = self._get_basket_comparison(db_session, basket)
        settings = FuelSettings(price_eur_per_litre=2.00, consumption_l_per_100km=10.0)
        trip_comp = TripService(db_session).compare(37.9838, 23.7275, comp, settings)

        for trip in trip_comp.trips:
            if trip.distance_km and trip.fuel_cost_eur:
                expected_rt = trip.distance_km * 2
                expected_fuel = expected_rt * (10.0 / 100.0) * 2.00
                assert trip.fuel_cost_eur == pytest.approx(expected_fuel, abs=0.02)


def _get_empty_comparison(db_session, basket):
    """Return a BasketComparison for an empty basket."""
    from app.services.basket import BasketService
    return BasketService(db_session).compare(basket.id)


# ── Recommendation logic ───────────────────────────────────────────────────────


class TestRecommendation:
    def _trip(self, chain_id, slug, name, basket, eff):
        return StoreTrip(
            chain_id=chain_id,
            chain_name=name,
            chain_slug=slug,
            basket_total=basket,
            available_count=1,
            total_items=1,
            nearest_store=None,
            distance_km=5.0 if eff else None,
            distance_is_estimate=True,
            duration_minutes=10,
            round_trip_km=10.0 if eff else None,
            fuel_cost_eur=(eff - basket if eff else None),
            effective_cost=eff,
        )

    def test_same_winner_message(self):
        t = self._trip(1, "lidl", "Lidl", 30.0, 32.0)
        msg = _build_recommendation(t, t, same=True)
        assert "Lidl" in msg
        assert "32" in msg

    def test_different_winner_mentions_both(self):
        best_basket = self._trip(1, "lidl", "Lidl", 30.0, 33.0)
        best_eff    = self._trip(2, "ab",   "AB",   32.0, 31.5)
        msg = _build_recommendation(best_basket, best_eff, same=False)
        assert "AB" in msg
        assert "Lidl" in msg

    def test_no_location_data(self):
        t = self._trip(1, "lidl", "Lidl", 30.0, None)
        msg = _build_recommendation(t, None, same=False)
        assert "Lidl" in msg

    def test_none_basket(self):
        msg = _build_recommendation(None, None, same=False)
        assert len(msg) > 0

    def test_savings_mentioned_when_different_winner(self):
        best_basket = self._trip(1, "lidl", "Lidl", 28.0, 34.0)
        best_eff    = self._trip(2, "ab",   "AB",   31.0, 32.0)
        msg = _build_recommendation(best_basket, best_eff, same=False)
        # 34.0 - 32.0 = 2.0 savings mentioned
        assert "2" in msg or "€" in msg


# ── Location service ───────────────────────────────────────────────────────────


class TestLocationService:
    def test_save_and_retrieve(self, db_session):
        from app.services.location import LocationInput, LocationService
        svc = LocationService(db_session)
        loc = svc.save_location(LocationInput(
            label="Σπίτι",
            latitude=37.9838,
            longitude=23.7275,
        ))
        assert loc.id is not None
        assert loc.label == "Σπίτι"
        assert loc.latitude == pytest.approx(37.9838)

    def test_get_location(self, db_session):
        from app.services.location import LocationInput, LocationService
        svc = LocationService(db_session)
        loc = svc.save_location(LocationInput(label="Work", latitude=37.99, longitude=23.72))
        fetched = svc.get_location(loc.id)
        assert fetched.id == loc.id

    def test_delete_location(self, db_session):
        from app.services.location import LocationInput, LocationService
        svc = LocationService(db_session)
        loc = svc.save_location(LocationInput(label="Tmp", latitude=1.0, longitude=2.0))
        svc.delete_location(loc.id)
        assert svc.get_location(loc.id) is None

    def test_locations_with_coords_filters(self, db_session):
        from app.services.location import LocationInput, LocationService
        svc = LocationService(db_session)
        svc.save_location(LocationInput(label="With coords", latitude=37.9, longitude=23.7))
        svc.save_location(LocationInput(label="No coords"))  # no lat/lng
        result = svc.locations_with_coords()
        for l in result:
            assert l.latitude is not None
            assert l.longitude is not None

    def test_unknown_id_returns_none(self, db_session):
        from app.services.location import LocationService
        assert LocationService(db_session).get_location(99999) is None
