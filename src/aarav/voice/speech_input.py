"""Microphone recording and speech-to-text. Audio stays in memory, never on disk."""

import ctypes
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

SAMPLE_RATE = 16_000  # what Whisper expects
# Words that may come. Without them Whisper hears "क्रोम खोलो" as "Grumkohler".
EXAMPLES = {
    "hi": "डांस करो। यूट्यूब खोलो। कैलकुलेटर खोलो। नोटपैड खोल दो। सेटिंग्स खोलो। कैमरा खोलो। शायरी सुनाओ। "
    "क्रोम खोलो। व्हाट्सऐप खोल दो। डाउनलोड्स में रिज्यूमे ढूंढो। फाइल खोलो। पहली वाली खोलो।",
    "en": "Open YouTube. Open Calculator. Open Notepad. Open Chrome. Open WhatsApp. Find my resume in Downloads. Open the first one.",
}

# All examples together are too long for Whisper, so sentences about time are heard a second time.
TIME_EXAMPLES = (
    "कल सुबह छह बजे का अलार्म लगा दो। मुझे सात बजे जगा देना। दस मिनट बाद याद दिलाना। आधे घंटे बाद उठा देना। "
    "शाम पाँच बजे दवाई की याद दिलाना। रात नौ बजे, साढ़े आठ बजे।"
)
CONTROL_EXAMPLES = (
    "आवाज़ कम करो। आवाज़ तेज़ करो। आवाज़ बढ़ाओ। आवाज़ बंद करो। वॉल्यूम पचास करो। ब्राइटनेस सत्तर करो। ब्राइटनेस बढ़ा दो। "
    "गाना रोको। अगला गाना चलाओ।"
)
_ABOUT_CONTROLS = re.compile(r"[आअ][बव] ?[आा][सजशज़]|ब्राइ|[वब][ॉुो]?ल्[यू]|गान")
_ABOUT_TIME = re.compile(r"लार्|अलार|बज[ेीई]|मिन|[घगख][ंन][टत]|जगा|उठा|दिला")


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


class Transcriber:
    def __init__(self, model_dir: Path, cpu_threads: int) -> None:
        self._model_dir = model_dir
        self._cpu_threads = cpu_threads
        self.on_graphics_card = False
        try:
            # About 0.4 GB, so it fits beside the chat model, and is several times faster.
            _load_graphics_libraries()
            self._model = self._load("cuda", "int8_float16")
            self._run(np.zeros(SAMPLE_RATE, np.float32), language="en", vad_filter=False)
            self.on_graphics_card = True
        except (OSError, RuntimeError, ValueError):
            self._model = self._load("cpu", "int8")

    def _load(self, device: str, compute_type: str) -> WhisperModel:
        return WhisperModel(
            str(self._model_dir),
            device=device,
            compute_type=compute_type,
            cpu_threads=self._cpu_threads,
            local_files_only=True,
        )

    def _run(self, audio: np.ndarray, **options: object) -> tuple[str, object]:
        segments, info = self._model.transcribe(audio, beam_size=5, **options)
        return " ".join(s.text.strip() for s in segments).strip(), info

    def transcribe(self, audio: np.ndarray) -> str:
        """Return the spoken text in Hindi or English, or '' when there is no speech."""
        if audio.size < SAMPLE_RATE // 4:
            return ""
        try:
            return self._hindi_or_english_text(audio)
        except RuntimeError:  # for example, the graphics card is full
            if not self.on_graphics_card:
                raise
            self.on_graphics_card = False
            self._model = self._load("cpu", "int8")
            return self._hindi_or_english_text(audio)

    def _hindi_or_english_text(self, audio: np.ndarray) -> str:
        # Only the language is needed here; Whisper writes no text until it is asked for it.
        _, info = self._model.transcribe(audio, vad_filter=True)
        # Short Hindi is often taken for Urdu, German or, without much certainty, English. Real
        # English measured 0.88 or more, "फाइल खोलो" at most 0.34.
        english = info.language == "en" and info.language_probability > 0.6
        language = "en" if english else "hi"
        text, _ = self._run(
            audio, vad_filter=True, language=language, initial_prompt=EXAMPLES[language]
        )
        if language == "hi" and _ABOUT_TIME.search(text):
            text, _ = self._run(
                audio, vad_filter=True, language=language, initial_prompt=TIME_EXAMPLES
            )
        elif language == "hi" and len(text.split()) <= 8 and _ABOUT_CONTROLS.search(text):
            text, _ = self._run(
                audio, vad_filter=True, language=language, initial_prompt=CONTROL_EXAMPLES
            )
        return text


def _load_graphics_libraries() -> None:
    """Use the NVIDIA files that Ollama already installed. Raises OSError if they are missing."""
    folder = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/lib/ollama/cuda_v12"
    for name in ("cublasLt64_12.dll", "cublas64_12.dll"):
        ctypes.WinDLL(str(folder / name))
