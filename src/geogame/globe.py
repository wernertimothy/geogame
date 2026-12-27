"""The globe: countries on a sphere that can be turned. Knows nothing about pygame."""

import math

from geogame.camera import MAX_ZOOM, REVEAL_CONTEXT, REVEAL_SIZE, Camera
from geogame.projections import EAST, WEST
from geogame.regions import Region
from geogame.world import Country, Point, Ring

Vector = tuple[float, float, float]

# Sizes in radians of the details left out in the coarser versions of the borders
DETAILS = (0.008, 0.002, 0.0005)
MAX_LAT = 85.0  # how far the globe can be tilted
WORLD_CENTER = (11.0, 20.0)  # what the globe shows at first
MAX_REVEAL_ANGLE = math.radians(70)  # countries further from the center are turned to
MARGIN = 4  # pixels around the globe at zoom 1


def to_vector(lon: float, lat: float) -> Vector:
    lon, lat = math.radians(lon), math.radians(lat)
    return (
        math.cos(lat) * math.cos(lon),
        math.cos(lat) * math.sin(lon),
        math.sin(lat),
    )


def angle_between(a: Vector, b: Vector) -> float:
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
    return math.acos(min(max(dot, -1.0), 1.0))


class SphereRing:
    """A closed line on the sphere, in several levels of detail."""

    def __init__(self, degrees: list[Point], cells: list[dict]) -> None:
        points = [to_vector(lon, lat) for lon, lat in degrees]
        self.points = points
        lons, lats = zip(*degrees)
        self.center = to_vector(
            (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
        )
        self.radius = max(angle_between(self.center, p) for p in points)
        self.levels = [
            (detail, self._simplify(detail, known))
            for detail, known in zip(DETAILS, cells)
        ]

    def _simplify(self, detail: float, known: dict) -> list[Vector]:
        """Merge the points in each cell of a grid.

        The countries share the known cells, so that neighbours keep the same border.
        """
        simple = []
        for point in self.points:
            x, y, z = point
            cell = (round(x / detail), round(y / detail), round(z / detail))
            point = known.setdefault(cell, point)
            if not simple or point is not simple[-1]:
                simple.append(point)
        return simple if len(set(simple)) > 2 else self.points

    def at_scale(self, pixels: float) -> list[Vector]:
        """The simplest version that looks right at a globe radius in pixels."""
        for detail, points in self.levels:
            if detail * pixels <= 1.1:
                return points
        return self.points


class Globe:
    """Keeps the polygons of the countries as they are seen from one side.

    World coordinates have the center of the globe at (0.5, 0.5).
    """

    def __init__(
        self,
        countries: list[Country],
        degrees: list[list[list[list[Point]]]],
        home_indexes: list[int],
    ) -> None:
        """Takes the polygons of each country in degrees."""
        self.countries = countries
        cells = [{} for _ in DETAILS]
        self._shapes = {
            country: [[SphereRing(ring, cells) for ring in p] for p in polygons]
            for country, polygons in zip(countries, degrees)
        }
        self._home_indexes = dict(zip(countries, home_indexes))
        self.radius = 0.25
        self.turn(*WORLD_CENTER)

    def home(self, country: Country) -> SphereRing:
        return self._shapes[country][self._home_indexes[country]][0]

    def turn(self, lon: float, lat: float) -> None:
        """Set the place in the center. Call place() to update the countries."""
        self.lon = (lon + 180) % 360 - 180
        self.lat = min(max(lat, -MAX_LAT), MAX_LAT)
        self.front = to_vector(self.lon, self.lat)
        lon, lat = math.radians(self.lon), math.radians(self.lat)
        self._east = (-math.sin(lon), math.cos(lon))
        self._north = (
            -math.sin(lat) * math.cos(lon),
            -math.sin(lat) * math.sin(lon),
            math.cos(lat),
        )

    def turn_to(self, point: Vector) -> None:
        x, y, z = point
        self.turn(math.degrees(math.atan2(y, x)), math.degrees(math.asin(z)))

    def place_at(self, x: float, y: float) -> Vector:
        """The place seen at a position, given for a radius of 1 with y upwards."""
        z = math.sqrt(max(1 - x * x - y * y, 0.0))
        east = (*self._east, 0.0)
        return tuple(
            x * e + y * n + z * f for e, n, f in zip(east, self._north, self.front)
        )

    def position_of(self, place: Vector) -> Point | None:
        """The opposite of place_at(). None if the place is on the far side."""
        if sum(a * b for a, b in zip(place, self.front)) < 0:
            return None
        east = (*self._east, 0.0)
        return (
            sum(a * b for a, b in zip(place, east)),
            sum(a * b for a, b in zip(place, self._north)),
        )

    def turn_so_that(self, place: Vector, x: float, y: float) -> None:
        """Turn until a place is seen at a position, given as in place_at()."""
        z = math.sqrt(max(1 - x * x - y * y, 0.0))
        # Solve place[2] = y * cos(lat) + z * sin(lat). Of the two solutions, take the
        # one that needs less turning.
        tilt = math.atan2(y, z)
        angle = math.asin(min(max(place[2] / math.hypot(y, z), -1.0), 1.0))
        lat = min(
            (angle - tilt, math.pi - angle - tilt),
            key=lambda lat: abs(lat - math.radians(self.lat)),
        )
        lon = math.atan2(place[1], place[0])
        lon -= math.atan2(x, z * math.cos(lat) - y * math.sin(lat))
        self.turn(math.degrees(lon), math.degrees(lat))

    def pose(self, country: Country) -> None:
        """Turn to a country and place all of its details, but no other country."""
        outlines = [outline for outline, *_ in self._shapes[country]]
        self.turn_to(max(outlines, key=lambda ring: ring.radius).center)
        self._place_country(country, math.inf, math.pi / 2)

    def place(self, pixels: float, view_angle: float) -> None:
        """Update all countries for a globe radius in pixels.

        Leaves out what is further from the center than the view angle.
        """
        for country in self.countries:
            self._place_country(country, pixels, view_angle)

    def _place_country(
        self, country: Country, pixels: float, view_angle: float
    ) -> None:
        country.polygons = []
        country.home_part = None
        home_index = self._home_indexes[country]
        for index, polygon in enumerate(self._shapes[country]):
            rings = [self._place_ring(ring, pixels, view_angle) for ring in polygon]
            if rings[0] is None:
                continue
            country.polygons.append([ring for ring in rings if ring])
            if index == home_index:
                country.home_part = rings[0]

    def _place_ring(
        self, ring: SphereRing, pixels: float, view_angle: float
    ) -> Ring | None:
        angle = angle_between(ring.center, self.front)
        if angle - ring.radius > view_angle:
            return None
        points = ring.at_scale(pixels)
        r = self.radius
        ex, ey = (r * v for v in self._east)
        nx, ny, nz = (r * v for v in self._north)
        flat = [
            (0.5 + x * ex + y * ey, 0.5 - x * nx - y * ny - z * nz)
            for x, y, z in points
        ]
        if angle + ring.radius >= math.pi / 2:
            flat = self._hide_back(points, flat)
            if flat is None:
                return None
        return Ring.from_points(flat)

    def _hide_back(self, points: list[Vector], flat: list[Point]) -> list[Point] | None:
        """Move points on the far side to the edge, which keeps the shape closed.

        Returns None if all points are on the far side.
        """
        fx, fy, fz = self.front
        result = []
        visible = False
        for (x, y, z), point in zip(points, flat):
            if x * fx + y * fy + z * fz >= 0:
                visible = True
            else:
                dx, dy = point[0] - 0.5, point[1] - 0.5
                stretch = self.radius / (math.hypot(dx, dy) or 1.0)
                point = (0.5 + dx * stretch, 0.5 + dy * stretch)
            result.append(point)
        return result if visible else None

    def extent(self, bounds: tuple[float, float, float, float]) -> Point:
        """Half the width and height of an area in degrees, for a radius of 1."""
        west, south, east, north = bounds
        steps = [i / 20 for i in range(21)]
        lons = [west + (east - west) * t for t in steps]
        lats = [south + (north - south) * t for t in steps]
        edge = [(lon, lat) for lon in lons for lat in (south, north)]
        edge += [(lon, lat) for lon in (west, east) for lat in lats]
        width = height = 0.0
        for lon, lat in edge:
            x, y, z = to_vector(lon, lat)
            if x * self.front[0] + y * self.front[1] + z * self.front[2] < 0:
                continue
            nx, ny, nz = self._north
            width = max(width, abs(x * self._east[0] + y * self._east[1]))
            height = max(height, abs(x * nx + y * ny + z * nz))
        return width, height


class GlobeCamera(Camera):
    """Looks at the globe. Dragging turns it, and its center never moves."""

    def __init__(
        self, width: int, height: int, globe: Globe, top: int = 0, bottom: int = 0
    ) -> None:
        super().__init__(width, height, top=top, bottom=bottom)
        self.globe = globe
        globe.radius = ((height - top - bottom) / 2 - MARGIN) / width
        self._update()

    @property
    def pixels(self) -> float:
        """Radius of the globe in pixels."""
        return self.globe.radius * self.scale

    @property
    def disc(self) -> tuple[Point, float] | None:
        """Center and radius on the canvas, or None if the globe covers all of it."""
        if self._corner_distance < self.pixels:
            return None
        return self.middle, self.pixels

    @property
    def _corner_distance(self) -> float:
        x, y = self.middle
        return math.hypot(max(x, self.width - x), max(y, self.height - y)) + 2

    @property
    def state(self) -> tuple[float, float, float]:
        return self.zoom, self.globe.lon, self.globe.lat

    @state.setter
    def state(self, state: tuple[float, float, float]) -> None:
        self.zoom, lon, lat = state
        self.globe.turn(lon, lat)
        self._update()

    @property
    def place(self) -> tuple[float, float, float]:
        return self.globe.lon, self.globe.lat, self.pixels

    def go_to(self, place: tuple[float, float, float]) -> None:
        lon, lat, pixels = place
        zoom = pixels / (self.globe.radius * self.width)
        self.state = (min(max(zoom, 1.0), MAX_ZOOM), lon, lat)

    def _update(self) -> None:
        self.x = 0.5 - self.middle[0] / self.scale
        self.y = 0.5 - self.middle[1] / self.scale
        self.globe.place(
            self.pixels, math.asin(min(self._corner_distance / self.pixels, 1.0))
        )

    def anchor(self, pos: Point) -> Vector:
        x, y = self.middle
        return self.globe.place_at(
            (pos[0] - x) / self.pixels, (y - pos[1]) / self.pixels
        )

    def locate(self, anchor: Vector) -> tuple[int, int] | None:
        position = self.globe.position_of(anchor)
        if position is None:
            return None
        x, y = self.middle
        return (
            round(x + position[0] * self.pixels),
            round(y - position[1] * self.pixels),
        )

    def drag(self, dx: float, dy: float) -> None:
        lat = self.globe.lat
        # Meridians are closer together near the poles.
        lon_step = dx / self.pixels / max(math.cos(math.radians(lat)), 0.2)
        self.globe.turn(
            self.globe.lon - math.degrees(lon_step),
            lat + math.degrees(dy / self.pixels),
        )
        self._update()

    def zoom_at(self, pos: Point, factor: float) -> None:
        dx, dy = pos[0] - self.middle[0], self.middle[1] - pos[1]
        old_pixels = self.pixels
        self.zoom = min(max(self.zoom * factor, 1.0), MAX_ZOOM)
        # Next to the globe there is no place to keep.
        if math.hypot(dx, dy) < min(old_pixels, self.pixels):
            place = self.globe.place_at(dx / old_pixels, dy / old_pixels)
            self.globe.turn_so_that(place, dx / self.pixels, dy / self.pixels)
        self._update()

    def _fit(self, half_width: float, half_height: float) -> None:
        """Zoom so that a part of the globe fits, given for a radius of 1."""
        free_height = self.height - self.top - self.bottom
        pixels = min(self.width / 2 / half_width, free_height / 2 / half_height)
        self.zoom = min(
            max(pixels / (self.globe.radius * self.width), 1.0), MAX_ZOOM
        )
        self._update()

    def focus(self, region: Region) -> None:
        if region.bounds is None:
            self.state = (1.0, *WORLD_CENTER)
            return
        west, south, east, north = region.bounds
        self.globe.turn((west + east) / 2, (south + north) / 2)
        self._fit(*self.globe.extent(region.bounds))

    def reveal(self, country: Country) -> None:
        home = self.globe.home(country)
        if (
            country.home_part
            and angle_between(home.center, self.globe.front) < MAX_REVEAL_ANGLE
            and self.shows(country.home_part)
        ):
            return
        context = math.radians(EAST - WEST) * REVEAL_CONTEXT / 2
        self.globe.turn_to(home.center)
        half = math.sin(min(max(home.radius * 2, context), math.pi / 2))
        self._fit(half, half)
