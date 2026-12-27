"""The visible part of the world map. Knows nothing about pygame."""

import math

from geogame.projections import EAST, WEST, FlatProjection
from geogame.regions import Region
from geogame.world import Box, Country, Point, Ring

MAX_ZOOM = 128.0
REVEAL_SIZE = 6  # countries smaller than this many pixels are zoomed in on
REVEAL_CONTEXT = 0.12  # part of the world's width to show around them


class Camera:
    """Converts between world coordinates and canvas pixels.

    At zoom 1 the world is exactly as wide as the canvas. With a projection, the
    camera stays on its map and has a maximum zoom. Without one it is free.
    """

    # Where the globe is on the canvas, None if there is none or it covers everything
    disc: tuple[Point, float] | None = None

    def __init__(
        self,
        width: int,
        height: int,
        projection: FlatProjection | None = None,
        top: int = 0,
        bottom: int = 0,
    ) -> None:
        self.projection = projection
        # Pixels covered at the top and bottom
        self.top = top
        self.bottom = bottom
        self.width = width
        self.height = height
        self.zoom = 1.0
        # World coordinates of the canvas' top left corner
        self.x = 0.0
        self.y = 0.0

    @property
    def state(self) -> tuple[float, float, float]:
        """What the camera shows, to come back to it later."""
        return self.zoom, self.x, self.y

    @state.setter
    def state(self, state: tuple[float, float, float]) -> None:
        self.zoom, self.x, self.y = state

    @property
    def middle(self) -> Point:
        """The center of the part of the canvas that isn't covered."""
        return self.width / 2, self.top + (self.height - self.top - self.bottom) / 2

    @property
    def place(self) -> tuple[float, float, float]:
        """The place in the middle in degrees, and the pixels per radian there.

        Unlike the state, it means the same in every projection.
        """
        lon, lat = self.projection.unproject(*self.to_world(self.middle))
        stretch = self.projection.stretch(lat)
        return lon, lat, self.scale / math.radians(EAST - WEST) * stretch

    def go_to(self, place: tuple[float, float, float]) -> None:
        """Show a place from any projection, as far as the map allows."""
        lon, lat, pixels = place
        lon = (lon - WEST) % 360 + WEST
        zoom = pixels / self.projection.stretch(lat) * math.radians(EAST - WEST)
        self.zoom = min(max(zoom / self.width, 1.0), MAX_ZOOM)
        x, y = self.projection.project(lon, lat)
        self.x = x - self.middle[0] / self.scale
        self.y = y - self.middle[1] / self.scale
        self._clamp()

    @property
    def scale(self) -> float:
        """Canvas pixels per world unit."""
        return self.width * self.zoom

    @property
    def offset(self) -> tuple[int, int]:
        """Top left corner in pixels, whole so that borders don't jitter in a drag."""
        return round(self.x * self.scale), round(self.y * self.scale)

    def to_world(self, pos: Point) -> Point:
        return self.x + pos[0] / self.scale, self.y + pos[1] / self.scale

    def anchor(self, pos: Point) -> tuple[float, ...]:
        """The place at a position, to find it again after the map has moved."""
        return self.to_world(pos)

    def locate(self, anchor: tuple[float, ...]) -> tuple[int, int] | None:
        """Where an anchor is on the canvas now, or None if it is on the far side."""
        x, y = anchor
        offset_x, offset_y = self.offset
        return round(x * self.scale) - offset_x, round(y * self.scale) - offset_y

    def drag(self, dx: float, dy: float) -> None:
        """Move the map by the given number of pixels."""
        self.x -= dx / self.scale
        self.y -= dy / self.scale
        self._clamp()

    def zoom_at(self, pos: Point, factor: float) -> None:
        """Zoom while keeping the place under pos where it is."""
        world_x, world_y = self.to_world(pos)
        self.zoom = min(max(self.zoom * factor, 1.0), MAX_ZOOM)
        self.x = world_x - pos[0] / self.scale
        self.y = world_y - pos[1] / self.scale
        self._clamp()

    def show(self, box: Box | None, top: int = 0, bottom: int = 0) -> None:
        """Fit a box on the canvas, or the whole map if it is None.

        The box stays clear of the given number of pixels at the top and bottom.
        """
        if box is None:
            self.zoom, self.x, self.y = 1.0, 0.0, 0.0
            self._clamp()
            return
        box_left, box_top, box_right, box_bottom = box
        free_height = self.height - top - bottom
        self.zoom = min(
            1 / (box_right - box_left),
            free_height / self.width / (box_bottom - box_top),
        )
        if self.projection:
            self.zoom = min(max(self.zoom, 1.0), MAX_ZOOM)
        self.x = (box_left + box_right - self.width / self.scale) / 2
        self.y = (box_top + box_bottom) / 2 - (top + free_height / 2) / self.scale
        self._clamp()

    def _clamp(self) -> None:
        """Keep the view on the map."""
        if not self.projection:
            return
        self.x = min(max(self.x, 0.0), 1.0 - 1.0 / self.zoom)
        canvas_height = self.height / self.width
        if self.projection.fills_canvas:
            first, last = 0.0, canvas_height - canvas_height / self.zoom
        else:
            # The edges of the map may move up to the covered parts of the canvas.
            first = -self.top / self.scale
            last = self.projection.height + self.bottom / self.scale
            last -= canvas_height / self.zoom
        if first > last:
            self.y = (first + last) / 2  # there is room for the whole map
        else:
            self.y = min(max(self.y, first), last)

    def focus(self, region: Region) -> None:
        """Show a region."""
        self.show(region.box(self.projection), self.top, self.bottom)

    def shows(self, part: Ring) -> bool:
        """Whether a shape is on the free part of the canvas and large enough to see."""
        x, y = part.center
        left, top = self.to_world((0, self.top))
        right, bottom = self.to_world((self.width, self.height - self.bottom))
        size = max(part.right - part.left, part.bottom - part.top)
        on_screen = left < x < right and top < y < bottom
        return on_screen and size * self.scale >= REVEAL_SIZE

    def reveal(self, country: Country) -> None:
        """Move to a country if it is off screen or too small to see."""
        part = country.home_part
        if self.shows(part):
            return
        x, y = part.center
        size = max(part.right - part.left, part.bottom - part.top)
        half = max(size, REVEAL_CONTEXT / 2)
        self.show((x - half, y - half, x + half, y + half), self.top, self.bottom)
