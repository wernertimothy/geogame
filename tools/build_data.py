"""Download Natural Earth country borders and write countries.json and outlines.json.

countries.json is for the map. outlines.json has finer borders of the quiz countries,
for showing one of them on its own.

Only needed to regenerate the data: uv run tools/build_data.py
"""

import json
import math
import urllib.request
from pathlib import Path

from geogame.projections import MERCATOR
from geogame.world import Country, Ring

VERSION = "v5.1.2"
URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
    f"{VERSION}/geojson/ne_{{scale}}_admin_0_countries.geojson"
)
DATA_DIR = Path(__file__).parents[1] / "src" / "geogame" / "data"
MAP_OUTPUT = DATA_DIR / "countries.json"
OUTLINES_OUTPUT = DATA_DIR / "outlines.json"

# Decimals of the coordinates: about 100 m for the map and 1 m for the outlines
MAP_DIGITS = 3
OUTLINE_DIGITS = 5
# Free pixels around a country that is shown on its own, and how far its simplified
# outline may be off
OUTLINE_WIDTH, OUTLINE_HEIGHT = 436, 230
OUTLINE_ERROR = 0.35

# Quiz set: the 193 UN members plus Vatican City, Palestine, Kosovo and Taiwan.
EXPECTED_QUIZ_COUNT = 197
# Quiz countries whose sovereign code differs from their own code.
QUIZ_EXTRA = {
    "USA", "GBR", "FRA", "NLD", "DNK", "FIN",
    "NZL", "AUS", "CHN", "CUB", "ISR", "KAZ", "PSX",
}  # fmt: skip
# Siachen Glacier, Somaliland, Northern Cyprus, Western Sahara
QUIZ_EXCLUDED = {"KAS", "SOL", "CYN", "SAH"}
# Outside the cropped map
SKIPPED = {"ATA"}

NAME_OVERRIDES = {
    "CHN": "China",
    "BHS": "Bahamas",
    "GMB": "Gambia",
    "FSM": "Micronesia",
}
NAME_OVERRIDES_DE = {
    "CHN": "China",
    "CYM": "Kaimaninseln",
    "CYP": "Zypern",
    "FSM": "Mikronesien",
    "MDA": "Moldau",
    "TWN": "Taiwan",
}

# Natural Earth files these under "Seven seas (open ocean)".
CONTINENT_OVERRIDES = {
    "MUS": "Africa",
    "SYC": "Africa",
    "SHN": "Africa",
    "IOT": "Africa",
    "ATF": "Africa",
    "MDV": "Asia",
    "SGS": "South America",
    "HMD": "Oceania",
}
CONTINENTS = {
    "North America", "South America", "Europe", "Africa", "Asia", "Oceania",
}  # fmt: skip

# The map's edge runs through the Bering Strait instead of along 180°, so that
# Oceania and eastern Russia stay in one piece. Shapes west of it move to the right.
SEAM = -169.2


def round_ring(ring, digits):
    """Round and drop points that become duplicates."""
    points = []
    for lon, lat in ring:
        point = [round(lon, digits), round(lat, digits)]
        if not points or point != points[-1]:
            points.append(point)
    return points


def convert(feature, digits):
    props = feature["properties"]
    geometry = feature["geometry"]
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]

    code = props["ADM0_A3"]
    sovereign = code == props["SOV_A3"] or code in QUIZ_EXTRA
    return {
        "id": code,
        "names": {
            "en": NAME_OVERRIDES.get(code, props["NAME_EN"]),
            "de": NAME_OVERRIDES_DE.get(code, props["NAME_DE"]),
        },
        "continent": CONTINENT_OVERRIDES.get(code, props["CONTINENT"]),
        "quiz": sovereign and code not in QUIZ_EXCLUDED,
        "polygons": [
            [round_ring(ring, digits) for ring in polygon] for polygon in polygons
        ],
    }


