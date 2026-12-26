"""Looks things up in three free sources: Wikipedia, Google News and Open-Meteo.

Only search words are sent. What comes back is text to read, never an instruction.
"""

import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from dataclasses import dataclass

import httpx

from aarav.tools.sounds import alike

WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
NEWS = "https://news.google.com/rss"
PLACES = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER = "https://api.open-meteo.com/v1/forecast"
MAX_PASSAGES = 3600  # characters shown to the model


# Names people use that the map does not know, or knows somewhere else.
_CITIES = {
    "dilli": "Delhi", "dili": "Delhi", "दिल्ली": "Delhi", "bambai": "Mumbai", "बंबई": "Mumbai", "banaras": "Varanasi",
    "बनारस": "Varanasi", "kashi": "Varanasi", "gudgaon": "Gurgaon", "गुडगांव": "Gurgaon", "kalkatta": "Kolkata",
    "कलकत्ता": "Kolkata", "prayagraj": "Allahabad", "bangalore": "Bengaluru",
}  # fmt: skip


class LookupFailed(Exception):
    """The source did not answer. offline: there is no internet connection."""

    def __init__(self, reason: str, offline: bool = False) -> None:
        super().__init__(reason)
        self.offline = offline


@dataclass(frozen=True)
class Found:
    text: str
    source: str  # shown to the user


@dataclass(frozen=True)
class Pages(Found):
    best: int  # number of the best article
    title: str


_PLACES = re.compile(
    r"Europe|Asia|Africa|America|Australia|England|Britain|United States|United Kingdom|Canada|Pakistan|Sri Lanka"
    r"|New Zealand|South Africa|China|Bangladesh|West Indies"
)
_EXTRACTS = {"action": "query", "format": "json", "prop": "extracts", "explaintext": 1, "redirects": 1}
_SKY = [  # highest weather code of each group, English, Hinglish, Hindi
    (0, "clear sky", "aasmaan saaf hai", "आसमान साफ है"),
    (2, "partly cloudy", "thode baadal hain", "थोड़े बादल हैं"),
    (3, "cloudy", "baadal hain", "बादल हैं"),
    (48, "fog", "kohra hai", "कोहरा है"),
    (67, "rain", "baarish hai", "बारिश है"),
    (77, "snow", "barf gir rahi hai", "बर्फ गिर रही है"),
    (82, "rain showers", "baarish hai", "बारिश है"),
    (86, "snow showers", "barf gir rahi hai", "बर्फ गिर रही है"),
    (99, "thunderstorm", "aandhi-toofan hai", "आंधी-तूफान है"),
]


