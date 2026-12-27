"""AARAV's desktop window."""

import getpass
import sys
import threading
import winsound
from datetime import datetime
from collections.abc import Callable, Iterator
from dataclasses import replace
from html import escape
from pathlib import Path

from PySide6.QtCore import QLockFile, QPoint, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QResizeEvent
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from aarav.brain.ollama_client import OllamaClient, start_ollama
from aarav.core.assistant import Assistant, Turn
from aarav.core.config import Settings, load_settings
from aarav.core.conversation import Conversation
from aarav.core.ending import leave
from aarav.core.personality import SYSTEM_PROMPT
from aarav.core.preferences import Preferences
from aarav.mind.researcher import Researcher
from aarav.mind.support import Support
from aarav.memory.database import MemoryDatabase
from aarav.memory.memory_manager import MemoryManager
from aarav.tools import startup
from aarav.tools.controls import Controls
from aarav.tools.desktop_tools import DesktopTools
from aarav.tools.google_search import GoogleAnswer, GoogleSearch
from aarav.tools.lookup import Lookup
from aarav.tools.reminders import Reminder, Reminders
from aarav.tools.secret_store import SecretStore
from aarav.ui import avatar_file
from aarav.ui.character import Character, Mood
from aarav.ui.dialogs import GoogleKeyDialog, MemoryDialog, SettingsDialog, confirm_and_save
from aarav.ui.style import STYLE, app_icon, avatar, link_colours
from aarav.ui.dance import BEATS, BEATS_A_MINUTE, SECONDS
from aarav.ui.worker import Worker
from aarav.voice.beat import RATE, drum_loop

READY = "Ready. Running only on this laptop."
RING_SOUND = Path("C:/Windows/Media/Alarm01.wav")
RING_SECONDS = 6
ALARM_ROUNDS, REMINDER_ROUNDS = 12, 2
PAUSE = 9_000  # milliseconds between two rounds, so that he can hear "band karo"


class Bubble(QLabel):
    """A message that is as wide as its text, up to a limit, and tall enough to show all of it."""

    def __init__(self, text: str, kind: str) -> None:
        super().__init__(text)
        self.setObjectName(kind)
        self.setTextFormat(Qt.TextFormat.PlainText)  # replies can never add formatting or links
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def fit(self, limit: int) -> None:
        self.ensurePolished()
        self.setMinimumSize(0, 0)
        self.setWordWrap(False)
        width = min(self.sizeHint().width() + 2, limit)
        self.setWordWrap(True)
        self.setFixedSize(width, self.heightForWidth(width))


