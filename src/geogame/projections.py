"""Flat map projections. Knows nothing about pygame."""

import math
from collections.abc import Callable
from dataclasses import dataclass

# Edges of the map in degrees. The sides lie in the Bering Strait. The map is a bit
# wider than 360° so that no island is cut. Longitudes run past 180 in the east.
WEST = -169.3
EAST = 191.7
NORTH = 84.0
SOUTH = -60.0


@dataclass(frozen=True)
class FlatProjection:
    """A projection whose parallels are straight, horizontal lines."""

    # For a latitude in degrees: the length of the parallel relative to the equator,
    # and the distance from the equator in units of the globe's radius.
    parallel: Callable[[float], tuple[float, float]]
    # Whether the map fills the canvas and is cut off at its bottom. Otherwise it
    # ends at SOUTH and has open sea above and below.
    fills_canvas: bool = False

    def project(self, lon: float, lat: float) -> tuple[float, float]:
        """Convert degrees to world coordinates.

        On the equator, x runs from 0 (WEST) to 1 (EAST). y uses the same scale,
        is 0 at NORTH and grows southwards.
        """
        width, y = self.parallel(lat)
        x = (lon - WEST) / (EAST - WEST)
        span = math.radians(EAST - WEST)
        return x + (x - 0.5) * (width - 1), self.parallel(NORTH)[1] / span - y / span

    def unproject(self, x: float, y: float) -> tuple[float, float]:
        """Convert world coordinates to degrees."""
        south, north = -89.0, 89.0
        for _ in range(40):  # halve the range until it is tiny
            lat = (south + north) / 2
            if self.project(0, lat)[1] > y:
                south = lat
            else:
                north = lat
        width, _ = self.parallel(lat)
        return WEST + (EAST - WEST) * (0.5 + (x - 0.5) / width), lat

    def stretch(self, lat: float) -> float:
        """How much wider things are drawn at a latitude than at the equator."""
        return self.parallel(lat)[0] / math.cos(math.radians(lat))

    @property
    def height(self) -> float:
        """World coordinate of the southern edge."""
        return self.project(0, SOUTH)[1]


def _mercator(lat: float) -> tuple[float, float]:
    return 1.0, math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def _miller(lat: float) -> tuple[float, float]:
    return 1.0, 1.25 * math.log(math.tan(math.pi / 4 + 0.4 * math.radians(lat)))


# Length of the parallel and distance from the equator, every 5° from 0 to 90
ROBINSON = [
    (1.0000, 0.0000), (0.9986, 0.0620), (0.9954, 0.1240), (0.9900, 0.1860),
    (0.9822, 0.2480), (0.9730, 0.3100), (0.9600, 0.3720), (0.9427, 0.4340),
    (0.9216, 0.4958), (0.8962, 0.5571), (0.8679, 0.6176), (0.8350, 0.6769),
    (0.7986, 0.7346), (0.7597, 0.7903), (0.7186, 0.8435), (0.6732, 0.8936),
    (0.6213, 0.9394), (0.5722, 0.9761), (0.5322, 1.0000),
]  # fmt: skip


def _robinson(lat: float) -> tuple[float, float]:
    index = min(int(abs(lat) / 5), len(ROBINSON) - 2)
    part = abs(lat) / 5 - index
    (width1, y1), (width2, y2) = ROBINSON[index : index + 2]
    y = (y1 + (y2 - y1) * part) * 1.3523 / 0.8487
    return width1 + (width2 - width1) * part, math.copysign(y, lat)


def _equal_earth(lat: float) -> tuple[float, float]:
    a1, a2, a3, a4 = 1.340264, -0.081106, 0.000893, 0.003796
    t = math.asin(math.sqrt(3) / 2 * math.sin(math.radians(lat)))
    slope = a1 + 3 * a2 * t**2 + 7 * a3 * t**6 + 9 * a4 * t**8
    y = a1 * t + a2 * t**3 + a3 * t**7 + a4 * t**9
    # Enlarged so that the equator has the same length as in the other projections
    return math.cos(t) * a1 / slope, y * a1 * math.sqrt(3) / 2


MERCATOR = FlatProjection(_mercator, fills_canvas=True)
FLAT_PROJECTIONS = {
    "mercator": MERCATOR,
    "miller": FlatProjection(_miller),
    "robinson": FlatProjection(_robinson),
    "equal_earth": FlatProjection(_equal_earth),
}
GLOBE = "globe"
PROJECTIONS = [*FLAT_PROJECTIONS, GLOBE]
