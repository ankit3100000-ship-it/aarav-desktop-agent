"""Alarms and reminders. Fixed rules understand them; a small file in the user's folder keeps them.

They can only ring while AARAV is running and the laptop is awake.
"""

import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from aarav.tools.requests import ORDINALS
from aarav.tools.sounds import tidy
from aarav.tools.spoken_time import Found, find_time, repair

LATE = timedelta(minutes=5)  # later than this it is reported as missed, without ringing
MOST = 50

_WAKE = r"(?:jaga|utha|जगा|उठा)(?:na|ना| ?(?:do|dena|de|dijiye|dijiyega|दो|देना|दे|दीजिए|दीजिएगा))|wake me(?: up)?"
_ALARM = r"alarm\w*|alaram|timer|अलार्म|अलाम|अलारम|टाइमर"
_REMIND = (
    r"ya+d ?dil\w*(?: (?:do|dena|dijiye|dijiyega|de))?|remind(?:er)?(?: me)?|yaad kara\w*(?: dena| do)?"
    r"|या[दध]? ?दिल\S*(?: (?:दो|देना|दीजिए|दीजिएगा|दे))?|याद करा\S*(?: (?:दो|देना))?|रिमाइंडर|रिमाइंड"
)
_ASKED = re.compile(rf"(?<!\S)(?:{_WAKE}|{_ALARM}|{_REMIND})(?!\S)")
_IS_ALARM = re.compile(rf"(?<!\S)(?:{_WAKE}|{_ALARM})(?!\S)")
_IS_WAKING = re.compile(rf"(?<!\S)(?:{_WAKE})(?!\S)")
_THING = re.compile(rf"(?<!\S)(?:{_ALARM}|reminders?|रिमाइंडर\S*)(?!\S)")
_REMOVE = re.compile(
    r"(?<!\S)(?:band|cancel|hata\w*|delete|remove|stop|turn off|बंद|कैंसिल|कैंसल|हटा\S*|रद्द|डिलीट)(?!\S)"
)
_LIST = re.compile(
    r"(?<!\S)(?:kaun\w*|kitne|dikha\w*|batao|list|show|which|what|कौन\S*|कितने|दिखा\S*|बताओ|लिस्ट)(?!\S)"
)
_NOT = re.compile(r"(?<!\S)(?:mat|nahi|nahin|nhi|don t|not|kaise|how|why|kyu\w*|मत|नहीं|कैसे|क्यों|hota|diya|होता|दिया)(?!\S)")
_ALL = re.compile(r"(?<!\S)(?:sab|sabhi|saare|sare|all|सब|सभी|सारे)(?!\S)")
_QUIET = re.compile(
    r"(?<!\S)(?:band|bas|stop|chup|ruko|ok|okay|theek|uth gaya|uth gayi|haan|बंद|बस|चुप|रुको|ठीक|उठ|हां|स्टॉप)(?!\S)"
)
_FILLER = set(
    "aarav please plz zara jara mujhe muje mera meri mere ko ek a an the to for that ka ki ke liye set laga "
    "lagao lagana lagado lga do dena dijiye dijiyega kar karo karna karke de baad mein me main in after "
    "later at on and aur bhai yaar hai par pe se bolna kehna alarm timer reminder ye yeh "
    "आरव जरा मुझे मुझको मेरा मेरी मेरे को एक का की के लिए सेट लगा लगाओ लगाना दो देना दीजिए दीजिएगा कर करो करना "
    "बाद में मे से पर और है कि प्लीज".split()
)


@dataclass(frozen=True)
class Reminder:
    when: datetime
    note: str
    alarm: bool
    daily: bool = False


