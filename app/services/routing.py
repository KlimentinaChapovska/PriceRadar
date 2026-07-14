"""Routing service — pluggable distance/route calculation.

Architecture
────────────
RoutingBackend  — Protocol that any routing provider implements.
HaversineBackend — Default: straight-line great-circle distance.
                   No external API, always available, labelled as estimate.
RoutingService  — Wraps the active backend, adds fuel calculations.

Adding a real routing provider (OSRM, Google Maps):
  1. Implement RoutingBackend (compute method returns RouteResult)
  2. Pass an instance to RoutingService(backend=YourBackend())
  No other code changes required.

Fuel formula (round-trip)
─────────────────────────
  round_trip_km  = one_way_km × 2
  litres         = round_trip_km × (consumption_l_per_100km / 100)
  fuel_cost_eur  = litres × price_eur_per_litre
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


# ── Constants ──────────────────────────────────────────────────────────────────

_EARTH_RADIUS_KM = 6_371.0

# Haversine gives straight-line distance; real roads are longer.
# 1.3 is a typical urban tortuosity factor for Greek cities.
_ROAD_FACTOR = 1.3

# Conservative urban driving speed estimate for duration when no real routing.
_URBAN_SPEED_KMH = 30.0

# ── Domain types ───────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class RouteResult:
    """Result returned by any RoutingBackend."""

    distance_km: float          # one-way road (or estimate) distance
    duration_minutes: int       # estimated one-way travel time
    is_estimate: bool           # True when not from a real routing provider
    provider: str               # "haversine" | "osrm" | "google" …


@dataclass
class FuelSettings:
    """User-configurable vehicle and fuel parameters."""

    fuel_type: str = "unleaded_95"   # unleaded_95 | diesel | unleaded_100
    price_eur_per_litre: float = 1.85
    consumption_l_per_100km: float = 7.0

    FUEL_TYPE_LABELS: dict[str, str] = field(
        default_factory=lambda: {
            "unleaded_95":  "Αμόλυβδη 95",
            "diesel":       "Diesel",
            "unleaded_100": "Αμόλυβδη 100",
        }
    )

    def label(self) -> str:
        return self.FUEL_TYPE_LABELS.get(self.fuel_type, self.fuel_type)


# ── Pure math ──────────────────────────────────────────────────────────────────


def haversine_km(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:
    """Return the great-circle distance in km between two WGS-84 points.

    Uses the Haversine formula.  Result is the shortest path over the
    Earth's surface — always less than or equal to road distance.
    """
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lng2 - lng1)

    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def round_trip_km(one_way_km: float) -> float:
    """Return double the one-way distance (round trip)."""
    return one_way_km * 2.0


def fuel_cost_eur(
    distance_km: float,
    consumption_l_per_100km: float,
    price_eur_per_litre: float,
) -> float:
    """Return the fuel cost (€) for a given distance.

    Pass round-trip distance when computing shopping-trip cost.
    """
    litres = distance_km * (consumption_l_per_100km / 100.0)
    return round(litres * price_eur_per_litre, 2)


def effective_trip_cost(basket_total: float, trip_fuel_cost: float) -> float:
    """Basket cost + round-trip fuel cost."""
    return round(basket_total + trip_fuel_cost, 2)


# ── Backend protocol ───────────────────────────────────────────────────────────


@runtime_checkable
class RoutingBackend(Protocol):
    """Any routing provider must implement this single method."""

    def compute(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> RouteResult: ...


# ── Haversine backend (default, no API required) ───────────────────────────────


class HaversineBackend:
    """Straight-line distance with a road-tortuosity factor.

    Applies a 1.3× road factor to convert as-the-crow-flies km to a
    rough road-distance estimate.  Duration assumes 30 km/h average
    urban speed.  Always sets is_estimate=True so the UI can warn users.
    """

    def compute(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> RouteResult:
        straight_km = haversine_km(origin_lat, origin_lng, dest_lat, dest_lng)
        road_km = round(straight_km * _ROAD_FACTOR, 2)
        duration = max(1, round(road_km / _URBAN_SPEED_KMH * 60))
        return RouteResult(
            distance_km=road_km,
            duration_minutes=duration,
            is_estimate=True,
            provider="haversine",
        )


# ── RoutingService ─────────────────────────────────────────────────────────────


class RoutingService:
    """Computes routes and fuel costs using a pluggable backend.

    Default backend is HaversineBackend — always works without external APIs.
    Swap it for OSRM or Google by passing a different backend at construction.
    """

    def __init__(self, backend: RoutingBackend | None = None) -> None:
        self._backend: RoutingBackend = backend or HaversineBackend()

    @property
    def provider_name(self) -> str:
        return getattr(self._backend, "__class__", type(self._backend)).__name__

    def compute_route(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
    ) -> RouteResult:
        """Compute one-way route between origin and destination."""
        return self._backend.compute(origin_lat, origin_lng, dest_lat, dest_lng)

    def compute_trip_fuel(
        self,
        one_way_km: float,
        settings: FuelSettings,
    ) -> float:
        """Return round-trip fuel cost in € for the given settings."""
        rt_km = round_trip_km(one_way_km)
        return fuel_cost_eur(
            rt_km,
            settings.consumption_l_per_100km,
            settings.price_eur_per_litre,
        )