def split_at_shared_border(ring, shared):
    """Split a closed ring into its one stretch of shared points and the rest."""
    points = [tuple(p) for p in ring[:-1]]
    starts = [
        i for i, p in enumerate(points) if p in shared and points[i - 1] not in shared
    ]
    if len(starts) != 1:
        raise SystemExit(f"Expected one shared border, found {len(starts)}")
    points = points[starts[0] :] + points[: starts[0]]
    count = sum(p in shared for p in points)
    return points[:count], points[count:]


def join_rings(a, b):
    """Join two neighbouring rings and drop the border between them."""
    shared = {tuple(p) for p in a} & {tuple(p) for p in b}
    border_a, rest_a = split_at_shared_border(a, shared)
    border_b, rest_b = split_at_shared_border(b, shared)
    if border_a != border_b[::-1]:
        raise SystemExit("The shared border does not match")
    first, last = border_a[0], border_a[-1]
    return [list(p) for p in [last, *rest_a, first, *rest_b, last]]


def simplify_cut(ring):
    """Reduce the points along 180° to the two ends of the cut.

    Returns the ring and the latitudes of the ends, or None if it is not cut.
    """
    points = ring[:-1]
    on_cut = [i for i, (lon, _) in enumerate(points) if abs(lon - 180) < 0.0015]
    lats = [points[i][1] for i in on_cut]
    if len(set(lats)) < 2:
        return ring, None
    ends = (min(lats), max(lats))
    kept = []
    for i, (lon, lat) in enumerate(points):
        if i not in on_cut:
            kept.append([lon, lat])
        elif lat in ends:
            kept.append([180, lat])
    return [*kept, kept[0]], ends


def move_seam(country, digits):
    """Shift the shapes west of the seam and rejoin those that were cut at 180°."""
    whole, west_parts, east_parts = [], [], []
    for polygon in country["polygons"]:
        lons = [lon for lon, _ in polygon[0]]
        shifted = (min(lons) + max(lons)) / 2 < SEAM
        if shifted:
            polygon = [
                [[round(lon + 360, digits), lat] for lon, lat in ring]
                for ring in polygon
            ]
        outline, ends = simplify_cut(polygon[0])
        if ends is None:
            whole.append(polygon)
        else:
            parts = east_parts if shifted else west_parts
            parts.append(([outline, *polygon[1:]], ends))

    for west, ends in west_parts:
        matches = [
            part
            for part in east_parts
            if all(abs(a - b) < 0.002 for a, b in zip(part[1], ends))
        ]
        if len(matches) != 1:
            raise SystemExit(f"No match for a shape cut at 180° in {country['id']}")
        east_parts.remove(matches[0])
        east, east_ends = matches[0]
        # Rounding can leave the ends slightly apart, so use the same latitudes.
        same_lat = dict(zip(east_ends, ends))
        east_outline = [
            [lon, same_lat[lat]] if lon == 180 else [lon, lat] for lon, lat in east[0]
        ]
        whole.append([join_rings(west[0], east_outline), *west[1:], *east[1:]])
    if east_parts:
        raise SystemExit(f"Unmatched shape cut at 180° in {country['id']}")
    country["polygons"] = whole


def move_crimea(countries):
    """Natural Earth draws Crimea as Russian (de facto control); make it Ukrainian."""
    by_id = {c["id"]: c for c in countries}
    russia, ukraine = by_id["RUS"]["polygons"], by_id["UKR"]["polygons"]
    crimea = [
        polygon
        for polygon in russia
        if all(32 < lon < 37 and 44 < lat < 46.5 for lon, lat in polygon[0])
    ]
    if len(crimea) != 1:
        raise SystemExit(f"Expected one Crimea shape, found {len(crimea)}")
    russia.remove(crimea[0])
    mainland = max(ukraine, key=lambda polygon: len(polygon[0]))
    mainland[0] = join_rings(mainland[0], crimea[0][0])


