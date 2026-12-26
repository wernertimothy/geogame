"""Settings that are kept between sessions, and the texts of each language."""

import json
from pathlib import Path

import pygame

# In the user's folder for app data, as the package itself may be read-only
SETTINGS_FILE = Path(pygame.system.get_pref_path("geogame", "geogame"), "settings.json")

LANGUAGES = {"en": "English", "de": "Deutsch"}

TEXTS = {
    "en": {
        "menu_find": "Find it on the map",
        "menu_name": "Name the country",
        "menu_explore": "Explore the map",
        "menu_language": "Language: {language}",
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
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if saved["language"] in LANGUAGES:
                self.language = saved["language"]
        except (OSError, ValueError, KeyError, TypeError):
            pass  # missing or unreadable: keep the defaults

    def next_language(self) -> None:
        """Switch to the next language and remember it."""
        codes = list(LANGUAGES)
        self.language = codes[(codes.index(self.language) + 1) % len(codes)]
        SETTINGS_FILE.write_text(
            json.dumps({"language": self.language}), encoding="utf-8"
        )

    def text(self, key: str, **values: str) -> str:
        return TEXTS[self.language][key].format(**values)
