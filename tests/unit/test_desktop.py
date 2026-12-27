import os
import threading
import time
import winreg
from datetime import datetime

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QObject, QPoint, Signal
from PySide6.QtWidgets import QApplication, QLabel

from test_avatar_file import write_vrm

from aarav.brain.ollama_client import BrainError
from aarav.core.assistant import Assistant
from aarav.core.config import load_settings
from aarav.core.conversation import Conversation
from aarav.core.preferences import Preferences
from aarav.memory.database import MemoryDatabase
from aarav.memory.memory_manager import MemoryManager
from aarav.tools.desktop_tools import DesktopTools
from aarav.tools.reminders import Reminder, Reminders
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
        self.waits, self.sentences, self.open = 0, [], False

    def listen_until(self, wait_for_stop):
        self.recordings += 1
        wait_for_stop(5)
        return self.heard

    def wait_for_sentence(self, should_stop):
        self.waits += 1
        self.open = True
        while not should_stop() and not self.sentences:
            time.sleep(0.005)
        self.open = False
        return None if should_stop() else self.sentences.pop(0)

    hears_well = True

    def understand(self, audio):
        return audio

    def say_while_arriving(self, pieces, should_stop, on_loudness):
        self.say_until("".join(pieces), should_stop, on_loudness)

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


def pause(milliseconds):
    end = time.monotonic() + milliseconds / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)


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


@pytest.fixture
def hands_free(window):
    voice = window._voice = FakeVoice()
    assert voice.waits == 0  # closed until the user turns it on
    window._hands_free.click()
    wait(lambda: voice.open)
    yield window, voice


def test_hands_free_conversation_needs_no_button(hands_free):
    window, voice = hands_free
    assert window._character.mood is Mood.LISTENING and "ON" in window._status.text()
    for number in (1, 2):
        voice.sentences.append(f"sentence {number}")
        wait(lambda n=number: len(voice.spoken) == n and voice.open)
    *earlier, last = window._assistant.client.seen[1]
    assert earlier == ["sys", "sentence 1", "ok"] and last.startswith("sentence 2")


def test_does_not_listen_while_speaking(hands_free):
    window, voice = hands_free
    during = []
    voice.say_until = lambda text, stop, loud: during.append(voice.open)
    voice.sentences.append("hello")
    wait(lambda: during and voice.open)
    assert during == [False]


def test_unclear_sound_is_ignored(hands_free):
    window, voice = hands_free
    voice.sentences.append("")
    wait(lambda: voice.waits == 2 and voice.open)
    assert window._assistant.client.seen == []


def test_stop_listening_closes_the_microphone(hands_free):
    window, voice = hands_free
    window._mic.click()
    assert not voice.open and not window._preferences.hands_free
    for _ in range(20):
        QApplication.processEvents()
    assert voice.waits == 1 and window._mic.text() == "Talk"


def test_typing_works_while_hands_free(hands_free):
    window, voice = hands_free
    type_and_send(window, "typed")
    wait(lambda: voice.spoken == ["ok"] and voice.open)


def test_hidden_window_does_not_listen_and_showing_it_resumes(hands_free):
    window, voice = hands_free
    window.close()
    for _ in range(20):
        QApplication.processEvents()
    assert not voice.open and not window.busy
    window.show_window()
    wait(lambda: voice.open)


def test_broken_microphone_turns_hands_free_off(window):
    voice = window._voice = FakeVoice()

    def broken(_stop):
        voice.waits += 1
        raise RuntimeError("no microphone")

    voice.wait_for_sentence = broken
    window._hands_free.click()
    wait(lambda: "no microphone" in shown(window))
    assert voice.waits == 1 and not window._preferences.hands_free


def test_clicking_the_character_stops_speech(hands_free):
    window, voice = hands_free
    stopped = []

    def long_speech(_text, should_stop, loud):
        loud(0.5)
        while not should_stop():
            time.sleep(0.005)
        stopped.append(True)

    voice.say_until = long_speech
    voice.sentences.append("hello")
    wait(lambda: "Speaking" in window._status.text())
    window._character.clicked.emit()
    wait(lambda: stopped and voice.open)
    voice.sentences.append("next")
    wait(lambda: len(window._assistant.client.seen) == 2)
    assert "ok" in window._assistant.client.seen[1]  # a finished reply stays in the chat
    window.stop()


