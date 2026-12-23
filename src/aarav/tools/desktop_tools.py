"""The only things AARAV can do on the laptop: open apps, find files by name, open them.

The owner's settings file says where and what never. File contents are never read.
"""

import ctypes
import heapq
import os
import re
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from aarav.tools.installed import InstalledApps
from aarav.tools.requests import (
    FindFiles,
    OpenApps,
    OpenFolder,
    OpenFound,
    Request,
    WhatCanYouDo,
    app_phrases,
    means_files,
    understand,
)
from aarav.tools.sounds import alike, latin, sound, tidy

SHOWN = 5  # files in one list
LIST_SECONDS = 180  # a short "haan" or "pehli wali" means the list only this long
MOST_FILES = 50_000  # looked at in one search

KINDS = {
    "pdf": {".pdf"},
    "photo": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".tif", ".tiff", ".svg"},
    "video": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".3gp"},
    "word": {".doc", ".docx", ".rtf", ".odt"},
    "excel": {".xls", ".xlsx", ".csv", ".ods"},
    "music": {".mp3", ".wav", ".m4a", ".flac", ".aac", ".ogg", ".opus"},
}
# Programs, scripts, shortcuts, web pages and macro files are left out on purpose.
SAFE_TO_OPEN = set().union(
    *KINDS.values(),
    {".txt", ".md", ".ppt", ".pptx", ".odp", ".epub", ".json", ".log", ".zip", ".rar", ".7z"},
)
WHOLE_LAPTOP = "Laptop"  # searched only when the other folders have nothing, or when asked for
# Windows' own files and the insides of programs.
_NOT_SEARCHED = set(
    "windows|program files|program files (x86)|programdata|appdata|perflogs|recovery|msocache"
    "|system volume information|config.msi|node_modules|site-packages|venv|__pycache__".split("|")
)

_WINDOWS_FOLDERS = {  # asked from Windows, because OneDrive may have moved them
    "windows:Downloads": "374DE290-123F-4565-9164-39C4925E467B",
    "windows:Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
    "windows:Desktop": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
    "windows:Pictures": "33E28130-4E1E-4676-835A-98395C3BC3BB",
    "windows:Music": "4BD8D571-6D19-48D3-BE97-422220080E43",
    "windows:Videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC",
}


@dataclass(frozen=True)
class App:
    open: str
    also_called: tuple[str, ...] = ()


@dataclass(frozen=True)
class Done:
    """What to show, what to say aloud, and what the model may know about it later."""

    text: str
    aloud: str
    summary: str


