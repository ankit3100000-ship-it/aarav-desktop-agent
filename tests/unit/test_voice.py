from types import SimpleNamespace

import numpy as np
import pytest

from aarav.core.config import load_settings
from aarav.core.language import reply_hint
from aarav.voice import speech_input, speech_output
from aarav.voice.speech_output import Speaker, speakable
from aarav.voice.voice_manager import VoiceError, VoiceManager


def test_code_emoji_and_markdown_are_not_spoken():
    assert speakable("**नमस्ते** 😊\n```python\nprint(1)\n```") == "नमस्ते"


def test_helplines_are_read_digit_by_digit():
    assert speakable("112 या 14416") == "1, 1, 2 या 1, 4, 4, 1, 6"
    assert speakable("2112 रुपये") == "2112 रुपये"


def test_hinglish_reply_is_devanagari_when_spoken():
    assert "Devanagari" in reply_hint("kya haal hai", spoken=True)
    assert "Hinglish" in reply_hint("kya haal hai")


def test_short_spoken_english_gets_an_english_reply():
    assert "in English," in reply_hint("Hello", spoken=True)


def hearing(texts, language="hi", sure=1.0):
    """A transcriber that hears these texts one after the other, and the list of its calls."""
    calls, texts = [], list(texts)

    def transcribe(_audio, **options):
        calls.append(options)
        text = texts.pop(0) if len(texts) > 1 else texts[0]
        return [SimpleNamespace(text=f" {text} ")], SimpleNamespace(
            language=language, language_probability=sure
        )

    transcriber = object.__new__(speech_input.Transcriber)
    transcriber._model = SimpleNamespace(transcribe=transcribe, forget=lambda: None, as_hindi=lambda: {"language": "hi"})
    return transcriber.transcribe(np.zeros(16000, np.float32)), calls


@pytest.mark.parametrize(
    ("language", "sure", "used"),
    [("hi", 0.9, [None]), ("en", 0.99, [None]), ("en", 0.94, [None, "hi"]), ("ur", 0.9, [None, "hi"])],
)
def test_only_hindi_or_certain_english_is_used(language, sure, used):
    long = "one two three four five six seven"
    text, calls = hearing([long], language, sure)
    assert text == long and [c.get("language") for c in calls] == used


@pytest.mark.parametrize(
    ("heard", "suggested", "used"),
    [
        ("क्रुंपूलोग", "क्रोम खोलो", "क्रोम खोलो"),
        ("Not bad, good though.", "नोटपैड खोल दो।", "नोटपैड खोल दो।"),
        ("मैं थोड़ा थक गया हूँ", "कैमरा खोलो", "मैं थोड़ा थक गया हूँ"),
        ("मैं खुश हूँ", "में खोलो", "मैं खुश हूँ"),
        ("How are you?", "शायरी सुनाओ", "How are you?"),
        ("तुम क्या करो", "डांस करो", "तुम क्या करो"),
    ],
)
def test_command_examples_may_correct_but_not_invent(heard, suggested, used):
    assert hearing([heard, suggested])[0] == used


@pytest.mark.parametrize(
    ("first", "examples"),
    [("सुबह साथ बजे", "TIME_EXAMPLES"), ("आबास कम करो", "CONTROL_EXAMPLES"), ("notepad खोल दो", "OPEN_EXAMPLES")],
)
def test_a_command_is_heard_again_with_fitting_examples(first, examples):
    text, calls = hearing([first, "second"])
    assert text == "second" and calls[-1]["initial_prompt"] == getattr(speech_input, examples)


def test_recording_is_limited_and_closes_the_microphone(monkeypatch):
    state = {}

    class FakeStream:
        def __init__(self, *_args, callback, **_kwargs):
            self.callback = callback

        def __enter__(self):
            state["open"] = True
            for _ in range(5):
                self.callback(np.ones((8000, 1), np.float32), 8000, None, None)

        def __exit__(self, *_):
            state["open"] = False

    monkeypatch.setattr(speech_input.sd, "InputStream", FakeStream)
    audio = speech_input.record(lambda: None, max_seconds=1)
    assert len(audio) == 16_000 and state["open"] is False


def test_speech_stops_when_interrupted(monkeypatch):
    calls = []
    monkeypatch.setattr(speech_output.sd, "play", lambda *_: calls.append("play"))
    monkeypatch.setattr(speech_output.sd, "stop", lambda: calls.append("stop"))
    speaker = Speaker.__new__(Speaker)
    speaker.synthesize = lambda _: iter([(np.zeros(22050 * 60), 22050)] * 3)
    answers = iter([False, False, True])
    assert speaker.say("x", lambda: next(answers)) is False
    assert calls == ["play", "stop"]


def test_missing_models_are_explained(tmp_path):
    with pytest.raises(VoiceError, match="download_voice_models"):
        VoiceManager(load_settings().voice, tmp_path)


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("मैग गुट " + "जो " * 40 + "जो", False),
        ("मैं कुछ " + "लाए बाइब " * 9 + "ला", False),
        ("हाँ हाँ हाँ ठीक है", True),
        ("नहीं नहीं नहीं नहीं", True),
        ("मैं आज बहुत बहुत खुश हूँ", True),
    ],
)
def test_words_whisper_got_stuck_on_are_dropped(text, kept):
    assert speech_input._sensible(text) == (text if kept else "")


def test_hindi_is_never_written_in_foreign_letters():
    model = object.__new__(speech_input._Whisper)
    model.hf_tokenizer = SimpleNamespace(get_vocab=lambda: {"kja": 1, "Ãŀ": 2, "à¤": 3, "kÃ¦r": 4, "Ġkar": 5})
    assert model.as_hindi()["suppress_tokens"] == [-1, 2, 4]
