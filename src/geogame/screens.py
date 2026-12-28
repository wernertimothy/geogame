"""The start menu and the modes. Each screen handles events and draws itself."""

from pathlib import Path

import pygame

from geogame.atlas import outline
from geogame.camera import Camera
from geogame.drawing import (
    BORDER,
    LAND,
    SAGE,
    SEA,
    STYLE_RIGHT,
    STYLE_SELECTED,
    STYLE_WRONG,
    TERRACOTTA,
    TERRACOTTA_BORDER,
    TEXT,
    Button,
    Style,
    draw_box,
    draw_country,
    draw_label,
)
from geogame.map_view import MapView
from geogame.quiz import Match, Quiz, check_answer
from geogame.regions import Region
from geogame.sea_life import SeaLife
from geogame.settings import LANGUAGES, Settings
from geogame.world import Country

NEXT_DELAY = 1000  # milliseconds a correct answer is shown
TYPO_DELAY = 2500  # the same if it had a typo, to read the right spelling
CONTINUE_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
ENTER_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)
MAX_ANSWER_LENGTH = 40

# Effects after an answer, in milliseconds and pixels
BLINK_PHASE = 100
BLINK_PHASES = 4  # every second one shows the plain color
SHAKE_PHASE = 50
SHAKE_OFFSETS = (3, -3, 2, -2, 1, -1)

FONT_FILE = Path(__file__).parent / "assets" / "Jersey10-Regular.ttf"
FONT_SIZE = 18  # the size at which the font's pixels are undistorted


class Fonts:
    def __init__(self) -> None:
        self.text = pygame.Font(FONT_FILE, FONT_SIZE)
        self.title = pygame.Font(FONT_FILE, FONT_SIZE * 3)


class Screen:
    shows_regions = True  # whether the region buttons are available
    limits_region = False  # whether countries outside the region are greyed out

    def __init__(self, map_view: MapView, fonts: Fonts, settings: Settings) -> None:
        self.map = map_view
        self.fonts = fonts
        self.settings = settings

    def name(self, country: Country) -> str:
        return country.names[self.settings.language]

    def start(self) -> None:
        """Called when the screen opens."""

    def focus(self, region: Region) -> None:
        """Called when a region is picked."""
        self.map.focus(region)

    @property
    def menu_region(self) -> Region:
        """The region to select when going back to the menu."""
        return self.map.region

    @property
    def is_typing(self) -> bool:
        """Whether letters are typed as text, so they can't be used as shortcuts."""
        return False

    def next_language(self) -> None:
        self.settings.next_language()

    def next_projection(self) -> None:
        self.settings.next_projection()
        self.map.set_projection(self.settings.projection)

    def draw_projection(self, surface: pygame.Surface) -> None:
        """Explain the projection in the corner, after it was changed."""
        name = self.settings.text(self.settings.projection)
        about = self.settings.text(f"about_{self.settings.projection}")
        top = 28 if self.shows_regions else 6
        box = draw_label(surface, self.fonts.text, name, SAGE, topleft=(6, top))
        for line in about.split("\n"):
            position = (6, box.bottom + 2)
            box = draw_label(surface, self.fonts.text, line, topleft=position)

    def handle(self, event: pygame.Event) -> "type[Screen] | None":
        """Handle an event. Returns the screen to open, if any."""

    def update(self, mouse_free: bool) -> bool:
        """Called every frame. Returns whether to redraw even without an event.

        mouse_free is False while the mouse is over the button bar.
        """
        return False

    def draw(self, surface: pygame.Surface) -> None:
        raise NotImplementedError


