"""The search of the whole web, against a pretend Tavily. Nothing goes online here."""

import json
from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from aarav.mind.researcher import Researcher
from aarav.tools.lookup import LookupFailed
from aarav.tools.questions import Question, search_topic
from aarav.tools.secret_store import SecretStore
from aarav.tools.web_search import KEY, WebFailed, WebSearch

TEST_KEY = "not-a-real-key-1234567890"


def reply(answer="Murali has 800 wickets.", sites=("https://www.espn.in/records",)):
    return {"answer": answer, "results": [{"url": site, "title": "t", "content": "c"} for site in sites]}


def web(answer=None, status=200, seen=None):
    def handle(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=reply() if answer is None else answer)

    return WebSearch(TEST_KEY, httpx.MockTransport(handle))


def test_an_answer_with_its_websites():
    seen = []
    answer = web(seen=seen).ask("Most Test wickets?")
    assert answer.text == "Murali has 800 wickets."
    assert answer.links == (("espn.in", "https://www.espn.in/records"),)
    assert json.loads(seen[0].content)["search_depth"] == "basic"  # advanced costs twice as much
    assert TEST_KEY not in str(seen[0].url) and TEST_KEY not in seen[0].content.decode()


@pytest.mark.parametrize(
    "long, short",
    [
        ("He is in the BJP. He is 58. He has a dog.", "He is in the BJP. He is 58."),
        ("Dr. B. R. Ambedkar wrote it. He was born in 1891.", "Dr. B. R. Ambedkar wrote it. He was born in 1891."),
        ("Murali has 800. This is according to multiple sources, including x.com. He played 133 matches.",
         "Murali has 800. He played 133 matches."),
        ("Murali holds it, according to multiple sources. Next one. More.", "Murali holds it, according to multiple sources. Next one."),
        ("According to several sources, the river is Ganga. It is long.", "The river is Ganga. It is long."),
    ],
)  # fmt: skip
def test_the_answer_is_short_enough_to_say(long, short):
    assert web(reply(long)).ask("q").text == short


@pytest.mark.parametrize(
    "answer",
    [
        "The sources provide conflicting information on the price.",
        "It is KKR. The sources do not provide a definitive answer.",
    ],
)
def test_websites_that_do_not_agree(answer):
    found = web(reply(answer)).ask("q")
    assert found.text == "" and found.links


@pytest.mark.parametrize(
    "status, body, stop",
    [
        (401, {}, True),
        (429, {}, False),
        (432, {}, False),
        (500, {}, False),
        (200, {}, False),
        (200, reply(sites=()), False),
        (200, reply(answer=None), False),
        (200, reply(sites=("file:///C:/Windows",)), False),
    ],
)
def test_no_answer(status, body, stop):
    with pytest.raises(WebFailed) as failed:
        web(body, status).ask("q")
    assert failed.value.stop is stop and TEST_KEY not in str(failed.value)


def test_no_internet():
    def handle(request):
        raise httpx.ConnectError("no")

    with pytest.raises(WebFailed):
        WebSearch(TEST_KEY, httpx.MockTransport(handle)).ask("q")


def test_what_looks_like_a_key():
    assert KEY.fullmatch(TEST_KEY)
    assert not KEY.fullmatch("hello") and not KEY.fullmatch("two words are not a key at all")


class NoWikipedia:
    def __getattr__(self, name):
        def fail(*_, **__):
            raise LookupFailed("no", offline=True)

        return fail


class Echo:
    """A chat model that repeats what it is given; as a title that is never NONE."""

    def __init__(self, title=None):
        self.title = title

    def stream_chat(self, messages, temperature=None):
        if self.title and "title" in messages[0]["content"]:
            return iter([self.title])
        return iter([messages[-1]["content"].splitlines()[-1]])


def researcher(search, title=None):
    return Researcher(Echo(title), NoWikipedia(), search)


def fact(text, strict=True):
    return Question("fact", text, text, False, strict)


def sent(request):
    return json.loads(request.content)["query"]


def test_facts_come_from_the_web_when_there_is_a_key():
    r = researcher(web())
    assert list(r.answer(fact("Most Test wickets?"), 0)) == ["Murali has 800 wickets."]
    assert r.source == "Web: espn.in" and r.links and r.finished


def test_disagreement_is_said_and_the_links_are_shown():
    r = researcher(web(reply("There is conflicting information.")))
    assert "do not agree" in list(r.answer(fact("Gold rate?"), 0))[0]
    assert r.links


def test_the_date_goes_along_only_when_it_matters():
    seen = []
    r = researcher(web(seen=seen))
    list(r.answer(fact("Who won the last IPL?"), 0))
    list(r.answer(fact("Who built the Taj Mahal?"), 0))
    assert str(date.today().year) in sent(seen[0]) and sent(seen[1]) == "Who built the Taj Mahal"


def test_nothing_is_searched_when_off_without_a_key_or_in_small_talk():
    for change in ({"on": False}, {"key": ""}, {}):
        seen = []
        search = web(seen=seen)
        for name, value in change.items():
            setattr(search, name, value)
        r = researcher(search, title=None if change else "NONE")
        list(r.answer(fact("Kaisa laga?", strict=False), 0))
        assert not seen and not r.links


