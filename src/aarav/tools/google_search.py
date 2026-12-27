"""Answers from Google Search, by way of Google's Gemini API with the owner's own free key."""

import re
from dataclasses import dataclass

import httpx

# The only model for which Google's price list has free searches (500 a day, December 2026)
MODEL = "gemini-2.5-flash-lite"
_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
_LANGUAGE = ("simple English", "simple, everyday spoken Hindi in Devanagari", "simple, everyday spoken Hindi in Devanagari")
_TASK = (
    "Always use Google Search, then answer the question in {}. The user lives in India. Use 1 to 3 short sentences "
    "that sound natural when read aloud, and begin with exactly what is asked. No lists, no markdown, no emoji. "
    "If the search results do not contain a reliable answer, say honestly that you did not find one; never guess."
)
KEY = re.compile(r"[A-Za-z0-9_.\-]{20,200}")


class GoogleFailed(Exception):
    """No answer from Google. The message is for the user; stop: asking again will not help."""

    def __init__(self, reason: str, stop: bool = False) -> None:
        super().__init__(reason)
        self.stop = stop


@dataclass(frozen=True)
class GoogleAnswer:
    text: str
    links: tuple[tuple[str, str], ...]  # name of the website and its address
    suggestions: str  # HTML that Google wants shown with the answer


class GoogleSearch:
    def __init__(self, key: str = "", transport: httpx.BaseTransport | None = None) -> None:
        self.key = key
        self.on = False  # the owner switches it on
        self._http = httpx.Client(timeout=20, transport=transport)

    @property
    def ready(self) -> bool:
        return self.on and bool(self.key)

    def ask(self, question: str, column: int = 0) -> GoogleAnswer:
        body = {
            "systemInstruction": {"parts": [{"text": _TASK.format(_LANGUAGE[column])}]},
            "contents": [{"role": "user", "parts": [{"text": question}]}],
            "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 600},
        }
        try:
            # The key goes into a header, because addresses end up in logs
            response = self._http.post(_URL, json=body, headers={"x-goog-api-key": self.key})
        except httpx.HTTPError:
            raise GoogleFailed("Google could not be reached.") from None
        if response.status_code != 200:
            raise _failure(response)
        try:
            return _read(response.json())
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise GoogleFailed("Google sent no usable answer.") from None


def _failure(response: httpx.Response) -> GoogleFailed:
    if response.status_code == 429:
        if "limit: 0" in response.text:  # not used up: this key never had free searches
            return GoogleFailed("Google does not offer this free search with your key.", stop=True)
        return GoogleFailed("Google's free limit is used up for now.")
    if response.status_code in (401, 403) or "API_KEY_INVALID" in response.text or "API key" in response.text:
        return GoogleFailed("Google did not accept the key. Please check it under 'Google key...'.", stop=True)
    if response.status_code in (400, 404):
        return GoogleFailed("Google does not offer this free search with your key.", stop=True)
    return GoogleFailed(f"Google does not answer right now ({response.status_code}).")


def _read(data: dict) -> GoogleAnswer:
    if not data.get("modelVersion", MODEL).startswith(MODEL):
        # Google sends requests for retired models to newer ones, whose searches are not free
        raise GoogleFailed("Google has replaced the free model, so I stopped asking it.", stop=True)
    candidate = data["candidates"][0]
    text = "".join(p.get("text", "") for p in candidate["content"]["parts"] if not p.get("thought")).strip()
    grounding = candidate.get("groundingMetadata") or {}
    links = {}
    for chunk in grounding.get("groundingChunks") or []:
        address = (web := chunk.get("web") or {}).get("uri", "")
        if address.startswith("https://"):
            links.setdefault(web.get("title") or "website", address)
    if not text or not links:  # from the model's memory, not from a search
        raise GoogleFailed("Google found nothing on that.")
    suggestions = (grounding.get("searchEntryPoint") or {}).get("renderedContent", "")
    return GoogleAnswer(text, tuple(links.items()), suggestions)