def test_reply_is_kept_when_the_speaker_breaks(window):
    voice = window._voice = FakeVoice()

    def broken(_text, _stop, _loud):
        raise RuntimeError("no speaker")

    voice.say_until = broken
    window._speak.setChecked(True)
    type_and_send(window, "hello there")
    wait(lambda: not window.busy)
    assert "ok" in shown(window) and "no speaker" in shown(window)
    assert window._assistant.client.seen


# ---------- the 3D character on the desktop ----------


class FakeCompanion(QObject):
    clicked = Signal()
    sign_clicked = Signal()
    menu_wanted = Signal(QPoint)
    failed = Signal(str)

    def __init__(self, character):
        super().__init__()
        self.said, self.moods, self.signs, self.shown, self.roaming = [], [], [], False, None

    dancing, danced = False, 0

    def dance(self):
        self.dancing, self.danced = True, self.danced + 1

    def stop_dance(self):
        self.dancing = False

    def appear(self):
        self.shown = True

    def leave(self):
        self.shown = False

    def set_mood(self, mood):
        self.moods.append(mood)

    def set_loudness(self, loudness):
        self.moods.append(loudness)

    def set_microphone(self, is_open, hands_free):
        self.signs.append((is_open, hands_free))

    def set_roaming(self, on):
        self.roaming = on

    def say(self, text, seconds=8):
        self.said.append(text)


@pytest.fixture
def companion(window, monkeypatch, tmp_path):
    monkeypatch.setattr("aarav.ui.companion.Companion", FakeCompanion)
    write_vrm(tmp_path / "character.glb")
    window.hide()
    window._voice = FakeVoice()
    window.start()
    yield window._companion
    window._set_hands_free(False)


def test_without_a_character_file_the_window_opens(window):
    window.hide()
    window.start()
    assert window.isVisible() and window._companion is None


def test_the_character_comes_without_a_window(window, companion):
    assert companion.shown and not window.isVisible()
    assert "right-click" in companion.said[-1]


def test_talking_hands_free_with_only_the_character(window, companion):
    companion.sign_clicked.emit()
    wait(lambda: window._voice.open)
    assert companion.signs[-1] == (True, True)
    window._voice.sentences.append("kaise ho")
    wait(lambda: window._voice.spoken == ["ok"] and window._voice.open)
    assert "Aap: kaise ho" in companion.said and "ok" in companion.said
    assert 0.8 in companion.moods and Mood.THINKING in companion.moods
    companion.sign_clicked.emit()
    assert not window._voice.open and companion.signs[-1] == (False, False)


def test_closing_the_chat_window_keeps_him_and_the_talk(window, companion):
    window.show_window()
    window._hands_free.click()
    wait(lambda: window._voice.open)
    window.close()
    assert not window.isVisible() and companion.shown and window._voice.open


def test_no_speech_bubble_while_the_chat_window_shows_the_text(window, companion):
    window.show_window()
    before = len(companion.said)
    type_and_send(window, "hello")
    wait(lambda: not window.busy)
    assert len(companion.said) == before


def test_sending_him_away_closes_the_microphone_when_the_window_is_hidden_too(window, companion):
    companion.sign_clicked.emit()
    wait(lambda: window._voice.open)
    window._on_desktop_clicked()
    assert window.isVisible() and window._companion is None and not companion.shown
    assert Preferences.load(window._preferences_path).on_desktop is False
    window.close()
    assert not window._voice.open


def test_a_character_that_cannot_be_shown_opens_the_window(window, companion):
    companion.failed.emit("no 3D")
    assert window.isVisible() and window._companion is None and "no 3D" in shown(window)


def test_a_damaged_character_file_opens_the_window(window, tmp_path):
    (tmp_path / "character.glb").write_bytes(b"nonsense" * 5)
    window.hide()
    window.start()
    assert window.isVisible() and "not a VRM" in shown(window)