class Reminders:
    def __init__(self, file: Path, clock: Callable[[], datetime] = datetime.now) -> None:
        self._file = file
        self._clock = clock
        self._items = self._load()
        self._unfinished: tuple[str, bool, bool] | None = None  # asked for, without a time
        self.ringing: Reminder | None = None

    # ---------- the list ----------

    def _load(self) -> list[Reminder]:
        try:
            rows = json.loads(self._file.read_text(encoding="utf-8"))
            return sorted(
                (
                    Reminder(datetime.fromisoformat(r["when"]), str(r["note"]), bool(r["alarm"]), bool(r["daily"]))
                    for r in rows
                ),
                key=lambda item: item.when,
            )
        except (OSError, ValueError, KeyError, TypeError):
            return []

    def _save(self) -> None:
        self._items.sort(key=lambda item: item.when)
        rows = [
            {"when": i.when.isoformat(), "note": i.note, "alarm": i.alarm, "daily": i.daily}
            for i in self._items
        ]
        self._file.parent.mkdir(parents=True, exist_ok=True)
        new = self._file.with_suffix(".new")  # a crash while writing must not lose the old list
        new.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(new, self._file)

    def due(self) -> tuple[Reminder, bool] | None:
        """The next one whose time has come, and whether it is too late to ring."""
        now = self._clock()
        if self.ringing or not self._items or self._items[0].when > now:
            return None
        item = self._items.pop(0)
        if item.daily:
            following = item.when
            while following <= now:
                following += timedelta(days=1)
            self._items.append(Reminder(following, item.note, item.alarm, True))
        self._save()
        missed = now - item.when > LATE
        if not missed:
            self.ringing = item
        return item, missed

    # ---------- talking about it ----------

    def answer(self, text: str, language: str) -> str | None:
        """The finished answer, or None when the message is about something else."""
        say = _Words(language, self._clock())
        plain = text = repair(text)
        unfinished, self._unfinished = self._unfinished, None
        if self.ringing and (reply := self._while_ringing(plain, say)):
            return reply
        thing = _THING.search(plain)
        if thing and _REMOVE.search(plain) and not _NOT.search(plain):
            return self._remove(plain, say)
        if thing and _LIST.search(plain) and not _NOT.search(plain):
            return say.all(self._items)
        if unfinished and len(plain.split()) <= 8 and not _ASKED.search(plain):
            note, alarm, waking = unfinished
            if found := find_time(text, self._clock(), waking):
                return self._add(found, note, alarm, say)
        if not _ASKED.search(plain) or _NOT.search(plain) or len(plain.split()) > 25:
            return None
        alarm, waking = bool(_IS_ALARM.search(plain)), bool(_IS_WAKING.search(plain))
        found = find_time(text, self._clock(), waking or bool(re.search("alarm|अला", plain)))
        note = _note(found.rest if found else plain)
        if found:
            return self._add(found, note, alarm, say)
        if not (thing or waking or re.search(r"remind me|dil|दिल", plain)):
            return None
        self._unfinished = (note, alarm, waking)
        return say.when()

    def _add(self, found: Found, note: str, alarm: bool, say: "_Words") -> str:
        if len(self._items) >= MOST:
            return say.too_many()
        item = Reminder(found.when, note, alarm, found.daily)
        self._items.append(item)
        self._save()
        return say.added(item)

    def _while_ringing(self, plain: str, say: "_Words") -> str | None:
        item, self.ringing = self.ringing, None  # any message means that the user is there
        later = find_time(plain, self._clock())
        if later and len(plain.split()) <= 8 and not _THING.search(plain):
            return self._add(Found(later.when, False, ""), item.note, item.alarm, say)
        return say.quiet() if _QUIET.search(plain) and len(plain.split()) <= 6 else None

    def _remove(self, plain: str, say: "_Words") -> str:
        numbers = [ORDINALS[w] for w in plain.split() if w in ORDINALS]
        found = find_time(plain, self._clock())
        same = [i for i in self._items if found and _same_time(i.when, found.when)]
        if not self._items:
            return say.all([])
        if _ALL.search(plain) or len(self._items) == 1 and not found:
            gone = list(self._items)
        elif same:
            gone = same
        elif numbers and not found and -1 <= numbers[0] <= len(self._items):
            gone = [self._items[numbers[0] - 1 if numbers[0] > 0 else -1]]
        else:
            return say.which(self._items)
        self._items = [i for i in self._items if i not in gone]
        self._save()
        return say.removed(gone)

    def announcement(self, item: Reminder, language: str) -> str:
        return _Words(language, self._clock()).now(item)

    def missed(self, item: Reminder, language: str) -> str:
        return _Words(language, self._clock()).missed(item)


def _same_time(first: datetime, second: datetime) -> bool:
    return (first.hour % 12, first.minute) == (second.hour % 12, second.minute)


def _note(rest: str) -> str:
    """What it is about: "bank jaana" from "mujhe bank jaana yaad dilana"."""
    words = _ASKED.sub(" ", tidy(rest)).split()
    while words and words[0] in _FILLER:
        words.pop(0)
    while words and words[-1] in _FILLER:
        words.pop()
    return " ".join(words)[:120]


