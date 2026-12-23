import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QRect
from PySide6.QtWidgets import QApplication

from aarav.ui.companion import LONGEST, SpeechBubble


def test_speech_bubble_fits_its_text_and_the_screen():
    app = QApplication.instance() or QApplication([])
    bubble = SpeechBubble()
    heights = []
    for text in ("Haan.", "ek do teen " * 15, "Haan."):
        bubble.say(text, 5)
        app.processEvents()
        heights.append(bubble.height())
        assert bubble.height() == bubble.heightForWidth(bubble.width())
    assert heights[0] == heights[2] < heights[1]

    bubble.say("shuru " + "lamba " * 100 + "ant", 5)
    assert bubble.text().startswith("... ") and bubble.text().endswith("ant")
    assert len(bubble.text()) <= LONGEST + 4
    screen = QRect(0, 0, 1000, 700)
    for left in (0, 770):
        bubble.follow(QRect(left, 300, 230, 400), screen)
        assert screen.contains(bubble.geometry())
    bubble.hide()
