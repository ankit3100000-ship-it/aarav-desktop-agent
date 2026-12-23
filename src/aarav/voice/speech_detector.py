"""Finds where a spoken sentence starts and ends, so no button is needed."""

from collections import deque
from collections.abc import Callable

import numpy as np

SAMPLE_RATE = 16_000
STEP = 1536  # samples looked at together: about 0.1 second
SECONDS_PER_STEP = STEP / SAMPLE_RATE
_CONTEXT = 8192  # the detector is more accurate when it also hears the half second before


class SpeechDetector:
    """Give it sound step by step. It returns a whole sentence once the speaker goes quiet."""

    def __init__(
        self,
        max_seconds: float,
        is_speech: Callable[[np.ndarray], bool] | None = None,
        quiet_seconds: float = 0.75,
    ) -> None:
        self._is_speech = is_speech or _SileroCheck()
        self._max_steps = int(max_seconds / SECONDS_PER_STEP)
        self._quiet_steps = round(quiet_seconds / SECONDS_PER_STEP)
        self._reset()

    def _reset(self) -> None:
        self._before: deque[np.ndarray] = deque(maxlen=5)  # keeps the first syllable
        self._sentence: list[np.ndarray] = []
        self._voiced = 0
        self._quiet = 0

    def feed(self, step: np.ndarray) -> np.ndarray | None:
        speech = self._is_speech(step)
        if not self._sentence:
            self._before.append(step)
            self._voiced = self._voiced + 1 if speech else 0
            if self._voiced >= 2:  # one step alone is often a click or a knock
                self._sentence = list(self._before)
            return None
        self._sentence.append(step)
        self._voiced += speech
        self._quiet = 0 if speech else self._quiet + 1
        if self._quiet < self._quiet_steps and len(self._sentence) < self._max_steps:
            return None
        sentence, voiced = np.concatenate(self._sentence), self._voiced
        self._reset()
        return sentence if voiced >= 3 else None


class _SileroCheck:
    """The small speech detector that comes with faster-whisper. Runs on the processor."""

    def __init__(self) -> None:
        from faster_whisper.vad import get_vad_model

        self._model = get_vad_model()
        self._heard = np.zeros(_CONTEXT, np.float32)

    def __call__(self, step: np.ndarray) -> bool:
        self._heard = np.concatenate([self._heard, step])[-_CONTEXT:]
        return float(self._model(self._heard)[-3:].max()) > 0.5
