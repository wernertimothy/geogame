"""Loads the countries and builds them for each projection."""

import json
from dataclasses import replace
from functools import cache
from pathlib import Path

from geogame.camera import Camera
from geogame.globe import Globe, GlobeCamera
from geogame.projections import FLAT_PROJECTIONS, GLOBE, MERCATOR, FlatProjection
from geogame.regions import home_region
from geogame.world import Country, Ring

DATA_DIR = Path(__file__).parent / "data"


@cache
def _entries() -> list[dict]:
    return json.loads((DATA_DIR / "countries.json").read_text(encoding="utf-8"))


@cache
def _outlines() -> dict[str, list]:
    """Finer polygons of the quiz countries in degrees, by country id."""
    return json.loads((DATA_DIR / "outlines.json").read_text(encoding="utf-8"))


@cache
def _countries() -> list[Country]:
    """The countries, shared by all projections. Their shapes are filled in later."""
    return [
        Country(
            id=entry["id"],
            names=entry["names"],
            continent=entry["continent"],
            quiz=entry["quiz"],
            polygons=[],
        )
        for entry in _entries()
    ]


def _project(polygons: list, projection: FlatProjection) -> list[list[Ring]]:
    return [
        [Ring.from_points([projection.project(*p) for p in ring]) for ring in polygon]
        for polygon in polygons
    ]


@cache
def _shapes(projection: FlatProjection) -> list[list[list[Ring]]]:
    """The polygons of each country in a projection."""
    return [_project(entry["polygons"], projection) for entry in _entries()]


@cache
def _home_indexes() -> list[int]:
    """Which polygon of each country is its largest one on its own continent.

    Always decided in one projection, so that it is the same in all of them.
    """
    indexes = []
    for country, polygons in zip(_countries(), _shapes(MERCATOR)):
        country = replace(country, polygons=polygons)
        home = country.main_part(home_region(country).box(MERCATOR))
        outlines = [outline for outline, *_ in polygons]
        indexes.append(next(i for i, o in enumerate(outlines) if o is home))
    return indexes


@cache
def _globe() -> Globe:
    degrees = [entry["polygons"] for entry in _entries()]
    return Globe(_countries(), degrees, _home_indexes())


def outline(country: Country, projection: str) -> Country:
    """A copy of a quiz country with finer borders, to be shown on its own."""
    degrees = _outlines()[country.id]
    if projection == GLOBE:
        detailed = replace(country)
        Globe([detailed], [degrees], [0]).pose(detailed)
        return detailed
    polygons = _project(degrees, FLAT_PROJECTIONS[projection])
    return replace(country, polygons=polygons, home_part=None)


def open_map(
    name: str, size: tuple[int, int], top: int, bottom: int
) -> tuple[list[Country], Camera]:
    """Give the countries their shapes in a projection and create a camera for it.

    The countries are always the same objects, so a game can go on with them.
    top and bottom are the pixels covered by other things.
    """
    countries = _countries()
    if name == GLOBE:
        return countries, GlobeCamera(*size, _globe(), top, bottom)
    projection = FLAT_PROJECTIONS[name]
    for country, polygons, home in zip(
        countries, _shapes(projection), _home_indexes()
    ):
        country.polygons = polygons
        country.home_part = polygons[home][0]
    return countries, Camera(*size, projection, top, bottom)