def test_walking_choice_is_remembered(window, companion):
    assert companion.roaming is True
    window._roaming_clicked()
    assert companion.roaming is False
    assert Preferences.load(window._preferences_path).roaming is False


def test_changing_the_character(window, companion, tmp_path):
    window._use_character(write_vrm(tmp_path / "new.vrm", version=0))
    assert window._companion is not companion and window._companion.shown
    kept = window._companion
    (tmp_path / "bad.vrm").write_bytes(b"nonsense" * 5)
    window._use_character(tmp_path / "bad.vrm")
    assert window._companion is kept and "not a VRM" in kept.said[-1]


def test_finding_a_file_shows_the_names_but_does_not_read_them_aloud(window, companion, tmp_path):
    (tmp_path / "resume 2026.pdf").write_text("x")
    window._assistant._tools = DesktopTools({}, {"Downloads": tmp_path}, lambda _: None)
    window.send("Downloads mein resume dhoondo", spoken=True)
    wait(lambda: not window.busy)
    assert companion.said[-1].startswith("Aap: Downloads mein resume dhoondo")
    assert "resume 2026.pdf" in companion.said[-1] and "resume 2026.pdf" in shown(window)
    assert len(window._voice.spoken) == 1 and "2026" not in window._voice.spoken[0]
    assert window._assistant.client.seen == []


def test_he_asks_at_the_start_who_is_there(window, monkeypatch, tmp_path):
    monkeypatch.setattr("aarav.ui.companion.Companion", FakeCompanion)
    write_vrm(tmp_path / "character.glb")
    window.hide()
    window._voice = FakeVoice()
    window._preferences.hands_free = True
    window.start()
    wait(lambda: not window.busy)
    assert "लड़की हैं या लड़का" in window._voice.spoken[0]
    assert "लड़की हैं या लड़का" in window._companion.said[-1]
    window._set_hands_free(False)
    window.send("main ladki hoon", spoken=False)
    assert window._assistant.charm.on


def test_he_does_not_ask_when_flirting_is_switched_off(window, companion):
    window._flirting_clicked()
    window._assistant.charm.reset()
    window.start()
    assert "ladki" not in companion.said[-1] and "right-click" in companion.said[-1]
    window.send("ladki", spoken=False)
    assert not window._assistant.charm.on


@pytest.fixture
def alarm(window, companion, monkeypatch, tmp_path):
    rings = []
    monkeypatch.setattr(desktop, "_play_ring", lambda stop: rings.append(1))
    monkeypatch.setattr(desktop, "PAUSE", 20)
    reminders = Reminders(tmp_path / "r.json")
    window._assistant.reminders = reminders
    reminders._items = [Reminder(datetime.now(), "paani", True)]
    return rings


def test_an_alarm_rings_again_until_band_karo(window, companion, alarm):
    window._check_reminders()
    wait(lambda: len(alarm) >= 3)
    assert "paani" in companion.said[-1] and "पानी" not in shown(window)
    wait(lambda: not window.busy)
    window.send("band karo", spoken=False)
    assert "band kar diya" in shown(window)
    count = len(alarm)
    pause(150)
    assert len(alarm) == count and window._assistant.reminders.ringing is None


def test_a_click_stops_the_alarm(window, companion, alarm):
    window._check_reminders()
    wait(lambda: alarm)
    companion.clicked.emit()
    count = len(alarm)
    pause(150)
    assert len(alarm) <= count + 1 and window._assistant.reminders.ringing is None


def test_an_alarm_gives_up_in_the_end(window, companion, alarm, monkeypatch):
    monkeypatch.setattr(desktop, "ALARM_ROUNDS", 2)
    window._check_reminders()
    wait(lambda: window._assistant.reminders.ringing is None)
    assert len(alarm) == 2


