import pygame

from geogame.drawing import Button
from geogame.map_view import MapView
from geogame.regions import REGIONS, WORLD, Region
from geogame.screens import Fonts, Menu, Screen
from geogame.settings import Settings

# Small canvas; pygame.SCALED enlarges it, which gives the chunky pixels.
# At this ratio the Mercator map ends at about 58°S.
CANVAS_SIZE = (480, 320)
FPS = 60
BUTTON_BAR_HEIGHT = 24
TEXT_BAR_HEIGHT = 30
PROJECTION_DELAY = 5000  # milliseconds a new projection is explained
# With one of these, a letter is a shortcut even while typing.
SHORTCUT_KEYS = pygame.KMOD_CTRL | pygame.KMOD_META
# 0 is the world, 1 to 6 are the continents
REGION_KEYS = {str(number): region for number, region in enumerate(REGIONS)}


def region_buttons(
    font: pygame.Font, settings: Settings
) -> list[tuple[Region, Button]]:
    """Place one button per region in a centered row at the top."""
    gap = 2
    names = [settings.text(region.name) for region in REGIONS]
    widths = [font.size(name)[0] + 8 for name in names]
    x = (CANVAS_SIZE[0] - sum(widths) - gap * (len(widths) - 1)) // 2
    buttons = []
    for region, name, width in zip(REGIONS, names, widths):
        buttons.append((region, Button(name, pygame.Rect(x, 3, width, 18))))
        x += width + gap
    return buttons


def main() -> None:
    pygame.init()
    canvas = pygame.display.set_mode(CANVAS_SIZE, pygame.SCALED | pygame.RESIZABLE)
    pygame.display.set_caption("geogame")
    pygame.key.set_repeat(400, 40)  # for holding backspace
    clock = pygame.time.Clock()

    fonts = Fonts()
    settings = Settings()
    buttons = region_buttons(fonts.text, settings)
    language = settings.language
    map_view = MapView(
        CANVAS_SIZE, settings.projection, top=BUTTON_BAR_HEIGHT, bottom=TEXT_BAR_HEIGHT
    )
    screen: Screen = Menu(map_view, fonts, settings)
    screen.start()

    def picked_region(event: pygame.Event) -> Region | None:
        if not screen.shows_regions:
            return None
        if event.type == pygame.KEYDOWN:
            return REGION_KEYS.get(event.unicode)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return next((r for r, button in buttons if button.hit(event.pos)), None)
        return None

    held_keys = set()
    projection_changed_at = None  # None if its name isn't shown
    ignore_text = False  # the key that opened a screen must not type into it
    running = True
    needs_redraw = True
    while running:
        for event in pygame.event.get():
            needs_redraw = True
            next_screen = None
            if event.type == pygame.KEYDOWN:
                # Only backspace repeats while it is held.
                if event.key in held_keys and event.key != pygame.K_BACKSPACE:
                    continue
                held_keys.add(event.key)
                ignore_text = False
            elif event.type == pygame.KEYUP:
                held_keys.discard(event.key)
            elif event.type == pygame.TEXTINPUT and ignore_text:
                continue

            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if isinstance(screen, Menu):
                    running = False
                else:
                    next_screen = Menu
            elif (
                event.type == pygame.KEYDOWN
                and event.key in (pygame.K_l, pygame.K_p)
                and (not screen.is_typing or event.mod & SHORTCUT_KEYS)
            ):
                if event.key == pygame.K_l:
                    screen.next_language()
                else:
                    screen.next_projection()
                    projection_changed_at = pygame.time.get_ticks()
                ignore_text = True
            elif region := picked_region(event):
                screen.focus(region)
            else:
                next_screen = screen.handle(event)

            if next_screen:
                map_view.focus(screen.menu_region)
                screen = next_screen(map_view, fonts, settings)
                map_view.limited = screen.limits_region
                map_view.scope = WORLD
                screen.start()
                projection_changed_at = None
                ignore_text = True

        if settings.language != language:
            language = settings.language
            buttons = region_buttons(fonts.text, settings)

        mouse = pygame.mouse.get_pos()
        on_button = screen.shows_regions and any(b.hit(mouse) for _, b in buttons)
        if screen.update(mouse_free=not on_button):
            needs_redraw = True

        if projection_changed_at is not None:
            if pygame.time.get_ticks() - projection_changed_at >= PROJECTION_DELAY:
                projection_changed_at = None
                needs_redraw = True

        if needs_redraw:
            screen.draw(canvas)
            if screen.shows_regions:
                for region, button in buttons:
                    button.draw(canvas, fonts.text, active=region is map_view.region)
            if projection_changed_at is not None:
                screen.draw_projection(canvas)
            needs_redraw = False
        pygame.display.flip()
        clock.tick(FPS)

    pygame.quit()
