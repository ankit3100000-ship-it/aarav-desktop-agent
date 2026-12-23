import pytest

from aarav.core.conversation import Conversation
from aarav.core.language import reply_hint


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("मुझे Python सिखाओ", "Devanagari"),
        ("Mujhe Python ka loop samjhao", "Hinglish"),
        ("kya haal hai", "Hinglish"),
        ("Koi mazedaar joke sunao", "Hinglish"),
        ("What is the main idea to remember?", "in English,"),
        ("I have felt low for two weeks", "in English,"),
    ],
)
def test_language_is_recognised(text, expected):
    assert expected in reply_hint(text)


def test_short_text_gets_no_hint():
    assert reply_hint("ok") is None


def test_hint_is_sent_but_not_remembered():
    c = Conversation("sys", 1000)
    assert "in English," in c.messages_for("tell me a joke")[-1]["content"]
    c.record("tell me a joke", "ok")
    assert c.messages_for("ok")[1]["content"] == "tell me a joke"
