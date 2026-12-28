"""All the animals in the sea of a map."""

import pygame

from geogame.dolphins import Dolphins
from geogame.map_view import MapView
from geogame.whale import Whale


class SeaLife:
    def __init__(self, map_view: MapView) -> None:
        self.animals = [Whale(map_view), Dolphins(map_view)]

    def update(self, avoid: pygame.Rect | None = None) -> bool:
        """Called every frame. Returns whether to redraw.

        No animal comes up in the area to avoid or where another one is.
        """
        changed = False
        for animal in self.animals:
            areas = [other.area for other in self.animals if other is not animal]
            if animal.update([area for area in (avoid, *areas) if area]):
                changed = True
        return changed

    def draw(self, surface: pygame.Surface) -> None:
        """Draw them on the map, before anything that covers the map."""
        for animal in self.animals:
            animal.draw(surface)