class MainWindow(QMainWindow):
    """States: idle, waiting (hands-free, microphone open), recording and busy.

    Only one job runs at a time. Waiting gives way to anything the user does.
    """

    def __init__(self, settings: Settings, assistant: Assistant, preferences: Preferences) -> None:
        super().__init__()
        self._settings = settings
        self._assistant = assistant
        self._preferences = preferences
        assistant.charm.allowed = preferences.flirting
        assistant.online = preferences.online
        self.secrets = SecretStore()
        self._preferences_path = settings.data_dir / "preferences.json"
        self._told_hearing = False
        self._voice = None
        self._companion = None  # the 3D character on the desktop
        self._worker: Worker | None = None
        self._stop = threading.Event()  # stops recording, thinking or speaking
        self._recording = False
        self._waiting = False
        self._discard_recording = False
        self._key_window_open = False
        self._quitting = False
        self._build_tray()
        self._build()
        self._brain_ready = False
        self._rounds_left = 0
        self._clock = QTimer(self)
        self._clock.timeout.connect(self._check_reminders)
        if assistant.reminders:
            self._clock.start(2000)
        self._note("Namaste! Type a message, or press Talk and speak in Hindi or English.")

    # ---------- layout ----------

    def _build(self) -> None:
        self.setWindowTitle("AARAV")
        self.setWindowIcon(app_icon())
        self.resize(1040, 760)
        self.setMinimumSize(520, 600)

        picture = QLabel()
        picture.setPixmap(avatar(40))
        title = QLabel("AARAV")
        title.setObjectName("title")
        self._status = QLabel(READY)
        self._status.setObjectName("status")
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(title)
        names.addWidget(self._status)

        self._speak = self._button("Voice replies", self._voice_replies_changed, "Read replies aloud")
        self._speak.setCheckable(True)
        self._hands_free = self._button(
            "Hands-free", self._hands_free_clicked, "Talk without pressing any button"
        )
        self._hands_free.setCheckable(True)
        self._hands_free.setChecked(self._preferences.hands_free)
        self._private = self._button("Private", self._private_changed, "Do not use or save memory")
        self._private.setCheckable(True)
        self._new = self._button("New chat", self._new_chat, "Clear this conversation")
        self._memory_button = self._button("Memory", self._open_memory, "See and delete memories")
        self._settings_button = self._button("Settings", self._open_settings, "Model, voice, tray")
        header = QHBoxLayout()
        header.addWidget(picture)
        header.addLayout(names)
        header.addStretch()

        options = QHBoxLayout()
        for button in (
            self._hands_free, self._speak, self._private, self._new, self._memory_button,
            self._settings_button,
        ):  # fmt: skip
            options.addWidget(button)
        options.addStretch()

        self._messages = QVBoxLayout()
        self._messages.setSpacing(10)
        self._messages.addStretch()
        holder = QWidget()
        holder.setLayout(self._messages)
        self._scroll = QScrollArea(widgetResizable=True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setWidget(holder)
        bar = self._scroll.verticalScrollBar()
        bar.rangeChanged.connect(lambda _low, high: bar.setValue(high))

        self._input = QLineEdit(placeholderText="Message AARAV", maxLength=2000)
        self._input.returnPressed.connect(self._send_typed)
        self._mic = self._button("Talk", self._mic_clicked, "Open the microphone")
        self._mic.setObjectName("mic")
        self._stop_button = self._button("Stop", self.stop, "Stop thinking or speaking (Esc)")
        self._stop_button.setShortcut("Esc")
        self._send = self._button("Send", self._send_typed, "Send the message")
        self._send.setObjectName("send")
        self._bottom = QHBoxLayout()
        self._bottom.addWidget(self._input)
        self._bottom.addWidget(self._stop_button)
        self._bottom.addWidget(self._send)

        self._character = Character()
        self._character.clicked.connect(self._character_clicked)
        self._side = QWidget()
        side = QVBoxLayout(self._side)
        side.setContentsMargins(0, 0, 0, 0)
        side.addWidget(self._character, 1)
        chat = QVBoxLayout()
        chat.setSpacing(12)
        chat.addWidget(self._scroll, 1)
        chat.addLayout(self._bottom)
        self._main = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._main.setSpacing(16)
        self._main.addWidget(self._side, 5)
        self._main.addLayout(chat, 6)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        layout.addLayout(header)
        layout.addLayout(options)
        layout.addLayout(self._main, 1)
        self.setCentralWidget(page)
        self._place_character()
        self._show_state()
        self._input.setFocus()

    def _place_character(self) -> None:
        """Beside the chat in a wide window, above it in a narrow one. Talk stays with him."""
        shown = self._preferences.show_character
        wide = self.width() >= 860
        self._side.setVisible(shown)
        if shown:
            self._side.layout().addWidget(self._mic)
        else:
            self._bottom.insertWidget(1, self._mic)
        self._mic.show()  # Qt hides a widget that leaves a hidden panel
        direction = QBoxLayout.Direction
        self._main.setDirection(direction.LeftToRight if wide else direction.TopToBottom)
        self._character.setMaximumHeight(16777215 if wide else max(150, self.height() // 3))

    def _button(self, text: str, action: Callable[[], None], tip: str) -> QPushButton:
        button = QPushButton(text, toolTip=tip)
        button.clicked.connect(lambda _=False: action())
        return button

    def _build_tray(self) -> None:
        self._tray = QSystemTrayIcon(app_icon(), self)
        self._tray.setToolTip("AARAV")
        self._menu = self._build_menu()
        self._tray.setContextMenu(self._menu)
        self._tray.activated.connect(
            lambda reason: reason == QSystemTrayIcon.ActivationReason.Trigger and self.show_window()
        )
        self._tray.show()

    def _build_menu(self) -> QMenu:
        """The same menu for the tray icon and for a right-click on the 3D character."""
        menu = QMenu(self)

        def add(text: str, action: Callable[[], None], checkable: bool = False) -> QAction:
            item = QAction(text, menu, checkable=checkable)
            item.triggered.connect(lambda _=False: action())
            menu.addAction(item)
            return item

        add("Chat", self.show_window)
        add("Stop speaking", self.stop)
        menu.addSeparator()
        hands_free = add("Hands-free (just speak)", self._hands_free_clicked, True)
        desktop = add("On the desktop", self._on_desktop_clicked, True)
        roaming = add("Walk around", self._roaming_clicked, True)
        autostart = add("Start with Windows", self._autostart_clicked, True)
        flirting = add("Light flirting (asks first)", self._flirting_clicked, True)
        online = add("Look things up online", self._online_clicked, True)
        google = add("Use Google Search", self._google_clicked, True)
        menu.addSeparator()
        add("Google key...", self._change_google_key)
        when_free = [
            add("Memory", self._open_memory),
            add("Settings", self._open_settings),
            add("Change 3D character...", self._choose_character),
        ]
        menu.addSeparator()
        add("Quit", self.quit)

        def refresh() -> None:
            hands_free.setChecked(self._preferences.hands_free)
            desktop.setChecked(self._companion is not None)
            roaming.setChecked(self._preferences.roaming)
            autostart.setChecked(startup.is_on())
            flirting.setChecked(self._preferences.flirting)
            online.setChecked(self._preferences.online)
            google.setChecked(self._google_on())
            roaming.setEnabled(self._companion is not None)
            for item in when_free:
                item.setEnabled(not self.busy)

        menu.aboutToShow.connect(refresh)
        return menu

    # ---------- the 3D character on the desktop ----------

    @property
    def present(self) -> bool:
        """Can the owner see AARAV? He never listens while he is hidden."""
        return self.isVisible() or self._companion is not None

    def start(self) -> None:
        """Show the 3D character if there is one, or else the window."""
        if not (self._preferences.on_desktop and self._show_companion()):
            self.show()
        elif self._preferences.hands_free:
            self._caption("Bas boliye, main sun raha hoon.")
        spoken = self._preferences.hands_free
        language = "hindi" if spoken else "hinglish"
        question = self._assistant.charm.ask_who(language) or (
            "क्या हाल है?" if spoken else "Kya haal hai?"
        )
        question = f"{greeting(datetime.now(), language)} {question}"
        self._bubble(question, "aarav")
        self._say(question, spoken)
        if self._companion is not None and not spoken:
            self._caption(
                f"{question}\n(Bolne ke liye mere upar 'Mic band hai' par click kijiye. "
                "Baaki options ke liye right-click kijiye.)"
            )

    def _show_companion(self) -> bool:
        character = self._settings.data_dir / avatar_file.FILE_NAME
        if self._companion is not None or not character.exists():
            return self._companion is not None
        try:
            from aarav.ui.companion import Companion

            companion = Companion(character)
        except (avatar_file.AvatarError, ImportError) as exc:
            self._problem(str(exc))
            return False
        companion.clicked.connect(self._character_clicked)
        companion.sign_clicked.connect(self._hands_free_clicked)
        companion.menu_wanted.connect(self._show_menu)
        companion.failed.connect(self._companion_failed)
        companion.set_roaming(self._preferences.roaming)
        self._companion = companion
        companion.appear()
        self._show_state(self._status.text())
        return True

    def _hide_companion(self) -> None:
        if self._companion is not None:
            self._companion.leave()
            self._companion.deleteLater()
            self._companion = None

    @Slot(QPoint)
    def _show_menu(self, place: QPoint) -> None:
        self._menu.popup(place)

    @Slot(str)
    def _companion_failed(self, error: str) -> None:
        self._hide_companion()
        self.show_window()
        self._problem(error)

    def _on_desktop_clicked(self) -> None:
        if self._companion is not None:
            self._preferences.on_desktop = False
            self._hide_companion()
            self.show_window()  # so that he does not just disappear
        elif (self._settings.data_dir / avatar_file.FILE_NAME).exists():
            self._preferences.on_desktop = True
            self._show_companion()
        else:
            self._choose_character()
        self._save_preferences()

    def _roaming_clicked(self) -> None:
        self._preferences.roaming = not self._preferences.roaming
        if self._companion is not None:
            self._companion.set_roaming(self._preferences.roaming)
        self._save_preferences()

    def _autostart_clicked(self) -> None:
        try:
            startup.switch(not startup.is_on())
        except OSError as exc:
            self._problem(str(exc))

    def _online_clicked(self) -> None:
        self._preferences.online = self._assistant.online = not self._preferences.online
        self._save_preferences()
        self._note(
            "For questions about facts, news and weather I now send the search words to Wikipedia, Google News "
            "or Open-Meteo. Never your voice, memories, files or private chat."
            if self._preferences.online
            else "I no longer look anything up online."
        )

    def _google(self) -> GoogleSearch | None:
        return self._assistant.researcher.google if self._assistant.researcher else None

    def _google_on(self) -> bool:
        return bool(self._google() and self._google().ready and self._preferences.online)

    def _google_clicked(self) -> None:
        if not self._google():
            return
        if self._google_on():
            self._set_google(False)
            self._note("Google Search is off. I look facts up in Wikipedia.")
        elif self._google().key:
            self._check_google()
        else:
            self._change_google_key()

    def _set_google(self, on: bool) -> None:
        self._preferences.google = self._google().on = on
        if on:
            self._preferences.online = self._assistant.online = True
        self._save_preferences()

    def _change_google_key(self) -> None:
        if not (google := self._google()):
            return
        if self._key_window_open:
            return
        self._key_window_open = True  # no listening while the key is typed
        self._end_waiting()
        self.stop()
        self.show_window()  # or the key window and the result of the check could stay unseen
        dialog = GoogleKeyDialog(self, bool(google.key))
        saved = dialog.exec()
        self._key_window_open = False
        if not saved:
            self._note("No key was saved. Google Search stays as it was.")
            self._listen_hands_free()
            return
        try:
            if dialog.key:
                self.secrets.save(dialog.key)
            else:
                self.secrets.delete()
        except OSError as exc:
            self._problem(str(exc))
            self._listen_hands_free()
            return
        google.key = dialog.key
        if dialog.key:
            self._check_google()
        else:
            self._set_google(False)
            self._note("The Google key is deleted from this laptop.")
            self._listen_hands_free()

    def _check_google(self) -> None:
        """One harmless question shows whether the key works, before it is switched on."""
        if self.busy:  # he may still be thinking, or loading his voice
            QTimer.singleShot(100, self._check_google)
            return

        def works(_: object) -> None:
            self._set_google(True)
            self._note("Google Search is on. Only your question goes to Google. Ask me something!")

        def fails(error: str) -> None:
            self._set_google(False)
            self._problem(f"{error} Google Search stays off; I use Wikipedia.")

        self._start("Checking the Google key...", lambda _: self._google().ask("भारत की राजधानी क्या है?", 2), works, fails)

    def _show_google_links(self, answer: GoogleAnswer) -> None:
        """The websites, and the search suggestions that Google requires next to its answers."""
        links = " | ".join(f'<a href="{escape(url)}">{escape(name)}</a>' for name, url in answer.links)
        for html in filter(None, (links, answer.suggestions.replace("</a><a", "</a> &nbsp; <a"))):
            label = QLabel(html)
            label.setObjectName("links")
            label.setTextFormat(Qt.TextFormat.RichText)
            label.setWordWrap(True)
            label.linkActivated.connect(_open_website)
            self._messages.addWidget(label)

    def _flirting_clicked(self) -> None:
        self._preferences.flirting = not self._preferences.flirting
        self._assistant.charm.allowed = self._preferences.flirting
        self._save_preferences()

    def _choose_character(self) -> None:
        name, _ = QFileDialog.getOpenFileName(
            self, "Choose a character made in VRoid Studio", "", "VRM character (*.vrm)"
        )
        if name:
            self._use_character(Path(name))

    def _use_character(self, source: Path) -> None:
        try:
            avatar_file.install(source, self._settings.data_dir)
        except (avatar_file.AvatarError, OSError) as exc:
            self._problem(str(exc))
            return
        self._hide_companion()
        self._preferences.on_desktop = True
        self._save_preferences()
        self._show_companion()

    def _caption(self, text: str) -> None:
        """The chat window shows every message, so he needs a speech bubble only without it."""
        if self._companion is not None and not self.isVisible():
            self._companion.say(text, max(8, len(text) / 12))

    def _set_mood(self, mood: Mood) -> None:
        self._character.set_mood(mood)
        if self._companion is not None:
            self._companion.set_mood(mood)

    # ---------- messages ----------

    def _bubble(self, text: str, kind: str) -> Bubble:
        if text != "...":
            self._caption(f"Aap: {text}" if kind == "user" else text)
        label = Bubble(text, kind)
        row = QHBoxLayout()
        if kind == "user":
            row.addStretch()
        row.addWidget(label)
        if kind != "user":
            row.addStretch()
        holder = QWidget()
        row.setContentsMargins(0, 0, 0, 0)
        holder.setLayout(row)
        self._messages.addWidget(holder)
        label.fit(self._bubble_limit())
        return label

    def _bubble_limit(self) -> int:
        return max(240, int(self._scroll.viewport().width() * 0.8))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._place_character()
        for label in self._scroll.widget().findChildren(Bubble):
            label.fit(self._bubble_limit())

    def _note(self, text: str) -> None:
        self._bubble(text, "note")

    def _clear_messages(self, note: str) -> None:
        while self._messages.count() > 1:  # keep the stretch at the top
            widget = self._messages.takeAt(1).widget()
            widget.hide()
            widget.deleteLater()
        self._note(note)

    # ---------- state ----------

    @property
    def busy(self) -> bool:
        return self._worker is not None and not self._waiting

    def _show_state(self, status: str = READY) -> None:
        self._status.setText(status)
        for widget in (
            self._send, self._new, self._private, self._speak, self._memory_button,
            self._settings_button,
        ):  # fmt: skip
            widget.setEnabled(not self.busy)
        hands_free = self._preferences.hands_free
        microphone_open = self._recording or self._waiting
        self._hands_free.setChecked(hands_free)
        self._mic.setEnabled(hands_free or not self.busy or self._recording)
        self._mic.setText(
            "Done" if self._recording else "Stop listening" if hands_free else "Talk"
        )
        self._mic.setProperty("recording", microphone_open)
        self._tray.setIcon(app_icon(listening=microphone_open))
        self._mic.style().polish(self._mic)
        self._stop_button.setEnabled(self.busy and not self._recording)
        self._set_mood(
            Mood.LISTENING if microphone_open else Mood.THINKING if self.busy else Mood.IDLE
        )
        if self._companion is not None:
            self._companion.set_microphone(microphone_open, hands_free)

    def _start(
        self,
        status: str,
        work: Callable[[Worker], object],
        done: Callable[[object], None],
        failed: Callable[[str], None] | None = None,
        piece: Callable[[str], None] | None = None,
        waiting: bool = False,
    ) -> None:
        """Run work in another thread. The callbacks always run in the window's thread."""
        self._end_waiting()
        self._waiting = waiting
        self._stop.clear()
        self._on_piece, self._on_done, self._on_failed = piece, done, failed or self._problem
        worker = Worker(work, self)
        # Bound methods of this window, so Qt delivers the signals in the window's thread.
        worker.piece.connect(self._piece_arrived)
        worker.loudness.connect(self._sound_playing)
        worker.succeeded.connect(self._work_succeeded)
        worker.failed.connect(self._work_failed)
        self._worker = worker
        self._show_state(status)
        worker.start()

    @Slot(str)
    def _piece_arrived(self, text: str) -> None:
        if self._on_piece and self.sender() is self._worker:
            self._on_piece(text)

    @Slot(float)
    def _sound_playing(self, loudness: float) -> None:
        if self.sender() is self._worker:
            self._status.setText("Speaking... press Stop or Esc to interrupt.")
            self._character.set_loudness(loudness)
            if self._companion is not None:
                self._companion.set_loudness(loudness)

    @Slot(object)
    def _work_succeeded(self, value: object) -> None:
        self._work_ended(self._on_done, value)

    @Slot(str)
    def _work_failed(self, error: str) -> None:
        self._work_ended(self._on_failed, error)

    def _work_ended(self, callback: Callable, value: object) -> None:
        if self.sender() is not self._worker:  # a hands-free wait that was already ended
            return
        self._worker.wait()
        self._worker.deleteLater()
        self._worker = None
        self._recording = self._waiting = False
        self._show_state()
        if not self._quitting:
            callback(value)
            self._listen_hands_free()

    def _end_waiting(self) -> None:
        """Close the hands-free microphone now and forget what it was hearing."""
        if self._waiting:
            self._stop.set()
            self._worker.wait()  # at most about a tenth of a second
            self._worker.deleteLater()
            self._worker = None
            self._waiting = False
            self._show_state()

    def _problem(self, error: str) -> None:
        self._note(f"Problem: {error}")

    def stop(self) -> None:
        self._stop.set()
        if self._assistant.reminders:
            self._assistant.reminders.ringing = None

    # ---------- alarms and reminders ----------

    def _check_reminders(self) -> None:
        if self.busy or self._quitting:
            return
        due = self._assistant.reminders.due()
        if not due:
            return
        item, missed = due
        if missed:
            text = self._assistant.reminders.missed(item, "hinglish")
            self._bubble(text, "aarav")
            self._tray.showMessage("AARAV", text)
            return
        text = self._assistant.reminders.announcement(item, "hinglish")
        self._bubble(text, "aarav")
        self._tray.showMessage("AARAV", text)
        self._rounds_left = ALARM_ROUNDS if item.alarm else REMINDER_ROUNDS
        self._ring(item)

    def _ring(self, item: Reminder) -> None:
        """Sound, then the words, then a pause for an answer. Again until the user reacts."""
        reminders = self._assistant.reminders
        if reminders.ringing is not item or self._quitting:
            return
        if self.busy:  # perhaps he is just understanding "band karo"
            QTimer.singleShot(1000, lambda: self._ring(item))
            return
        if self._rounds_left <= 0:
            reminders.ringing = None
            return
        self._rounds_left -= 1
        self._caption(
            f"{reminders.announcement(item, 'hinglish')}\n(Rokne ke liye 'band karo' boliye ya mujh par click kijiye.)"
        )
        spoken = reminders.announcement(item, "hindi")
        if item.alarm and self._assistant.controls:
            self._assistant.controls.make_audible()

        def work(worker: Worker) -> None:
            _play_ring(self._stop)
            if not self._stop.is_set():
                self._get_voice().say_until(spoken, self._stop.is_set, worker.loudness.emit)

        def again(_: object = None) -> None:
            QTimer.singleShot(PAUSE, lambda: self._ring(item))

        def failed(error: str) -> None:
            self._problem(error)
            again()

        self._start("Ringing. Say 'band karo' or press Stop.", work, again, failed)

    # ---------- chatting ----------

    def _send_typed(self) -> None:
        text = self._input.text().strip()
        if text and not self.busy:
            self._input.clear()
            self._end_waiting()
            self.send(text, spoken=self._speak.isChecked() or self._preferences.hands_free)
            self._listen_hands_free()

    def send(self, text: str, spoken: bool) -> None:
        self._bubble(text, "user")
        self._assistant.can_dance = self._companion is not None
        turn = self._assistant.prepare(text, spoken)
        if turn.fixed_reply:
            self._bubble(turn.fixed_reply, "aarav")
            if spoken:  # shows at once whether he heard it right
                self._caption(f"Aap: {text}\n{turn.fixed_reply}")
            self._assistant.finish(turn, turn.fixed_reply)
            then = self._dance if turn.dance else None
            self._say(turn.aloud or turn.fixed_reply, spoken, then)
        elif turn.to_remember:
            self._ask_to_save(turn.to_remember)
        else:
            self._ask_model(turn, spoken)

    def _ask_to_save(self, text: str) -> None:
        if self._assistant.private:
            self._note("Not saved: private chat is on.")
        elif confirm_and_save(self, self._assistant.memory, text):
            self._note("Saved. You can see it under Memory.")
        else:
            self._note("Not saved.")

    def _ask_model(self, turn: Turn, spoken: bool) -> None:
        if not self._brain_ready:
            self._note("Laptop abhi start ho raha hai. Main jaag raha hoon, jawab mein thoda time lagega.")
        label = self._bubble("...", "aarav")
        parts: list[str] = []

        def work(worker: Worker) -> tuple[bool, str]:
            """Returns whether the reply is complete, and what went wrong with the voice."""
            completed = False

            def pieces() -> Iterator[str]:
                nonlocal completed
                self._assistant.client.should_stop = self._stop.is_set
                for text in self._assistant.stream(turn):
                    if self._stop.is_set():
                        return
                    worker.piece.emit(text)
                    yield text
                completed = True
                self._brain_ready = True

            voice, voice_error = None, ""
            if spoken:
                try:
                    voice = self._get_voice()
                except Exception as exc:  # the written reply is still useful
                    voice_error = str(exc)
            if voice is None:
                for _ in pieces():
                    pass
                return completed, voice_error
            try:
                voice.say_while_arriving(pieces(), self._stop.is_set, worker.loudness.emit)
            except Exception as exc:
                if not completed:
                    raise
                voice_error = str(exc)
            return completed, voice_error

        def piece(text: str) -> None:
            parts.append(text)
            label.setText("".join(parts).strip())
            self._caption(label.text())
            label.fit(self._bubble_limit())

        def done(result: object) -> None:
            completed, voice_error = result
            if not completed:
                self._note("Stopped. This reply is not used in the rest of the chat.")
                return
            interrupted = self._stop.is_set()
            if self._assistant.source:
                self._note(f"Source - {self._assistant.source}")
                self._caption(f"{label.text()}\n({self._assistant.source})")
                if answer := self._assistant.researcher.from_google:
                    self._show_google_links(answer)
            if self._assistant.researcher and turn.question and (problem := self._assistant.researcher.problem):
                self._note(f"{problem} I used Wikipedia instead.")
            if correction := self._assistant.finish(turn, "".join(parts)):
                self._bubble(correction, "aarav")
            if voice_error:
                self._problem(voice_error)
            elif correction and not interrupted:
                self._say(correction, spoken)

        def failed(error: str) -> None:
            if not parts:
                label.setText("(no reply)")
            self._problem(error)

        self._start("Thinking...", work, done, failed, piece)

    # ---------- voice ----------

    def _get_voice(self):
        """Load the voice models on first use. Called only inside a worker."""
        if self._voice is None:
            from aarav.voice.voice_manager import VoiceManager

            voice = replace(self._settings.voice, speed=self._preferences.speech_speed)
            self._voice = VoiceManager(voice, self._settings.data_dir / "models")
        return self._voice

    def _dance(self) -> None:
        """The music runs in a worker, so the microphone is closed and a click stops both."""
        if self._companion is None or self._stop.is_set():
            return

        def ended(_: object = None) -> None:
            if self._companion is not None:
                self._companion.stop_dance()

        def failed(error: str) -> None:
            ended()
            self._problem(error)

        self._start("Dancing... click him to stop.", lambda _: _play_beat(self._stop), ended, failed)
        self._companion.dance()

    def _say(self, text: str, spoken: bool, then: Callable[[], None] | None = None) -> None:
        if then and not spoken:
            self._stop.clear()
            then()
        if spoken:
            self._start(
                "Speaking... press Stop or Esc to interrupt.",
                lambda worker: self._get_voice().say_until(
                    text, self._stop.is_set, worker.loudness.emit
                ),
                lambda _: then() if then else None,
            )

    def _hands_free_clicked(self) -> None:
        self._set_hands_free(not self._preferences.hands_free)
        if self._preferences.hands_free:
            self._note(
                "Hands-free is on: the microphone is open while you can see AARAV. He answers "
                "anything he hears, also a TV. Audio is never saved. Click the red sign to "
                "close it, or AARAV to stop his speech."
            )
            self._listen_hands_free()
        else:
            self._note("Hands-free is off. The microphone is closed.")

    def _set_hands_free(self, on: bool) -> None:
        self._preferences.hands_free = on
        self._save_preferences()
        if not on:
            self._end_waiting()
        self._show_state(self._status.text() if self.busy else READY)

    def _listen_hands_free(self) -> None:
        """Open the microphone if hands-free is on and AARAV is doing nothing else."""
        if not self._preferences.hands_free or self._worker or self._quitting or self._key_window_open:
            return
        if not self.present:  # never listen while hidden in the tray
            return
        if self._voice is None:
            self._start(
                "Preparing voice...", lambda _: self._get_voice(), lambda _: None, self._no_hands
            )
            return
        self._start(
            "Microphone is ON. Just speak.",
            lambda _: self._voice.wait_for_sentence(self._stop.is_set),
            self._sentence_ended,
            self._no_hands,
            waiting=True,
        )

    def _sentence_ended(self, audio: object) -> None:
        if audio is not None and self._preferences.hands_free and self.present:
            self._start(
                "Understanding...",
                lambda _: self._voice.understand(audio),
                self._heard_hands_free,
            )

    def _heard_hands_free(self, text: str) -> None:
        self._tell_if_hearing_is_poor()
        if text and self.present:
            self.send(text, spoken=True)
        elif not text:
            self._note("I did not catch that. Please say it again.")

    def _tell_if_hearing_is_poor(self) -> None:
        if not self._voice.hears_well and not self._told_hearing:
            self._told_hearing = True
            self._note(
                "The graphics card is full or not available, so I hear slower and make more mistakes. "
                "Close games or video programs, then quit and open me again."
            )

    def _no_hands(self, error: str) -> None:
        self._set_hands_free(False)  # do not try again and again
        self._problem(f"{error} Hands-free is now off.")

    def _character_clicked(self) -> None:
        ringing = self._assistant.reminders and self._assistant.reminders.ringing
        if (self.busy or ringing) and not self._recording:
            self.stop()

    def _mic_clicked(self) -> None:
        if self._preferences.hands_free and not self._recording:
            self._hands_free_clicked()
        elif self._recording:
            self._mic.setEnabled(False)
            self._status.setText("Microphone closed. Understanding...")
            self._set_mood(Mood.THINKING)
            self._stop.set()
        elif not self.busy:
            self._start("Preparing voice...", lambda _: self._get_voice(), lambda _: self._record())

    def _record(self) -> None:
        if not self.isVisible():  # closed while the voice was loading
            return
        self._recording = True
        self._discard_recording = False
        self._start(
            "Microphone is ON. Speak, then press Done.",
            lambda _: self._voice.listen_until(self._stop.wait),
            self._heard,
        )

    def _heard(self, text: object) -> None:
        self._tell_if_hearing_is_poor()
        if self._discard_recording:
            self._note("Recording thrown away because the window was closed.")
        elif text:
            self.send(str(text), spoken=True)
        else:
            self._note("I did not hear any words. Press Talk to try again.")

    def _voice_replies_changed(self) -> None:
        state = "on" if self._speak.isChecked() else "off"
        self._note(f"Voice replies for typed messages are {state}.")

    # ---------- memory, settings ----------

    def _new_chat(self) -> None:
        self._assistant.new_chat()
        self._clear_messages("Fresh chat. Saved memories are kept.")

    def _private_changed(self) -> None:
        self._assistant.set_private(self._private.isChecked())
        self._clear_messages(
            "Private chat is on. Memory is not used or saved."
            if self._assistant.private
            else "Private chat is off. Fresh chat started."
        )

    def _open_memory(self) -> None:
        self._end_waiting()
        dialog = MemoryDialog(self, self._assistant.memory, self._settings.data_dir)
        dialog.exec()
        if dialog.changed:
            self._assistant.new_chat()
            self._clear_messages("Memory changed, so a fresh chat was started.")
        self._listen_hands_free()

    def _open_settings(self) -> None:
        self._start(
            "Reading installed models...",
            lambda _: self._assistant.client.installed_models(),
            lambda models: self._edit_settings(models),
            lambda _error: self._edit_settings([]),
        )

    def _edit_settings(self, models: object) -> None:
        client = self._assistant.client
        dialog = SettingsDialog(self, self._preferences, client.model, list(models))
        if not dialog.exec():
            return
        dialog.apply_to(self._preferences)
        self._save_preferences()
        self._place_character()
        self._voice = None  # reload with the new speed next time
        if self._preferences.model != client.model:
            brain = replace(self._settings.brain, model=self._preferences.model)
            self._assistant.client = OllamaClient(brain, start_server=start_ollama)
            client.close()
            self._note(f"Now using {brain.model}. The first reply will be slower.")

    def _save_preferences(self) -> None:
        try:
            self._preferences.save(self._preferences_path)
        except OSError as exc:
            self._problem(f"Settings could not be saved: {exc}")

    # ---------- window and tray ----------

    def check_brain(self, tries: int = 24) -> None:
        """Tell the user when Ollama is off or the model is missing. When both start together
        with Windows, Ollama needs a little longer, so it is asked again for two minutes."""
        if self._quitting:
            return

        def ready(_: object) -> None:
            self._brain_ready = True

        def failed(error: str) -> None:
            if tries > 1:
                self._status.setText("Waiting for Ollama to start...")
                QTimer.singleShot(5000, lambda: self._check_again(tries - 1))
            else:
                self._problem(error)

        self._start(
            "Checking the AI model...", lambda _: self._assistant.client.check_ready(),
            ready, failed,
        )  # fmt: skip

    def _check_again(self, tries: int) -> None:
        if self.busy:  # he is speaking or being spoken to
            QTimer.singleShot(2000, lambda: self._check_again(tries))
        else:
            self.check_brain(tries)

    def show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self._listen_hands_free()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._companion is not None and not self._quitting:  # he stays on the desktop
            event.ignore()
            if self._recording:
                self._discard_recording = True
                self.stop()
            self.hide()
            return
        self._end_waiting()
        if self._quitting or not self._preferences.keep_in_tray or not self._tray.isVisible():
            event.accept()
            self.quit()
            return
        if not self._preferences.tray_explained and not self._ask_about_tray():
            event.accept()
            self.quit()
            return
        event.ignore()
        self._discard_recording = True
        self.stop()  # never keep listening or speaking while hidden
        self.hide()

    def _ask_about_tray(self) -> bool:
        """The first time only: should closing hide AARAV or quit it?"""
        box = QMessageBox(self)
        box.setWindowTitle("Close AARAV")
        box.setText(
            "Keep AARAV running in the background?\n\n"
            "To open it again, start AARAV as usual or click the A icon near the clock. "
            "Windows may hide the icon behind the ^ arrow. You can change this in Settings."
        )
        keep = box.addButton("Keep running", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Quit", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        self._preferences.keep_in_tray = box.clickedButton() is keep
        self._preferences.tray_explained = True
        self._save_preferences()
        return self._preferences.keep_in_tray

    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        self._end_waiting()
        self.stop()
        self._hide_companion()
        self.hide()
        self._tray.hide()
        self._quit_when_idle()

    def _quit_when_idle(self) -> None:
        """Closing a running thread can crash, so wait for it without freezing."""
        if self.busy:
            QTimer.singleShot(50, self._quit_when_idle)
        else:
            QApplication.quit()


def _open_website(address: str) -> None:
    if address.startswith("https://"):
        QDesktopServices.openUrl(QUrl(address))


def greeting(now: datetime, language: str) -> str:
    """"Good night" is a farewell, so late hours get "Good evening" too."""
    part = 0 if 4 <= now.hour < 12 else 1 if 12 <= now.hour < 17 else 2
    if language == "hindi":  # for the Hindi voice
        return ("गुड मॉर्निंग!", "गुड आफ़्टरनून!", "गुड ईवनिंग!")[part]
    return ("Good morning!", "Good afternoon!", "Good evening!")[part]


def _play_beat(stop: threading.Event) -> None:
    import sounddevice as sd

    try:
        sd.play(drum_loop(BEATS, BEATS_A_MINUTE), RATE)
    except sd.PortAudioError:
        pass  # no speaker: he dances without music
    stop.wait(SECONDS)
    sd.stop()


def _play_ring(stop: threading.Event) -> None:
    """Runs in a worker, so waiting here does not freeze the window."""
    flags = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP | winsound.SND_NODEFAULT
    try:
        winsound.PlaySound(str(RING_SOUND), flags)
        stop.wait(RING_SECONDS)
    except RuntimeError:  # no sound device, or no such file: the words still come
        pass
    finally:
        winsound.PlaySound(None, 0)


def _server_name() -> str:
    return f"aarav-app-{getpass.getuser()}"


def show_running_app(name: str) -> bool:
    """Ask an AARAV that is already running to show its window."""
    socket = QLocalSocket()
    socket.connectToServer(name)
    connected = socket.waitForConnected(1000)
    socket.disconnectFromServer()
    return connected


def listen_for_second_start(name: str, show: Callable[[], None]) -> QLocalServer:
    """Any connection means "show the window". No data is read from it."""
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)

    def connected() -> None:
        while (socket := server.nextPendingConnection()) is not None:
            socket.disconnected.connect(socket.deleteLater)
            socket.disconnectFromServer()
        show()

    server.newConnection.connect(connected)
    server.listen(name)
    return server


def main() -> None:
    leave(run())


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("AARAV")
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(STYLE)
    app.setPalette(link_colours(app.palette()))
    client = database = None
    try:
        settings = load_settings()
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(settings.data_dir / "app.lock"))
        if not lock.tryLock(100):
            if not show_running_app(_server_name()):
                QMessageBox.information(
                    None, "AARAV", "AARAV is already running. Click the A icon near the clock."
                )
            return 0
        preferences = Preferences.load(settings.data_dir / "preferences.json")
        google = GoogleSearch(SecretStore().read())
        google.on = preferences.google
        brain = replace(settings.brain, model=preferences.model or settings.brain.model)
        client = OllamaClient(brain, start_server=start_ollama)
        database = MemoryDatabase(settings.data_dir / "memory.db")
        assistant = Assistant(
            client,
            Conversation(SYSTEM_PROMPT, settings.max_history_chars),
            MemoryManager(database, "default", settings.max_memory_chars),
            DesktopTools.from_settings(settings),
            Reminders(settings.data_dir / "reminders.json"),
            Controls(),
            Support(settings.data_dir / "what_helped.json"),
            Researcher(client, Lookup(), google),
        )
        window = MainWindow(settings, assistant, preferences)
        server = listen_for_second_start(_server_name(), window.show_window)  # noqa: F841
        window.start()
        window.check_brain()
        return app.exec()
    except Exception as exc:  # no terminal is visible, so show the reason
        QMessageBox.critical(None, "AARAV could not start", str(exc))
        return 1
    finally:
        if client:
            client.close()
        if database:
            database.close()


if __name__ == "__main__":
    main()
