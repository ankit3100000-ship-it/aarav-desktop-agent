import os
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from aarav.brain.ollama_client import BrainError
from aarav.core.assistant import Assistant
from aarav.core.config import load_settings
from aarav.core.conversation import Conversation
from aarav.core.preferences import Preferences
from aarav.memory.database import MemoryDatabase
from aarav.memory.memory_manager import MemoryManager
from aarav.ui import desktop
from aarav.ui.character import Mood
from aarav.ui.desktop import MainWindow
from aarav.ui.dialogs import MemoryDialog


class FakeClient:
    model = "fake"

    def __init__(self):
        self.replies = []
        self.seen = []
        self.hold = None

    def stream_chat(self, messages):
        self.seen.append([m["content"] for m in messages])
        self.thread = threading.current_thread()
        reply = self.replies.pop(0) if self.replies else "ok"
        if isinstance(reply, Exception):
            raise reply
        yield reply
        if self.hold:
            self.hold.wait(5)
            yield " more"


class FakeVoice:
    def __init__(self, heard="नमस्ते"):
        self.heard, self.spoken, self.recordings = heard, [], 0

    def listen_until(self, wait_for_stop):
        self.recordings += 1
        wait_for_stop(5)
        return self.heard

    def say_until(self, text, should_stop, on_loudness):
        on_loudness(0.8)
        self.spoken.append(text)


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    application.setQuitOnLastWindowClosed(False)
    return application


@pytest.fixture
def window(app, tmp_path):
    from dataclasses import replace

    database = MemoryDatabase(tmp_path / "m.db")
    assistant = Assistant(
        FakeClient(), Conversation("sys", 1000), MemoryManager(database, "default", 800)
    )
    w = MainWindow(replace(load_settings(), data_dir=tmp_path), assistant, Preferences(tray_explained=True))
    w.show()
    yield w
    w.stop()
    wait(lambda: not w.busy)
    w._tray.hide()
    w.deleteLater()
    database.close()


