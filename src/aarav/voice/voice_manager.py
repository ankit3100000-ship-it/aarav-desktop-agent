"""Joins microphone, speech recognition and speech for the terminal chat."""

import msvcrt
from pathlib import Path

import sounddevice as sd

from aarav.core.config import VoiceSettings
from aarav.voice.speech_input import Transcriber, record
from aarav.voice.speech_output import Speaker


class VoiceError(Exception):
    """Voice cannot be used. The message is safe to show the user."""


class VoiceManager:
    def __init__(self, settings: VoiceSettings, models: Path) -> None:
        whisper = models / "whisper-small"
        piper = models / "piper" / settings.voice_file
        if not (whisper / "model.bin").exists() or not piper.exists():
            raise VoiceError(
                "Voice models are missing. Run: uv run python scripts/download_voice_models.py"
            )
        try:
            self._transcriber = Transcriber(whisper, settings.cpu_threads)
            self._speaker = Speaker(piper, settings.speed)
        except Exception as exc:  # the libraries raise many different types
            raise VoiceError(f"Voice models could not be loaded: {exc}") from exc
        self._max_seconds = settings.max_record_seconds

    def listen(self) -> str:
        """Record until Enter is pressed, then return the recognised text."""
        try:
            audio = record(lambda: input("[Mic ON] Speak, then press Enter: "), self._max_seconds)
        except sd.PortAudioError as exc:
            raise VoiceError(
                "The microphone could not be opened. Check Windows Settings > Privacy & "
                f"security > Microphone. ({exc})"
            ) from exc
        print("[Mic OFF] Understanding...")
        return self._transcriber.transcribe(audio)

    def say(self, text: str) -> None:
        """Speak a reply. Any key stops it."""
        _key_pressed()  # forget keys pressed before speech began
        try:
            self._speaker.say(text, _key_pressed)
        except sd.PortAudioError as exc:
            raise VoiceError(f"The speaker could not be used. ({exc})") from exc


def _key_pressed() -> bool:
    pressed = False
    while msvcrt.kbhit():
        msvcrt.getwch()
        pressed = True
    return pressed