class _Words:
    def __init__(self, language: str, now: datetime) -> None:
        self._column = ("english", "hinglish", "hindi").index(language)
        self._now = now

    def _pick(self, *choices: str) -> str:
        return choices[self._column]

    def _time(self, when: datetime, day: bool = True) -> str:
        part = 0 if 4 <= when.hour < 12 else 1 if 12 <= when.hour < 16 else 2 if 16 <= when.hour < 20 else 3
        clock = f"{when.hour % 12 or 12}" + (f":{when.minute:02d}" if when.minute else "")
        ahead = (when.date() - self._now.date()).days
        if self._column == 0:
            name = {0: "today", 1: "tomorrow"}.get(ahead, f"on {when:%A, %d %B}")
            return f"{name} at " * day + f"{clock} {'AM' if when.hour < 12 else 'PM'}"
        names = (("aaj", "kal", "parson"), ("आज", "कल", "परसों"))[self._column - 1]
        if when.hour < 4 and ahead > 0:
            ahead -= 1  # people call midnight "aaj raat 12 baje"
        parts = (("subah", "dopahar", "shaam", "raat"), ("सुबह", "दोपहर", "शाम", "रात"))[self._column - 1]
        name = names[ahead] if 0 <= ahead <= 2 else f"{when:%d-%m-%Y}"
        return f"{name} " * day + f"{parts[part]} {clock} " + ("baje" if self._column == 1 else "बजे")

    def _line(self, item: Reminder) -> str:
        every = self._pick("every day at ", "roz ", "रोज़ ") if item.daily else ""
        kind = self._pick("alarm", "alarm", "अलार्म") if item.alarm else self._pick("reminder", "reminder", "रिमाइंडर")
        return f"{every}{self._time(item.when, day=not item.daily)}: {item.note or kind}"

    def added(self, item: Reminder) -> str:
        about = f" ({item.note})" if item.note else ""
        time = self._time(item.when, day=not item.daily)
        kind = self._pick("Alarm", "Alarm", "अलार्म") if item.alarm else self._pick("Reminder", "Reminder", "रिमाइंडर")
        every = self._pick("every day at ", "roz ", "रोज़ ") if item.daily else ""
        return self._pick(
            f"{kind} set for {every}{time}{about}. Keep the laptop on and me running.",
            f"{kind} set: {every}{time}{about}. Tab laptop on aur main chalu rahun, tabhi bajega.",
            f"{kind} सेट: {every}{time}{about}। तब लैपटॉप ऑन और मैं चालू रहूँ, तभी बजेगा।",
        )

    def when(self) -> str:
        return self._pick(
            "At what time? For example: tomorrow at 6 AM.",
            "Kitne baje? Jaise: kal subah 6 baje, ya 10 minute baad.",
            "कितने बजे? जैसे: कल सुबह छह बजे, या दस मिनट बाद।",
        )

    def too_many(self) -> str:
        return self._pick(
            "The list is full. Remove some first.",
            "List bhar gayi hai. Pehle kuch hataiye.",
            "लिस्ट भर गई है। पहले कुछ हटाइए।",
        )

    def all(self, items: list[Reminder]) -> str:
        if not items:
            return self._pick(
                "No alarm or reminder is set.",
                "Koi alarm ya reminder set nahi hai.",
                "कोई अलार्म या रिमाइंडर सेट नहीं है।",
            )
        return "\n".join(f"{n}. {self._line(i)}" for n, i in enumerate(items[:8], 1))

    def which(self, items: list[Reminder]) -> str:
        ask = self._pick(
            "Which one? Say: remove the first alarm, or remove all alarms.",
            "Kaunsa? Boliye: pehla alarm hatao, ya sab alarm hatao.",
            "कौन सा? बोलिए: पहला अलार्म हटाओ, या सब अलार्म हटाओ।",
        )
        return f"{ask}\n{self.all(items)}"

    def removed(self, items: list[Reminder]) -> str:
        what = "; ".join(self._line(i) for i in items[:3]) + ("..." if len(items) > 3 else "")
        return self._pick(f"Removed: {what}.", f"Hata diya: {what}.", f"हटा दिया: {what}।")

    def quiet(self) -> str:
        return self._pick("All right, stopped.", "Theek hai, band kar diya.", "ठीक है, बंद कर दिया।")

    def now(self, item: Reminder) -> str:
        time = self._time(item.when, day=False)
        if item.note:
            return self._pick(
                f"It is {time}. Reminder: {item.note}.",
                f"{time} ho gaye. Yaad dila raha hoon: {item.note}.",
                f"{time} हो गए। याद दिला रहा हूँ: {item.note}।",
            )
        return self._pick(
            f"It is {time}. Your alarm is ringing.",
            f"{time} ho gaye. Uthiye, alarm baj raha hai.",
            f"{time} हो गए। उठिए, अलार्म बज रहा है।",
        )

    def missed(self, item: Reminder) -> str:
        line = self._line(item)
        return self._pick(
            f"I was off, so this was missed: {line}.",
            f"Main ya laptop band tha, isliye ye chhoot gaya: {line}.",
            f"मैं या लैपटॉप बंद था, इसलिए ये छूट गया: {line}।",
        )