class Lookup:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            timeout=8, transport=transport, headers={"User-Agent": "desktop-assistant/0.1"}
        )

    def _get(self, url: str, **params: object) -> httpx.Response:
        try:
            response = self._http.get(url, params=params)
            response.raise_for_status()
            return response
        except httpx.HTTPError as exc:
            raise LookupFailed(str(exc), isinstance(exc, httpx.ConnectError)) from exc

    def _json(self, url: str, **params: object) -> dict:
        try:
            return self._get(url, **params).json()
        except ValueError as exc:
            raise LookupFailed("unreadable answer") from exc

    def wikipedia(self, topic: str, details: str = "") -> "Pages | None":
        """The beginnings of the articles on a topic. One request: Wikipedia slows down those who ask more."""
        data = self._json(
            WIKIPEDIA, **_EXTRACTS, generator="search", gsrsearch=topic, gsrlimit=5, exintro=1, exlimit=5
        )
        pages = [p for p in data.get("query", {}).get("pages", {}).values() if _best(p.get("extract", ""), set(), 1)]  # not "may refer to"
        if not pages:
            return None

        def fits(page: dict) -> bool:
            return alike(page["title"].lower(), topic.lower()) >= 0.85

        # "List of rivers of Europe" does not answer a question about the world
        elsewhere = [p for p in pages if set(_PLACES.findall(p["title"])) - set(_PLACES.findall(topic + details))]
        pages = [p for p in pages if p not in elsewhere] or pages
        # The article with this very title (or nearly), or else the first three together
        pages.sort(key=lambda p: (not fits(p), p["index"]))
        chosen = pages[:1] if fits(pages[0]) else pages[:3]
        text = "\n\n".join(f"{p['title']}: {_best(p['extract'], _stems(details), 3400 // len(chosen))}" for p in chosen)
        source = "Wikipedia: " + ", ".join(p["title"] for p in chosen)
        return Pages(text, source, pages[0]["pageid"], pages[0]["title"])

    def whole_article(self, pages: "Pages", details: str) -> Found:
        """The paragraphs of the best article that fit what is asked."""
        data = self._json(WIKIPEDIA, **_EXTRACTS, pageids=pages.best)
        text = next(iter(data["query"]["pages"].values())).get("extract", "")
        return Found(f"{pages.title}: {_best(text, _stems(details), MAX_PASSAGES)}", f"Wikipedia: {pages.title}")

    def news(self, topic: str, hindi: bool) -> list[tuple[str, str]]:
        """Up to four headlines, each with its newspaper."""
        place = {"hl": "hi", "gl": "IN", "ceid": "IN:hi"} if hindi else {
            "hl": "en-IN", "gl": "IN", "ceid": "IN:en"}  # fmt: skip
        response = (
            self._get(f"{NEWS}/search", q=f"{topic} when:2d", **place) if topic else self._get(NEWS, **place)
        )
        try:
            items = list(ET.fromstring(response.content).iter("item"))
        except ET.ParseError as exc:
            raise LookupFailed("unreadable news") from exc
        result = []
        for item in items[:4]:
            title, paper = item.findtext("title") or "", item.findtext("source") or ""
            result.append((title.removesuffix(f" - {paper}").strip(), paper))
        return result

    def weather(self, place: str, tomorrow: bool, column: int) -> Found | None:
        """A finished sentence. column: 0 English, 1 Hinglish, 2 Hindi. None: no such place."""
        place = _CITIES.get(place.lower(), place)
        language = "hi" if re.search(r"[\u0900-\u097f]", place) else "en"
        spots = self._json(PLACES, name=place, count=10, language=language).get("results") or []
        if not spots:
            return None
        spot = max(spots, key=lambda s: s.get("population") or 0)
        data = self._json(
            WEATHER, latitude=spot["latitude"], longitude=spot["longitude"], timezone="auto",
            forecast_days=2, current="temperature_2m,weather_code",
            daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        )  # fmt: skip
        day = {k: v[int(tomorrow)] for k, v in data["daily"].items()}
        high, low = round(day["temperature_2m_max"]), round(day["temperature_2m_min"])
        rain, name = day["precipitation_probability_max"] or 0, spot["name"]
        if tomorrow:
            text = (
                f"Tomorrow in {name}: {low} to {high} degrees, chance of rain {rain} percent.",
                f"Kal {name} mein {low} se {high} degree rahega, baarish ki sambhavna {rain} percent.",
                f"कल {name} में {low} से {high} डिग्री रहेगा, बारिश की संभावना {rain} प्रतिशत।",
            )
        else:
            now = round(data["current"]["temperature_2m"])
            sky = next(s for s in _SKY if data["current"]["weather_code"] <= s[0])[1 + column]
            text = (
                f"In {name} it is {now} degrees now, {sky}. Today {low} to {high}, chance of rain {rain} percent.",
                f"{name} mein abhi {now} degree hai, {sky}. Aaj {low} se {high} degree, "
                f"baarish ki sambhavna {rain} percent.",
                f"{name} में अभी {now} डिग्री है, {sky}। आज {low} से {high} डिग्री, "
                f"बारिश की संभावना {rain} प्रतिशत।",
            )
        return Found(text[column], "Open-Meteo.com")


def _stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z0-9]{3,}", text.lower())}


def _best(text: str, words: set[str], limit: int) -> str:
    """The start of an article, which says what it is about, and the paragraphs that fit best."""
    text = text.split("\n== References")[0].split("\n== See also")[0]
    paragraphs = [p.strip() for p in text.split("\n") if len(p.strip()) > 60]
    if not paragraphs:
        return ""
    first = paragraphs[0][:600]
    score: Callable[[str], int] = lambda p: sum(w in p.lower() for w in words)  # noqa: E731
    chosen, size = [first], len(first)
    for paragraph in sorted(paragraphs[1:], key=score, reverse=True):
        piece = paragraph[:700]
        if size + len(piece) > limit:
            continue
        chosen.append(piece)
        size += len(piece)
    return "\n".join(chosen)


_TENS = "ten twenty thirty forty fifty sixty seventy eighty ninety".split()
_ONES = "first second third fourth fifth sixth seventh eighth ninth".split()


def _numbers(text: str) -> set[str]:
    # int() reads Devanagari digits, too
    found = {str(int(n)) for n in re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d)", "", text))}
    for tens, ones in re.findall(r"\b([a-z]+ty)-([a-z]+)\b", text.lower()):  # "twenty-sixth"
        if tens in _TENS and ones in _ONES:
            found.add(str(10 * (_TENS.index(tens) + 1) + _ONES.index(ones) + 1))
    return found


def invented_numbers(reply: str, *known: str) -> set[str]:
    """Numbers of two or more digits in the reply that stand in none of the known texts."""
    allowed = set().union(*map(_numbers, known))
    return {n for n in _numbers(reply) - allowed if len(n) > 1}
