"""The 3D character who lives on the desktop, without a window around him."""

import math
import random
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QMouseEvent, QPainter, QPaintEvent, QVector3D
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QLabel

from aarav.ui import avatar_file
from aarav.ui.character import BLINK_SECONDS, Mood
from aarav.ui.motion import RELAXED_HANDS, Action, Life, Pose

SCENE = Path(__file__).parent / "companion.qml"
HEIGHT = 400  # of his window, in screen pixels
WIDTH = 230
SIGN_HEIGHT = 24
FALL_SPEED = 1600  # pixels a second, after he is dropped
FRAME = 33  # milliseconds between pictures while he moves
CALM_FRAME = 50  # and while he only breathes
LONGEST = 420  # letters in the speech bubble
BUBBLE_WIDTH = 270


class SpeechBubble(QLabel):
    """Shows the end of what he says. The mouse goes through it."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setWordWrap(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet(
            "background: transparent; color: #E8ECEF; padding: 9px 12px; font-size: 13px;"
        )
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(self.hide)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(24, 31, 38, 235))
        painter.drawRoundedRect(self.rect(), 12, 12)
        painter.end()
        super().paintEvent(event)

    def say(self, text: str, seconds: float) -> None:
        text = "\n".join(" ".join(line.split()) for line in text.strip().splitlines())
        if len(text) > LONGEST:
            text = "... " + text[-LONGEST:].split(" ", 1)[-1]
        self.setText(text)
        self.ensurePolished()  # or the first height would miss the padding
        self.setMinimumSize(0, 0)  # an earlier height would count as the smallest one
        self.setFixedSize(BUBBLE_WIDTH, self.heightForWidth(BUBBLE_WIDTH))
        self._timer.start(int(seconds * 1000))
        self.show()

    def follow(self, body: QRect, screen: QRect) -> None:
        x = body.center().x() - self.width() // 2
        x = min(max(x, screen.left() + 6), screen.right() - self.width() - 6)
        self.move(x, max(screen.top() + 6, body.top() - self.height() - 4))


class Companion(QQuickView):
    clicked = Signal()
    sign_clicked = Signal()
    menu_wanted = Signal(QPoint)
    failed = Signal(str)

    def __init__(self, character: Path) -> None:
        self._avatar = avatar_file.load(character)
        super().__init__()
        self.setFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setColor(QColor(0, 0, 0, 0))
        self.setTitle("AARAV")
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.setSource(QUrl.fromLocalFile(str(SCENE)))
        self._scene = self.rootObject()
        if self._scene is None:
            raise avatar_file.AvatarError("The 3D view could not start.")
        tall = self._avatar.head_height + 0.42  # hair, and room for the sign
        self._pixels = HEIGHT / tall  # in one metre
        self._scene.setProperty("tall", tall)
        self._scene.setProperty("hipsName", self._avatar.bones["hips"].node)
        self._scene.setProperty("character", QUrl.fromLocalFile(str(character)))
        self.resize(WIDTH, HEIGHT)

        self.bubble = SpeechBubble()
        self._mood = Mood.IDLE
        self._loudness = self._mouth = 0.0
        self._height = 0.0  # pixels above the floor
        self._hands_done = False
        self._grabbed: QPoint | None = None  # where he was taken hold of
        self._pressed_at = QPoint()
        self._moved = False
        self._last = time.monotonic()
        self._next_blink = self._last + 2
        self._life = Life(0, 1)
        self._fit_screen()
        self._life.move_to(self._life.right)
        self._timer = QTimer(self, interval=FRAME)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)

    # ---------- what the rest of AARAV uses ----------

    def appear(self) -> None:
        self._last = time.monotonic()
        self._place()
        self.show()
        self._timer.start()

    def leave(self) -> None:
        self._timer.stop()
        self.bubble.hide()
        self.hide()

    def set_mood(self, mood: Mood) -> None:
        self._mood = mood
        self._loudness = 0.0

    @Slot(float)
    def set_loudness(self, loudness: float) -> None:
        if loudness > 0:
            self._mood = Mood.SPEAKING
        self._loudness = loudness

    def set_microphone(self, is_open: bool, hands_free: bool) -> None:
        text, colour = "Mic band hai", "#59656F"
        if is_open:
            text, colour = "\u25cf Sun raha hoon", "#C0403A"
        elif hands_free:
            text = "Mic abhi band"  # closed only while he thinks or speaks
        self._scene.setProperty("sign", text)
        self._scene.setProperty("signColour", QColor(colour))

    def dance(self) -> None:
        self._life.dance()

    def stop_dance(self) -> None:
        self._life.stop_dance()

    def set_roaming(self, on: bool) -> None:
        self._life.roaming = on

    def say(self, text: str, seconds: float = 8) -> None:
        if text and self.isVisible():
            self.bubble.say(text, seconds)
            self.bubble.follow(self.geometry(), self._screen())

    # ---------- moving ----------

    def _screen(self) -> QRect:
        return QGuiApplication.primaryScreen().availableGeometry()

    def _fit_screen(self) -> None:
        self._area = self._screen()
        self._life.set_room(0, (self._area.width() - WIDTH) / self._pixels)

    def _place(self) -> None:
        x = self._area.left() + round(self._life.x * self._pixels)
        y = self._area.bottom() + 1 - HEIGHT - round(self._height)
        self.setPosition(x, y)
        if self.bubble.isVisible():
            self.bubble.follow(QRect(x, y, WIDTH, HEIGHT), self._area)

    def _tick(self) -> None:
        now = time.monotonic()
        seconds = min(0.1, now - self._last)
        self._last = now
        if problem := self._scene.property("problem"):
            self._timer.stop()
            self.failed.emit(f"The 3D character could not be shown: {problem}")
            return
        if self._screen() != self._area:
            self._fit_screen()
        held = self._grabbed is not None and self._moved
        if not held and self._height > 0:
            self._height = max(0.0, self._height - FALL_SPEED * seconds)
        attentive = held or self._height > 0 or self._mood in (Mood.THINKING, Mood.SPEAKING)
        self._life.update(seconds, attentive, self._mood is Mood.SPEAKING)
        if not held:
            self._place()
        self._show_body(now)
        calm = not self._life.is_dancing and self._life.action is not Action.WALK and self._mood is not Mood.SPEAKING
        self._timer.setInterval(CALM_FRAME if calm and not attentive else FRAME)

    def _show_body(self, now: float) -> None:
        avatar = self._avatar
        pose = self._life.pose(now)
        turns = self._turns(pose)
        if not self._hands_done and self._scene.property("ready"):
            turns += self._turns(RELAXED_HANDS)
            self._hands_done = True
        drop = self._life.hips_drop(pose, avatar.thigh, avatar.shin)
        x, y, z = avatar.hips
        self._scene.setProperty("hipsAt", QVector3D(x, y - drop, z))
        turned = 180 if avatar.looks_backwards else 0
        self._scene.setProperty("facing", self._life.facing + turned)
        self._mouth += (self._loudness - self._mouth) * 0.5
        strength = {"aa": self._mouth, "blink": self._eyes_closed(now), "happy": 0.25}
        faces = [
            [shape, weight * strength[name]]
            for name, shapes in avatar.faces.items()
            for shape, weight in shapes
        ]
        self._scene.show(turns, faces)

    def _turns(self, pose: Pose) -> list[list]:
        turns = []
        for name, degrees in pose.items():
            if name in self._avatar.bones:
                x, y, z, w = self._avatar.turn(name, *degrees)
                turns.append([self._avatar.bones[name].node, w, x, y, z])
        return turns

    def _eyes_closed(self, now: float) -> float:
        progress = (now - self._next_blink) / BLINK_SECONDS
        if progress > 1:
            self._next_blink = now + random.uniform(2.5, 6)
        return math.sin(math.pi * progress) if 0 < progress < 1 else 0.0

    # ---------- mouse ----------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self.menu_wanted.emit(event.globalPosition().toPoint())
        elif event.button() == Qt.MouseButton.LeftButton:
            self._pressed_at = event.globalPosition().toPoint()
            self._grabbed = self._pressed_at - self.position()
            self._moved = False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._grabbed is None:
            return
        place = event.globalPosition().toPoint()
        if (place - self._pressed_at).manhattanLength() > 6:
            self._moved = True
        if self._moved:
            corner = place - self._grabbed
            self._life.move_to((corner.x() - self._area.left()) / self._pixels)
            floor = self._area.bottom() + 1 - HEIGHT
            self._height = min(max(0, floor - corner.y()), self._area.height() - HEIGHT)
            self._place()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._grabbed is None:
            return
        self._grabbed = None
        if self._moved:
            return
        if event.position().y() < SIGN_HEIGHT:
            self.sign_clicked.emit()
        else:
            self.clicked.emit()
