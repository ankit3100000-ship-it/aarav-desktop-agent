"""The AARAV character: one picture, brought to life with blinking, breathing and speech.

Positions such as (616, 227) are pixels in the original 1199 x 1312 picture.
"""

import math
import random
import time
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import (
    QColor,
    QHideEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QShowEvent,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

PICTURE = Path(__file__).parent / "assets" / "aarav.webp"
CARD = QColor("#EDF4F2")
SKIN = QColor("#F2AA78")
LINE = QColor("#2A1712")
EYES = (QPointF(638, 160), QPointF(723, 188))
FACE_TILT = 17  # degrees
BREATHING_LINE = 862  # the body above this line moves; the books and laptop below do not
BLINK_SECONDS = 0.18
CLOSE_UP_HEIGHT = 330  # with less room than this, show only head and shoulders


class Mood(Enum):
    IDLE = ""
    LISTENING = "Sun raha hoon..."
    THINKING = "Soch raha hoon"
    SPEAKING = "Bol raha hoon..."


class Character(QWidget):
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._picture = QPixmap(str(PICTURE))
        self._scaled = QPixmap()
        self._mood = Mood.IDLE
        self._mouth = 0.0  # how open it is drawn now, 0 to 1
        self._loudness = 0.0
        self._next_blink = time.monotonic() + 2
        self._timer = QTimer(self, interval=40)
        self._timer.timeout.connect(self._tick)
        self.setMinimumSize(200, 150)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(440, 520)

    @property
    def mood(self) -> Mood:
        return self._mood

    def set_mood(self, mood: Mood) -> None:
        self._mood = mood
        self._loudness = 0.0
        self.setAccessibleName(f"AARAV. {mood.value}")
        self.update()

    @Slot(float)
    def set_loudness(self, loudness: float) -> None:
        """Called many times a second while AARAV speaks."""
        if loudness > 0:
            self._mood = Mood.SPEAKING
        self._loudness = loudness

    def mousePressEvent(self, _event: QMouseEvent) -> None:
        self.clicked.emit()

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self._timer.stop()  # no work while AARAV is hidden in the tray

    def _tick(self) -> None:
        self._mouth += (self._loudness - self._mouth) * 0.5
        if time.monotonic() > self._next_blink + BLINK_SECONDS:
            self._next_blink = time.monotonic() + random.uniform(2.5, 6)
        self.update()

    def _eyes_closed(self) -> float:
        """0 is open and 1 is closed."""
        progress = (time.monotonic() - self._next_blink) / BLINK_SECONDS
        return math.sin(math.pi * progress) if 0 < progress < 1 else 0.0

    # ---------- drawing ----------

    def paintEvent(self, _event: QPaintEvent) -> None:
        now = time.monotonic()
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        card = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        outline = QPainterPath()
        outline.addRoundedRect(card, 18, 18)
        painter.fillPath(outline, CARD)
        caption = 34
        room = card.adjusted(6, 8, -6, -caption)
        width, height = self._picture.width(), self._picture.height()
        if room.height() < CLOSE_UP_HEIGHT:
            scale = room.height() / 600
            top = room.top()
        else:
            scale = min(room.width() / width, room.height() / height)
            top = room.bottom() - height * scale
        left = room.center().x() - width * scale / 2
        painter.save()
        painter.setClipRect(QRectF(card.left(), card.top(), card.width(), room.bottom() - card.top()))
        self._draw_person(painter, left, top, scale, now)
        painter.restore()
        self._draw_mood(painter, card, caption, now)

    def _draw_person(
        self, painter: QPainter, left: float, top: float, scale: float, now: float
    ) -> None:
        ratio = self.devicePixelRatioF()
        width = max(1, round(self._picture.width() * scale * ratio))
        if self._scaled.width() != width:
            self._scaled = self._on_card(width)
        source = self._scaled.width() / self._picture.width()
        full_width = self._picture.width()
        painter.translate(left, top)
        painter.scale(scale, scale)

        painter.save()
        breath = 1 + 0.004 * (1 + math.sin(now * 1.6))
        painter.translate(0, BREATHING_LINE)
        painter.scale(1, breath)
        painter.translate(0, -BREATHING_LINE)
        body = QRectF(0, 0, full_width, BREATHING_LINE + 6)  # overlaps, so no seam shows
        painter.drawPixmap(body, self._scaled, _times(body, source))
        self._draw_eyelids(painter)
        self._draw_mouth(painter)
        painter.restore()

        rest = QRectF(0, BREATHING_LINE, full_width, self._picture.height() - BREATHING_LINE)
        painter.drawPixmap(rest, self._scaled, _times(rest, source))
        self._draw_steam(painter, now)

    def _on_card(self, width: int) -> QPixmap:
        """The picture at the right size, with its white background in the card's colour."""
        picture = self._picture.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        result = QPixmap(picture.size())
        result.fill(CARD)
        painter = QPainter(result)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
        painter.drawPixmap(0, 0, picture)
        painter.end()
        return result

    def _draw_eyelids(self, painter: QPainter) -> None:
        closed = self._eyes_closed()
        if closed < 0.15:
            return
        for eye in EYES:
            painter.save()
            painter.translate(eye)
            painter.rotate(FACE_TILT)
            painter.setClipRect(QRectF(-30, -16, 60, 30 * closed + 2))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(SKIN)
            painter.drawEllipse(QRectF(-27, -14, 54, 28))
            painter.restore()
            if closed > 0.7:  # the lashes of a closed, smiling eye
                painter.save()
                painter.translate(eye)
                painter.rotate(FACE_TILT)
                lashes = QPainterPath(QPointF(-23, 4))
                lashes.quadTo(QPointF(0, 14), QPointF(23, 4))
                painter.strokePath(lashes, _pen(LINE, 4))
                painter.restore()

    def _draw_mouth(self, painter: QPainter) -> None:
        if self._mouth < 0.05:
            return
        left, right = QPointF(622, 231), QPointF(698, 253)
        drop = 12 + 34 * self._mouth
        mouth = QPainterPath(left)
        mouth.quadTo(QPointF(656, 249), right)
        mouth.quadTo(QPointF(654 - drop * 0.3, 246 + drop), left)
        lip = QPainterPath(right)
        lip.quadTo(QPointF(654 - drop * 0.3, 246 + drop), left)
        painter.strokePath(lip, _pen(QColor("#DD8068"), 9))
        painter.fillPath(mouth, QColor("#5A1F1F"))
        painter.save()
        painter.setClipPath(mouth, Qt.ClipOperation.IntersectClip)
        teeth = QPainterPath(QPointF(626, 233))
        teeth.quadTo(QPointF(656, 251), QPointF(694, 253))
        painter.strokePath(teeth, _pen(QColor("#F7F1EA"), 9))
        painter.restore()
        painter.strokePath(mouth, _pen(LINE, 2))

    def _draw_steam(self, painter: QPainter, now: float) -> None:
        for number in range(3):
            age = (now / 3.5 + number / 3) % 1
            y = 1060 - 150 * age
            x = 935 + 18 * number + 10 * math.sin(now * 1.3 + number * 2)
            wisp = QPainterPath(QPointF(x, y))
            wisp.cubicTo(x - 14, y - 16, x + 14, y - 32, x, y - 48)
            colour = QColor(150, 160, 165, int(70 * math.sin(math.pi * age)))
            painter.strokePath(wisp, _pen(colour, 9))

    def _draw_mood(self, painter: QPainter, card: QRectF, caption: int, now: float) -> None:
        if self._mood is Mood.LISTENING:
            pulse = 0.5 + 0.5 * math.sin(now * 5)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(_pen(QColor(179, 68, 63, int(130 + 125 * pulse)), 5))
            painter.drawRoundedRect(card, 18, 18)
        text = self._mood.value
        if self._mood is Mood.THINKING:
            text += "." * (1 + int(now * 2.5) % 3)
        painter.setPen(QColor("#38514E"))
        area = QRectF(card.left(), card.bottom() - caption, card.width(), caption)
        painter.drawText(area, Qt.AlignmentFlag.AlignCenter, text)


def _times(area: QRectF, factor: float) -> QRectF:
    return QRectF(
        area.x() * factor, area.y() * factor, area.width() * factor, area.height() * factor
    )


def _pen(colour: QColor, width: float) -> QPen:
    return QPen(
        colour, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin
    )