class Menu(Screen):
    def __init__(self, map_view, fonts, settings):
        super().__init__(map_view, fonts, settings)
        self.sea_life = SeaLife(map_view)
        self.panel = pygame.Rect(0, 0, 260, 278)
        self.panel.midtop = (map_view.camera.width // 2, 28)

    def start(self):
        language = LANGUAGES[self.settings.language]
        projection = self.settings.text(self.settings.projection)
        self.items = []
        for index, (key, text, action) in enumerate(
            [
                (pygame.K_f, self.settings.text("menu_find"), FindGame),
                (pygame.K_n, self.settings.text("menu_name"), NameGame),
                (pygame.K_e, self.settings.text("menu_explore"), Explore),
                # These change a setting instead of opening a screen.
                (
                    pygame.K_l,
                    self.settings.text("menu_language", language=language),
                    self.next_language,
                ),
                (
                    pygame.K_p,
                    self.settings.text("menu_projection", projection=projection),
                    self.next_projection,
                ),
            ]
        ):
            rect = pygame.Rect(0, 0, 200, 24)
            rect.midtop = (self.map.camera.width // 2, 106 + index * 30)
            shortcut = f"[{pygame.key.name(key).upper()}]"
            self.items.append((key, Button(text, rect, shortcut), action))

    def next_language(self) -> None:
        super().next_language()
        self.start()

    def next_projection(self) -> None:
        super().next_projection()
        self.start()

    def draw_projection(self, surface):
        """The menu always shows the name and the description."""

    def handle(self, event):
        for key, button, action in self.items:
            pressed = event.type == pygame.KEYDOWN and event.key == key
            clicked = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
            if pressed or (clicked and button.hit(event.pos)):
                if isinstance(action, type):
                    return action
                action()
                return None
        return None

    def update(self, mouse_free):
        return self.sea_life.update(avoid=self.panel)

    def draw(self, surface):
        self.map.draw(surface, [])
        self.sea_life.draw(surface)
        panel = self.panel
        draw_box(surface, panel, SEA)
        center = (panel.centerx, panel.top + 40)
        for color, offset in ((TERRACOTTA_BORDER, 3), (LAND, 0)):
            title = self.fonts.title.render("geogame", False, color)
            surface.blit(title, title.get_rect(center=center).move(offset, offset))
        for _, button, _ in self.items:
            button.draw(surface, self.fonts.text)
        about = self.settings.text(f"about_{self.settings.projection}")
        top = self.items[-1][1].rect.bottom + 6
        for line in about.split("\n"):
            text = self.fonts.text.render(line, False, TEXT)
            top = surface.blit(text, text.get_rect(midtop=(panel.centerx, top))).bottom


class Explore(Screen):
    limits_region = True

    def start(self):
        self.selected = None
        self.sea_life = SeaLife(self.map)

    def focus(self, region):
        super().focus(region)
        if self.selected and not region.contains(self.selected):
            self.selected = None

    def handle(self, event):
        clicked = self.map.handle(event)
        if clicked:
            self.selected = self.map.country_at(clicked)

    def update(self, mouse_free):
        self.map.update_hover(mouse_free)
        return self.sea_life.update()

    def draw(self, surface):
        highlights = [(self.selected, STYLE_SELECTED)] if self.selected else []
        self.map.draw(surface, highlights)
        self.sea_life.draw(surface)
        if self.selected:
            draw_label(
                surface,
                self.fonts.text,
                self.name(self.selected),
                bottomleft=(6, surface.get_height() - 6),
            )


class QuizScreen(Screen):
    """What both game modes share: ask, show the result, go on.

    The region picked in the menu decides what is asked for the whole game.
    """

    next_delay = NEXT_DELAY

    def start(self):
        self.asked_region = self.map.region
        self.map.scope = self.asked_region
        self.quiz = Quiz(
            [c for c in self.map.countries if self.asked_region.contains(c)]
        )
        self.correct = None  # None while the question is open
        self.answered_at = 0
        self.effect_running = False
        self.ask()

    @property
    def menu_region(self):
        return self.asked_region

    def ask(self) -> None:
        """Prepare the screen for a new target."""

    def finish(self, correct: bool) -> None:
        self.quiz.answer(correct)
        self.correct = correct
        self.answered_at = pygame.time.get_ticks()

    def go_on(self) -> None:
        self.quiz.advance()
        self.correct = None
        self.ask()

    @property
    def elapsed(self) -> int:
        """Milliseconds since the answer."""
        return pygame.time.get_ticks() - self.answered_at

    def update(self, mouse_free):
        if self.correct and self.elapsed >= self.next_delay:
            self.go_on()
            return True
        was_running = self.effect_running
        duration = BLINK_PHASE * BLINK_PHASES
        if self.correct is False:
            duration = SHAKE_PHASE * len(SHAKE_OFFSETS)
        self.effect_running = self.correct is not None and self.elapsed < duration
        # One more redraw after the end, to leave everything in its place
        return self.effect_running or was_running

    @property
    def right_style(self) -> Style:
        """Style of the target, which blinks after a right answer."""
        phase = self.elapsed // BLINK_PHASE
        if self.correct and phase < BLINK_PHASES and phase % 2:
            return (LAND, BORDER)
        return STYLE_RIGHT

    @property
    def shake(self) -> int:
        """Sideways offset of the message, which shakes after a wrong answer."""
        phase = self.elapsed // SHAKE_PHASE
        if self.correct is False and phase < len(SHAKE_OFFSETS):
            return SHAKE_OFFSETS[phase]
        return 0

    def draw_status(self, surface: pygame.Surface, text: str) -> None:
        """Draw the main text at the bottom and the score in the corner."""
        width, height = surface.get_size()
        color = {None: LAND, True: SAGE, False: TERRACOTTA}[self.correct]
        bottom = height - 6
        if self.correct is False:
            hint = draw_label(
                surface,
                self.fonts.text,
                self.settings.text("go_on"),
                midbottom=(width // 2, bottom),
            )
            bottom = hint.top - 2
        # The longest names need one line per sentence.
        font = self.fonts.text
        lines = [text]
        if font.size(text)[0] > width - 20:
            lines = text.replace(". ", ".\n").split("\n")
        center = width // 2 + self.shake
        for line in reversed(lines):
            box = draw_label(surface, font, line, color, midbottom=(center, bottom))
            bottom = box.top - 2
        region = self.settings.text(self.asked_region.name)
        score = f"{region}: {self.quiz.correct} / {self.quiz.asked}"
        if self.quiz.streak > 1:
            score += f"  x{self.quiz.streak}"
        top = 28 if self.shows_regions else 6
        draw_label(surface, self.fonts.text, score, topright=(width - 6, top))


class FindGame(QuizScreen):
    limits_region = True

    def start(self):
        self.clicked = None  # the wrong country that was clicked
        self.view_before = None  # what the map showed before the answer was revealed
        super().start()

    def focus(self, region):
        super().focus(region)
        self.view_before = None  # stay here for the next question

    def next_projection(self):
        super().next_projection()
        if self.view_before:  # the solution may be on the far side of the globe
            self.map.camera.reveal(self.quiz.target)

    def go_on(self):
        if self.view_before:
            self.map.view = self.view_before
            self.view_before = None
        self.clicked = None
        super().go_on()

    def handle(self, event):
        clicked = self.map.handle(event)
        if self.correct is not None:
            if clicked or (event.type == pygame.KEYDOWN and event.key in CONTINUE_KEYS):
                self.go_on()
        elif clicked:
            self.check(clicked)

    def check(self, pos: tuple[int, int]) -> None:
        if self.map.is_hit(pos, self.quiz.target):
            self.finish(True)
            return
        self.clicked = self.map.country_at(pos)
        if self.clicked is None:
            return  # open sea doesn't count as an answer
        self.finish(False)
        self.view_before = self.map.view
        self.map.camera.reveal(self.quiz.target)

    def update(self, mouse_free):
        changed = super().update(mouse_free)
        self.map.update_hover(mouse_free and self.correct is None)
        return changed

    def draw(self, surface):
        name = self.name(self.quiz.target)
        highlights = []
        text = self.settings.text("find", name=name)
        if self.correct is not None:
            highlights.append((self.quiz.target, self.right_style))
            text = self.settings.text("right", name=name)
        if self.clicked:
            highlights.append((self.clicked, STYLE_WRONG))
            clicked = self.name(self.clicked)
            text = self.settings.text("wrong_click", clicked=clicked, name=name)
        self.map.draw(surface, highlights)
        self.draw_status(surface, text)


class NameGame(QuizScreen):
    shows_regions = False  # there is no map to focus

    def start(self):
        camera = self.map.camera
        self.camera = Camera(camera.width, camera.height)
        super().start()

    def ask(self):
        self.text = ""
        self.match = None  # how well the answer fits, None while the question is open
        self.show_target()

    @property
    def is_typing(self):
        return self.correct is None

    def next_projection(self):
        super().next_projection()
        self.show_target()

    def show_target(self) -> None:
        # The map's borders are too coarse for a country that fills the canvas.
        self.outline = outline(self.quiz.target, self.map.projection)
        left, top, right, bottom = self.outline.core_box()
        margin = (right - left) * 0.05
        self.camera.show((left - margin, top, right + margin, bottom), 34, 56)

    def handle(self, event):
        if event.type == pygame.KEYDOWN and event.key in ENTER_KEYS:
            if self.correct is None:
                self.match = check_answer(
                    self.text,
                    self.quiz.target,
                    self.map.countries,
                    self.settings.language,
                )
                typo = self.match is Match.TYPO
                self.next_delay = TYPO_DELAY if typo else NEXT_DELAY
                self.finish(self.match is not Match.WRONG)
            else:
                self.go_on()
        elif self.correct is not None:
            return
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_BACKSPACE:
            self.text = self.text[:-1]
        elif event.type == pygame.TEXTINPUT:
            letters = "".join(c for c in event.text if not c.isdigit())
            self.text = (self.text + letters)[:MAX_ANSWER_LENGTH]

    def draw(self, surface):
        surface.fill(SEA)
        style = (LAND, BORDER)
        text = self.text + "_"
        if self.correct is not None:
            style = self.right_style if self.correct else STYLE_WRONG
            key = {
                Match.EXACT: "right",
                Match.TYPO: "typo",
                Match.WRONG: "wrong_name",
            }[self.match]
            text = self.settings.text(key, name=self.name(self.quiz.target))
        draw_country(surface, self.outline, self.camera, style, hole_color=SEA)
        self.draw_status(surface, text)
