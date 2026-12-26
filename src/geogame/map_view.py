"""The interactive map: zooming, dragging, hovering and clicking."""

import math

import pygame

from geogame.camera import Camera
from geogame.drawing import STYLE_HOVER, Style, draw_country, draw_map, draw_marker
from geogame.regions import WORLD, Region, home_region
from geogame.world import Country, find_country

ZOOM_STEP = 1.15  # per mouse wheel notch
DRAG_THRESHOLD = 3  # pixels the mouse may move before a click becomes a drag
CLICK_TOLERANCE = 3  # pixels a click may miss a country by
REVEAL_SIZE = 6  # countries smaller than this many pixels are zoomed in on
REVEAL_CONTEXT = 0.12  # part of the world's width to show around them


class MapView:
    def __init__(
        self, size: tuple[int, int], countries: list[Country], top: int, bottom: int
    ) -> None:
        self.countries = countries
        # Pixels covered by the button bar and by the text of the games
        self.top = top
        self.bottom = bottom
        self.camera = Camera(*size)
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
        self.focus(WORLD)

    def focus(self, region: Region) -> None:
        """Move the map to a region."""
        self.region = region
        self.release()
        self.camera.show(region.box, self.top, self.bottom)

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

    def reveal(self, country: Country) -> None:
        """Move to a country if it is off screen or too small to see."""
        part = country.main_part(home_region(country).box)
        x, y = part.center
        left, top = self.camera.to_world((0, self.top))
        right, bottom = self.camera.to_world(
            (self.camera.width, self.camera.height - self.bottom)
        )
        size = max(part.right - part.left, part.bottom - part.top)
        on_screen = left < x < right and top < y < bottom
        if on_screen and size * self.camera.scale >= REVEAL_SIZE:
            return
        half = max(size, REVEAL_CONTEXT / 2)
        self.camera.show(
            (x - half, y - half, x + half, y + half), self.top, self.bottom
        )

    def draw(
        self, surface: pygame.Surface, highlights: list[tuple[Country, Style]]
    ) -> None:
        """Draw the map with some countries highlighted, plus the hovered one."""
        state = (self.camera.zoom, self.camera.offset, self.active_region)
        if state != self._map_state:
            draw_map(self._map, self.countries, self.camera, self.active_region)
            self._map_state = state
        surface.blit(self._map, (0, 0))

        styles = list(highlights)
        if self.hovered and all(self.hovered is not c for c, _ in highlights):
            styles.append((self.hovered, STYLE_HOVER))
        # Larger first, so that a country inside another one's hole stays visible
        for country, style in sorted(styles, key=lambda s: s[0].size, reverse=True):
            draw_country(surface, country, self.camera, style)
        for country, (_, border_color) in highlights:
            part = country.main_part(home_region(country).box)
            draw_marker(surface, part, self.camera, border_color)
