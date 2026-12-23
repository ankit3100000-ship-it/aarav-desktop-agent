"""The only things AARAV can do on the laptop: open listed apps, find files by name, open them.

Everything not on the owner's list in the settings file is refused. File contents are never read.
"""

import ctypes
import difflib
import heapq
import os
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from aarav.tools.requests import FindFiles, OpenApps, OpenFound, Request, WhatCanYouDo, tidy

SHOWN = 5  # files in one list
MOST_FILES = 50_000  # looked at in one search

KINDS = {
    "pdf": {".pdf"},
    "photo": {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic"},
    "video": {".mp4", ".mkv", ".mov", ".avi", ".webm"},
    "word": {".doc", ".docx"},
    "excel": {".xls", ".xlsx", ".csv"},
    "music": {".mp3", ".wav", ".m4a"},
}
# Programs, scripts, shortcuts, web pages and macro files are left out on purpose.
SAFE_TO_OPEN = set().union(*KINDS.values(), {".txt", ".md", ".ppt", ".pptx"})

_WINDOWS_FOLDERS = {  # asked from Windows, because OneDrive may have moved them
    "windows:Downloads": "374DE290-123F-4565-9164-39C4925E467B",
    "windows:Documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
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
    ) -> None:
        self._apps = apps
        self._folders = folders
        self._start = start or os.startfile
        self._found: list[Path] = []

    def forget(self) -> None:
        self._found = []

    def run(self, request: Request, words: "Words") -> Done:
        if isinstance(request, OpenApps):
            return self._open_apps(request, words)
        if isinstance(request, FindFiles):
            return self._find(request, words)
        if isinstance(request, WhatCanYouDo):
            return words.abilities(", ".join(self._apps), ", ".join(self._folders))
        return self._open_found(request, words)

    # ---------- apps ----------

    def _open_apps(self, request: OpenApps, words: "Words") -> Done:
        names = [self._app_called(name) for name in request.names]
        if None in names:
            return words.unknown_app(", ".join(self._apps))
        failed = [name for name in names if not self._started(self._apps[name].open)]
        if failed:
            return words.did_not_open(", ".join(failed))
        return words.opened(", ".join(names))

    def _app_called(self, spoken: str) -> str | None:
        spoken = tidy(spoken).replace(" ", "")
        known = {
            tidy(called).replace(" ", ""): name
            for name, app in self._apps.items()
            for called in (name, *app.also_called)
        }
        near = difflib.get_close_matches(spoken, known, 1, 0.8)  # forgives one wrong letter
        return known[near[0]] if near else None

    def _started(self, target: str) -> bool:
        try:
            self._start(target)
        except OSError:  # Windows refused, or there is no such app
            return False
        return True

    # ---------- files ----------

    def _find(self, request: FindFiles, words: "Words") -> Done:
        self._found = []
        if request.folder and request.folder not in self._folders:
            return words.unknown_folder(request.folder, ", ".join(self._folders))
        folders = [request.folder] if request.folder else list(self._folders)
        if not request.words and not request.kinds:
            return words.which_file()
        wanted = set().union(*(KINDS[kind] for kind in request.kinds))
        files = [
            file
            for folder in folders
            for file in self._files(self._folders[folder])
            if not wanted or file.suffix.lower() in wanted
        ]
        matching = [f for f in files if _has_words(f.stem, request.words)]
        if not matching:
            matching = [f for f in files if _sounds_like(f.stem, request.words)]
        if not matching:
            return words.nothing_found(", ".join(folders))
        self._found = heapq.nlargest(SHOWN, matching, key=_changed)
        lines = [
            f"{number}. {_short(file.name)} ({datetime.fromtimestamp(_changed(file)):%d-%m-%Y})"
            for number, file in enumerate(self._found, 1)
        ]
        return words.found(len(matching), "\n".join(lines))

    def _files(self, folder: Path) -> list[Path]:
        files: list[Path] = []
        for place, inside, names in os.walk(folder):  # does not follow links to other places
            inside[:] = [name for name in inside if not name.startswith((".", "$"))]
            files += [Path(place, name) for name in names if name.lower() != "desktop.ini"]
            if len(files) >= MOST_FILES:
                break
        return files

    def _open_found(self, request: OpenFound, words: "Words") -> Done:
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
    return all(word in name or _latin(word) in name for word in words)


def _sounds_like(name: str, words: tuple[str, ...]) -> bool:
    """Forgives spelling: aadhar and aadhaar, or Hindi letters for an English file name."""
    parts = [p for p in re.split(r"[\s\d]+", tidy(name.replace("_", " "))) if len(p) > 2]
    return bool(words) and all(
        any(difflib.SequenceMatcher(None, _latin(word), part).ratio() >= 0.75 for part in parts)
        for word in words
    )


# English words that speech recognition writes in Hindi letters, as they appear in file names.
_ENGLISH = {
    "रिज्यूम": "resume", "रिज्यूमे": "resume", "रेज्यूमे": "resume", "रिजूमे": "resume",
    "रेज्युमे": "resume", "सीवी": "cv", "आधार": "aadhaar", "पैन": "pan", "कार्ड": "card",
    "बिल": "bill", "टिकट": "ticket", "रिपोर्ट": "report", "मार्कशीट": "marksheet",
    "सर्टिफिकेट": "certificate", "इनवॉइस": "invoice", "स्टेटमेंट": "statement",
    "प्रोजेक्ट": "project", "लेटर": "letter", "फॉर्म": "form", "नोट्स": "notes",
}  # fmt: skip
_ENGLISH = {tidy(hindi): english for hindi, english in _ENGLISH.items()}
_VOWELS = dict(zip("अआइईउऊएऐओऔऑािीुूेैोौॉृं", "a a i i u u e ai o au o a i i u u e ai o au o ri n".split(),
                   strict=True))  # fmt: skip
_CONSONANTS = dict(zip(
    "कखगघचछजझटठडढणतथदधनपफबभमयरलवशषसह",
    "k kh g gh ch chh j jh t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split(),
    strict=True,
))  # fmt: skip


def _latin(word: str) -> str:
    """A rough spelling in English letters."""
    if word in _ENGLISH:
        return _ENGLISH[word]
    result = ""
    for i, letter in enumerate(word):
        if letter in _CONSONANTS:
            following = word[i + 1 : i + 2]
            bare = not following or following == "्" or ("ा" <= following <= "ौ")
            result += _CONSONANTS[letter] + ("" if bare else "a")
        else:
            result += _VOWELS.get(letter, "" if letter == "्" else letter)
    return result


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

    def abilities(self, apps: str, folders: str) -> Done:
        return self._done(
            "(Told the user what AARAV can do.)",
            f"I can chat with you, remember things you approve, open {apps}, and find and open files "
            f"in {folders}. I cannot delete or move files, send messages, set alarms or use the "
            "internet.",
            f"Main baat kar sakta hoon, aapki ijazat se baatein yaad rakh sakta hoon, {apps} khol "
            f"sakta hoon, aur {folders} mein file dhoondh kar khol sakta hoon. File delete ya move "
            "karna, message bhejna, alarm lagana aur internet abhi nahi.",
            f"मैं बात कर सकता हूँ, आपकी इजाज़त से बातें याद रख सकता हूँ, {apps} खोल सकता हूँ, और "
            f"{folders} में फ़ाइल ढूंढकर खोल सकता हूँ। फ़ाइल डिलीट या मूव करना, मैसेज भेजना, अलार्म "
            "लगाना और इंटरनेट अभी नहीं।",
        )

    def opened(self, what: str) -> Done:
        return self._done(
            "(Opened what the user asked for.)",
            f"Opened {what}.", f"{what} khol diya.", f"{what} खोल दिया।",
        )  # fmt: skip

    def did_not_open(self, what: str) -> Done:
        return self._done(
            "(Could not open it.)",
            f"I could not open {what}.",
            f"{what} nahi khul paya.",
            f"{what} नहीं खुल पाया।",
        )

    def unknown_app(self, allowed: str) -> Done:
        return self._done(
            f"(Refused: only {allowed} may be opened.)",
            f"I can only open {allowed}. For a file, say: find resume in Downloads.",
            f"Main sirf {allowed} khol sakta hoon. File ke liye boliye: Downloads mein resume dhoondo.",
            f"मैं सिर्फ {allowed} खोल सकता हूँ। फ़ाइल के लिए बोलिए: डाउनलोड्स में रिज्यूमे ढूंढो।",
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
