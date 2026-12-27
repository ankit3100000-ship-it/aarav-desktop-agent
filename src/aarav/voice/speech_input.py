"""Microphone recording and speech-to-text. Audio stays in memory, never on disk."""

import ctypes
import os
import re
import threading
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

from aarav.tools.sounds import alike, sound

SAMPLE_RATE = 16_000  # what Whisper expects
# Words that may come. Without them Whisper hears "क्रोम खोलो" as "Grumkohler".
# Whisper's further attempts are slow and random, so there is one more only when it repeats itself.
_STEADY = {
    "beam_size": 5,
    "temperature": [0.0, 0.4],
    "log_prob_threshold": None,
    "condition_on_previous_text": False,
}

# Sentences that look like a command are heard a second time, with examples of such commands.
OPEN_EXAMPLES = (
    "डांस करो। यूट्यूब खोलो। कैलकुलेटर खोलो। नोटपैड खोल दो। सेटिंग्स खोलो। कैमरा खोलो। शायरी सुनाओ। "
    "क्रोम खोलो। व्हाट्सऐप खोल दो। डाउनलोड्स में रिज्यूमे ढूंढो। फाइल खोलो। पहली वाली खोलो।"
)
_ABOUT_OPENING = re.compile(
    r"[खग][ोुू]ल|को दो|ढ[ूुौ]|शायरी|शाय|[डद](?:ां|ाँ|ान्|ैं|ाउ)|\b(?:open|notepad|youtube|chrome|whatsapp|settings|camera)\b",
    re.IGNORECASE,
)
TIME_EXAMPLES = (
    "कल सुबह छह बजे का अलार्म लगा दो। मुझे सात बजे जगा देना। दस मिनट बाद याद दिलाना। आधे घंटे बाद उठा देना। "
    "शाम पाँच बजे दवाई की याद दिलाना। रात नौ बजे, साढ़े आठ बजे।"
)
CONTROL_EXAMPLES = (
    "आवाज़ कम करो। आवाज़ तेज़ करो। आवाज़ बढ़ाओ। आवाज़ बंद करो। वॉल्यूम पचास करो। ब्राइटनेस सत्तर करो। ब्राइटनेस बढ़ा दो। "
    "गाना रोको। अगला गाना चलाओ।"
)
_ABOUT_CONTROLS = re.compile(r"[आअ][बव] ?[आा][सजशज़]|ब्राइ|[वब][ॉुोा]?ल[्ि]यू|गान")
_ABOUT_TIME = re.compile(r"लार्|अलार|[बव]ज[ेीई]|मिन|[घगख][ंन][टत]|जगा|उठा|दिला")

_OPENS = re.compile(r"खोल|ढूंढ|ढूँढ|शायरी सुना")
_SECOND_HEARING = [
    (_ABOUT_TIME, TIME_EXAMPLES),
    (_ABOUT_CONTROLS, CONTROL_EXAMPLES),
    (_ABOUT_OPENING, OPEN_EXAMPLES),
]


def record(wait_for_stop: Callable[[], object], max_seconds: float) -> np.ndarray:
    """Record until wait_for_stop returns. The microphone is open only during this call."""
    blocks: list[np.ndarray] = []
    limit = int(max_seconds * SAMPLE_RATE)
    recorded = 0
    lock = threading.Lock()

    def on_audio(data: np.ndarray, frames: int, _time: object, _status: object) -> None:
        nonlocal recorded
        with lock:
            if recorded < limit:
                blocks.append(data[:, 0].copy())
                recorded += frames

    with sd.InputStream(SAMPLE_RATE, channels=1, dtype="float32", callback=on_audio):
        wait_for_stop()
    with lock:
        return np.concatenate(blocks)[:limit] if blocks else np.zeros(0, np.float32)


# Freeing a model that used the graphics card makes the program crash when it ends, so none is ever freed.
_KEPT: list[WhisperModel] = []