class DesktopTools:
    def __init__(
        self,
        apps: dict[str, App],
        folders: dict[str, Path],
        start: Callable[[str], None] | None = None,
        installed: InstalledApps | None = None,
    ) -> None:
        self._apps = apps
        self._folders = folders
        self._installed = installed
        self._start = start or os.startfile
        self._found: list[Path] = []
        self._found_at = 0.0

    @classmethod
    def from_settings(cls, settings) -> "DesktopTools":
        installed = InstalledApps(settings.nicknames, settings.never_open)
        return cls(settings.apps, settings.folders, installed=installed)

    def forget(self) -> None:
        self._found = []

    def understand(self, text: str) -> Request | None:
        listed = {name: app.also_called for name, app in self._apps.items()}
        request = understand(text, listed)
        complete = isinstance(request, OpenApps) and not request.more_was_asked
        if self._installed and not complete and not isinstance(request, (OpenFound, WhatCanYouDo)):
            names = []
            for phrase in app_phrases(text):
                one = understand(f"{phrase} open", listed)
                if isinstance(one, OpenApps) and not one.more_was_asked:
                    names += one.names
                else:
                    names.append(self._installed.named(phrase, exactly=means_files(phrase)))
            if len(names) == 1 and not names[0]:  # "काल को लिटर": one name heard as many words
                whole = app_phrases(text, keep_small=True)
                names = [self._installed.named(whole[0], exactly=means_files(whole[0]))]
            if names and all(names):
                return OpenApps(tuple(names))
        return request

    def _app_target(self, name: str) -> str:
        if name in self._apps:
            return self._apps[name].open
        return (self._installed and self._installed.target(name)) or name

    def run(self, request: Request, words: "Words") -> Done | None:
        """None: it was ordinary chat after all."""
        if isinstance(request, OpenApps):
            return self._open_apps(request, words)
        if isinstance(request, OpenFolder):
            return self._open_folder(request.folder, words)
        if isinstance(request, FindFiles):
            return self._find(request, words)
        if isinstance(request, WhatCanYouDo):
            return words.abilities()
        return self._open_found(request, words)

    # ---------- apps ----------

    def _open_apps(self, request: OpenApps, words: "Words") -> Done:
        failed = [name for name in request.names if not self._started(self._app_target(name))]
        if failed:
            return words.did_not_open(", ".join(failed))
        return words.opened(", ".join(request.names), request.more_was_asked)

    def _open_folder(self, folder: str, words: "Words") -> Done:
        if folder not in self._folders:
            return words.unknown_folder(folder, ", ".join(self._folders))
        place = self._folders[folder]
        if not place.is_dir() or not self._started(str(place)):
            return words.did_not_open(folder)
        return words.opened(folder)

    def _started(self, target: str) -> bool:
        try:
            self._start(target)
        except OSError:  # Windows refused, or there is no such app
            return False
        return True

    # ---------- files ----------

    def _find(self, request: FindFiles, words: "Words") -> Done | None:
        self._found = []
        if request.folder and request.folder not in self._folders:
            return words.unknown_folder(request.folder, ", ".join(self._folders))
        if not request.words and not request.kinds:
            return None if request.unsure else words.which_file()
        usual = [name for name in self._folders if name != WHOLE_LAPTOP]
        places = [[request.folder]] if request.folder else [usual, [WHOLE_LAPTOP]]
        places = [[p for p in place if p in self._folders] for place in places]
        wanted = set().union(*(KINDS[kind] for kind in request.kinds))
        searched = []
        for folders in places:
            files = [file for folder in folders for file in self._files(self._folders[folder])]
            if wanted:
                files = [file for file in files if file.suffix.lower() in wanted]
            if request.open:  # a program with that name is not what is meant
                files = [file for file in files if file.suffix.lower() in SAFE_TO_OPEN]
            searched.append(files)
            if matching := [f for f in files if _has_words(f.stem, request.words)]:
                break
        else:
            for files in searched:
                if matching := [f for f in files if _sounds_like(f.stem, request.words)]:
                    break
        if not matching and request.unsure:
            return None
        if not matching and request.open and not (request.folder or request.kinds):
            app = self._installed and self._installed.containing(request.words)
            if app:
                return self._open_apps(OpenApps((app,)), words)
            return words.unknown_app(" ".join(request.words))
        if not matching:
            return words.nothing_found(request.folder or WHOLE_LAPTOP)
        self._found = heapq.nlargest(SHOWN, matching, key=_changed)
        self._found_at = time.monotonic()
        if request.open and len(matching) == 1:
            return self._open_found(OpenFound(1), words)
        lines = [
            f"{number}. {_short(file.name)} ({datetime.fromtimestamp(_changed(file)):%d-%m-%Y})"
            for number, file in enumerate(self._found, 1)
        ]
        return words.found(len(matching), "\n".join(lines))

    def _files(self, folder: Path) -> list[Path]:
        files: list[Path] = []
        for place, inside, names in os.walk(folder):  # does not follow links to other places
            inside[:] = [
                name
                for name in inside
                if not name.startswith((".", "$")) and name.lower() not in _NOT_SEARCHED
            ]
            files += [
                Path(place, name)
                for name in names
                if not name.lower().endswith((".ini", ".sys", ".lnk", ".tmp"))
            ]
            if len(files) >= MOST_FILES:
                break
        return files

    def _open_found(self, request: OpenFound, words: "Words") -> Done | None:
        old = time.monotonic() - self._found_at > LIST_SECONDS
        if request.unsure and (not self._found or old):
            return None
        if not self._found:
            return words.find_first()
        if request.number == 0 and len(self._found) > 1:
            return words.which_number()
        number = {0: 1, -1: len(self._found)}.get(request.number, request.number)
        if number > len(self._found):
            return words.which_number()
        file = self._found[number - 1]
        name = _short(file.name)
        if file.suffix.lower() not in SAFE_TO_OPEN:
            return words.not_a_safe_file(name)
        if not self._still_allowed(file) or not self._started(str(file)):
            return words.did_not_open(name)
        return words.opened(name)

    def _still_allowed(self, file: Path) -> bool:
        """Checked again just before opening: the real file, not a link to somewhere else."""
        try:
            real = file.resolve(strict=True)
        except OSError:
            return False
        return (
            real.is_file()
            and real.suffix.lower() in SAFE_TO_OPEN
            and any(real.is_relative_to(folder.resolve()) for folder in self._folders.values())
        )


