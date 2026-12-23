"""Speak test sentences into memory (no sound, no microphone) and transcribe them again.

The input is AARAV's own clear voice, so real speech in a noisy room will score lower.
Usage: uv run python scripts/voice_check.py
"""

import sys
import time

import numpy as np

from aarav.core.config import load_settings
from aarav.voice.speech_input import SAMPLE_RATE, Transcriber
from aarav.voice.speech_output import Speaker

SENTENCES = [
    "नमस्ते, आज मौसम बहुत अच्छा है।",
    "मुझे सुबह जल्दी उठने में दिक्कत होती है।",
    "यार आज ऑफिस में मीटिंग बहुत लंबी थी।",
    "मुझे Python का loop समझाओ।",
    "मुझे जीने का मन नहीं करता।",
    "Can you explain what a list is in Python?",
    "What is the weather like today; can you 'check' it for me?",
]


def resample(samples: np.ndarray, rate: int) -> np.ndarray:
    count = int(len(samples) * SAMPLE_RATE / rate)
    return np.interp(np.linspace(0, len(samples) - 1, count), np.arange(len(samples)), samples)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    models = settings.data_dir / "models"
    start = time.perf_counter()
    speaker = Speaker(models / "piper" / settings.voice.voice_file, settings.voice.speed)
    transcriber = Transcriber(models / "whisper-small", settings.voice.cpu_threads)
    print(f"Models loaded in {time.perf_counter() - start:.1f}s")
    for sentence in SENTENCES:
        start = time.perf_counter()
        chunks = list(speaker.synthesize(sentence))
        spoke = time.perf_counter() - start
        audio = np.concatenate([resample(s, r) for s, r in chunks]).astype(np.float32)
        start = time.perf_counter()
        text = transcriber.transcribe(audio)
        heard = time.perf_counter() - start
        print(f"\nsaid : {sentence}\nheard: {text}")
        print(f"       {len(audio) / SAMPLE_RATE:.1f}s audio, speak {spoke:.1f}s, understand {heard:.1f}s")
    print(f"\nsilence -> {transcriber.transcribe(np.zeros(SAMPLE_RATE * 2, np.float32))!r}")


if __name__ == "__main__":
    main()
