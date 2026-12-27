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


def spoken(pattern, loudness=0.0):
    """Every step counts as speech. 'S' is the speaker, 'b' the television behind him, '.' is silence."""
    level = {"S": 0.05, "b": 0.004, ".": 0.0}
    detector = SpeechDetector(20, is_speech=lambda step: step.any(), speaker_loudness=loudness)
    found = []
    for number, mark in enumerate(pattern):
        result = detector.feed(np.full(STEP, level[mark], np.float32))
        if result is not None:
            found.append((number, len(result) // STEP))
    return found


def test_background_voices_do_not_keep_a_sentence_open():
    [(end, steps), *_] = spoken("..." + "S" * 10 + "b" * 40)
    assert end <= 13 + 8 and steps <= 22


def test_background_before_the_speaker_is_left_out():
    [(_, steps), *_] = spoken("b" * 30 + "S" * 10 + "." * 12)
    assert steps <= 5 + 10 + 8


def test_background_alone_is_ignored_right_after_the_speaker():
    assert spoken("b" * 10 + "." * 12, loudness=0.05) == []


def test_a_quiet_speaker_alone_is_heard():
    assert len(spoken("b" * 10 + "." * 12)) == 1


def test_real_detector_ignores_silence_and_noise():
    detector = SpeechDetector(20)
    noise = np.random.default_rng(1).normal(0, 0.02, STEP * 40).astype(np.float32)
    assert all(detector.feed(part) is None for part in noise.reshape(-1, STEP))
