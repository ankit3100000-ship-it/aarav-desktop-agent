import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest
from PySide6.QtWidgets import QApplication

from aarav.ui.character import Character, Mood
from aarav.voice.speech_output import loudness


@pytest.fixture
def character():
    app = QApplication.instance() or QApplication([])
    widget = Character()
    widget.resize(440, 520)
    widget.show()
    yield widget
    widget.close()
    app.processEvents()


def test_picture_is_present(character):
    assert (character._picture.width(), character._picture.height()) == (1199, 1312)


def test_mouth_opens_with_sound_and_closes_after(character):
    character.set_loudness(0.9)
    for _ in range(8):
        character._tick()
    assert character.mood is Mood.SPEAKING and character._mouth > 0.8
    character.set_mood(Mood.IDLE)
    for _ in range(12):
        character._tick()
    assert character._mouth < 0.05


def test_blinks_and_then_waits_for_the_next_blink(character):
    character._next_blink = time.monotonic() - 0.09
    assert character._eyes_closed() > 0.9
    character._next_blink = time.monotonic() - 1
    character._tick()
    assert character._eyes_closed() == 0 and character._next_blink > time.monotonic() + 2


def test_does_no_work_while_hidden(character):
    assert character._timer.isActive()
    character.hide()
    assert not character._timer.isActive()


@pytest.mark.parametrize("size", [(200, 150), (440, 520), (900, 300)])
def test_draws_in_every_mood_and_size(character, size):
    character.resize(*size)
    for mood in Mood:
        character.set_mood(mood)
        character._mouth = 1.0
        character._next_blink = time.monotonic() - 0.09
        assert not character.grab().isNull()


def test_loudness_follows_the_samples():
    rate = 1000
    samples = np.concatenate([np.zeros(500), np.full(500, 0.5)]).astype(np.float32)
    assert loudness(samples, rate, 0.1) == 0
    assert loudness(samples, rate, 0.7) == 1
    assert loudness(samples, rate, 5) == 0
