import threading
import time

import numpy as np
import pytest

from aarav.voice import speech_output
from aarav.voice.speech_output import Speaker, sentences


def test_sentences_are_given_out_as_soon_as_they_end():
    arrived = []

    def pieces():
        for piece in ["आप थके हैं", "। ", "आराम ", "कर लीजिए।", " ठीक है?"]:
            arrived.append(piece)
            yield piece

    result = sentences(pieces())
    assert next(result) == "आप थके हैं। "
    assert len(arrived) == 2
    assert list(result) == ["आराम कर लीजिए। ", "ठीक है?"]


@pytest.mark.parametrize(
    "text", ["Call 1800-891-4416 or 14416 now", "It costs 3.5 rupees", "1. Eat well and rest"]
)
def test_numbers_are_not_split(text):
    assert list(sentences([text])) == [text]


@pytest.fixture
def speaker(monkeypatch):
    played = []
    monkeypatch.setattr(speech_output.sd, "play", lambda samples, _rate: played.append(samples[0]))
    monkeypatch.setattr(speech_output.sd, "stop", lambda: None)
    result = Speaker.__new__(Speaker)
    result.played = played
    result.voices = []

    def synthesize(text, hindi=False):
        result.voices.append(hindi)
        yield np.full(100, len(result.voices), np.float32), 1000

    result.synthesize = synthesize
    return result


def test_first_sentence_is_heard_before_the_reply_is_complete(speaker):
    finish = threading.Event()

    def pieces():
        yield "यह पहला वाक्य है। "
        assert finish.wait(5)
        yield "And this is the second."

    thread = threading.Thread(
        target=speaker.say_while_arriving, args=(pieces(), lambda: False, lambda _: None)
    )
    thread.start()
    deadline = time.monotonic() + 5
    while not speaker.played and time.monotonic() < deadline:
        time.sleep(0.01)
    assert speaker.played == [1]
    finish.set()
    thread.join(5)
    assert speaker.played == [1, 2] and speaker.voices == [True, True]


def test_error_from_the_reply_is_raised(speaker):
    def pieces():
        yield "One whole sentence here. "
        raise RuntimeError("model stopped")

    with pytest.raises(RuntimeError, match="model stopped"):
        speaker.say_while_arriving(pieces(), lambda: False, lambda _: None)


def test_stop_ends_speech_but_reads_the_reply_to_its_end(speaker):
    read = []

    def pieces():
        for number in range(3):
            read.append(number)
            yield "This is one sentence. "

    speaker.say_while_arriving(pieces(), lambda: True, lambda _: None)
    assert speaker.played == [] and read == [0, 1, 2]