@pytest.mark.parametrize(
    ("hour", "words"),
    [(6, "Good morning!"), (12, "Good afternoon!"), (18, "Good evening!"), (1, "Good evening!")],
)
def test_greeting_fits_the_time(hour, words):
    assert desktop.greeting(datetime(2026, 12, 23, hour), "hinglish") == words


def test_start_with_windows_can_be_switched_on_and_off(window, monkeypatch):
    # A key of its own, so the user's real start-up list is never touched.
    monkeypatch.setattr(desktop.startup, "KEY", r"Software\AARAV-test")
    try:
        window._autostart_clicked()
        assert desktop.startup.is_on()
        window._autostart_clicked()
        assert not desktop.startup.is_on()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\AARAV-test")


def test_he_dances_when_asked_and_a_click_stops_him(window, companion, monkeypatch):
    monkeypatch.setattr(desktop, "_play_beat", lambda stop: stop.wait(5))
    window.send("dance karo", spoken=False)
    assert companion.dancing and window.busy
    companion.clicked.emit()
    wait(lambda: not window.busy)
    assert not companion.dancing


def test_he_first_answers_and_then_dances(window, companion, monkeypatch):
    monkeypatch.setattr(desktop, "_play_beat", lambda stop: None)
    window.send("माइकल जैक्सन जैसा डांस करो", spoken=True)
    wait(lambda: not window.busy)
    assert companion.danced == 1 and not companion.dancing


@pytest.mark.parametrize("text", ["mujhe dance pasand hai", "dance mat karo", "dance video kholo"])
def test_talk_about_dancing_is_not_a_request(window, companion, text):
    window.send(text, spoken=False)
    assert not companion.dancing


def test_without_the_3d_character_he_says_why(window):
    window.send("dance karo", spoken=False)
    assert "3D" in shown(window)


@pytest.mark.parametrize("heard", ["दान्स कर के दिखाओ।", "दाउस करो।", "डाउन्स करो"])
def test_dance_as_speech_recognition_wrote_it(window, companion, monkeypatch, heard):
    monkeypatch.setattr(desktop, "_play_beat", lambda stop: None)
    window.send(heard, spoken=False)
    assert companion.danced == 1


def test_the_source_is_shown_and_looking_up_can_be_switched_off(window, tmp_path):
    from aarav.tools.questions import Question

    class Researcher:
        source, finished, asked_city = "", True, False

        def answer(self, question, column):
            assert isinstance(question, Question)
            self.source = "Wikipedia: Taj Mahal"
            yield "Shah Jahan."

    window._assistant.researcher = Researcher()
    type_and_send(window, "who built the Taj Mahal")
    wait(lambda: "Source - Wikipedia: Taj Mahal" in shown(window) and not window.busy)
    window._online_clicked()
    assert not Preferences.load(tmp_path / "preferences.json").online
    type_and_send(window, "who built the Qutub Minar")
    wait(lambda: not window.busy)
    assert shown(window).count("Shah Jahan.") == 1


@pytest.mark.parametrize("way", ["_heard", "_heard_hands_free"])
def test_poor_hearing_is_told_once(window, way):
    window._voice = FakeVoice()
    window._voice.hears_well = False
    getattr(window, way)("")
    getattr(window, way)("")
    assert shown(window).count("graphics card is full") == 1


class FakeSecrets:
    def __init__(self):
        self.saved = None

    def save(self, key):
        self.saved = key

    def delete(self):
        self.saved = ""


def with_google(window, status=200):
    from test_google_search import NoWikipedia, google

    from aarav.mind.researcher import Researcher

    search = google(status=status)
    search.on = False
    window._assistant.researcher = Researcher(window._assistant.client, NoWikipedia(), search)
    window.secrets = FakeSecrets()
    return search


def texts(window):
    from PySide6.QtWidgets import QLabel

    return [label.text() for label in window._scroll.widget().findChildren(QLabel)]


def test_google_is_switched_on_only_after_the_key_worked(window):
    search = with_google(window)
    window._google_clicked()
    wait(lambda: not window.busy)
    assert search.on and window._preferences.google and window._google_on()
    window._google_clicked()
    assert not search.on and not window._preferences.google


