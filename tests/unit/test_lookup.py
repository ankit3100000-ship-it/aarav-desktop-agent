import httpx
import pytest

from aarav.core.assistant import Assistant
from aarav.core.conversation import Conversation
from aarav.mind.researcher import Researcher
from aarav.tools.lookup import Lookup, invented_numbers
from aarav.tools.questions import as_place, understand


@pytest.mark.parametrize(
    ("text", "kind", "about"),
    [("Konark ka Surya Mandir kisne banwaya tha?", "fact", ""), ("भारत का प्रधानमंत्री कौन है?", "fact", ""),
     ("mujhe batao ki black hole kya hota hai", "fact", ""), ("मुझे विराट कोहली के बारे में बताओ", "fact", ""), ("who invented the telephone", "fact", ""),
     ("aaj ki khabar sunao", "news", ""), ("cricket ki khabar batao", "news", "cricket"),
     ("kal dilli ka mausam kaisa rahega", "weather", "dilli"), ("आज जयपुर का मौसम कैसा है?", "weather", "जयपुर")],
)  # fmt: skip
def test_questions_that_are_looked_up(text, kind, about):
    question = understand(text)
    assert (question.kind, question.about) == (kind, about)


@pytest.mark.parametrize(
    "text",
    ["tum kaun ho", "mera naam kya hai", "main kya karun", "मुझे नींद क्यों नहीं आती", "meri girlfriend kab maanegi",
     "mujhe batao mujhe neend kyun nahi aati", "mujhe apne dukh ke baare mein batana hai", "मुझे इतना डर क्यों लगता है",
     "kaise ho", "क्या चल रहा है", "9876543210 kiska number hai", "a@b.com kiska hai", "kitna pyara din hai na",
     "mausam bahut achha hai", "Python me loop kya hota hai?", "aaj main bahut khush hoon", "why does she hate me"],
)  # fmt: skip
def test_personal_and_small_talk_never_goes_online(text):
    assert understand(text) is None


def test_the_answer_to_which_city():
    assert as_place("Jaipur ka") == "jaipur" and as_place("जयपुर") == "जयपुर"
    assert as_place("mujhe nahi pata yaar chhodo") == ""


def test_invented_numbers_are_found():
    assert invented_numbers("१२५० में, 26 वें", "about 1,250 CE, the twenty-sixth") == set()
    assert invented_numbers("in 1984", "in 1947") == {"1984"}


class Model:
    """Answers by what it is asked to do, and remembers what it saw."""

    def __init__(self, title="Taj Mahal", read=("Shah Jahan built it in 1632.",), hindi="शाहजहाँ ने 1632 में बनवाया।"):
        self.title, self.read, self.hindi, self.seen = title, list(read), hindi, []

    def stream_chat(self, messages, temperature=None):
        task, text = messages[0]["content"], messages[-1]["content"]
        self.seen.append((task, text))
        if task.startswith("Translate the user"):
            yield "Who built the Taj Mahal?"
        elif task.startswith("Write the title"):
            yield self.title
        elif task.startswith("You answer"):
            yield self.read.pop(0) if self.read else "NOT FOUND"
        elif task.startswith("Translate the text"):
            yield self.hindi
        else:
            yield "ordinary"


class Web:
    def __init__(self, status=200, error=None):
        self.asked, self.status, self.error = [], status, error

    def __call__(self, request):
        self.asked.append(request.url)
        if self.error:
            raise self.error
        if "wikipedia" in request.url.host:
            page = {"pageid": 7, "index": 1, "title": "Taj Mahal", "extract": "Shah Jahan had it built in 1632. " * 4}
            return httpx.Response(self.status, json={"query": {"pages": {"7": page}}})
        if "google" in request.url.host:
            item = "<item><title>Big match won - Paper</title><source>Paper</source></item>"
            return httpx.Response(200, text=f"<rss><channel>{item}</channel></rss>")
        if "geocoding" in request.url.host:
            spots = [{"name": "Small", "latitude": 1, "longitude": 1}, {"name": "Delhi", "latitude": 28, "longitude": 77, "population": 9}]
            return httpx.Response(200, json={"results": spots})
        daily = {"temperature_2m_max": [30, 25], "temperature_2m_min": [20, 15], "precipitation_probability_max": [5, None]}
        return httpx.Response(200, json={"current": {"temperature_2m": 24.6, "weather_code": 0}, "daily": daily})