class _Whisper(WhisperModel):
    """Remembers the slow first half of the work, because one sentence is heard up to three times."""

    _features: np.ndarray | None = None
    _encoded: object = None
    _foreign: list[int] | None = None

    def encode(self, features: np.ndarray) -> object:
        if self._features is None or not np.array_equal(features, self._features):
            self._features, self._encoded = features.copy(), super().encode(features)
        return self._encoded

    def as_hindi(self) -> dict[str, object]:
        """Hindi, but without letters such as Þ, æ and ó: the owner's "tum kya kar rahe ho" came out
        as Icelandic "Þúm kja kær, Rahi, hú?". English letters stay possible."""
        if self._foreign is None:
            # In Whisper's vocabulary, these letters begin with one of the bytes shown as Ã to É
            vocabulary = self.hf_tokenizer.get_vocab().items()
            self._foreign = [n for token, n in vocabulary if any("Ã" <= c <= "É" for c in token)]
        return {"language": "hi", "vad_filter": True, "suppress_tokens": [-1, *self._foreign]}

    def forget(self) -> None:
        """The sound of a sentence is not kept after it was understood."""
        self._features = self._encoded = None


class Transcriber:
    def __init__(self, small: Path, cpu_threads: int, large: Path | None = None) -> None:
        """large hears Hindi far better, but is only fast enough on the graphics card."""
        self._small = small
        self._cpu_threads = cpu_threads
        self.on_graphics_card = False
        try:
            _load_graphics_libraries()
            self._model = self._load(large or small, "cuda", "int8_float16")
            self._run(np.zeros(SAMPLE_RATE, np.float32), language="en", vad_filter=False)
            self.on_graphics_card = True
        except (OSError, RuntimeError, ValueError):
            self._model = self._load(self._small, "cpu", "int8")

    def _load(self, model_dir: Path, device: str, compute_type: str) -> _Whisper:
        model = _Whisper(
            str(model_dir),
            device=device,
            compute_type=compute_type,
            cpu_threads=self._cpu_threads,
            local_files_only=True,
        )
        _KEPT.append(model)
        return model

    def _run(self, audio: np.ndarray, **options: object) -> tuple[str, object]:
        segments, info = self._model.transcribe(audio, **_STEADY, **options)
        return _joined(segments), info

    def transcribe(self, audio: np.ndarray) -> str:
        """Return the spoken text in Hindi or English, or '' when there is no speech."""
        if audio.size < SAMPLE_RATE // 4:
            return ""
        try:
            return _sensible(self._hindi_or_english_text(audio))
        except RuntimeError:  # for example, the graphics card is full
            if not self.on_graphics_card:
                raise
            self.on_graphics_card = False
            self._model = self._load(self._small, "cpu", "int8")
            return _sensible(self._hindi_or_english_text(audio))
        finally:
            self._model.forget()

    def _hindi_or_english_text(self, audio: np.ndarray) -> str:
        # First without any examples: with command examples "मैं थक गया हूँ" became "कैमरा खोलो".
        segments, info = self._model.transcribe(audio, vad_filter=True, **_STEADY)
        # Hindi with English names is often taken for English: at most 0.94, real English 0.99.
        english = info.language == "en" and info.language_probability > 0.96
        if not english and info.language != "hi":  # Hindi is often taken for Urdu, too
            segments, _ = self._model.transcribe(audio, **self._model.as_hindi(), **_STEADY)
        text = _joined(segments)
        words = len(text.split())
        if not english and words <= 12:
            for looks_like_it, examples in _SECOND_HEARING:
                if looks_like_it.search(text):
                    return self._hear_again(audio, examples) or text
        if 0 < words <= 6 or text and len(set(text.split())) <= 2:
            # "क्रोम खोलो" may have come out as "क्रुंपूलोग". The examples may only correct the
            # spelling: what they suggest must sound like what was heard without them.
            again = self._hear_again(audio, OPEN_EXAMPLES)
            if _OPENS.search(again) and alike(sound(text), sound(again)) >= 0.65:
                return again
        return text

    def _hear_again(self, audio: np.ndarray, examples: str) -> str:
        return self._run(audio, initial_prompt=examples, **self._model.as_hindi())[0]


def _sensible(text: str) -> str:
    """Whisper sometimes gets stuck on unclear sound: "जो जो जो जो ...". That is nothing anybody said."""
    stuck = re.search(r"(?<!\S)(\S+(?: \S+){0,3})(?: \1){5}", text)
    return "" if stuck else text


def _joined(segments: Iterable) -> str:
    return " ".join(s.text.strip() for s in segments).strip()


def _load_graphics_libraries() -> None:
    """Use the NVIDIA files that Ollama already installed. Raises OSError if they are missing."""
    folder = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/lib/ollama/cuda_v12"
    for name in ("cublasLt64_12.dll", "cublas64_12.dll"):
        ctypes.WinDLL(str(folder / name))