def wait(condition, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        if condition():
            return
        time.sleep(0.005)
    raise AssertionError("timed out")


def shown(w):
    QApplication.processEvents()
    return "\n".join(label.text() for label in w._scroll.widget().findChildren(QLabel))


def type_and_send(w, text):
    w._input.setText(text)
    w._send.click()


def test_typed_message_gets_a_reply_without_freezing(window):
    client = window._assistant.client
    type_and_send(window, "hello")
    assert window.busy and not window._send.isEnabled()
    wait(lambda: not window.busy)
    assert "hello" in shown(window) and "ok" in shown(window)
    assert client.thread is not threading.main_thread()
    type_and_send(window, "again")
    wait(lambda: not window.busy)
    assert client.seen[1] == ["sys", "hello", "ok", "again"]


def test_stop_ends_the_reply_and_forgets_it(window):
    client = window._assistant.client
    client.hold = threading.Event()
    type_and_send(window, "long")
    wait(lambda: "ok" in shown(window))
    window._stop_button.click()
    client.hold.set()
    wait(lambda: not window.busy)
    client.hold = None
    assert "Stopped" in shown(window)
    type_and_send(window, "next")
    wait(lambda: not window.busy)
    assert client.seen[-1] == ["sys", "next"]


def test_error_is_shown_and_chat_continues(window):
    window._assistant.client.replies = [BrainError("Ollama is not running."), "back"]
    type_and_send(window, "a")
    wait(lambda: not window.busy)
    assert "Ollama is not running." in shown(window)
    type_and_send(window, "b")
    wait(lambda: not window.busy)
    assert "back" in shown(window)


def test_crisis_message_never_reaches_the_model(window):
    type_and_send(window, "main marna chahta hoon")
    assert "14416" in shown(window)
    assert window._assistant.client.seen == []


def test_false_promise_is_corrected(window):
    window._assistant.client.replies = ["I'll remind you."]
    type_and_send(window, "hmm")
    wait(lambda: not window.busy)
    assert "cannot actually do that" in shown(window)


@pytest.mark.parametrize("answer", [("chai pasand hai", True), ("chai pasand hai", False)])
def test_memory_is_saved_only_after_ok(window, monkeypatch, answer):
    monkeypatch.setattr(
        "aarav.ui.dialogs.QInputDialog.getMultiLineText", lambda *_args: answer
    )
    type_and_send(window, "yaad rakhna ki chai pasand hai")
    assert len(window._assistant.memory.all()) == int(answer[1])
    assert window._assistant.client.seen == []


def test_microphone_opens_only_after_talk_and_closes_on_done(window):
    voice = window._voice = FakeVoice()
    type_and_send(window, "typed")
    wait(lambda: not window.busy)
    assert voice.recordings == 0 and voice.spoken == []
    window._mic.click()
    wait(lambda: voice.recordings == 1)
    assert "ON" in window._status.text() and window._mic.text() == "Done"
    window._mic.click()
    wait(lambda: voice.spoken == ["ok"] and not window.busy)
    assert "नमस्ते" in shown(window)


def test_closing_the_window_throws_the_recording_away(window):
    voice = window._voice = FakeVoice("private words")
    window._mic.click()
    wait(lambda: voice.recordings == 1)
    window.close()
    wait(lambda: not window.busy)
    assert window.isHidden()
    assert "private words" not in shown(window) and window._assistant.client.seen == []


def test_private_mode_hides_memory(window):
    window._assistant.memory.save("chai pasand hai")
    window._private.click()
    type_and_send(window, "hello")
    wait(lambda: not window.busy)
    assert window._assistant.client.seen[0] == ["sys", "hello"]


def test_deleting_in_the_memory_window(window, monkeypatch, tmp_path):
    memory = window._assistant.memory
    memory.save("a")
    dialog = MemoryDialog(window, memory, tmp_path)
    dialog._list.setCurrentRow(0)
    monkeypatch.setattr("aarav.ui.dialogs._sure", lambda *_: False)
    dialog._delete()
    assert len(memory.all()) == 1 and not dialog.changed
    monkeypatch.setattr("aarav.ui.dialogs._sure", lambda *_: True)
    dialog._delete()
    assert memory.all() == [] and dialog.changed


def test_reply_markup_is_shown_as_plain_text(window):
    window._assistant.client.replies = ["<b>x</b><img src='http://example.com/a.png'>"]
    type_and_send(window, "hi there")
    wait(lambda: not window.busy)
    assert "<b>x</b>" in shown(window)


def test_quit_waits_for_running_work(window, monkeypatch):
    quits = []
    monkeypatch.setattr(desktop.QApplication, "quit", lambda: quits.append(window.busy))
    window._assistant.client.hold = threading.Event()
    type_and_send(window, "long")
    wait(lambda: window._assistant.client.seen)
    window.quit()
    assert quits == []
    window._assistant.client.hold.set()
    wait(lambda: quits)
    assert quits == [False]


def test_preferences_survive_damage(tmp_path):
    path = tmp_path / "p.json"
    Preferences(model="x", speech_speed=1.2).save(path)
    assert Preferences.load(path) == Preferences(model="x", speech_speed=1.2)
    path.write_text('{"model": 5, "speech_speed": 99.0, "other": 1}')
    assert Preferences.load(path) == Preferences(speech_speed=1.5)
    path.write_text("{broken")
    assert Preferences.load(path) == Preferences()


def test_long_replies_are_not_cut_off(window):
    window._assistant.client.replies = ["यह एक लंबा जवाब है जो कई लाइनों में आता है। " * 20]
    type_and_send(window, "hi there")
    wait(lambda: not window.busy)
    for width in (900, 540):
        window.resize(width, 600)
        QApplication.processEvents()
        for label in window._scroll.widget().findChildren(desktop.Bubble):
            assert label.height() >= label.heightForWidth(label.width())
            assert label.width() <= window._scroll.viewport().width()


def test_starting_again_shows_the_hidden_window(window):
    server = desktop.listen_for_second_start("aarav-test-server", window.show_window)
    window.close()
    assert window.isHidden()
    results = []
    second = threading.Thread(
        target=lambda: results.append(desktop.show_running_app("aarav-test-server"))
    )
    second.start()
    wait(lambda: results and window.isVisible())
    second.join()
    assert results == [True]
    server.close()
    assert desktop.show_running_app("aarav-test-server") is False


def test_first_close_asks_and_quit_means_quit(window, monkeypatch):
    quits = []
    monkeypatch.setattr(desktop.QApplication, "quit", lambda: quits.append(True))
    window._preferences.tray_explained = False
    monkeypatch.setattr(window, "_ask_about_tray", lambda: False)
    window.close()
    wait(lambda: quits)


def test_character_shows_what_aarav_is_doing(window):
    voice = window._voice = FakeVoice()
    character = window._character
    assert character.mood is Mood.IDLE
    window._mic.click()
    wait(lambda: voice.recordings == 1)
    assert character.mood is Mood.LISTENING
    window._mic.click()
    assert character.mood is Mood.THINKING
    wait(lambda: voice.spoken and not window.busy)
    assert character.mood is Mood.IDLE


def test_talk_button_stays_when_the_character_is_hidden(window):
    window._preferences.show_character = False
    window._place_character()
    assert window._side.isHidden() and window._mic.isVisible()
    window._preferences.show_character = True
    window._place_character()
    assert window._character.isVisible() and window._mic.isVisible()
