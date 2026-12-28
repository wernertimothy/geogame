"""A herd of dolphins that now and then leaps through the open sea."""

import math

import pygame

from geogame.animal import FOAM, Animal, make_sprite
from geogame.map_view import MapView

COLORS = {
    "o": (62, 84, 110),  # back
    "b": (112, 142, 170),  # side
    "l": (226, 232, 226),  # belly
}

BODY = """
.......oo.......
......ooo.......
...oooooooo.....
..obbbbbbbooo...
oobbbbbbbbbbooo.
..lllllbbbbbbooo
....lolll...oo.o
.....oo......o..
"""

SIZE = (72, 30)  # the free sea they need
WATER = 20  # height of the water line of those at the back

LEAP_TIME = 1000  # milliseconds
LEAP_WIDTH = 24
LEAP_HEIGHT = 15
DEPTH = 9  # how far below the water a leap starts and ends
STEEPEST = 50  # degrees
SPLASH_TIME = 450
# Each dolphin leaps twice, further left the second time.
SECOND_LEAP = (1500, 26)  # milliseconds later and pixels further
# Start, middle of the first leap and distance to the water line at the back,
# from back to front
HERD = (
    (250, 50, 0),
    (900, 56, 1),
    (0, 44, 3),
    (650, 53, 5),
    (350, 46, 8),
)


class Dolphins(Animal):
    size = SIZE
    water = WATER
    end = max(start for start, _, _ in HERD) + SECOND_LEAP[0] + LEAP_TIME + SPLASH_TIME
    first_pause = 5000
    pauses = (7000, 15000)

    def __init__(self, map_view: MapView) -> None:
        super().__init__(map_view)
        self.body = make_sprite(BODY, COLORS)

    def picture(self, time: int) -> pygame.Surface:
        picture = pygame.Surface(SIZE, pygame.SRCALPHA)
        delay, distance = SECOND_LEAP
        for start, middle, nearer in HERD:
            water = WATER + nearer
            self._draw_leap(picture, time - start, middle, water)
            self._draw_leap(picture, time - start - delay, middle - distance, water)
        return picture

    def _draw_leap(
        self, picture: pygame.Surface, time: int, middle: int, water: int
    ) -> None:
        part = time / LEAP_TIME
        if 0 <= part < 1:
            rise = LEAP_HEIGHT + DEPTH
            x = middle + LEAP_WIDTH * (0.5 - part)
            y = water + DEPTH - rise * 4 * part * (1 - part)
            # Looks where it goes: up at first, down in the end
            slope = math.degrees(math.atan2(rise * 4 * (1 - 2 * part), LEAP_WIDTH))
            angle = round(min(max(slope, -STEEPEST), STEEPEST) / 10) * 10
            body = pygame.transform.rotate(self.body, -angle)
            picture.set_clip((0, 0, SIZE[0], water))  # hide what is under water
            picture.blit(body, body.get_rect(center=(round(x), round(y))))
            picture.set_clip(None)
        # It breaks through the water a bit after the start and before the end.
        self._draw_splash(picture, time - LEAP_TIME * 0.1, middle + 9, water)
        self._draw_splash(picture, time - LEAP_TIME * 0.85, middle - 9, water)

    def _draw_splash(
        self, picture: pygame.Surface, time: float, x: int, water: int
    ) -> None:
        """Foam on the water and drops that fly up to both sides."""
        age = time / SPLASH_TIME
        if not 0 <= age < 1:
            return
        half = round(2 + 4 * age)
        for offset in range(-half, half + 1):
            if (offset + half) % 4 < 3:
                picture.set_at((x + offset, water), FOAM)
        for side in (-1, -0.4, 0.5, 1):
            height = 24 * age * (1 - age) * (1.3 - abs(side) * 0.6)
            picture.set_at((round(x + side * 6 * age), round(water - height)), FOAM)