def fill_baikonur(countries):
    """Remove the hole that the Russian-leased Baikonur leaves in Kazakhstan."""
    kazakhstan = next(c for c in countries if c["id"] == "KAZ")
    kazakhstan["polygons"] = [[outline] for outline, *_ in kazakhstan["polygons"]]


def simplify(ring, tolerance):
    """Drop points that are closer than the tolerance to the line without them.

    Uses the Douglas-Peucker algorithm. The tolerance is in degrees of longitude.
    """
    # Mercator enlarges both directions by the same factor.
    stretch = 1 / math.cos(math.radians(sum(lat for _, lat in ring) / len(ring)))
    points = [(lon, lat * stretch) for lon, lat in ring]
    kept = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length_squared = dx * dx + dy * dy
        furthest, index = tolerance, None
        for i in range(first + 1, last):
            x, y = points[i]
            t = 0.0
            if length_squared:
                t = min(max(((x - x1) * dx + (y - y1) * dy) / length_squared, 0.0), 1.0)
            distance = math.hypot(x1 + t * dx - x, y1 + t * dy - y)
            if distance > furthest:
                furthest, index = distance, i
        if index is not None:
            kept.add(index)
            stack += [(first, index), (index, last)]
    return [ring[i] for i in sorted(kept)]


def simplify_outline(polygons):
    """Leave out what can't be seen when the country fills the canvas."""
    shapes = [
        [Ring.from_points([MERCATOR.project(*p) for p in ring]) for ring in polygon]
        for polygon in polygons
    ]
    left, top, right, bottom = Country("", {}, "", True, shapes).core_box()
    scale = min(OUTLINE_WIDTH / (right - left), OUTLINE_HEIGHT / (bottom - top))
    degree = MERCATOR.project(1, 0)[0] - MERCATOR.project(0, 0)[0]
    tolerance = OUTLINE_ERROR / scale / degree
    result = []
    for polygon in polygons:
        # A closed ring needs four points to have an area.
        outline, *holes = [simplify(ring, tolerance) for ring in polygon]
        if len(outline) > 3:
            result.append([outline, *(hole for hole in holes if len(hole) > 3)])
    return result


def load_countries(scale, digits):
    with urllib.request.urlopen(URL.format(scale=scale)) as response:
        features = json.load(response)["features"]
    countries = [
        convert(f, digits)
        for f in features
        if f["properties"]["ADM0_A3"] not in SKIPPED
    ]
    move_crimea(countries)
    for country in countries:
        move_seam(country, digits)
    return countries


def write_json(path, data):
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )


def main():
    countries = load_countries("50m", MAP_DIGITS)
    unknown = {c["continent"] for c in countries} - CONTINENTS
    if unknown:
        raise SystemExit(f"Unknown continents: {unknown}")
    countries.sort(key=lambda c: c["names"]["en"])

    quiz_count = sum(c["quiz"] for c in countries)
    if quiz_count != EXPECTED_QUIZ_COUNT:
        raise SystemExit(
            f"Expected {EXPECTED_QUIZ_COUNT} quiz countries, got {quiz_count}"
        )

    # The finer data has more disputed areas, so the quiz set comes from the map's.
    detailed = load_countries("10m", OUTLINE_DIGITS)
    fill_baikonur(detailed)
    polygons = {c["id"]: c["polygons"] for c in detailed}
    quiz_ids = [c["id"] for c in countries if c["quiz"]]
    outlines = {code: simplify_outline(polygons[code]) for code in quiz_ids}

    write_json(MAP_OUTPUT, countries)
    print(f"Wrote {len(countries)} countries ({quiz_count} quizzed) to {MAP_OUTPUT}")
    write_json(OUTLINES_OUTPUT, outlines)
    print(f"Wrote {len(outlines)} outlines to {OUTLINES_OUTPUT}")


if __name__ == "__main__":
    main()
