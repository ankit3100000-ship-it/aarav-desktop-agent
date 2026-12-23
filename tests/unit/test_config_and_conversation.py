import pytest

from aarav.core.config import DEFAULT_PATH, ConfigError, load_settings
from aarav.core.conversation import Conversation


def test_default_settings_load():
    assert load_settings().brain.model


def test_missing_file_is_reported(tmp_path):
    with pytest.raises(ConfigError):
        load_settings(tmp_path / "none.yaml")


@pytest.mark.parametrize("url", ["https://example.com", "http://127.0.0.1.example.com:11434"])
def test_remote_server_is_refused(tmp_path, url):
    text = DEFAULT_PATH.read_text(encoding="utf-8").replace("http://127.0.0.1:11434", url)
    path = tmp_path / "s.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigError, match="this computer"):
        load_settings(path)


def test_history_is_sent_with_next_turn():
    c = Conversation("sys", 1000)
    c.record("hi", "hello")
    assert [m["content"] for m in c.messages_for("next")] == ["sys", "hi", "hello", "next"]


def test_oldest_turns_are_dropped_but_system_stays():
    c = Conversation("sys", 10)
    c.record("aaaa", "bbbb")
    c.record("cccc", "dddd")
    assert [m["content"] for m in c.messages_for("x")] == ["sys", "cccc", "dddd", "x"]


def test_clear_forgets_history():
    c = Conversation("sys", 100)
    c.record("a", "b")
    c.clear()
    assert len(c.messages_for("x")) == 2
