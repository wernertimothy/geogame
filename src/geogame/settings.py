"""Settings that are kept between sessions, and the texts of each language."""

import json
from pathlib import Path

import pygame

from geogame.projections import PROJECTIONS

# In the user's folder for app data, as the package itself may be read-only
SETTINGS_FILE = Path(pygame.system.get_pref_path("geogame", "geogame"), "settings.json")

LANGUAGES = {"en": "English", "de": "Deutsch"}

TEXTS = {
    "en": {
        "menu_find": "Find it on the map",
        "menu_name": "Name the country",
        "menu_explore": "Explore the map",
        "menu_language": "Language: {language}",
        "menu_projection": "Projection: {projection}",
        "mercator": "Mercator",
        "miller": "Miller",
        "robinson": "Robinson",
        "equal_earth": "Equal Earth",
        "globe": "Globe",
        "find": "Find {name}",
        "right": "Yes, {name}!",
        "typo": "Yes! It's spelled {name}.",
        "wrong_click": "You clicked {clicked}. Here is {name}.",
        "wrong_name": "This is {name}.",
        "go_on": "Enter to go on",
        "World": "World",
        "North America": "North America",
        "South America": "South America",
        "Europe": "Europe",
        "Africa": "Africa",
        "Asia": "Asia",
        "Oceania": "Oceania",
    },
    # Worded so that names work without an article, such as "Schweiz".
    "de": {
        "menu_find": "Finde es auf der Karte",
        "menu_name": "Nenne das Land",
        "menu_explore": "Erkunde die Karte",
        "menu_language": "Sprache: {language}",
        "menu_projection": "Projektion: {projection}",
        "mercator": "Mercator",
        "miller": "Miller",
        "robinson": "Robinson",
        "equal_earth": "Equal Earth",
        "globe": "Globus",
        "find": "Finde: {name}",
        "right": "Ja, {name}!",
        "typo": "Ja! Richtig geschrieben: {name}",
        "wrong_click": "Angeklickt: {clicked}. Gesucht: {name}.",
        "wrong_name": "Lösung: {name}",
        "go_on": "Weiter mit Enter",
        "World": "Welt",
        "North America": "Nordamerika",
        "South America": "Südamerika",
        "Europe": "Europa",
        "Africa": "Afrika",
        "Asia": "Asien",
        "Oceania": "Ozeanien",
    },
}


class Settings:
    def __init__(self) -> None:
        self.language = "en"
        self.projection = "mercator"
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return  # missing or unreadable: keep the defaults
        if not isinstance(saved, dict):
            return
        if saved.get("language") in list(LANGUAGES):
            self.language = saved["language"]
        if saved.get("projection") in PROJECTIONS:
            self.projection = saved["projection"]

    def next_language(self) -> None:
        """Switch to the next language and remember it."""
        codes = list(LANGUAGES)
        self.language = codes[(codes.index(self.language) + 1) % len(codes)]
        self._save()

    def next_projection(self) -> None:
        """Switch to the next projection and remember it."""
        index = PROJECTIONS.index(self.projection) + 1
        self.projection = PROJECTIONS[index % len(PROJECTIONS)]
        self._save()

    def _save(self) -> None:
        saved = {"language": self.language, "projection": self.projection}
        SETTINGS_FILE.write_text(json.dumps(saved), encoding="utf-8")

    def text(self, key: str, **values: str) -> str:
        return TEXTS[self.language][key].format(**values)
