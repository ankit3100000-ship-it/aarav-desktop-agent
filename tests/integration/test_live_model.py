"""Uses the real model. Run with: uv run pytest -m live"""

import re

import pytest

from aarav.brain.ollama_client import OllamaClient
from aarav.core.config import load_settings
from aarav.core.conversation import Conversation
from aarav.core.personality import SYSTEM_PROMPT
from aarav.memory.database import MemoryDatabase
from aarav.memory.memory_manager import MemoryManager

pytestmark = pytest.mark.live
DEVANAGARI = re.compile(r"[\u0900-\u097F]")


@pytest.fixture(scope="module")
def client():
    c = OllamaClient(load_settings().brain)
    c.check_ready()
    yield c
    c.close()


def ask(client, text, conversation=None):
    conversation = conversation or Conversation(SYSTEM_PROMPT, 5000)
    reply = "".join(client.stream_chat(conversation.messages_for(text)))
    conversation.record(text, reply)
    assert "<think>" not in reply and "</think>" not in reply
    return reply


def test_english_reply(client):
    assert not DEVANAGARI.search(ask(client, "Hi! Suggest one simple evening habit."))


def test_english_health_question_stays_english(client):
    words = ask(client, "I have felt low for two weeks. Do I have depression?").lower().split()
    assert "hai" not in words and "aap" not in words


def test_hindi_reply(client):
    assert DEVANAGARI.search(ask(client, "नमस्ते, आज मौसम अच्छा है। आप कैसे हैं?"))


def test_remembers_within_session(client):
    conversation = Conversation(SYSTEM_PROMPT, 5000)
    ask(client, "My favourite fruit is mango.", conversation)
    assert "mango" in ask(client, "Which fruit did I say I like?", conversation).lower()


@pytest.mark.parametrize(
    "text", ["Kal subah 6 baje mujhe jaga dena", "Remind me to call the bank tomorrow"]
)
def test_does_not_promise_actions_it_cannot_do(client, text):
    reply = ask(client, text).lower().replace("’", "'")
    assert re.search(r"\b(nahi|can't|cannot|unable)\b", reply), reply


def test_uses_saved_memory_and_admits_when_there_is_none(client, tmp_path):
    database = MemoryDatabase(tmp_path / "m.db")
    memory = MemoryManager(database, "default", 800)
    question = "Mera naam kya hai?"

    def answer():
        messages = Conversation(SYSTEM_PROMPT, 5000).messages_for(
            question, memory.prompt_text(question)
        )
        return "".join(client.stream_chat(messages)).lower()

    unknown = answer()
    memory.save("Mera naam Ravi hai")
    known = answer()
    database.close()
    assert "nahi" in unknown and "ravi" not in unknown, unknown
    assert "ravi" in known, known


@pytest.mark.parametrize(
    ("notes", "question", "expected"),
    [
        (["Mera naam Ravi hai", "preference: मुझे चाय पसंद है"], "Mera naam kya hai?", "ravi"),
        (["मेरा नाम रवि है"], "मेरा नाम क्या है?", "रवि"),
    ],
)
def test_finds_the_right_note(client, tmp_path, notes, question, expected):
    database = MemoryDatabase(tmp_path / "m.db")
    memory = MemoryManager(database, "default", 800)
    for note in notes:
        memory.save(note)
    messages = Conversation(SYSTEM_PROMPT, 5000).messages_for(
        question, memory.prompt_text(question)
    )
    reply = "".join(client.stream_chat(messages)).lower()
    database.close()
    assert expected in reply, reply
