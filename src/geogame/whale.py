"""A whale that now and then comes up in the open sea."""

import math
import random

import pygame

from geogame.drawing import SEA
from geogame.map_view import MapView

COLORS = {
    "o": (70, 92, 112),  # outline
    "b": (108, 138, 158),  # body
    "l": (222, 228, 220),  # belly
}
FOAM = (244, 250, 248)

BODY = """
........ooooooooo...........
.....ooobbbbbbbbbooo........
...oobbbbbbbbbbbbbbboo......
..obbbbbbbbbbbbbbbbbbboo....
.obbbbbbbbbbbbbbbbbbbbbbo...
.obbbbbbbbbbbbbbbbbbbbbbboo.
obbbbbobbbbbbbbbbbbbbbbbbbbo
obbbbbbbbbbbbbbbbbbbbbbbbbbo
ooooobbbbbbbbbbbbbbbbbbbbbbo
olllloobbbbbbbbbbbbbbbbbbbo.
.ollllloobbbbbbbbbbbbbbboo..
..oolllllooobbbbbbbbbooo....
....ooolllllllllloooo.......
"""
FIN = """
.ooo.........ooo.
obbboo.....oobbbo
obbbbboo.oobbbbbo
.obbbbbbobbbbbbo.
..oobbbbbbbbboo..
....oobbbbboo....
......obbbo......
......obbbo......
......obbbo......
.....obbbbbo.....
.....obbbbbo.....
....obbbbbbbo....
"""

