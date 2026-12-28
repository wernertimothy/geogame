"""What the animals that now and then come up in the open sea share."""

import random

import pygame

from geogame.drawing import SEA, Color
from geogame.map_view import MapView

FOAM = (244, 250, 248)
FRAME = 50  # milliseconds, slow enough to look like an old game
RETRY_PAUSE = 1000  # milliseconds until looking again for free sea


def make_sprite(rows: str, colors: dict[str, Color]) -> pygame.Surface:
    lines = rows.split()
    sprite = pygame.Surface((len(lines[0]), len(lines)), pygame.SRCALPHA)
    for y, line in enumerate(lines):
        for x, letter in enumerate(line):
            if letter in colors:
                sprite.set_at((x, y), colors[letter])
    return sprite


def progress(time: int, start: int, end: int) -> float:
    """How much of a phase is over, from 0 to 1, with a soft start and end."""
    part = min(max((time - start) / (end - start), 0.0), 1.0)
    return part * part * (3 - 2 * part)


class Animal:
    size: tuple[int, int]  # the free sea it needs
    water: int  # height of the water line in there
    end: int  # milliseconds the animation takes
    first_pause: int  # milliseconds until the first visit
    pauses: tuple[int, int]  # shortest and longest time between two visits

    def __init__(self, map_view: MapView) -> None:
        self.map = map_view
        self.center = (self.size[0] // 2, self.water)  # stays at its place on the map
        self.anchor = None  # its place on the map, None while it is away
        self.projection = map_view.projection  # the one the anchor belongs to
        self.flipped = False
        self.started_at = 0
        self.frame = 0
        self.next_visit = pygame.time.get_ticks() + self.first_pause

    @property
    def area(self) -> pygame.Rect | None:
        """What it takes up on the canvas now, None if it can't be seen."""
        if self.anchor is None or self.map.projection != self.projection:
            return None
        center = self.map.camera.locate(self.anchor)
        if center is None:
            return None
        pos = (center[0] - self.center[0], center[1] - self.center[1])
        return pygame.Rect(pos, self.size)

    def update(self, avoid: list[pygame.Rect]) -> bool:
        """Called every frame. Returns whether to redraw.

        The animal doesn't come up in the areas to avoid.
        """
        now = pygame.time.get_ticks()
        if self.anchor is None:
            if now < self.next_visit:
                return False
            pos = self.map.find_sea(self.size, avoid)
            if pos is None:
                self.next_visit = now + RETRY_PAUSE
                return False
            center = (pos[0] + self.center[0], pos[1] + self.center[1])
            self.anchor = self.map.camera.anchor(center)
            self.projection = self.map.projection
            self.flipped = random.random() < 0.5
            self.started_at = now
            self.frame = 0
            return True
        if now - self.started_at >= self.end or self.map.projection != self.projection:
            self._leave(now)
            return True
        frame = (now - self.started_at) // FRAME
        changed = frame != self.frame
        self.frame = frame
        return changed

    def _leave(self, now: int) -> None:
        self.anchor = None
        self.next_visit = now + random.randint(*self.pauses)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw it on the map, before anything that covers the map."""
        area = self.area
        if area is None:
            return
        visible = area.clip(surface.get_rect())
        if not visible:
            return
        picture = self.picture(self.frame * FRAME)
        picture = pygame.transform.flip(picture, self.flipped, False)
        # It keeps its size, so after zooming out there may be land next to it.
        # Leaving out what isn't above the sea puts the animal behind the coast.
        land = pygame.mask.from_threshold(surface.subsurface(visible), SEA, (1, 1, 1))
        land.invert()
        part = picture.subsurface(visible.move(-area.x, -area.y))
        land.to_surface(part, setcolor=(0, 0, 0, 0), unsetcolor=None)
        surface.blit(part, visible)

    def picture(self, time: int) -> pygame.Surface:
        """The animal, looking to the left, at a time of the animation."""
        raise NotImplementedError
