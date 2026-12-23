"""Microphone recording and speech-to-text. Audio stays in memory, never on disk."""

import ctypes
import os
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

SAMPLE_RATE = 16_000  # what Whisper expects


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
        text, info = self._run(audio, vad_filter=True)
        if info.language not in ("hi", "en"):
            text, _ = self._run(audio, vad_filter=True, language=_hindi_or_english(info))
        return text


def _load_graphics_libraries() -> None:
    """Use the NVIDIA files that Ollama already installed. Raises OSError if they are missing."""
    folder = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/lib/ollama/cuda_v12"
    for name in ("cublasLt64_12.dll", "cublas64_12.dll"):
        ctypes.WinDLL(str(folder / name))


def _hindi_or_english(info: object) -> str:
    """Spoken Hindi is often detected as Urdu, which would give Urdu script."""
    scores = dict(getattr(info, "all_language_probs", None) or [])
    hindi = scores.get("hi", 0) + scores.get("ur", 0)
    return "hi" if hindi >= scores.get("en", 0) else "en"