def test_a_refused_key_leaves_google_off(window):
    search = with_google(window, status=403)
    window._google_clicked()
    wait(lambda: not window.busy)
    assert not search.on and not window._preferences.google
    assert any("did not accept the key" in text for text in texts(window))


def test_a_new_key_is_stored_and_can_be_deleted(window, monkeypatch):
    from aarav.ui import desktop

    search = with_google(window)
    given = ["new-key-1234567890123456", ""]

    class Dialog:
        def __init__(self, *_):
            self.key = given.pop(0)

        def exec(self):
            return True

    monkeypatch.setattr(desktop, "GoogleKeyDialog", Dialog)
    window._change_google_key()
    wait(lambda: not window.busy)
    assert window.secrets.saved == search.key == "new-key-1234567890123456" and search.on
    window._change_google_key()
    assert window.secrets.saved == search.key == "" and not search.on


def test_a_google_answer_shows_its_websites_and_stays_out_of_the_chat_model(window):
    search = with_google(window)
    search.on = True
    window.send("Who has the most Test wickets?", spoken=False)
    wait(lambda: not window.busy)
    shown = texts(window)
    assert "Murali has 800 wickets." in shown
    assert any('href="https://example.com/espn.in"' in text for text in shown)
    assert "<div>chips</div>" in shown
    turn = window._assistant.prepare("ok")
    assert not any("800" in message["content"] for message in turn.messages)


def test_the_key_window_hides_the_key_and_refuses_nonsense(app):
    from PySide6.QtWidgets import QLineEdit

    from aarav.ui.dialogs import GoogleKeyDialog

    dialog = GoogleKeyDialog(None, saved=True)
    assert dialog._field.echoMode() == QLineEdit.EchoMode.Password
    dialog._field.setText("hello")
    dialog._save()
    assert dialog.key == "" and not dialog.result()
    dialog._field.setText("  new-key-1234567890123456 ")
    dialog._save()
    assert dialog.key == "new-key-1234567890123456" and dialog.result()


def test_the_microphone_rests_and_the_window_shows_while_the_key_is_typed(window, monkeypatch):
    from aarav.ui import desktop

    with_google(window)
    events = []
    monkeypatch.setattr(window, "_end_waiting", lambda: events.append("mic closed"))
    monkeypatch.setattr(window, "_listen_hands_free", lambda: events.append("mic may open"))

    class Dialog:
        key = ""

        def __init__(self, *_):
            pass

        def exec(self):
            assert "mic closed" in events and window._key_window_open and window.isVisible()
            return False

    monkeypatch.setattr(desktop, "GoogleKeyDialog", Dialog)
    window.hide()
    window._change_google_key()
    assert events[-1] == "mic may open"
    assert any("No key was saved" in text for text in texts(window))


def test_the_key_window_opens_while_he_is_busy(window, monkeypatch):
    """With hands-free on he is busy most of the time, and the menu entry was grey then."""
    import threading

    from aarav.ui import desktop

    search = with_google(window)
    go_on = threading.Event()

    class Dialog:
        key = "new-key-1234567890123456"

        def __init__(self, *_):
            pass

        def exec(self):
            return True

    monkeypatch.setattr(desktop, "GoogleKeyDialog", Dialog)
    window._start("Preparing voice...", lambda _: go_on.wait(5), lambda _: None)
    window._menu.aboutToShow.emit()
    entry = next(item for item in window._menu.actions() if item.text() == "Google key...")
    assert window.busy and entry.isEnabled()
    entry.trigger()
    assert window.secrets.saved == Dialog.key and not search.on
    go_on.set()
    wait(lambda: search.on)


def test_the_microphone_stays_closed_when_work_ends_behind_the_key_window(window):
    window._preferences.hands_free = True
    window._key_window_open = True
    window._listen_hands_free()
    assert window._worker is None
    window._preferences.hands_free = False


def test_the_program_ends_at_once(monkeypatch):
    from aarav.core import ending

    codes = []
    monkeypatch.setattr(ending.os, "_exit", codes.append)
    ending.leave(1)
    assert codes == [1]
