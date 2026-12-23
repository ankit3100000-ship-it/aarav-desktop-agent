import pytest

from aarav.brain.ollama_client import BrainError
from aarav.core.assistant import Assistant
from aarav.core.conversation import Conversation
from aarav.core.session import ChatSession
from aarav.memory.database import MemoryDatabase
from aarav.memory.memory_manager import MemoryManager


class FakeClient:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.seen = []

    def stream_chat(self, messages):
        self.seen.append([m["content"] for m in messages])
        reply = next(self.replies, "ok")
        if isinstance(reply, BaseException):
            yield "half"
            raise reply
        yield reply


@pytest.fixture
def run(monkeypatch, tmp_path):
    database = MemoryDatabase(tmp_path / "m.db")
    memory = MemoryManager(database, "default", 800)

    def no_voice():
        raise RuntimeError("no voice in this test")

    def go(inputs, replies=(), load_voice=no_voice):
        lines = iter(inputs)

        def fake_input(_prompt):
            try:
                return next(lines)
            except StopIteration:
                raise EOFError from None

        monkeypatch.setattr("builtins.input", fake_input)
        client = FakeClient(replies)
        assistant = Assistant(client, Conversation("sys", 1000), memory)
        ChatSession(assistant, tmp_path, load_voice).run()
        return client.seen

    go.memory = memory
    go.dir = tmp_path
    yield go
    database.close()


def test_context_then_new_chat(run):
    seen = run(["a", "b", "/new", "", "c", "/exit"], ["A", "B", "C"])
    assert seen == [["sys", "a"], ["sys", "a", "A", "b"], ["sys", "c"]]


def test_failed_or_stopped_reply_is_not_remembered(run, capsys):
    seen = run(["a", "b", "c"], [BrainError("down"), KeyboardInterrupt(), "C"])
    assert seen[-1] == ["sys", "c"]
    out = capsys.readouterr().out
    assert "[Problem] down" in out and "[Stopped]" in out


def test_crisis_message_never_reaches_the_model(run, capsys):
    seen = run(["main marna chahta hoon", "ok"])
    assert "14416" in capsys.readouterr().out
    assert len(seen) == 1 and seen[0][-1] == "ok"


@pytest.mark.parametrize(
    "text",
    [
        "/remember mujhe chai pasand hai",
        "yaad rakhna ki mujhe chai pasand hai",
        "Remember that mujhe chai pasand hai",
        "याद रखना कि mujhe chai pasand hai",
    ],
)
def test_nothing_is_saved_without_a_yes(run, text):
    run([text, "no", text, ""])
    assert run.memory.all() == []
    assert run([text, "haan"]) == []  # handled by code, not by the model
    assert [m.content for m in run.memory.all()] == ["mujhe chai pasand hai"]


def test_ordinary_chat_is_never_saved(run):
    run(["Mera naam Ravi hai", "yaad hai kal kya hua?"])
    assert run.memory.all() == []


def test_memory_reaches_the_model_until_deleted(run):
    run.memory.save("chai pasand hai")
    number = run.memory.all()[0].id
    seen = run(["hello", f"/forget {number}", "hello"])
    assert "chai pasand hai" in seen[0][-1]
    assert seen[1] == ["sys", "hello"]  # no note and no earlier chat


def test_private_chat_neither_uses_nor_saves(run):
    run.memory.save("chai pasand hai")
    seen = run(["/private", "hello", "/remember kuch aur", "yes", "/private", "hello"])
    assert seen[0] == ["sys", "hello"]
    assert "chai" in seen[-1][-1]
    assert len(run.memory.all()) == 1


def test_profile_switch_hides_memory_and_chat(run):
    run.memory.save("chai pasand hai")
    seen = run(["mera raaz", "/profile behen", "hello"])
    assert seen[1] == ["sys", "hello"]


def test_forget_all_needs_a_yes(run):
    run.memory.save("a")
    run(["/forget all", "no"])
    assert len(run.memory.all()) == 1
    run(["/forget all", "yes"])
    assert run.memory.all() == []


def test_export_and_bad_commands(run, capsys):
    run.memory.save("a")
    run(["/export", "/forget abc", "/edit 999 x", "/wat"])
    assert len(list(run.dir.glob("aarav-memory-*.json"))) == 1
    out = capsys.readouterr().out
    assert "[Not done]" in out and "Nothing changed" in out and "Unknown command" in out


class FakeVoice:
    def __init__(self, heard=(), broken=False):
        self.heard, self.broken, self.listened, self.spoken = iter(heard), broken, 0, []

    def listen(self):
        self.listened += 1
        if self.broken:
            raise RuntimeError("no microphone")
        return next(self.heard)

    def say(self, text):
        self.spoken.append(text)


def test_microphone_is_used_only_in_voice_mode_after_enter(run):
    voice = FakeVoice(["नमस्ते", ""])
    seen = run(["", "typed", "/voice", "", "", "/voice", ""], ["A", "नमस्ते जी"], lambda: voice)
    assert voice.listened == 2
    assert voice.spoken == ["नमस्ते जी"]
    assert len(seen) == 2 and "नमस्ते" in seen[1][-1]


def test_crisis_reply_is_also_spoken(run):
    voice = FakeVoice(["मुझे जीने का मन नहीं करता"])
    assert run(["/voice", ""], [], lambda: voice) == []
    assert "14416" in voice.spoken[0]


def test_voice_failures_do_not_end_the_chat(run, capsys):
    assert len(run(["/voice", "hello"])) == 1  # voice cannot load
    assert len(run(["/voice", "", "hello"], [], lambda: FakeVoice(broken=True))) == 1
    assert "no microphone" in capsys.readouterr().out


def test_spoken_memory_still_needs_a_yes(run):
    run(["/voice", "", "no"], [], lambda: FakeVoice(["याद रखना कि मुझे चाय पसंद है"]))
    assert run.memory.all() == []


def test_false_promise_is_corrected_on_screen_and_aloud(run, capsys):
    voice = FakeVoice()
    run(["/voice", "dawai ka dhyan rakhna"], ["Main yaad dila dunga."], lambda: voice)
    assert "nahi kar sakta" in capsys.readouterr().out
    assert "nahi kar sakta" in voice.spoken[0]


def test_misheard_ki_is_removed_from_memory(run):
    run(["याद रखना की मुझे चाय पसंद है", "yes"])
    assert run.memory.all()[0].content == "मुझे चाय पसंद है"
