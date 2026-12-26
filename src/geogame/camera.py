"""The visible part of the world map. Knows nothing about pygame."""

from geogame.world import Box, Point

MAX_ZOOM = 128.0


class Camera:
    """Converts between world coordinates and canvas pixels.

    At zoom 1 the world is exactly as wide as the canvas. A bounded camera never
    shows anything beyond the map and has a maximum zoom.
    """

    def __init__(self, width: int, height: int, bounded: bool = True) -> None:
        self.bounded = bounded
        self.width = width
        self.height = height
        self.zoom = 1.0
        # World coordinates of the canvas' top left corner
        self.x = 0.0
        self.y = 0.0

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
            return
        box_left, box_top, box_right, box_bottom = box
        free_height = self.height - top - bottom
        self.zoom = min(
            1 / (box_right - box_left),
            free_height / self.width / (box_bottom - box_top),
        )
        if self.bounded:
            self.zoom = min(max(self.zoom, 1.0), MAX_ZOOM)
        self.x = (box_left + box_right - self.width / self.scale) / 2
        self.y = (box_top + box_bottom) / 2 - (top + free_height / 2) / self.scale
        self._clamp()

    def _clamp(self) -> None:
        """Keep the view inside the area that is visible at zoom 1."""
        if not self.bounded:
            return
        self.x = min(max(self.x, 0.0), 1.0 - 1.0 / self.zoom)
        max_y = self.height / self.width
        self.y = min(max(self.y, 0.0), max_y - max_y / self.zoom)
