"""Choices made in the Settings window. Kept in the user's data folder, not in the project."""

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path


@dataclass
class Preferences:
    model: str = ""  # empty = the model in default-settings.yaml
    speech_speed: float = 1.0
    hands_free: bool = False  # the microphone stays open only if the user chose it
    show_character: bool = True
    on_desktop: bool = True  # the 3D character, once the owner has given a file
    roaming: bool = True
    flirting: bool = True  # may be offered; starts only after a yes in the chat
    online: bool = True  # look questions up in Wikipedia, Google News and Open-Meteo
    web_search: bool = True  # facts from the whole web, once the owner has given a key
    keep_in_tray: bool = True
    tray_explained: bool = False

    @classmethod
    def load(cls, path: Path) -> "Preferences":
        """Read saved choices. A missing or damaged file gives the defaults."""
        result = cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return result
        if isinstance(data, dict):
            for field in fields(cls):
                value = data.get(field.name)
                if type(value) is type(getattr(result, field.name)):
                    setattr(result, field.name, value)
        result.speech_speed = min(1.5, max(0.7, result.speech_speed))
        return result

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