def _changed(file: Path) -> float:
    try:
        return file.stat().st_mtime
    except OSError:
        return 0.0


def _short(name: str) -> str:
    """Long names keep their ending, so the file type is always visible."""
    name = "".join(c for c in name if c.isprintable())
    return name if len(name) <= 44 else f"{name[:30]}...{name[-11:]}"


def _has_words(name: str, words: tuple[str, ...]) -> bool:
    name = tidy(name.replace("_", " "))
    return all(word in name or latin(word) in name for word in words)


def _sounds_like(name: str, words: tuple[str, ...]) -> bool:
    """Forgives spelling: aadhar and aadhaar, or Hindi letters for an English file name."""
    parts = [p for p in re.split(r"[\s\d]+", tidy(name.replace("_", " "))) if len(p) > 2]
    return bool(words) and all(
        any(
            alike(latin(word), part) >= 0.75
            or (len(sound(word)) >= 3 and sound(latin(word)) == sound(part))
            for part in parts
        )
        for word in words
    )


def folder_path(place: str) -> Path:
    """A folder from the settings file: "windows:Downloads", or an ordinary path."""
    if place not in _WINDOWS_FOLDERS:
        return Path(place).expanduser()
    wanted = uuid.UUID(_WINDOWS_FOLDERS[place]).bytes_le
    answer = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(wanted, 0, None, ctypes.byref(answer)):
        raise OSError(f"Windows does not know the folder {place}")
    path = Path(answer.value)
    ctypes.windll.ole32.CoTaskMemFree(answer)
    return path


