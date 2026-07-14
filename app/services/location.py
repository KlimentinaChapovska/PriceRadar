"""LocationService — CRUD for saved user locations.

Geocoding is NOT implemented here; it requires an external API key
(Google Maps, Nominatim, etc.).  The service accepts pre-geocoded
coordinates (lat/lng) or address-only entries without coordinates.

UI note: direct lat/lng input is always available.  Address-only
entries are stored but cannot be used for distance calculations
until coordinates are added.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models.location import Location
from app.services.base import BaseService


@dataclass
class LocationInput:
    """Validated input for creating or updating a Location record."""

    label: str
    latitude: float | None = None
    longitude: float | None = None
    address: str | None = None
    city: str | None = None
    location_type: str = "waypoint"  # home | work | waypoint


class LocationService(BaseService):
    """CRUD operations for saved user locations."""

    def get_locations(self) -> list[Location]:
        """Return all saved locations, most recent first."""
        return (
            self._session.query(Location)
            .order_by(Location.id.desc())
            .all()
        )

    def get_location(self, location_id: int) -> Location | None:
        return self._session.get(Location, location_id)

    def save_location(self, inp: LocationInput) -> Location:
        """Create a new named location."""
        loc = Location(
            label=inp.label.strip(),
            latitude=inp.latitude,
            longitude=inp.longitude,
            address=inp.address,
            city=inp.city,
            location_type=inp.location_type,
        )
        self._session.add(loc)
        self._session.flush()
        return loc

    def update_location(self, location_id: int, inp: LocationInput) -> Location | None:
        loc = self._session.get(Location, location_id)
        if not loc:
            return None
        loc.label = inp.label.strip()
        loc.latitude = inp.latitude
        loc.longitude = inp.longitude
        loc.address = inp.address
        loc.city = inp.city
        loc.location_type = inp.location_type
        self._session.flush()
        return loc

    def delete_location(self, location_id: int) -> None:
        loc = self._session.get(Location, location_id)
        if loc:
            self._session.delete(loc)
            self._session.flush()

    def locations_with_coords(self) -> list[Location]:
        """Return only locations that have geocoded coordinates."""
        return [
            loc for loc in self.get_locations()
            if loc.latitude is not None and loc.longitude is not None
        ]
