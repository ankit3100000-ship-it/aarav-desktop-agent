"""Talks to the local Ollama server over its HTTP API."""

import json
from collections.abc import Iterator

import httpx

from aarav.core.config import BrainSettings


class BrainError(Exception):
    """The model could not answer. The message is safe to show the user."""


class OllamaClient:
    def __init__(
        self, settings: BrainSettings, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._s = settings
        self._http = httpx.Client(
            base_url=settings.base_url,
            timeout=httpx.Timeout(settings.read_timeout_s, connect=settings.connect_timeout_s),
            transport=transport,
            trust_env=False,  # ignore system proxies: this traffic must stay local
        )
        self.last_stats: dict = {}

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
            raise BrainError(
                "Ollama is not running. Start the Ollama app and try again."
            ) from exc
        except (httpx.HTTPStatusError, ValueError, KeyError, TypeError) as exc:
            raise BrainError(f"Ollama gave an unexpected answer: {exc}") from exc

    def check_ready(self) -> None:
        """Raise BrainError if Ollama is off or the model is not downloaded."""
        wanted = self._s.model if ":" in self._s.model else f"{self._s.model}:latest"
        if wanted not in self.installed_models():
            raise BrainError(
                f"Model '{self._s.model}' is not downloaded. Run: ollama pull {self._s.model}"
            )

    def stream_chat(self, messages: list[dict[str, str]]) -> Iterator[str]:
        """Yield the reply piece by piece. Raises BrainError if it is cut off or empty."""
        payload = {
            "model": self._s.model,
            "messages": messages,
            "stream": True,
            "keep_alive": self._s.keep_alive,
            "options": {
                "num_ctx": self._s.context_tokens,
                "num_predict": self._s.max_reply_tokens,
                "temperature": self._s.temperature,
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
                    raise BrainError(f"Ollama error: {_error_text(response)}")
                for line in response.iter_lines():
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if "error" in chunk:
                        raise BrainError(f"Ollama error: {chunk['error']}")
                    text = chunk.get("message", {}).get("content", "")
                    if text:
                        got_text = True
                        yield text
                    if chunk.get("done"):
                        self.last_stats = chunk
        except httpx.TimeoutException as exc:
            raise BrainError("The model took too long to answer.") from exc
        except httpx.TransportError as exc:
            raise BrainError("Lost the connection to Ollama.") from exc
        except json.JSONDecodeError as exc:
            raise BrainError("Ollama sent an unreadable answer.") from exc
        if not self.last_stats:
            raise BrainError("The answer was cut off before it finished.")
        if not got_text:
            raise BrainError("The model returned an empty answer.")


def _error_text(response: httpx.Response) -> str:
    response.read()
    try:
        return str(response.json()["error"])
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"
