"""Finds a time in "kal subah 6 baje", "saadhe paanch baje", "10 minute baad" or "at 7:30 pm"."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from aarav.tools.sounds import tidy

_WORDS = """1 ek one एक|2 do two दो|3 teen three तीन|4 char chaar four चार|5 paanch panch five पांच पाच
|6 chhe chhah cheh che chah six छह छः छ छे छै|7 saat sat seven सात|8 aath aat eight आठ|9 nau no nine नौ|10 das dus ten दस
|11 gyarah gyara eleven ग्यारह|12 barah bara twelve बारह|15 pandrah pandra fifteen पंद्रह पन्द्रह|20 bees twenty बीस
|25 pachees पच्चीस|30 tees thirty तीस|40 chalis forty चालीस|45 paintalis पैंतालीस|50 pachas fifty पचास
|60 saath sixty साठ|70 sattar seventy सत्तर|80 assi eighty अस्सी|90 nabbe ninety नब्बे|100 sau hundred सौ"""
NUMBER = {tidy(w): int(row.split()[0]) for row in _WORDS.split("|") for w in row.split()[1:] if tidy(w)}
_N = r"(\d{1,3}|" + "|".join(sorted(NUMBER, key=len, reverse=True)) + ")"
_B, _E = r"(?<!\S)", r"(?!\S)"
_MINUTE = r"(?:minutes?|minat|mint|mins?|मिनट|मिनिट|मिनटों)"
_HOUR = r"(?:ghante|ghanta|ghanton|hours?|hrs?|घंटे|घंटा|घंटों|घण्टे)"
_SECOND = r"(?:seconds?|secs?|सेकंड|सेकेंड|सैकंड)"
_BAJE = r"(?:baje|bajay|baj|bje|बजे|बज)"

_FIXED = [  # minutes for sayings
    (rf"{_B}(?:aadh[ae]|adh[ae]|आधे|आधा) {_HOUR}{_E}|{_B}half an? hour{_E}", 30),
    (rf"{_B}(?:paun[ae]|पौने|पौन) {_HOUR}{_E}", 45),
    (rf"{_B}(?:sava|sawa|सवा) {_HOUR}{_E}", 75),
    (rf"{_B}(?:dedh|derh|डेढ|डेढ़) {_HOUR}{_E}", 90),
    (rf"{_B}(?:dhai|dhaai|ढाई) {_HOUR}{_E}", 150),
    (rf"{_B}an hour{_E}", 60),
]
_DURATION = re.compile(rf"{_B}(?:{_N} {_HOUR}(?: (?:aur|and|और))?)? ?(?:{_N} {_MINUTE})?(?:{_N} {_SECOND})?{_E}")
_CLOCK = [
    (re.compile(rf"{_B}(?:sa+dhe|sarhe|साढे|साडे|साठे) {_N}(?: {_BAJE})?{_E}"), 30),
    (re.compile(rf"{_B}(?:sava|sawa|सवा) {_N}(?: {_BAJE})?{_E}"), 15),
    (re.compile(rf"{_B}(?:paune|पौने) {_N}(?: {_BAJE})?{_E}"), -15),
]
_HALF = [
    (re.compile(rf"{_B}(?:dedh|derh|डेढ) {_BAJE}{_E}"), (1, 30)),
    (re.compile(rf"{_B}(?:dhai|dhaai|ढाई) {_BAJE}{_E}"), (2, 30)),
]
_AT = re.compile(rf"{_B}{_N}(?: {_N})? {_BAJE}(?: ?kar {_N} {_MINUTE}| कर {_N} {_MINUTE})?{_E}")
_AM_PM = re.compile(r"(?<!\S)(?:at )?(\d{1,2})(?: ([0-5]\d))? ?(am|pm|a m|p m|o clock)(?!\S)")
_AT_ENGLISH = re.compile(rf"{_B}at {_N}(?: ([0-5]\d))?{_E}")

_PERIOD = {
    "morning": r"subah|subha|savere|morning|सुबह|सवेरे",
    "noon": r"dopahar|dopehar|dupahar|afternoon|noon|दोपहर",
    "evening": r"shaam|sham|evening|शाम",
    "night": r"raat|rat|tonight|night|रात",
}
_DAYS = {0: r"aaj|today|tonight|आज", 1: r"kal|tomorrow|कल", 2: r"parson?|परसों|परसो"}
_WEEKDAYS = (
    r"somvaar|somwar|monday|सोमवार", r"mangalvaar|mangalwar|tuesday|मंगलवार", r"budhvaar|budhwar|wednesday|बुधवार",
    r"guruvaar|guruwar|thursday|गुरुवार|गुरूवार", r"shukravaar|shukrawar|friday|शुक्रवार",
    r"shanivaar|shaniwar|saturday|शनिवार", r"ravivaar|raviwar|itwaar|itwar|sunday|रविवार|इतवार",
)  # fmt: skip
_DAILY = rf"{_B}(?:roz(?:ana|aana)?|daily|every ?day|har (?:din|roz)|रोज(?:ाना)?|हर (?:दिन|रोज)){_E}"


_BEFORE_BAJE = r"(?= (?:\S+ )?बजे)"
_REPAIRS = [  # what speech recognition wrote -> what was said
    (r"(?:का|की|के)? ?(?<![\u0900-\u097f])(?:का|की)?अ?लार्?[मनवभ]?[ूुे]?(?: (?:में|मे|भी))?(?!\S)", " अलार्म "),
    (r"(?:[बभ]ज(?:ेई|ेए|ी|ई|े)|(?<!\S)वजे)(?!\S)", " बजे"),
    (r"(?:जगा|चगा|जका) ?(?:द[िीे]ना|दो|दू|तो)(?!\S)", " जगा देना"),
    (r"उठा ?(?:द[िीे]ना|दो|दू|तो)(?!\S)", " उठा देना"),
    (r"(?:या[दडध]्?द?|गया) ?द[िी]ला\S*", " याद दिलाना"),
    (r"(?<!\S)मिन(?!ट)\S*", "मिनट"),
    (r"(?<!\S)[घगख][ंन]्?[टत][ेीो](?!\S)", "घंटे"),
    (r"(?<!\S)आ[दध](?: ?ही|ह|ी|े)(?= घंटे)", "आधे"),
    (r"(?<!\S)(?:सारहे|सार्हे|साहे|साडे|सारे|साढी|साढ ?ही)(?= \S+ बजे)", "साढे"),
    (r"(?<!\S)(?:तल|काल)(?= (?:सुबह|शाम|रात|दोपहर))", "कल"),
    (r"(?<!\S)(?:दोग|दूग)(?= घंटे)", "दो"),
    (r"(?<!\S)साथ" + _BEFORE_BAJE, "सात"),
    (r"(?<!\S)(?:पा[छजच]|पांछ|पांज)" + _BEFORE_BAJE, "पांच"),
    (r"(?<!\S)नो" + _BEFORE_BAJE, "नौ"),
    (r"(?<!\S)(?:चै|छै|चे|छे|चह|छ|च)" + _BEFORE_BAJE, "छह"),
    (r"(?<!\S)(?:आत|आट|आत्|आट्|आथ)" + _BEFORE_BAJE, "आठ"),
    (r"(?<!\S)(?:सुभह|सुबहा?[रटतदस]?|सुबा)(?!\S)", "सुबह"),
]
_REPAIRS = [(re.compile(pattern), right) for pattern, right in _REPAIRS]


def repair(text: str) -> str:
    """Fixes common mishearings in a sentence about time. Only for Hindi letters."""
    text = tidy(text)
    for pattern, right in _REPAIRS:
        text = " ".join(pattern.sub(right, text).split())
    return text


@dataclass(frozen=True)
class Found:
    when: datetime
    daily: bool
    rest: str  # the sentence without the words about time


def number(word: str) -> int:
    return int(word) if word.isdigit() else NUMBER[word]


def find_time(text: str, now: datetime, waking: bool = False) -> Found | None:
    """waking: without "subah" or "shaam", a time to wake up is in the morning."""
    text = tidy(text)
    if re.search(rf"{_B}(?:pehle|pahle|before|पहले){_E}", text):
        return None  # "6 baje se 10 minute pehle" is not supported, so it must not be guessed
    if minutes := _minutes_from_now(text):
        length, rest = minutes
        if not 0 < length <= 60 * 24 * 7:
            return None
        return Found(now + timedelta(minutes=length), False, _clean(rest))
    clock = _clock(text)
    if not clock:
        return None
    hour, minute, rest = clock
    if hour > 23 or minute > 59:
        return None
    daily, rest = _take(_DAILY, rest)
    period = None
    for name, words in _PERIOD.items():
        found, rest = _take(rf"{_B}(?:{words}){_E}", rest)
        period = period or (name if found else None)
    day = None
    if re.search(rf"{_B}tonight{_E}", text):
        day = 0
    for ahead, words in _DAYS.items():
        found, rest = _take(rf"{_B}(?:{words}){_E}", rest)
        day = ahead if found and day is None else day
    for weekday, words in enumerate(_WEEKDAYS):
        found, rest = _take(rf"{_B}(?:{words}){_E}", rest)
        if found and day is None:
            day = (weekday - now.weekday()) % 7 or 7
    when = _resolve(hour, minute, period, day, now, waking)
    return Found(when, daily, _clean(rest)) if when else None


def _resolve(hour, minute, period, day, now, waking) -> datetime | None:
    start = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=day or 0)
    next_day = 0
    if 1 <= hour <= 12:
        twelve = hour % 12
        if period == "morning":
            hour = twelve
        elif period == "noon":
            hour = hour if hour >= 10 else hour + 12
        elif period == "evening" or period == "pm":
            hour = twelve + 12
        elif period == "night":
            next_day = 1 if hour == 12 or hour <= 4 else 0
            hour = twelve if next_day else twelve + 12
        elif waking:
            hour = twelve if hour != 12 else 12
        elif day:  # "kal 5 baje" is rarely 5 in the morning
            hour = hour + 12 if hour <= 6 else hour
        else:  # the next time the clock shows it
            options = [start + timedelta(hours=h, minutes=minute) for h in (twelve, twelve + 12, twelve + 24)]
            return next(o for o in options if o > now)
    when = start + timedelta(days=next_day, hours=hour, minutes=minute)
    if day is None and next_day and when - timedelta(days=1) > now:
        when -= timedelta(days=1)  # said after midnight: "raat 2 baje" is tonight
    if when <= now:
        return when + timedelta(days=1) if day is None else None
    return when


def _minutes_from_now(text: str) -> tuple[float, str] | None:
    if re.search(rf"{_B}{_BAJE}{_E}", text):
        return None
    for words, minutes in _FIXED:
        if re.search(words, text):
            return minutes, re.sub(words, " ", text, count=1)
    for match in _DURATION.finditer(text):
        hours, minutes, seconds = match.groups()
        if hours or minutes or seconds:
            total = (
                number(hours or "0") * 60 + number(minutes or "0") + number(seconds or "0") / 60
            )
            return total, text[: match.start()] + " " + text[match.end() :]
    return None


def _clock(text: str) -> tuple[int, int, str] | None:
    def without(match):
        return text[: match.start()] + " " + text[match.end() :]

    for pattern, (hour, minute) in _HALF:
        if match := pattern.search(text):
            return hour, minute, without(match)
    for pattern, extra in _CLOCK:
        if match := pattern.search(text):
            hour = number(match[1])
            return (hour, extra, without(match)) if extra > 0 else ((hour - 1) or 12, 45, without(match))
    if match := _AM_PM.search(text):
        half = match[3].replace(" ", "")
        word = {"am": " subah", "pm": " shaam"}.get(half, "")
        return int(match[1]), int(match[2] or 0), without(match) + word
    if match := _AT.search(text):
        later = match[2] or match[3] or match[4]
        return number(match[1]), number(later) if later else 0, without(match)
    if match := _AT_ENGLISH.search(text):
        return number(match[1]), int(match[2] or 0), without(match)
    return None


def _take(pattern: str, text: str) -> tuple[bool, str]:
    rest, count = re.subn(pattern, " ", text)
    return bool(count), rest


def _clean(text: str) -> str:
    return " ".join(text.split())
