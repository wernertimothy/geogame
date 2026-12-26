"""Country data and map projection. Knows nothing about pygame."""

import json
import math
from dataclasses import dataclass
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "countries.json"

# Edges of the map in degrees. The sides lie in the Bering Strait. The map is a bit
# wider than 360° so that no island is cut. Longitudes run past 180 in the east.
WEST = -169.3
EAST = 191.7
NORTH = 84.0

Point = tuple[float, float]
Box = tuple[float, float, float, float]  # left, top, right, bottom


@dataclass(frozen=True)
class Ring:
    """A closed line in world coordinates with its bounding box."""

    points: list[Point]
    left: float
    top: float
    right: float
    bottom: float

    @classmethod
    def from_points(cls, points: list[Point]) -> "Ring":
        xs = [x for x, _ in points]
        ys = [y for _, y in points]
        return cls(points, min(xs), min(ys), max(xs), max(ys))

    @property
    def center(self) -> Point:
        return (self.left + self.right) / 2, (self.top + self.bottom) / 2

    @property
    def area(self) -> float:
        """Area of the bounding box, for rough comparisons."""
        return (self.right - self.left) * (self.bottom - self.top)

    def near(self, point: Point, margin: float = 0.0) -> bool:
        """Whether the point is in the bounding box, widened by the margin."""
        x, y = point
        return (
            self.left - margin <= x <= self.right + margin
            and self.top - margin <= y <= self.bottom + margin
        )

    def contains(self, point: Point) -> bool:
        if not self.near(point):
            return False
        # Count how many edges a ray to the right crosses: odd means inside.
        x, y = point
        inside = False
        x1, y1 = self.points[-1]
        for x2, y2 in self.points:
            if (y1 > y) != (y2 > y) and x < x1 + (x2 - x1) * (y - y1) / (y2 - y1):
                inside = not inside
            x1, y1 = x2, y2
        return inside

    def distance(self, point: Point) -> float:
        """Distance from the point to the nearest edge."""
        x, y = point
        nearest = math.inf
        x1, y1 = self.points[-1]
        for x2, y2 in self.points:
            dx, dy = x2 - x1, y2 - y1
            length_squared = dx * dx + dy * dy
            t = 0.0
            if length_squared:
                t = min(max(((x - x1) * dx + (y - y1) * dy) / length_squared, 0.0), 1.0)
            nearest = min(nearest, math.hypot(x1 + t * dx - x, y1 + t * dy - y))
            x1, y1 = x2, y2
        return nearest


@dataclass(frozen=True)
class Country:
    id: str
    names: dict[str, str]  # by language code
    continent: str
    quiz: bool  # False for territories that are drawn but never asked
    # Each polygon is a list of rings: the outline first, then any holes.
    polygons: list[list[Ring]]

    def contains(self, point: Point) -> bool:
        return any(
            outline.contains(point) and not any(hole.contains(point) for hole in holes)
            for outline, *holes in self.polygons
        )

    def distance(self, point: Point, limit: float) -> float:
        """Distance to the nearest border, or infinity if it is beyond the limit."""
        distances = [
            outline.distance(point)
            for outline, *_ in self.polygons
            if outline.near(point, limit)
        ]
        nearest = min(distances, default=math.inf)
        return nearest if nearest <= limit else math.inf

    @property
    def size(self) -> float:
        """Bounding box area of the largest part, for rough comparisons."""
        return self.main_part().area

    def main_part(self, box: Box | None = None) -> Ring:
        """The largest part, if possible one that lies in the box."""
        parts = [outline for outline, *_ in self.polygons]
        if box:
            left, top, right, bottom = box
            inside = [
                part
                for part in parts
                if left <= part.center[0] <= right and top <= part.center[1] <= bottom
            ]
            parts = inside or parts
        return max(parts, key=lambda part: part.area)

    def core_box(self) -> Box:
        """A box around the main part and what belongs to its shape.

        Leaves out remote territories, which would shrink the rest to a dot.
        """
        main = self.main_part()
        left, top, right, bottom = main.left, main.top, main.right, main.bottom
        parts = [outline for outline, *_ in self.polygons]
        added = True
        while added:
            added = False
            size = max(right - left, bottom - top)
            for part in parts:
                gap = max(
                    left - part.right, part.left - right,
                    top - part.bottom, part.top - bottom,
                )  # fmt: skip
                # Large parts may be further away than small ones.
                reach = 0.65 if part.area > main.area * 0.05 else 0.3
                if gap <= size * reach:
                    left, right = min(left, part.left), max(right, part.right)
                    top, bottom = min(top, part.top), max(bottom, part.bottom)
                    parts.remove(part)
                    added = True
                    break
        return left, top, right, bottom

    def is_tiny(self, size: float) -> bool:
        """Whether every part of the country is smaller than size."""
        return all(
            max(outline.right - outline.left, outline.bottom - outline.top) < size
            for outline, *_ in self.polygons
        )


def _mercator(lat: float) -> float:
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)) / math.radians(
        EAST - WEST
    )


def project(lon: float, lat: float) -> Point:
    """Convert degrees to world coordinates.

    x runs from 0 (WEST) to 1 (EAST). y uses the same scale, is 0 at NORTH
    and grows southwards.
    """
    return (lon - WEST) / (EAST - WEST), _mercator(NORTH) - _mercator(lat)


def load_countries() -> list[Country]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return [
        Country(
            id=entry["id"],
            names=entry["names"],
            continent=entry["continent"],
            quiz=entry["quiz"],
            polygons=[
                [
                    Ring.from_points([project(lon, lat) for lon, lat in ring])
                    for ring in polygon
                ]
                for polygon in entry["polygons"]
            ],
        )
        for entry in raw
    ]


def find_country(
    countries: list[Country], point: Point, tolerance: float
) -> Country | None:
    """Return the country at a point, forgiving misses up to the tolerance.

    Tiny countries win over a larger one around or next to them, because they
    are nearly impossible to hit exactly.
    """
    exact = next((c for c in countries if c.contains(point)), None)
    if exact and exact.is_tiny(tolerance):
        return exact

    candidates = countries
    if exact:
        candidates = [c for c in countries if c.is_tiny(tolerance)]
    nearest = min(candidates, key=lambda c: c.distance(point, tolerance), default=None)
    if nearest and nearest.distance(point, tolerance) <= tolerance:
        return nearest
    return exact
