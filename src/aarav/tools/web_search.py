"""Searches the whole web with Tavily, using the owner's own free key."""

import re
from dataclasses import dataclass

import httpx

_URL = "https://api.tavily.com/search"
KEY = re.compile(r"[A-Za-z0-9_.\-]{20,200}")
# Says about itself that the websites do not agree, or that it found nothing
_UNSURE = re.compile(
    r"conflicting|contradict|definitive answer|(?:do|does|did) not (?:\w+ )?(?:provide|contain|mention|specify|state)"
    r"|no (?:specific |clear )?information|unclear|cannot (?:be )?determine",
    re.IGNORECASE,
)
_ABOUT_SOURCES = re.compile(r"\bsources?\b|\baccording to\b.*\.(?:com|in|org)\b", re.IGNORECASE)
_SOURCES_SAY = re.compile(r"^(?:according to|based on) [^,]*,\s*|^(?:the )?(?:\w+ )?sources (?:say|indicate|state|show) that ", re.IGNORECASE)
_SENTENCES = re.compile(r"(?:(?<=[a-z0-9)%]{2}[.!?])|(?<=[A-Z]{2}[.!?]))\s+(?=[A-Z])")  # not after "Dr." or "B. R."


class WebFailed(Exception):
    """No answer from the web. The message is for the user; stop: asking again will not help."""

    def __init__(self, reason: str, stop: bool = False) -> None:
        super().__init__(reason)
        self.stop = stop


@dataclass(frozen=True)
class WebAnswer:
    text: str  # English, or "" when the websites do not agree
    links: tuple[tuple[str, str], ...]  # name of the website and its address


class WebSearch:
    def __init__(self, key: str = "", transport: httpx.BaseTransport | None = None) -> None:
        self.key = key
        self.on = True  # does nothing without a key
        self._http = httpx.Client(timeout=15, transport=transport)

    @property
    def ready(self) -> bool:
        return self.on and bool(self.key)

    def ask(self, question: str) -> WebAnswer:
        """One search costs one of the 1,000 free credits a month."""
        body = {"query": question[:400], "search_depth": "basic", "max_results": 5, "include_answer": "basic"}
        try:
            response = self._http.post(_URL, json=body, headers={"Authorization": f"Bearer {self.key}"})
        except httpx.HTTPError:
            raise WebFailed("The web search could not be reached.") from None
        if response.status_code in (401, 403):
            raise WebFailed("Tavily did not accept the key. Please check it under 'Web search key...'.", stop=True)
        if response.status_code in (429, 432, 433):
            raise WebFailed("The free web searches are used up for now.")
        if response.status_code != 200:
            raise WebFailed(f"The web search does not answer right now ({response.status_code}).")
        try:
            return _read(response.json())
        except (ValueError, KeyError, TypeError, AttributeError):
            raise WebFailed("The web search sent no usable answer.") from None


def _read(data: dict) -> WebAnswer:
    links = {}
    for result in data["results"]:
        address = result["url"]
        if address.startswith("https://"):
            links.setdefault(httpx.URL(address).host.removeprefix("www."), address)
    answer = (data.get("answer") or "").strip()
    if not answer or not links:
        raise WebFailed("The web search found nothing on that.")
    if _UNSURE.search(answer):
        return WebAnswer("", tuple(links.items()))
    first, *more = _SENTENCES.split(_SOURCES_SAY.sub("", " ".join(answer.split())))
    more = [s for s in more if not _ABOUT_SOURCES.search(s)]  # the links are shown anyway
    return WebAnswer(" ".join([first[:1].upper() + first[1:], *more[:1]]), tuple(links.items()))