def test_weather_and_news_keep_their_sources():
    seen = []
    r = researcher(web(seen=seen))
    for kind in ("weather", "news"):
        list(r.answer(Question(kind, "Delhi", "Delhi", False, True), 0))
    assert not seen


@pytest.mark.parametrize("status, still_on", [(429, True), (401, False)])
def test_wikipedia_takes_over(status, still_on):
    search = web({}, status)
    r = researcher(search)
    list(r.answer(fact("Most Test wickets?"), 0))
    assert r.problem and not r.links and search.on is still_on


def test_the_key_store():
    store = SecretStore("AARAV test entry")
    try:
        store.save("first")
        store.save(TEST_KEY)
        assert store.read() == TEST_KEY
    finally:
        store.delete()
    assert store.read() == ""


def test_he_becomes_a_name_before_searching():
    seen = []
    r = researcher(web(seen=seen))
    r.client.stream_chat = lambda messages, temperature=None: iter(
        ["How many matches did Murali play?" if "understood alone" in messages[0]["content"] else messages[-1]["content"].splitlines()[-1]]
    )
    list(r.answer(fact("Who has the most Test wickets?"), 0))
    list(r.answer(fact("How many matches did he play?"), 0))
    assert sent(seen[1]) == "How many matches did Murali play"


def test_prices_of_today_are_searched_and_news_takes_over():
    seen = []
    price = Question("news", "Gold price in Delhi today?", "gold delhi", live=True)
    r = researcher(web(seen=seen))
    answer = list(r.answer(price, 0))[0]
    assert "may not be from today" in answer and "Murali has 800 wickets." in answer
    assert sent(seen[0]).endswith(" in India")
    assert str(date.today().year) not in sent(seen[0])  # or an old price is called today's
    r = researcher(web({}, 429))
    r._lookup = SimpleNamespace(news=lambda topic, hindi: [("Gold is up", "Mint")])
    assert "Gold is up" in list(r.answer(price, 0))[0] and r.source.startswith("Google News")


@pytest.mark.parametrize(
    "text, topic",
    [
        ("internet par search karo Virat Kohli", "virat kohli"),
        ("mujhe internet se search karke batao ki dengue ke lakshan kya hain", "dengue ke lakshan kya hain"),
        ("इंटरनेट पर सर्च करो सबसे महंगी कार", "सबसे महंगी कार"),
        ("गूगल करके बताओ ताजमहल किसने बनाया", "ताजमहल किसने बनाया"),
        ("search the internet for best laptops", "best laptops"),
        ("net pe search karo", ""),
        ("internet par search mat karo", None),
        ("google kholo", None),
        ("google chrome kholo", None),
        ("Downloads mein resume search karo", None),
        ("resume dhoondo", None),
        ("internet nahi chal raha", None),
    ],
)
def test_orders_to_search(text, topic):
    assert search_topic(text) == topic


def assistant(tmp_path):
    from aarav.core.assistant import Assistant
    from aarav.core.conversation import Conversation
    from aarav.memory.database import MemoryDatabase
    from aarav.memory.memory_manager import MemoryManager
    from aarav.mind.support import Support

    memory = MemoryManager(MemoryDatabase(tmp_path / "m.db"), "default", 800)
    return Assistant(Echo(), Conversation("sys", 2000), memory, support=Support(), researcher=researcher(web()))


def test_an_order_is_obeyed_even_after_a_sad_moment(tmp_path):
    a = assistant(tmp_path)
    a.prepare("main bahut dukhi hoon")
    assert a.support.active and not a.prepare("Bihar ka mukhyamantri kaun hai").question
    turn = a.prepare("internet se search karke batao Bihar ka mukhyamantri kaun hai")
    assert turn.question.text == "bihar ka mukhyamantri kaun hai"
    assert list(a.stream(turn)) == ["Murali has 800 wickets."]


def test_an_order_without_a_topic(tmp_path):
    a = assistant(tmp_path)
    assert a.prepare("internet se search karo").fixed_reply == "Kya search karun?"
    assert a.prepare("Virat Kohli").question.text == "Virat Kohli"
    a.new_chat()
    a.prepare("Bihar ka mukhyamantri kaun hai")
    assert a.prepare("internet se search karke batao").question.text == "Bihar ka mukhyamantri kaun hai"
    a.prepare("meri dost mujhse naraz hai")
    assert a.prepare("internet se search karke batao").fixed_reply  # not sent without being told what


def test_an_order_never_leaves_a_private_chat_or_sends_numbers(tmp_path):
    a = assistant(tmp_path)
    assert a.prepare("net par search karo 98765 43210").fixed_reply
    a.online = False
    assert a.prepare("internet par search karo Virat Kohli").fixed_reply
    a.online = True
    a.set_private(True)
    turn = a.prepare("internet par search karo Virat Kohli")
    assert turn.fixed_reply and not turn.question


def test_another_model_also_answers_the_questions(tmp_path):
    a = assistant(tmp_path)
    other = Echo()
    a.use_client(other)
    assert a.client is a.researcher.client is other
