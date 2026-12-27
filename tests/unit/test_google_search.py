"""Google Search through the Gemini API, against a pretend Google. Nothing goes online here."""

import json
from types import SimpleNamespace

import httpx
import pytest

from aarav.mind.researcher import Researcher
from aarav.tools.google_search import KEY, MODEL, GoogleFailed, GoogleSearch
from aarav.tools.lookup import LookupFailed
from aarav.tools.questions import Question
from aarav.tools.secret_store import SecretStore

TEST_KEY = "not-a-real-key-1234567890"


def reply(text="Murali has 800 wickets.", links=("espn.in",), model=MODEL, **more):
    chunks = [{"web": {"uri": f"https://example.com/{name}", "title": name}} for name in links]
    grounding = {"groundingChunks": chunks, "searchEntryPoint": {"renderedContent": "<div>chips</div>"}}
    return {
        "modelVersion": model,
        "candidates": [{"content": {"parts": [{"text": text}]}, "groundingMetadata": grounding}],
        **more,
    }


def google(answer=None, status=200, seen=None):
    def handle(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=reply() if answer is None else answer)

    search = GoogleSearch(TEST_KEY, httpx.MockTransport(handle))
    search.on = True
    return search


def test_an_answer_with_its_websites():
    seen = []
    answer = google(seen=seen).ask("Most Test wickets?", 2)
    assert answer.text == "Murali has 800 wickets."
    assert answer.links == (("espn.in", "https://example.com/espn.in"),)
    assert answer.suggestions == "<div>chips</div>"
    body = json.loads(seen[0].content)
    assert body["tools"] == [{"google_search": {}}]
    assert "Devanagari" in body["systemInstruction"]["parts"][0]["text"]


def test_the_key_never_stands_in_the_address():
    seen = []
    google(seen=seen).ask("q")
    assert TEST_KEY not in str(seen[0].url) and seen[0].headers["x-goog-api-key"] == TEST_KEY


@pytest.mark.parametrize(
    "status, body, stop",
    [
        (429, {"error": "quota"}, False),
        (429, {"error": "free_tier_requests, limit: 0"}, True),
        (400, {"error": "API key not valid"}, True),
        (403, {}, True),
        (404, {}, True),
        (503, {}, False),
        (200, {}, False),
        (200, reply(links=()), False),  # from memory, not from a search
        (200, reply(text=""), False),
        (200, reply(model="gemini-9-flash"), True),  # a newer model would not be free
    ],
)
def test_no_answer(status, body, stop):
    with pytest.raises(GoogleFailed) as failed:
        google(body, status).ask("q")
    assert failed.value.stop is stop
    assert TEST_KEY not in str(failed.value)


def test_no_internet():
    def handle(request):
        raise httpx.ConnectError("no")

    with pytest.raises(GoogleFailed):
        GoogleSearch(TEST_KEY, httpx.MockTransport(handle)).ask("q")


def test_only_https_links():
    body = reply()
    body["candidates"][0]["groundingMetadata"]["groundingChunks"].append(
        {"web": {"uri": "file:///C:/Windows", "title": "bad"}}
    )
    assert [name for name, _ in google(body).ask("q").links] == ["espn.in"]


def test_what_looks_like_a_key():
    assert KEY.fullmatch(TEST_KEY)
    assert not KEY.fullmatch("hello") and not KEY.fullmatch("two words are not a key at all")


class NoWikipedia:
    def __getattr__(self, name):
        def fail(*_, **__):
            raise LookupFailed("no", offline=True)

        return fail


def researcher(search):
    client = SimpleNamespace(stream_chat=lambda *_, **__: iter(["Something"]))
    return Researcher(client, NoWikipedia(), search)


def fact(text):
    return Question("fact", text, text, False, True)


def test_facts_come_from_google_when_it_is_on():
    r = researcher(google())
    assert list(r.answer(fact("Most Test wickets?"), 0)) == ["Murali has 800 wickets."]
    assert r.source == "Google Search: espn.in" and r.from_google and r.finished


def test_google_is_not_asked_when_off_or_without_a_key():
    for change in ({"on": False}, {"key": ""}):
        seen = []
        search = google(seen=seen)
        for name, value in change.items():
            setattr(search, name, value)
        r = researcher(search)
        list(r.answer(fact("Most Test wickets?"), 0))
        assert not seen and r.from_google is None


def test_weather_and_news_never_go_to_google():
    seen = []
    r = researcher(google(seen=seen))
    for kind in ("weather", "news"):
        list(r.answer(Question(kind, "Delhi", "Delhi", False, True), 0))
    assert not seen


def test_the_next_question_may_refer_to_the_last():
    seen = []
    r = researcher(google(seen=seen))
    list(r.answer(fact("Taj Mahal kisne banaya?"), 1))
    list(r.answer(fact("aur wo kab bana tha?"), 1))
    assert "Taj Mahal" in json.loads(seen[1].content)["contents"][0]["parts"][0]["text"]


@pytest.mark.parametrize("status, still_on", [(429, True), (403, False)])
def test_wikipedia_takes_over(status, still_on):
    search = google({}, status)
    r = researcher(search)
    list(r.answer(fact("Most Test wickets?"), 0))
    assert r.problem and r.from_google is None and search.on is still_on


def test_the_key_store():
    store = SecretStore("AARAV test entry")
    try:
        store.save("first")
        store.save(TEST_KEY)
        assert store.read() == TEST_KEY
    finally:
        store.delete()
    assert store.read() == ""
