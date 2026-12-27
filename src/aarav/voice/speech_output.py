"""Text-to-speech: Piper for Hindi, the built-in Windows voice for English. Can be stopped."""

import io
import queue
import re
import subprocess
import threading
import time
import wave
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

import numpy as np
import sounddevice as sd
from piper_tts import PiperVoice, SynthesisConfig

_CODE = re.compile(r"```.*?(?:```|$)", re.DOTALL)
_HELPLINE = re.compile(r"\b(?:1800-891-4416|14416|112)\b")
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_SENTENCE_END = re.compile(r"(?<!\d)[.?!।]+\s|\n")
_NOT_SPOKEN = re.compile(r"[*_#`~|\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")


# A fixed script: the text arrives on standard input, so it can never run as a command.
_WINDOWS_SPEECH = """
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$in = New-Object IO.StreamReader([Console]::OpenStandardInput(), [Text.Encoding]::UTF8)
$text = $in.ReadToEnd()
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoiceByHints('Male', 'Adult', 0, 'en-US')
$voice.Rate = RATE
$wav = New-Object IO.MemoryStream
$voice.SetOutputToWaveStream($wav)
$voice.Speak($text)
$out = [Console]::OpenStandardOutput()
$wav.WriteTo($out)
$out.Flush()
"""


def speakable(text: str) -> str:
    """Remove what should be seen but not heard, and read helplines digit by digit."""
    text = _CODE.sub(" ", text)
    text = _HELPLINE.sub(lambda m: ", ".join(m[0].replace("-", "")), text)
    text = _NOT_SPOKEN.sub("", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def loudness(samples: np.ndarray, rate: int, seconds: float) -> float:
    """How loud the speech is at this moment, from 0 (silent) to 1."""
    start = int(seconds * rate)
    part = samples[start : start + int(0.05 * rate)]
    return min(1.0, float(np.sqrt(np.mean(part**2))) * 5) if len(part) else 0.0


def sentences(pieces: Iterable[str]) -> Iterator[str]:
    """Join small pieces of a reply and give out each sentence as soon as it is complete."""
    text = ""
    for piece in pieces:
        text += piece
        while text.count("```") % 2 == 0 and (end := _SENTENCE_END.search(text, 8)):
            yield text[: end.end()]
            text = text[end.end() :]
    if text.strip():
        yield text


class Speaker:
    def __init__(self, voice_file: Path, speed: float) -> None:
        self._voice = PiperVoice.load(voice_file)
        self.set_speed(speed)

    def set_speed(self, speed: float) -> None:
        self._config = SynthesisConfig(length_scale=1 / speed)
        self._windows_rate = max(-10, min(10, round((speed - 1) * 10)))

    def synthesize(self, text: str, hindi: bool = False) -> Iterator[tuple[np.ndarray, int]]:
        """Yield (samples, sample rate) piece by piece."""
        text = speakable(text)
        if not text:
            return
        if hindi or _DEVANAGARI.search(text):
            for chunk in self._voice.synthesize(text, self._config):
                yield chunk.audio_float_array, chunk.sample_rate
        else:  # the Hindi voice cannot pronounce English clearly
            yield _windows_speech(text, self._windows_rate)

    def say(
        self,
        text: str,
        should_stop: Callable[[], bool],
        on_loudness: Callable[[float], None] = lambda _: None,
    ) -> bool:
        """Speak the text and report how loud it is now. Returns False if it was interrupted."""
        try:
            return all(
                _play(samples, rate, should_stop, on_loudness)
                for samples, rate in self.synthesize(text)
            )
        finally:
            sd.stop()
            on_loudness(0.0)

    def say_while_arriving(
        self,
        pieces: Iterable[str],
        should_stop: Callable[[], bool],
        on_loudness: Callable[[float], None],
    ) -> None:
        """Speak each sentence while the rest of the reply is still being written.

        Another thread reads the pieces and prepares sound. Its errors are raised here.
        """
        ready: queue.Queue = queue.Queue()

        def prepare() -> None:
            hindi = False  # one reply keeps one voice
            try:
                for sentence in sentences(pieces):
                    hindi = hindi or bool(_DEVANAGARI.search(sentence))
                    if should_stop():
                        continue  # the reader of the pieces decides when to end
                    for sound in self.synthesize(sentence, hindi):
                        ready.put(sound)
                ready.put(None)
            except Exception as exc:  # raised again in the speaking thread
                ready.put(exc)

        thread = threading.Thread(target=prepare, daemon=True)
        thread.start()
        try:
            while (sound := ready.get()) is not None:
                if isinstance(sound, Exception):
                    raise sound
                if not _play(*sound, should_stop, on_loudness):
                    return
        finally:
            sd.stop()
            on_loudness(0.0)
            thread.join()


def _play(
    samples: np.ndarray,
    rate: int,
    should_stop: Callable[[], bool],
    on_loudness: Callable[[float], None],
) -> bool:
    """Play one sound to its end. Returns False if it was interrupted."""
    if should_stop():
        return False
    sd.play(samples, rate)
    start = time.monotonic()
    end = start + len(samples) / rate + 0.1
    while time.monotonic() < end:
        if should_stop():
            return False
        on_loudness(loudness(samples, rate, time.monotonic() - start))
        time.sleep(0.03)
    return True


def _windows_speech(text: str, rate: int) -> tuple[np.ndarray, int]:
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         _WINDOWS_SPEECH.replace("RATE", str(rate))],
        input=text.encode("utf-8"),
        capture_output=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )  # fmt: skip
    if result.returncode != 0:
        raise RuntimeError("The Windows English voice failed.")
    with wave.open(io.BytesIO(result.stdout)) as wav:
        samples = np.frombuffer(wav.readframes(wav.getnframes()), np.int16)
        return samples.astype(np.float32) / 32768, wav.getframerate()
