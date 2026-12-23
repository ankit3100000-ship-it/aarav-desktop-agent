"""Load and validate settings from the YAML file."""

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

import yaml

from aarav.tools.desktop_tools import App, folder_path

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "config" / "default-settings.yaml"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class ConfigError(Exception):
    """The settings file is missing or has a wrong value."""


@dataclass(frozen=True)
class BrainSettings:
    base_url: str
    model: str
    think: bool | None
    context_tokens: int
    gpu_layers: int | None
    max_reply_tokens: int
    temperature: float
    keep_alive: str
    connect_timeout_s: float
    read_timeout_s: float

    def __post_init__(self) -> None:
        # Conversations must never leave this computer by a config mistake.
        if urlparse(self.base_url).hostname not in LOCAL_HOSTS:
            raise ConfigError(f"base_url must be on this computer, got: {self.base_url}")


@dataclass(frozen=True)
class VoiceSettings:
    voice_file: str
    speed: float
    max_record_seconds: float
    cpu_threads: int


@dataclass(frozen=True)
class Settings:
    brain: BrainSettings
    max_history_chars: int
    max_memory_chars: int
    data_dir: Path
    voice: VoiceSettings
    apps: dict[str, App]
    folders: dict[str, Path]
    nicknames: dict[str, list[str]]
    never_open: list[str]


def load_settings(path: Path = DEFAULT_PATH) -> Settings:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return Settings(
            brain=BrainSettings(**data["brain"]),
            max_history_chars=int(data["conversation"]["max_history_chars"]),
            max_memory_chars=int(data["memory"]["max_prompt_chars"]),
            data_dir=Path(data["memory"]["data_dir"]).expanduser(),
            voice=VoiceSettings(**data["voice"]),
            apps={
                name: App(str(app["open"]), tuple(app.get("also_called", ())))
                for name, app in data["tools"]["apps"].items()
            },
            folders={name: folder_path(str(p)) for name, p in data["tools"]["folders"].items()},
            nicknames={n: [str(x) for x in v] for n, v in data["tools"]["nicknames"].items()},
            never_open=[str(x) for x in data["tools"]["never_open"]],
        )
    except (OSError, yaml.YAMLError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ConfigError(f"Could not read settings from {path}: {exc}") from exc
