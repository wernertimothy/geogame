"""A whale that now and then comes up in the open sea."""

import math

import pygame

from geogame.animal import FOAM, Animal, make_sprite, progress
from geogame.map_view import MapView

COLORS = {
    "o": (70, 92, 112),  # outline
    "b": (108, 138, 158),  # body
    "l": (222, 228, 220),  # belly
}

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

DROP_TIME = 700  # milliseconds a drop of water is in the air
DROP_INTERVAL = 25


class Whale(Animal):
    size = SIZE
    water = WATER
    end = END
    first_pause = 1500
    pauses = (6000, 14000)

    def __init__(self, map_view: MapView) -> None:
        super().__init__(map_view)
        self.body = make_sprite(BODY, COLORS)
        self.fin = make_sprite(FIN, COLORS)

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
