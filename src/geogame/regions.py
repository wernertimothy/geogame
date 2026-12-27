"""The parts of the world that can be picked. Knows nothing about pygame."""

from dataclasses import dataclass

from geogame.projections import FlatProjection
from geogame.world import Box, Country, Ring


@dataclass(frozen=True)
class Region:
    name: str
    # Degrees shown when the region is picked: west, south, east, north.
    # None shows the whole map.
    bounds: tuple[float, float, float, float] | None

    def contains(self, country: Country) -> bool:
        return self.bounds is None or country.continent == self.name

    def box(self, projection: FlatProjection) -> Box | None:
        """A box around the bounds in world coordinates."""
        if self.bounds is None:
            return None
        west, south, east, north = self.bounds
        # The sides may be curved, so look at several places along them.
        lats = [south + (north - south) * i / 20 for i in range(20)] + [north]
        ring = Ring.from_points(
            [projection.project(lon, lat) for lat in lats for lon in (west, east)]
        )
        return ring.left, ring.top, ring.right, ring.bottom


WORLD = Region("World", None)
# Names match the continents in the country data.
REGIONS = [
    WORLD,
    Region("North America", (-168, 7, -20, 78)),
    Region("South America", (-82, -56, -34, 13)),
    Region("Europe", (-25, 34, 50, 71)),
    Region("Africa", (-26, -36, 58, 38)),
    Region("Asia", (26, -11, 146, 56)),
    Region("Oceania", (112, -48, 191, 21)),
]


def home_region(country: Country) -> Region:
    """The continent a country belongs to."""
    return next(r for r in REGIONS if r is not WORLD and r.contains(country))