SIZE = (48, 40)  # the free sea it needs
WATER = 35  # height of the water line in there
CENTER = (SIZE[0] // 2, WATER)  # the point that stays at its place on the map
BODY_LEFT = 8
BODY_TOP = WATER - 10  # when it is up
BLOWHOLE = (BODY_LEFT + 11, BODY_TOP)
FIN_LEFT = 24

# Milliseconds from the start of the animation
UP = 900
BLOW = (1100, 2500)  # start and end of the water leaving the blowhole
DIVE = (3300, 4500)
FIN_UP = (4100, 4700)
FIN_DOWN = (5300, 6000)
END = 6500

FRAME = 50  # milliseconds, slow enough to look like an old game
DROP_TIME = 700  # milliseconds a drop of water is in the air
DROP_INTERVAL = 25
FIRST_PAUSE = 1500
PAUSES = (6000, 14000)  # shortest and longest time between two visits


def make_sprite(rows: str) -> pygame.Surface:
    lines = rows.split()
    sprite = pygame.Surface((len(lines[0]), len(lines)), pygame.SRCALPHA)
    for y, line in enumerate(lines):
        for x, letter in enumerate(line):
            if letter in COLORS:
                sprite.set_at((x, y), COLORS[letter])
    return sprite


def progress(time: int, start: int, end: int) -> float:
    """How much of a phase is over, from 0 to 1, with a soft start and end."""
    part = min(max((time - start) / (end - start), 0.0), 1.0)
    return part * part * (3 - 2 * part)


class Whale:
    def __init__(self, map_view: MapView) -> None:
        self.map = map_view
        self.body = make_sprite(BODY)
        self.fin = make_sprite(FIN)
        self.anchor = None  # its place on the map, None while it is away
        self.projection = map_view.projection  # the one the anchor belongs to
        self.flipped = False
        self.started_at = 0
        self.frame = 0
        self.next_visit = pygame.time.get_ticks() + FIRST_PAUSE

    def update(self, avoid: pygame.Rect | None = None) -> bool:
        """Called every frame. Returns whether to redraw.

        The whale doesn't come up in the area to avoid.
        """
        now = pygame.time.get_ticks()
        if self.anchor is None:
            if now < self.next_visit:
                return False
            pos = self.map.find_sea(SIZE, avoid)
            if pos is None:
                self._leave(now)
                return False
            center = (pos[0] + CENTER[0], pos[1] + CENTER[1])
            self.anchor = self.map.camera.anchor(center)
            self.projection = self.map.projection
            self.flipped = random.random() < 0.5
            self.started_at = now
            self.frame = 0
            return True
        if now - self.started_at >= END or self.map.projection != self.projection:
            self._leave(now)
            return True
        frame = (now - self.started_at) // FRAME
        changed = frame != self.frame
        self.frame = frame
        return changed

    def _leave(self, now: int) -> None:
        self.anchor = None
        self.next_visit = now + random.randint(*PAUSES)

    def draw(self, surface: pygame.Surface) -> None:
        """Draw it on the map, before anything that covers the map."""
        if self.anchor is None or self.map.projection != self.projection:
            return
        center = self.map.camera.locate(self.anchor)
        if center is None:
            return
        picture = self.picture(self.frame * FRAME)
        picture = pygame.transform.flip(picture, self.flipped, False)
        pos = (center[0] - CENTER[0], center[1] - CENTER[1])
        visible = picture.get_rect(topleft=pos).clip(surface.get_rect())
        if not visible:
            return
        # It keeps its size, so after zooming out there may be land next to it.
        # Leaving out what isn't above the sea puts the whale behind the coast.
        land = pygame.mask.from_threshold(surface.subsurface(visible), SEA, (1, 1, 1))
        land.invert()
        part = picture.subsurface(visible.move(-pos[0], -pos[1]))
        land.to_surface(part, setcolor=(0, 0, 0, 0), unsetcolor=None)
        surface.blit(part, visible)

    def picture(self, time: int) -> pygame.Surface:
        """The whale, looking to the left, at a time of the animation."""
        picture = pygame.Surface(SIZE, pygame.SRCALPHA)
        picture.set_clip((0, 0, SIZE[0], WATER))  # hide what is under water
        if time < DIVE[1]:
            self._draw_body(picture, time)
        if FIN_UP[0] <= time < FIN_DOWN[1]:
            height = progress(time, *FIN_UP) - progress(time, *FIN_DOWN)
            top = WATER - round(height * self.fin.get_height())
            picture.blit(self.fin, (FIN_LEFT, top))
        self._draw_spout(picture, time)
        picture.set_clip(None)
        self._draw_waves(picture, time)
        return picture

    def _draw_body(self, picture: pygame.Surface, time: int) -> None:
        dive = progress(time, *DIVE)
        depth = (1 - progress(time, 0, UP)) * 11 + dive * 22
        if UP <= time < DIVE[0]:
            depth += time // 400 % 2  # bob on the waves
        # Dives head first
        body = pygame.transform.rotate(self.body, round(dive * 6) * 5)
        center = self.body.get_rect(topleft=(BODY_LEFT, BODY_TOP + round(depth))).center
        picture.blit(body, body.get_rect(center=center))

    def _draw_spout(self, picture: pygame.Surface, time: int) -> None:
        """Drops that fly up from the blowhole and fall to both sides."""
        for index, start in enumerate(range(*BLOW, DROP_INTERVAL)):
            age = (time - start) / DROP_TIME
            if not 0 <= age < 1:
                continue
            side = (index * 5 % 11 - 5) / 5  # spreads the drops evenly
            x = BLOWHOLE[0] + side * 9 * age
            y = BLOWHOLE[1] - 84 * age * (1 - age) * (1 - abs(side) * 0.2)
            size = 2 if index % 3 else 1
            picture.fill(FOAM, (round(x), round(y), size, size))

    def _draw_waves(self, picture: pygame.Surface, time: int) -> None:
        """Foam where the whale breaks through the water."""
        if time < DIVE[1]:
            left, right = BODY_LEFT, BODY_LEFT + self.body.get_width()
        else:
            left, right = FIN_LEFT + 3, FIN_LEFT + self.fin.get_width() - 3
        # Grows at the start and fades to nothing at the end
        size = progress(time, 0, UP / 2) - progress(time, FIN_DOWN[1] - 200, END)
        middle = (left + right) / 2
        half = ((right - left) / 2 + 2) * size
        shift = time // 200
        for x in range(math.ceil(middle - half), math.floor(middle + half)):
            if (x + shift) % 6 < 4:
                picture.set_at((x, WATER + (x + shift) // 6 % 2), FOAM)
            if (x - shift) % 9 < 3 and abs(x - middle) < half - 4:
                picture.set_at((x, WATER + 3), FOAM)