class Words:
    """Every sentence about an action. Written here, not by the model, so it is always true."""

    def __init__(self, language: str) -> None:
        self._column = ("english", "hinglish", "hindi").index(language)

    def _done(self, summary: str, *choices: str, text: str = "") -> Done:
        sentence = choices[self._column]
        return Done(f"{sentence}\n{text}" if text else sentence, sentence, summary)

    def abilities(self) -> Done:
        return self._done(
            "(Told the user what AARAV can do.)",
            "I can chat, tell Urdu poetry, remember things you approve, open the apps on this laptop, "
            "find and open your files, and set alarms and reminders in the desktop app. I cannot delete or "
            "move files, send messages or search the internet.",
            "Main baat kar sakta hoon, shayari suna sakta hoon, aapki ijazat se baatein yaad rakh "
            "sakta hoon, laptop ki apps khol sakta hoon, aapki files dhoondh kar khol sakta hoon, aur "
            "desktop app mein alarm aur reminder laga sakta hoon. File delete ya move karna, message "
            "bhejna aur internet par dhoondhna abhi nahi.",
            "मैं बात कर सकता हूँ, शायरी सुना सकता हूँ, आपकी इजाज़त से बातें याद रख सकता हूँ, लैपटॉप की ऐप "
            "खोल सकता हूँ, आपकी फ़ाइलें ढूंढकर खोल सकता हूँ, और डेस्कटॉप ऐप में अलार्म और रिमाइंडर "
            "लगा सकता हूँ। फ़ाइल डिलीट या मूव करना, मैसेज भेजना और इंटरनेट पर ढूंढना अभी नहीं।",
        )

    def opened(self, what: str, more_was_asked: bool = False) -> Done:
        rest = (
            (" I could not do the rest.", " Baaki kaam main nahi kar sakta.",
             " बाकी काम मैं नहीं कर सकता।") if more_was_asked else ("", "", "")
        )  # fmt: skip
        return self._done(
            "(Opened what the user asked for.)",
            f"Opened {what}.{rest[0]}",
            f"{what} khol diya.{rest[1]}",
            f"{what} खोल दिया।{rest[2]}",
        )

    def did_not_open(self, what: str) -> Done:
        return self._done(
            "(Could not open it.)",
            f"I could not open {what}.",
            f"{what} nahi khul paya.",
            f"{what} नहीं खुल पाया।",
        )

    def unknown_app(self, asked: str) -> Done:
        return self._done(
            "(Found no such app or file.)",
            f"I found no app or file called {asked}.",
            f"{asked} naam ki koi app ya file nahi mili.",
            f"{asked} नाम की कोई ऐप या फ़ाइल नहीं मिली।",
        )

    def unknown_folder(self, folder: str, allowed: str) -> Done:
        return self._done(
            f"(Refused: only {allowed} may be searched.)",
            f"I may not look in {folder}. I can search only {allowed}.",
            f"{folder} mein dekhne ki ijazat nahi hai. Main sirf {allowed} mein dhoondh sakta hoon.",
            f"{folder} में देखने की इजाज़त नहीं है। मैं सिर्फ {allowed} में ढूंढ सकता हूँ।",
        )

    def which_file(self) -> Done:
        return self._done(
            "(Asked for the name of the file.)",
            "Which file? Tell me a word from its name.",
            "Kaunsi file? Uske naam ka koi shabd bataiye.",
            "कौन सी फ़ाइल? उसके नाम का कोई शब्द बताइए।",
        )

    def nothing_found(self, where: str) -> Done:
        return self._done(
            "(Found no file with that name.)",
            f"I found no file with that name in {where}.",
            f"{where} mein is naam ki koi file nahi mili.",
            f"{where} में इस नाम की कोई फ़ाइल नहीं मिली।",
        )

    def found(self, count: int, lines: str) -> Done:
        if count == 1:
            choices = (
                "I found one file. Say: open it.",
                "Ek file mili. Kholne ke liye boliye: ise kholo.",
                "एक फ़ाइल मिली। खोलने के लिए बोलिए: इसे खोलो।",
            )
        else:
            newest = (
                (f" Here are the newest {SHOWN}.", f" Sabse nayi {SHOWN} ye hain.",
                 f" सबसे नई {SHOWN} ये हैं।") if count > SHOWN else ("", "", "")
            )  # fmt: skip
            choices = (
                f"I found {count} files.{newest[0]} Which one? Say: open the first one.",
                f"{count} files mili.{newest[1]} Kaunsi kholun? Boliye: pehli wali kholo.",
                f"{count} फ़ाइलें मिलीं।{newest[2]} कौन सी खोलूँ? बोलिए: पहली वाली खोलो।",
            )
        return self._done(f"(Showed the user {count} matching file names.)", *choices, text=lines)

    def find_first(self) -> Done:
        return self._done(
            "(There is no list of found files.)",
            "First ask me to find a file. For example: find resume in Downloads.",
            "Pehle file dhoondhne ko kahiye. Jaise: Downloads mein resume dhoondo.",
            "पहले फ़ाइल ढूंढने को कहिए। जैसे: डाउनलोड्स में रिज्यूमे ढूंढो।",
        )

    def which_number(self) -> Done:
        return self._done(
            "(Asked which file in the list.)",
            "Which one in the list? For example: open the first one.",
            "List mein kaunsi? Jaise: pehli wali kholo.",
            "लिस्ट में कौन सी? जैसे: पहली वाली खोलो।",
        )

    def not_a_safe_file(self, name: str) -> Done:
        return self._done(
            "(Refused: this type of file is not opened.)",
            f"For safety I do not open this type of file: {name}. You can open it yourself.",
            f"Suraksha ke liye main is tarah ki file nahi kholta: {name}. Aap khud khol sakte hain.",
            f"सुरक्षा के लिए मैं इस तरह की फ़ाइल नहीं खोलता: {name}। आप खुद खोल सकते हैं।",
        )
