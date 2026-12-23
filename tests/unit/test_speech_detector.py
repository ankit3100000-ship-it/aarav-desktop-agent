import numpy as np

from aarav.voice.speech_detector import SECONDS_PER_STEP, STEP, SpeechDetector


def run(pattern, max_seconds=20):
    """'s' is a step with speech and '.' is a quiet one. Returns (index, steps) of sentences."""
    marks = iter(pattern)
    detector = SpeechDetector(max_seconds, is_speech=lambda _step: next(marks) == "s")
    found = []
    for number in range(len(pattern)):
        result = detector.feed(np.full(STEP, number, np.float32))
        if result is not None:
            found.append((number, [int(v) for v in result[::STEP]]))
    return found


def test_sentence_ends_after_a_pause_and_keeps_its_beginning():
    [(end, steps)] = run("....." + "s" * 10 + "." * 12)
    assert steps[:4] == [2, 3, 4, 5]  # sound from just before the speech is included
    assert (end - 14) * SECONDS_PER_STEP < 1


def test_short_pause_does_not_split_a_sentence():
    assert len(run("s" * 6 + "....." + "s" * 6 + "." * 12)) == 1


def test_knocks_and_silence_are_ignored():
    assert run("..s...s....s......." + "ss" + "." * 15) == []


def test_two_sentences():
    assert len(run(("s" * 6 + "." * 12) * 2)) == 2


def test_endless_sound_is_cut():
    [(end, _)] = run("s" * 25, max_seconds=2)
    assert end <= 21


def test_real_detector_ignores_silence_and_noise():
    detector = SpeechDetector(20)
    noise = np.random.default_rng(1).normal(0, 0.02, STEP * 40).astype(np.float32)
    assert all(detector.feed(part) is None for part in noise.reshape(-1, STEP))
