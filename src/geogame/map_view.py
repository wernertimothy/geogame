"""The interactive map: zooming, dragging, hovering and clicking."""

import math
import random
from dataclasses import dataclass

import pygame

from geogame.atlas import open_map
from geogame.drawing import (
    SEA,
    STYLE_HOVER,
    Style,
    draw_country,
    draw_map,
    draw_marker,
)
from geogame.regions import WORLD, Region
from geogame.world import Country, find_country

ZOOM_STEP = 1.15  # per mouse wheel notch
DRAG_THRESHOLD = 3  # pixels the mouse may move before a click becomes a drag
CLICK_TOLERANCE = 3  # pixels a click may miss a country by


@dataclass(frozen=True)
class View:
    """What the map shows, to come back to it even in another projection."""

    projection: str
    state: tuple[float, float, float]  # of the camera, only for the same projection
    # For other projections. None if the map shows its region and wasn't moved.
    place: tuple[float, float, float] | None


class MapView:
    def __init__(
        self, size: tuple[int, int], projection: str, top: int, bottom: int
    ) -> None:
        # Pixels covered by the button bar and by the text of the games
        self.top = top
        self.bottom = bottom
        self.hovered: Country | None = None
        self._map = pygame.Surface(size)
        self._map_state = None  # what the cached map shows
        self._press_pos = None  # where the button went down, None while it is up
        self._drag_pos = None  # last mouse position in a drag, None if not dragging
        # Whether countries outside the region are greyed out and can't be picked
        self.limited = False
        # The region being played. If it is a continent, only that one is active,
        # wherever the map is moved.
        self.scope = WORLD
        self._open(projection)
        self.focus(WORLD)

    def _open(self, projection: str) -> None:
        self.projection = projection
        self.countries, self.camera = open_map(
            projection, self._map.get_size(), self.top, self.bottom
        )
        self._map_state = None

    def set_projection(self, name: str) -> None:
        """Change the projection but keep showing the same place."""
        view = self.view
        self.release()
        self._open(name)
        self.view = view

    @property
    def view(self) -> View:
        state = self.camera.state
        moved = (self.projection, state) != self._focused
        return View(self.projection, state, self.camera.place if moved else None)

    @view.setter
    def view(self, view: View) -> None:
        if view.projection == self.projection:
            self.camera.state = view.state
        elif view.place:
            self.camera.go_to(view.place)
        else:
            self.focus(self.region)

    def focus(self, region: Region) -> None:
        """Move the map to a region."""
        self.region = region
        self.release()
        self.camera.focus(region)
        self._focused = (self.projection, self.camera.state)

    @property
    def active_region(self) -> Region:
        """The region whose countries can be picked. The others are greyed out."""
        if not self.limited:
            return WORLD
        return self.region if self.scope is WORLD else self.scope

    @property
    def pickable(self) -> list[Country]:
        return [c for c in self.countries if self.active_region.contains(c)]

    def release(self) -> None:
        """Forget a click or drag in progress."""
        self._press_pos = self._drag_pos = None
        self.hovered = None

    @property
    def tolerance(self) -> float:
        return CLICK_TOLERANCE / self.camera.scale

    def country_at(self, pos: tuple[int, int]) -> Country | None:
        return find_country(self.pickable, self.camera.to_world(pos), self.tolerance)

    def is_hit(self, pos: tuple[int, int], target: Country) -> bool:
        """Whether a click counts for the target, even if a tiny neighbour is near."""
        if not self.active_region.contains(target):
            return False  # greyed out
        point = self.camera.to_world(pos)
        return (
            target.contains(point)
            or self.country_at(pos) is target
            or (
                target.is_tiny(self.tolerance)
                and target.distance(point, self.tolerance) <= self.tolerance
            )
        )

    def handle(self, event: pygame.Event) -> tuple[int, int] | None:
        """Zoom and drag. Returns the position if the event completes a click."""
        if event.type == pygame.MOUSEWHEEL:
            self.camera.zoom_at(pygame.mouse.get_pos(), ZOOM_STEP**event.precise_y)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._press_pos = event.pos
        elif event.type == pygame.MOUSEMOTION and self._press_pos is not None:
            if self._drag_pos is None:
                if math.dist(event.pos, self._press_pos) <= DRAG_THRESHOLD:
                    return None
                self._drag_pos = self._press_pos
            dx = event.pos[0] - self._drag_pos[0]
            dy = event.pos[1] - self._drag_pos[1]
            self.camera.drag(dx, dy)
            self._drag_pos = event.pos
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            clicked = self._press_pos if self._drag_pos is None else None
            self._press_pos = self._drag_pos = None
            return clicked
        return None

    def update_hover(self, enabled: bool) -> None:
        if enabled and self._drag_pos is None and pygame.mouse.get_focused():
            self.hovered = self.country_at(pygame.mouse.get_pos())
        else:
            self.hovered = None

    @property
    def state(self) -> tuple:
        """Changes whenever the map has to be drawn anew."""
        return self.projection, self.camera.state, self.active_region

    def find_sea(
        self, size: tuple[int, int], avoid: pygame.Rect | None = None
    ) -> tuple[int, int] | None:
        """A random place for something of a size in the open sea, if there is any."""
        if self._map_state != self.state:
            return None  # not drawn yet
        width, height = self._map.get_size()
        land = pygame.mask.from_threshold(self._map, SEA, (1, 1, 1))
        land.invert()
        if avoid:
            land.draw(pygame.Mask(avoid.size, fill=True), avoid.topleft)
        area = pygame.Mask(size, fill=True)
        for _ in range(300):
            x = random.randint(0, width - size[0])
            y = random.randint(self.top, height - self.bottom - size[1])
            if not land.overlap(area, (x, y)):
                return x, y
        return None

    def draw(
        self, surface: pygame.Surface, highlights: list[tuple[Country, Style]]
    ) -> None:
        """Draw the map with some countries highlighted, plus the hovered one."""
        if self.state != self._map_state:
            draw_map(self._map, self.countries, self.camera, self.active_region)
            self._map_state = self.state
        surface.blit(self._map, (0, 0))

        styles = list(highlights)
        if self.hovered and all(self.hovered is not c for c, _ in highlights):
            styles.append((self.hovered, STYLE_HOVER))
        # Larger first, so that a country inside another one's hole stays visible
        for country, style in sorted(styles, key=lambda s: s[0].size, reverse=True):
            draw_country(surface, country, self.camera, style)
        for country, (_, border_color) in highlights:
            if country.home_part:
                draw_marker(surface, country.home_part, self.camera, border_color)
