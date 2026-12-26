"""Rules of the quiz. Knows nothing about pygame."""

import random
import unicodedata
from enum import Enum

from geogame.world import Country

RETRY_AFTER = 5  # a missed country comes back after this many others

# Other names that count as correct, by language. See normalize() for the differences
# that never matter.
ALIASES = {
    "en": {
        "ARE": ["UAE", "Emirates"],
        "ATG": ["Antigua"],
        "BIH": ["Bosnia"],
        "CAF": ["CAR"],
        "CHN": ["People's Republic of China"],
        "CIV": ["Côte d'Ivoire"],
        "COD": ["DR Congo", "DRC", "Congo-Kinshasa"],
        "COG": ["Congo", "Congo-Brazzaville"],
        "CPV": ["Cabo Verde"],
        "CZE": ["Czechia"],
        "FSM": ["Federated States of Micronesia"],
        "GBR": ["UK", "Great Britain", "Britain"],
        "KNA": ["Saint Kitts"],
        "MKD": ["Macedonia"],
        "MMR": ["Burma"],
        "NLD": ["Holland"],
        "STP": ["São Tomé"],
        "SWZ": ["Swaziland"],
        "TLS": ["Timor-Leste"],
        "TTO": ["Trinidad"],
        "TUR": ["Türkiye"],
        "USA": ["USA", "US", "United States", "America"],
        "VAT": ["Vatican", "Holy See"],
        "VCT": ["Saint Vincent"],
    },
    "de": {
        "ARE": ["VAE", "Emirate"],
        "ATG": ["Antigua"],
        "BIH": ["Bosnien"],
        "BLR": ["Weißrussland"],
        "CAF": ["ZAR"],
        "CHN": ["Volksrepublik China"],
        "CIV": ["Côte d'Ivoire"],
        "COD": ["DR Kongo", "Kongo-Kinshasa"],
        "COG": ["Kongo", "Kongo-Brazzaville"],
        "CPV": ["Cabo Verde"],
        "CYP": ["Republik Zypern"],
        "CZE": ["Tschechische Republik"],
        "FSM": ["Föderierte Staaten von Mikronesien"],
        "GBR": ["UK", "Großbritannien"],
        "KGZ": ["Kirgistan", "Kirgisien"],
        "KNA": ["St. Kitts"],
        "MDA": ["Moldawien", "Republik Moldau", "Moldova"],
        "MKD": ["Mazedonien"],
        "MMR": ["Burma", "Birma"],
        "NLD": ["Holland"],
        "RUS": ["Russische Föderation"],
        "SLB": ["Salomoninseln"],
        "STP": ["São Tomé"],
        "SWZ": ["Swasiland"],
        "TLS": ["Timor-Leste"],
        "TTO": ["Trinidad"],
        "TUR": ["Türkiye"],
        "USA": ["USA", "US", "Vereinigte Staaten von Amerika", "Amerika"],
        "VAT": ["Vatikan"],
        "VCT": ["St. Vincent"],
    },
}
ARTICLES = {"the", "der", "die", "das"}
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue"})


def normalize(text: str) -> str:
    """Reduce a name to what matters.

    Ignores case, accents, punctuation, a leading article and the word "and", and
    treats "St." as "Saint".
    """
    text = unicodedata.normalize("NFKD", text.casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("'", "").replace("’", "")
    words = "".join(c if c.isalnum() else " " for c in text).split()
    if words and words[0] in ARTICLES:
        words = words[1:]
    words = [word for word in words if word not in ("and", "und")]
    return "".join("saint" if word == "st" else word for word in words)


def edit_distance(a: str, b: str) -> int:
    """Number of typos between two words: a missing, extra, wrong or swapped letter."""
    before_previous: list[int] = []
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, 1):
        current = [i]
        for j, char_b in enumerate(b, 1):
            cost = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (char_a != char_b),
            )
            if i > 1 and j > 1 and char_a == b[j - 2] and a[i - 2] == char_b:
                cost = min(cost, before_previous[j - 2] + 1)
            current.append(cost)
        before_previous, previous = previous, current
    return previous[-1]


def accepted_names(country: Country, language: str) -> set[str]:
    names = [country.names[language], *ALIASES[language].get(country.id, [])]
    # Umlauts can be typed as "ä", "a" or "ae".
    names += [name.casefold().translate(UMLAUTS) for name in names]
    return {normalize(name) for name in names}


def allowed_typos(name: str) -> int:
    """Short names allow none, as they are too similar, such as Iran and Iraq."""
    if len(name) < 5:
        return 0
    return 1 if len(name) < 9 else 2


class Match(Enum):
    EXACT = "exact"
    TYPO = "typo"
    WRONG = "wrong"


def check_answer(
    answer: str, target: Country, countries: list[Country], language: str
) -> Match:
    """Compare an answer with the target, forgiving small typos.

    A typo doesn't count if the answer is just as close to one of the other countries.
    """
    text = normalize(answer)
    names = accepted_names(target, language)
    if text in names:
        return Match.EXACT
    typos = min(
        (d for n in names if (d := edit_distance(text, n)) <= allowed_typos(n)),
        default=None,
    )
    if typos is None:
        return Match.WRONG
    for other in countries:
        if other.id != target.id and any(
            edit_distance(text, name) <= typos
            for name in accepted_names(other, language)
        ):
            return Match.WRONG
    return Match.TYPO


class Quiz:
    """Asks for all countries in random order, forever, and keeps the score."""

    def __init__(self, countries: list[Country]) -> None:
        self._countries = [c for c in countries if c.quiz]
        self._queue: list[Country] = []
        self.asked = 0
        self.correct = 0
        self.streak = 0  # right answers in a row
        self.target: Country | None = None
        self.advance()

    def answer(self, correct: bool) -> None:
        self.asked += 1
        self.correct += correct
        self.streak = self.streak + 1 if correct else 0
        if not correct:
            # Move it forward if it is already waiting for the next round.
            self._queue = [c for c in self._queue if c is not self.target]
            self._queue.insert(RETRY_AFTER, self.target)

    def advance(self) -> None:
        """Pick the next target."""
        if len(self._queue) <= RETRY_AFTER:
            taken = {c.id for c in self._queue}
            if self.target:
                taken.add(self.target.id)
            refill = [c for c in self._countries if c.id not in taken]
            random.shuffle(refill)
            self._queue += refill
        self.target = self._queue.pop(0)
