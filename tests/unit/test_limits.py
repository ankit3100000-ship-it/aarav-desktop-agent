import pytest

from aarav.core.conversation import Conversation
from aarav.core.limits import limit_hint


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
