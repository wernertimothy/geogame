"""Colors and everything that puts pixels on a surface."""

import pygame

from geogame.camera import Camera
from geogame.regions import Region
from geogame.world import Country, Point, Ring

Color = tuple[int, int, int]

SEA = (178, 209, 212)
SPACE = (120, 150, 160)  # around the globe
LAND = (244, 230, 200)
BORDER = (122, 96, 88)
# Countries outside the picked region
MUTED_LAND = (205, 216, 211)
MUTED_BORDER = (163, 180, 180)
TERRACOTTA = (214, 156, 124)
TERRACOTTA_BORDER = (146, 82, 58)
SAGE = (203, 204, 156)
SAGE_BORDER = (118, 122, 78)
TEXT = (78, 58, 54)

# Fill and border color of a highlighted country
Style = tuple[Color, Color]
STYLE_HOVER: Style = (SAGE, SAGE_BORDER)
STYLE_SELECTED: Style = (TERRACOTTA, TERRACOTTA_BORDER)
STYLE_RIGHT = STYLE_HOVER
STYLE_WRONG = STYLE_SELECTED

# Countries smaller than this many pixels get a circle around them
MARKER_SIZE = 6


def clip_rows(points: list[Point], top: float, bottom: float) -> list[Point]:
    """Cut a closed shape down to the part between two y values."""
    for limit, sign in ((top, 1), (bottom, -1)):
        clipped = []
        previous = points[-1]
        previous_inside = (previous[1] - limit) * sign >= 0
        for point in points:
            inside = (point[1] - limit) * sign >= 0
            if inside != previous_inside:
                (x1, y1), (x2, y2) = previous, point
                clipped.append((x1 + (x2 - x1) * (limit - y1) / (y2 - y1), limit))
            if inside:
                clipped.append(point)
            previous, previous_inside = point, inside
        points = clipped
        if not points:
            break
    return points


def to_pixels(points: list[Point], camera: Camera) -> list[tuple[int, int]]:
    scale = camera.scale
    offset_x, offset_y = camera.offset
    return [(int(x * scale) - offset_x, int(y * scale) - offset_y) for x, y in points]


def visible_rings(country: Country, camera: Camera) -> list[tuple[Ring, bool]]:
    """The country's rings on screen, each with whether it is a hole."""
    left, top = camera.to_world((-1, -1))
    right, bottom = camera.to_world((camera.width + 1, camera.height + 1))
    return [
        (ring, index > 0)
        for polygon in country.polygons
        for index, ring in enumerate(polygon)
        if ring.left <= right
        and ring.right >= left
        and ring.top <= bottom
        and ring.bottom >= top
    ]


def fill_ring(
    surface: pygame.Surface, ring: Ring, camera: Camera, color: Color
) -> None:
    points = ring.points
    _, top = camera.to_world((0, -1))
    _, bottom = camera.to_world((0, camera.height + 1))
    # pygame walks through every row of a shape, even far off screen, which
    # is very slow for large countries when zoomed in.
    if ring.top < top or ring.bottom > bottom:
        points = clip_rows(points, top, bottom)
    if len(points) > 2:
        pygame.draw.polygon(surface, color, to_pixels(points, camera))


def outline_ring(
    surface: pygame.Surface, ring: Ring, camera: Camera, color: Color
) -> None:
    pygame.draw.lines(surface, color, True, to_pixels(ring.points, camera))


def draw_map(
    surface: pygame.Surface, countries: list[Country], camera: Camera, region: Region
) -> None:
    surface.fill(SEA)
    if camera.disc:
        surface.fill(SPACE)
        pygame.draw.circle(surface, SEA, *camera.disc)
    # Holes need no special care here: they are other countries, so also land.
    active, muted = [], []
    for country in countries:
        rings = active if region.contains(country) else muted
        rings.extend(ring for ring, _ in visible_rings(country, camera))
    # Fill everything first so that no country covers a neighbour's border.
    for ring in muted:
        fill_ring(surface, ring, camera, MUTED_LAND)
    for ring in active:
        fill_ring(surface, ring, camera, LAND)
    for ring in muted:
        outline_ring(surface, ring, camera, MUTED_BORDER)
    for ring in active:
        outline_ring(surface, ring, camera, BORDER)


def draw_country(
    surface: pygame.Surface,
    country: Country,
    camera: Camera,
    style: Style,
    hole_color: Color = LAND,
) -> None:
    color, border_color = style
    rings = visible_rings(country, camera)
    for ring, is_hole in rings:
        fill_ring(surface, ring, camera, hole_color if is_hole else color)
    for ring, _ in rings:
        outline_ring(surface, ring, camera, border_color)


def draw_marker(
    surface: pygame.Surface, ring: Ring, camera: Camera, color: Color
) -> None:
    """Circle a shape that is too small to notice."""
    if max(ring.right - ring.left, ring.bottom - ring.top) * camera.scale < MARKER_SIZE:
        pygame.draw.circle(surface, color, to_pixels([ring.center], camera)[0], 8, 1)


def draw_box(surface: pygame.Surface, rect: pygame.Rect, color: Color) -> None:
    """Draw a raised box with cut corners, like an old game button."""
    pygame.draw.rect(surface, BORDER, rect.inflate(-2, 0))
    pygame.draw.rect(surface, BORDER, rect.inflate(0, -2))
    inside = rect.inflate(-2, -2)
    pygame.draw.rect(surface, color, inside)
    light = pygame.Color(color).lerp("white", 0.5)
    dark = pygame.Color(color).lerp(BORDER, 0.35)
    right, bottom = inside.right - 1, inside.bottom - 1
    pygame.draw.line(surface, light, inside.topleft, (right, inside.top))
    pygame.draw.line(surface, dark, (inside.left, bottom), (right, bottom))


def draw_label(
    surface: pygame.Surface, font: pygame.Font, text: str, color: Color = LAND, **anchor
) -> pygame.Rect:
    """Draw a text box, placed by a pygame.Rect attribute such as midbottom=(x, y)."""
    label = font.render(text, False, TEXT)
    box = label.get_rect().inflate(10, 2)
    for name, position in anchor.items():
        setattr(box, name, position)
    draw_box(surface, box, color)
    surface.blit(label, label.get_rect(center=box.center))
    return box


class Button:
    """A button with centered text, or with a shortcut and the text in two columns."""

    def __init__(self, text: str, rect: pygame.Rect, shortcut: str = "") -> None:
        self.text = text
        self.rect = rect
        self.shortcut = shortcut

    def hit(self, pos: tuple[int, int]) -> bool:
        return self.rect.collidepoint(pos)

    def draw(self, surface: pygame.Surface, font: pygame.Font, active=False) -> None:
        color = LAND
        if active:
            color = TERRACOTTA
        elif self.hit(pygame.mouse.get_pos()):
            color = SAGE
        draw_box(surface, self.rect, color)
        text = font.render(self.text, False, TEXT)
        if not self.shortcut:
            surface.blit(text, text.get_rect(center=self.rect.center))
            return
        shortcut = font.render(self.shortcut, False, TEXT)
        left, middle = self.rect.left, self.rect.centery
        surface.blit(shortcut, shortcut.get_rect(midleft=(left + 12, middle)))
        surface.blit(text, text.get_rect(midleft=(left + 38, middle)))
