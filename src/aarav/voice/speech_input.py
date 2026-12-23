"""Microphone recording and speech-to-text. Audio stays in memory, never on disk."""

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
        # The CPU is used because the chat model fills most of the 4 GB GPU.
        self._model = WhisperModel(
            str(model_dir),
            device="cpu",
            compute_type="int8",
            cpu_threads=cpu_threads,
            local_files_only=True,
        )

    def transcribe(self, audio: np.ndarray) -> str:
        """Return the spoken text in Hindi or English, or '' when there is no speech."""
        if audio.size < SAMPLE_RATE // 4:
            return ""
        segments, info = self._model.transcribe(audio, vad_filter=True, beam_size=5)
        if info.language not in ("hi", "en"):
            segments, _ = self._model.transcribe(
                audio, vad_filter=True, beam_size=5, language=_hindi_or_english(info)
            )
        return " ".join(s.text.strip() for s in segments).strip()


def _hindi_or_english(info: object) -> str:
    """Spoken Hindi is often detected as Urdu, which would give Urdu script."""
    scores = dict(getattr(info, "all_language_probs", None) or [])
    hindi = scores.get("hi", 0) + scores.get("ur", 0)
    return "hi" if hindi >= scores.get("en", 0) else "en"
