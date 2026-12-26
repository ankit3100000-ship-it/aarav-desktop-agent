"""Talks to the local Ollama server over its HTTP API."""

import json
import os
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx

from aarav.core.config import BrainSettings


class BrainError(Exception):
    """The model could not answer. The message is safe to show the user."""


class _ModelCrashed(Exception):
    """Ollama is running, but the model inside it stopped."""


_NOT_RUNNING = "Ollama is not running. Start the Ollama app and try again."
_APP = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama app.exe"


def start_ollama() -> None:
    """Start the installed Ollama app in the background. A second start does no harm."""
    if _APP.exists():
        subprocess.Popen([str(_APP), "--hide"], creationflags=subprocess.CREATE_NO_WINDOW)


class OllamaClient:
    def __init__(
        self, settings: BrainSettings, transport: httpx.BaseTransport | None = None,
        start_server: Callable[[], None] | None = None,
    ) -> None:
        self._s = settings
        self._http = httpx.Client(
            base_url=settings.base_url,
            timeout=httpx.Timeout(settings.read_timeout_s, connect=settings.connect_timeout_s),
            transport=transport,
            trust_env=False,  # ignore system proxies: this traffic must stay local
        )
        self.last_stats: dict = {}
        self._start_server = start_server
        self._can_start = start_server is not None
        self.patience_s = 120  # right after Windows starts, everything is slow
        self.should_stop: Callable[[], bool] = lambda: False

    def wake(self) -> None:
        """Start Ollama, once. Does not wait for it."""
        start, self._start_server = self._start_server, None
        if start:
            try:
                start()
            except OSError:
                pass  # then the user is told that Ollama is not running

    def _wait_until_running(self) -> bool:
        if not self._can_start:
            return False
        self.wake()
        end = time.monotonic() + self.patience_s
        while time.monotonic() < end and not self.should_stop():
            try:
                self._http.get("/api/version")
                return True
            except httpx.TransportError:
                time.sleep(0.5)
        return False

    @property
    def model(self) -> str:
        return self._s.model

    def close(self) -> None:
        self._http.close()

    def installed_models(self) -> list[str]:
        """Names of downloaded models. Raises BrainError if Ollama is off."""
        try:
            response = self._http.get("/api/tags")
            response.raise_for_status()
            return sorted(m["name"] for m in response.json()["models"])
        except httpx.TransportError as exc:
            self.wake()
            raise BrainError(_NOT_RUNNING) from exc
        except (httpx.HTTPStatusError, ValueError, KeyError, TypeError) as exc:
            raise BrainError(f"Ollama gave an unexpected answer: {exc}") from exc

    def check_ready(self) -> None:
        """Raise BrainError if Ollama is off or the model is not downloaded."""
        wanted = self._s.model if ":" in self._s.model else f"{self._s.model}:latest"
        if wanted not in self.installed_models():
            raise BrainError(
                f"Model '{self._s.model}' is not downloaded. Run: ollama pull {self._s.model}"
            )

    def stream_chat(
        self, messages: list[dict[str, str]], temperature: float | None = None
    ) -> Iterator[str]:
        """Yield the reply piece by piece. Raises BrainError if it is cut off or empty.

        temperature: 0 always gives the most likely words; None means the one from the settings.

        A model can fail to start when another program fills the graphics card for a moment, so
        that is tried once more. A reply that has already begun is never started again.
        """
        waited = crashed = False
        for last_try in (False, False, True):
            started = False
            try:
                for text in self._stream_once(messages, temperature):
                    started = True
                    yield text
                return
            except httpx.ConnectError as exc:  # nothing was sent yet, so asking again is safe
                if waited or not self._wait_until_running():
                    raise BrainError(_NOT_RUNNING) from exc
                waited = True
            except _ModelCrashed as exc:
                if started or crashed or last_try:
                    raise BrainError(
                        "The AI model stopped. Usually the graphics card is full. Close heavy "
                        "programs (games, VRoid Studio) and try again."
                    ) from exc
                crashed = True

    def _stream_once(self, messages: list[dict[str, str]], temperature: float | None) -> Iterator[str]:
        payload = {
            "model": self._s.model,
            "messages": messages,
            "stream": True,
            "keep_alive": self._s.keep_alive,
            "options": {
                "num_ctx": self._s.context_tokens,
                "num_predict": self._s.max_reply_tokens,
                "temperature": self._s.temperature if temperature is None else temperature,
            },
        }
        if self._s.gpu_layers is not None:
            payload["options"]["num_gpu"] = self._s.gpu_layers
        if self._s.think is not None:
            payload["think"] = self._s.think

        self.last_stats = {}
        got_text = False
        try:
            with self._http.stream("POST", "/api/chat", json=payload) as response:
                if response.is_error:
                    raise _problem(_error_text(response))
                for line in response.iter_lines():
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if "error" in chunk:
                        raise _problem(str(chunk["error"]))
                    text = chunk.get("message", {}).get("content", "")
                    if text:
                        got_text = True
                        yield text
                    if chunk.get("done"):
                        self.last_stats = chunk
        except httpx.TimeoutException as exc:
            raise BrainError("The model took too long to answer.") from exc
        except httpx.ConnectError:
            raise
        except httpx.TransportError as exc:
            raise BrainError("Lost the connection to Ollama.") from exc
        except json.JSONDecodeError as exc:
            raise BrainError("Ollama sent an unreadable answer.") from exc
        if not self.last_stats:
            raise BrainError("The answer was cut off before it finished.")
        if not got_text:
            raise BrainError("The model returned an empty answer.")


def _problem(text: str) -> Exception:
    if "process has terminated" in text or "runner" in text:
        return _ModelCrashed(text)
    return BrainError(f"Ollama error: {text}")


def _error_text(response: httpx.Response) -> str:
    response.read()
    try:
        return str(response.json()["error"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"
