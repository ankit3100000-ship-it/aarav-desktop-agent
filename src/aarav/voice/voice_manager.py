"""Joins microphone, speech recognition and speech for the terminal chat."""

import msvcrt
import time
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import sounddevice as sd

from aarav.core.config import VoiceSettings
from aarav.voice.speech_detector import SAMPLE_RATE, STEP, SpeechDetector
from aarav.voice.speech_input import Transcriber, record
from aarav.voice.speech_output import Speaker


_REMEMBER_SPEAKER_SECONDS = 60


class VoiceError(Exception):
    """Voice cannot be used. The message is safe to show the user."""


class VoiceManager:
    def __init__(self, settings: VoiceSettings, models: Path) -> None:
        small, large = models / "whisper-small", models / "whisper-turbo"
        piper = models / "piper" / settings.voice_file
        if not (small / "model.bin").exists() or not piper.exists():
            raise VoiceError(
                "Voice models are missing. Run: uv run python scripts/download_voice_models.py"
            )
        try:
            self._transcriber = Transcriber(
                small, settings.cpu_threads, large if (large / "model.bin").exists() else None
            )
            self._speaker = Speaker(piper, settings.speed)
        except Exception as exc:  # the libraries raise many different types
            raise VoiceError(f"Voice models could not be loaded: {exc}") from exc
        self._loudness, self._spoken_at = 0.0, float("-inf")
        self._max_seconds = settings.max_record_seconds

    def set_speed(self, speed: float) -> None:
        self._speaker.set_speed(speed)

    def listen(self) -> str:
        """Terminal: record until Enter is pressed, then return the recognised text."""

        def wait_for_enter() -> None:
            input("[Mic ON] Speak, then press Enter: ")
            print("[Mic OFF] Understanding...")

        return self.listen_until(lambda _max_seconds: wait_for_enter())

    def listen_until(self, wait_for_stop: Callable[[float], object]) -> str:
        """Record until wait_for_stop(max_seconds) returns, then return the recognised text."""
        try:
            audio = record(lambda: wait_for_stop(self._max_seconds), self._max_seconds)
        except sd.PortAudioError as exc:
            raise _microphone_error(exc) from exc
        return self._transcriber.transcribe(audio)

    def wait_for_sentence(self, should_stop: Callable[[], bool]) -> np.ndarray | None:
        """Hands-free: keep the microphone open until a sentence is over. None if stopped.

        Sound without speech is dropped at once. Nothing is written to disk.
        """
        # Remembered only briefly: the speaker may move away or somebody quieter may talk to him
        known = time.monotonic() - self._spoken_at < _REMEMBER_SPEAKER_SECONDS
        detector = SpeechDetector(self._max_seconds, speaker_loudness=self._loudness if known else 0.0)
        try:
            with sd.InputStream(SAMPLE_RATE, STEP, channels=1, dtype="float32") as microphone:
                while not should_stop():
                    step, _overflowed = microphone.read(STEP)
                    if (sentence := detector.feed(step[:, 0].copy())) is not None:
                        self._loudness, self._spoken_at = detector.loudness, time.monotonic()
                        return sentence
        except sd.PortAudioError as exc:
            raise _microphone_error(exc) from exc
        return None

    @property
    def hears_well(self) -> bool:
        """False when the graphics card is missing or full, and the small model must do."""
        return self._transcriber.on_graphics_card

    def understand(self, audio: np.ndarray) -> str:
        return self._transcriber.transcribe(audio)

    def say(self, text: str) -> None:
        """Terminal: speak a reply. Any key stops it."""
        _key_pressed()  # forget keys pressed before speech began
        self.say_until(text, _key_pressed)

    def say_until(
        self,
        text: str,
        should_stop: Callable[[], bool],
        on_loudness: Callable[[float], None] = lambda _: None,
    ) -> None:
        try:
            self._speaker.say(text, should_stop, on_loudness)
        except sd.PortAudioError as exc:
            raise VoiceError(f"The speaker could not be used. ({exc})") from exc

    def say_while_arriving(
        self,
        pieces: Iterable[str],
        should_stop: Callable[[], bool],
        on_loudness: Callable[[float], None],
    ) -> None:
        try:
            self._speaker.say_while_arriving(pieces, should_stop, on_loudness)
        except sd.PortAudioError as exc:
            raise VoiceError(f"The speaker could not be used. ({exc})") from exc


def _microphone_error(exc: Exception) -> VoiceError:
    return VoiceError(
        "The microphone could not be opened. Check Windows Settings > Privacy & "
        f"security > Microphone. ({exc})"
    )


def _key_pressed() -> bool:
    pressed = False
    while msvcrt.kbhit():
        msvcrt.getwch()
        pressed = True
    return pressed