class NoMemory:
    def prompt_text(self, _text):
        return "SECRET NOTE"


def assistant(model=None, web=None):
    model, web = model or Model(), web or Web()
    a = Assistant(model, Conversation("sys", 1000), NoMemory(), researcher=Researcher(model, Lookup(httpx.MockTransport(web))))
    return a, model, web


def ask(a, text):
    turn = a.prepare(text)
    reply = turn.fixed_reply or "".join(a.stream(turn))
    a.finish(turn, reply)
    return reply


def test_a_fact_comes_from_the_source_in_hindi():
    a, model, web = assistant()
    assert ask(a, "Taj Mahal kisne banwaya tha?") == "शाहजहाँ ने 1632 में बनवाया।"
    assert a.source == "Wikipedia: Taj Mahal" and len(web.asked) == 1
    assert not any("SECRET" in text for _, text in model.seen)


def test_an_answer_with_invented_numbers_is_refused():
    a, _, _ = assistant(Model(read=["Built in 1999."] * 9))
    assert "pakka jawab" in ask(a, "Taj Mahal kisne banwaya tha?") and not a.source


def test_wrong_hindi_gives_way_to_the_correct_english():
    a, _, _ = assistant(Model(hindi="शाहjahan ने 1777 में"))
    assert ask(a, "Taj Mahal kisne banwaya tha?") == "Shah Jahan built it in 1632."


@pytest.mark.parametrize(
    ("web", "words"), [(Web(429), "Ek minute baad"), (Web(error=httpx.ConnectError("off")), "internet se jud nahi")]
)
def test_problems_are_told_instead_of_guessing(web, words):
    a, _, _ = assistant(web=web)
    assert words in ask(a, "Taj Mahal kisne banwaya tha?")


def test_an_unchecked_explanation_says_so():
    a, _, _ = assistant(web=Web(429))
    reply = ask(a, "black hole kya hota hai")
    assert "jaanch nahi paaya" in reply and reply.endswith("ordinary")


def test_the_model_can_say_it_is_ordinary_talk():
    a, _, web = assistant(Model(title="NONE"))
    assert ask(a, "zindagi kya hoti hai") == "ordinary" and not web.asked


def test_a_clear_question_is_looked_up_even_if_the_model_says_no():
    a, _, web = assistant(Model(title="NONE"))
    assert "1632" in ask(a, "Taj Mahal kisne banwaya tha?") and web.asked


def test_a_remembered_office_holder_is_never_looked_up():
    class Office(Model):
        def stream_chat(self, messages, temperature=None):
            if messages[0]["content"].startswith("Translate the user"):
                yield "Who is the governor of the Reserve Bank of India?"
            else:
                yield from super().stream_chat(messages, temperature)

    a, _, web = assistant(Office(title="Shaktikanta Das"))
    ask(a, "RBI ke governor kaun hain?")
    assert web.asked and not any("Shaktikanta" in str(url) for url in web.asked)


def test_weather_and_the_question_for_the_city():
    a, model, _ = assistant()
    assert ask(a, "mausam kaisa hai") == "Kis sheher ka mausam?"
    assert "Delhi" in (reply := ask(a, "Dilli")) and "25 degree" in reply
    assert "15 se 25" in ask(a, "kal dilli ka mausam kaisa rahega")
    assert not model.seen  # worded by code


def test_news_is_read_out_as_it_stands():
    a, model, _ = assistant()
    assert "1. Big match won." in ask(a, "aaj ki khabar sunao")
    assert a.source == "Google News: Paper" and not model.seen


@pytest.mark.parametrize("how", ["private", "switched off", "sad"])
def test_nothing_is_sent_when_it_must_not_be(how):
    a, _, web = assistant()
    if how == "private":
        a.set_private(True)
    elif how == "switched off":
        a.online = False
    else:
        ask(a, "mera mann udaas hai")
    ask(a, "Taj Mahal kisne banwaya tha?")
    assert not web.asked
