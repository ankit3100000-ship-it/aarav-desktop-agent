from datetime import datetime

import pytest

from aarav.core.conversation import Conversation
from aarav.core.limits import limit_hint, promise_correction


@pytest.mark.parametrize(
    "text",
    [
        "Remind me to call the bank tomorrow",
        "Can you open Chrome",
        "Kal subah 6 baje mujhe jaga dena",
        "Shaam ko dawai lene ki yaad dila dena",
        "Papa ko message bhej do",
        "Downloads folder saaf kar do",
        "मुझे दवाई की याद दिला देना",
        "शाम को दवाय लेने की यादिला देना",
    ],
)
def test_action_requests_are_spotted(text):
    assert limit_hint(text)


@pytest.mark.parametrize(
    "text",
    ["Mujhe apne school ki yaad aati hai", "How do I open a file in Python?", "Ek joke sunao"],
)
def test_ordinary_chat_is_left_alone(text):
    assert limit_hint(text) is None


def test_limit_is_sent_to_the_model():
    sent = Conversation("sys", 1000).messages_for("Remind me to drink water")[-1]["content"]
    assert "Do not promise" in sent and "in English," in sent


@pytest.mark.parametrize(
    ("reply", "part"),
    [
        ("Sure! I’ll remind you to call the bank.", "Sorry"),
        ("Theek hai, main aapko kal 6 baje jaga dunga.", "Maaf"),
        ("Aapko shaam ko dawai ki yaad dila deta hoon.", "Maaf"),
        ("मैं आपको शाम को दवा लेने की याद दिलाऊँगा।", "माफ़"),
    ],
)
def test_false_promises_are_corrected(reply, part):
    assert part in promise_correction(reply)


@pytest.mark.parametrize(
    "reply",
    [
        "I can't remind you, but your phone can.",
        "Main yaad nahi dila sakta. Aap phone mein alarm laga lijiye.",
        "मैं याद नहीं दिला सकता।",
        "I will explain lists with an example.",
    ],
)
def test_honest_replies_are_not_corrected(reply):
    assert promise_correction(reply) is None


@pytest.mark.parametrize(
    "text",
    [
        "आज मौसम कैसा है?",
        "Aaj mausam kaisa hai",
        "What's the weather like today?",
        "aaj ki taaza khabar batao",
        "India ka cricket score kya hai",
        "aaj sone ka bhav kya hai",
    ],
)
def test_live_facts_are_not_invented(text):
    assert "no internet" in limit_hint(text)


@pytest.mark.parametrize("text", ["Abhi kitne baje hain?", "what is the date", "आज क्या तारीख है"])
def test_time_comes_from_the_clock(text):
    assert "25 December 2026, 04:05 PM" in limit_hint(text, datetime(2026, 12, 25, 16, 5))


def test_talking_about_weather_is_fine():
    assert limit_hint("Mujhe barish ka mausam pasand hai") is None
