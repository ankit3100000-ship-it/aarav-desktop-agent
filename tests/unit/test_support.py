import json

import pytest

from aarav.mind.support import EXERCISES, Support


def test_he_listens_first_then_offers_then_helps(tmp_path):
    support = Support(tmp_path / "helped.json")
    first = support.answer("aaj mera mann bahut udaas hai", "hinglish")
    assert first.endswith("?") and "aazmayein" not in first
    assert support.answer("dost ne baat karna band kar diya", "hinglish") is None
    assert "Hinglish" in support.note()
    assert "aazmayein" in support.after_reply()
    assert EXERCISES["small_step"].hinglish in support.answer("haan", "hinglish")
    assert "Achha laga" in support.answer("haan thoda halka laga", "hinglish")
    assert json.loads((tmp_path / "helped.json").read_text()) == {"small_step": [1, 1]}


def test_he_learns_what_helps_and_writes_only_numbers(tmp_path):
    file = tmp_path / "helped.json"
    file.write_text(json.dumps({"small_step": [0, 4], "friend": [3, 3]}))
    support = Support(file)
    support.answer("main bahut dukhi hoon", "hinglish")
    support.answer("papa se baat nahi hoti", "hinglish")
    support.after_reply()
    assert EXERCISES["friend"].hinglish in support.answer("haan", "hinglish")
    support.answer("nahi", "hinglish")
    assert json.loads(file.read_text()) == {"small_step": [0, 4], "friend": [3, 4]}


def test_a_private_chat_teaches_nothing(tmp_path):
    support = Support(tmp_path / "helped.json")
    support.keep_results = False
    support.answer("mujhe ghabrahat ho rahi hai", "hinglish")
    support.answer("kal interview hai", "hinglish")
    support.after_reply()
    support.answer("haan", "hinglish")
    support.answer("haan", "hinglish")
    assert not (tmp_path / "helped.json").exists()


def test_a_no_to_the_offer_is_respected():
    support = Support()
    support.answer("I feel lonely", "english")
    support.answer("I moved to a new city", "english")
    assert support.after_reply()
    assert support.answer("no", "english") is None
    assert support.after_reply() is None


def test_long_trouble_brings_the_helpline_once():
    support = Support()
    assert "14416" in support.answer("do hafte se mann nahi lag raha", "hinglish")
    support.answer("bas aise hi", "hinglish")
    assert "14416" not in (support.after_reply() or "")


@pytest.mark.parametrize(
    "text", ["chinta mat karo", "mera dost udaas hai", "tum udaas ho kya", "depression kya hota hai",
             "main akela ja raha hoon", "aaj mausam achha hai"]
)  # fmt: skip
def test_no_written_opening_when_it_is_not_about_him(text):
    assert Support().answer(text, "hinglish") is None


def test_grief_starts_afresh():
    support = Support()
    support.answer("mann nahi lag raha", "hinglish")
    assert "afsos" in support.answer("meri nani guzar gayi", "hinglish")


@pytest.mark.parametrize(
    "text", ["main khush hoon", "ab main bahut khush hoon", "मैं खुश हूँ।", "मैं कुश हूं", "main dukhi nahi hoon", "ab theek hoon"]
)
def test_good_news_ends_the_careful_talk(text):
    support = Support()
    support.answer("mera mann udaas hai", "hinglish")
    assert "achha laga" in support.answer(text, "hinglish")
    assert not support.active and support.note() == "" and support.after_reply() is None


@pytest.mark.parametrize(
    "text", ["main khush hoon", "main dukhi nahi hoon, main khush hoon", "मुझे कोई टेंशन नहीं है", "I am not sad"]
)
def test_happy_people_are_not_consoled(text):
    support = Support()
    assert support.answer(text, "hinglish") is None and not support.active


@pytest.mark.parametrize("text", ["main khush nahi hoon", "मैं खुश नहीं हूँ", "tension nahi jaa rahi", "khush hoon par akela lagta hai"])
def test_sadness_with_these_words_is_still_heard(text):
    support = Support()
    assert support.answer(text, "hinglish") and support.active
