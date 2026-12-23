"""The apps in the Windows Start menu, and which one a spoken name means."""

import json
import re
import subprocess
import threading
from collections.abc import Mapping, Sequence

from aarav.tools.sounds import alike, latin, sound, tidy

_ASK_WINDOWS = (
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "ConvertTo-Json -Compress @(Get-StartApps | Select-Object Name,AppID)"
)
_MAKERS = re.compile(r"^(?:microsoft|google|windows) ")


def start_menu() -> dict[str, str]:
    """Name -> what Windows opens. Takes about a second. Empty if Windows does not answer."""
    try:
        answer = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _ASK_WINDOWS],
            capture_output=True,
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout
        rows = json.loads(answer.decode("utf-8"))
        return {
            row["Name"]: f"shell:AppsFolder\\{row['AppID']}"
            for row in rows
            if not row["AppID"].startswith("http")
        }
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return {}


class InstalledApps:
    def __init__(
        self,
        nicknames: Mapping[str, Sequence[str]],
        never_open: Sequence[str],
        read=start_menu,
    ) -> None:
        self._nicknames = nicknames
        self._never = re.compile("|".join(map(re.escape, never_open)) or "(?!)", re.IGNORECASE)
        self._read = read
        self._apps: dict[str, str] = {}
        self._names: dict[str, set[str]] = {}
        self._reader = threading.Thread(target=self._load, daemon=True)
        self._reader.start()

    def _load(self) -> None:
        apps = {name: how for name, how in self._read().items() if not self._never.search(name)}
        for name in apps:
            plain = tidy(re.sub(r"\([^)]*\)|[®™]", " ", name))
            plain = re.sub(r"(?: \d+)+$", "", plain)  # "Python 3 14"
            called = {plain, _MAKERS.sub("", plain)}
            called |= {tidy(n) for n in self._nicknames.get(name, ())}
            self._names[name] = {c.replace(" ", "") for c in called if len(c) > 2}
        self._apps = apps

    def target(self, name: str) -> str | None:
        self._reader.join(10)
        return self._apps.get(name)

    def named(self, phrase: str, exactly: bool = False) -> str | None:
        """The app that is clearly meant."""
        self._reader.join(10)
        spoken = phrase.replace(" ", "")
        if len(spoken) < 3:
            return None
        same = [name for name, called in self._names.items() if spoken in called]
        if same:
            return max(same)  # the newest of "Python 3.13" and "Python 3.14"
        if exactly:
            return None
        best, best_score = None, 0.0
        hindi = "\u0900" <= spoken[0] <= "\u097f"
        for name, called in self._names.items():
            for c in called:
                if hindi:
                    heard = "".join(map(latin, phrase.split()))
                    same_sound = alike(sound(spoken), sound(c))
                    fits = same_sound == 1 or (same_sound >= 0.85 and len(sound(c)) >= 5)
                    spelling = alike(heard, c.replace("c", "k"))
                    fits = fits and len(sound(c)) >= 3 and spelling >= 0.4
                    score, enough = (same_sound + spelling, 1.0) if fits else (0.0, 1.0)
                else:
                    score, enough = alike(spoken, c), 0.85
                if score >= enough and score > best_score and len(c) >= 4:
                    best, best_score = name, score
        return best

    def containing(self, words: Sequence[str]) -> str | None:
        """The only app whose name has these words: "acrobat" for "Adobe Acrobat"."""
        self._reader.join(10)
        wanted = {latin(w) for w in words if len(w) > 3}
        found = [n for n in self._names if wanted and wanted <= set(tidy(n).split())]
        return found[0] if len(found) == 1 else None
