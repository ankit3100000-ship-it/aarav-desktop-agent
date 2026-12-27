"""Understands requests such as "Chrome kholo" or "mera resume khol do".

Fixed rules, not the AI model, decide what is a request. They look for words with a meaning (open,
find, an app, a folder, a file), not for exact sentences, because people say it in many ways.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from aarav.tools.sounds import alike, sound, tidy


@dataclass(frozen=True)
class OpenApps:
    names: tuple[str, ...]
    more_was_asked: bool = False  # "... and send a message": that part is not done


@dataclass(frozen=True)
class OpenFolder:
    folder: str


@dataclass(frozen=True)
class FindFiles:
    words: tuple[str, ...]
    kinds: frozenset[str] = frozenset()  # "pdf", "photo", ...
    folder: str = ""  # empty = every allowed folder
    open: bool = False  # open it at once if there is only one
    unsure: bool = False  # ordinary chat if no such file exists


@dataclass(frozen=True)
class OpenFound:
    number: int  # 0 = "this one", -1 = the last one
    unsure: bool = False  # ordinary chat if no list was shown


@dataclass(frozen=True)
class WhatCanYouDo:
    pass


Request = OpenApps | OpenFolder | FindFiles | OpenFound | WhatCanYouDo

_ABILITIES = re.compile(
    r"^(?:what (?:all )?can you do(?: for me| on my (?:laptop|computer|pc))?|what are your abilities"
    r"|(?:tum |aap )?(?:mere liye )?(?:kya |kya kya |kya kuch )kar (?:sakte|sakta) (?:ho|hain|hai)"
    r"|(?:तुम |आप )?(?:मेरे लिए )?(?:क्या |क्या क्या |क्या कुछ )कर (?:सकते|सकता) (?:हो|हैं|है))$"
)


def _table(rows: Mapping) -> dict:
    return {word: meaning for meaning, words in rows.items() for word in words.split()}


_OPEN = re.compile(
    r"^(?:khol(?:o|na|iye|iyega|ke|kar|do|dena|de|enge)?|open|launch|start|chalu|chalao"
    r"|ख[ोुू]ल(?:[ोू]|ना|नी|ने|िए|िये|के|कर|्?दो|्?डो)?|[कप][ुोू]ल(?:ो|्?दो)|ओपन|ओपेन|चालू|स्टार्ट|चलाओ)$"
)
_FIND = re.compile(
    r"^(?:dh(?:oo|u|o)n?dh?(?:o|na|iye|ke|kar)?|khoj(?:o|na|iye|ke|kar)?|search|find|talash|locate"
    r"|[ढद][ूु]ं?[ढडदटत](?:[ोू]|ना|नी|िए|िये|के|कर)?|दूंगो|दूनो|दूलो|र[ूु](?:ं|न्)?[डढ]ो|rundo|खोज(?:ो|ना|िए|के|कर)?|सर्च|फाइंड|तलाश)$"
)
# "Where is my resume", "I need the bill", "show me the photo".
_WANT = set("chahiye chaiye kahan kaha dikhao dikha show where चाहिए कहां कहा दिखाओ दिखा".split())
_NOT_A_REQUEST = set(
    "mat nahi nahin nhi not don t dont never kaise kyu kyun kab how why when explain "
    "raha rahi rahe tha thi gaya gayi khola khula kholte khulta bhool opened "
    "मत नहीं न कैसे क्यों कब रहा रही रहे था थी गया गई गयी खोला खुला खोलते खुलता भूल".split()
)
ORDINALS = _table({
    1: "1 one first 1st pehli pehla pahli pahla ek पहली पहला पहले तहली एक १",
    2: "2 two second 2nd doosri dusri doosra dusra दूसरी दूसरा दुसरी तुस्री तुस्ली दूसली २",
    3: "3 three third 3rd teesri tisri teesra teen तीसरी तीसरा तीन ३",
    4: "4 four fourth 4th chauthi chothi chautha char चौथी चौथा चार ४",
    5: "5 five fifth 5th paanchvi panchvi paanchva paanch पांचवी पांचवीं पांचवा पांच ५",
    -1: "last aakhri akhri आखिरी आखरी",
})  # fmt: skip
_THIS = set("ise isko ye yeh wo woh wahi use usko usse it this that इसे इसी इसको ये यह वो वह वही उसे उसको उसी".split())
_YES = set("haan han ha yes ok okay ji हां हा जी ओके".split())
_KIND = _table({
    "pdf": "pdf pdfs पीडीएफ",
    "photo": "photo photos image images picture pic tasveer फोटो पोटो तस्वीर इमेज",
    "video": "video वीडियो विडियो",
    "word": "docx वर्ड",
    "excel": "excel xlsx एक्सेल",
    "music": "song songs gaana gaane mp3 गाना गाने",
})  # fmt: skip
_FILE = set("file files फाइल फाइलें फाइले फाईल".split())
# Names people give to files. "Resume dhoondo" is then clearly about a file.
_FILE_NAMES = set(
    "resume cv bill aadhaar aadhar adhar marksheet certificate invoice statement report ticket "
    "रिज्यूमे रिज्यूम रेज्यूमे सीवी बिल आधार मार्कशीट सर्टिफिकेट इनवॉइस स्टेटमेंट रिपोर्ट टिकट".split()
)
# Places people name. Only those on the owner's list are then used.
_PLACE = _table({
    "Downloads": "downloads download डाउनलोड डाउनलोड्स डाउनलोडस",
    "Documents": "documents document डॉक्यूमेंट डॉक्यूमेंट्स डॉक्युमेंट डॉक्युमेंट्स",
    "Desktop": "desktop डेस्कटॉप",
    "Pictures": "pictures gallery पिक्चर्स गैलरी",
    "Music": "music म्यूजिक",
    "Videos": "videos",
    "OneDrive": "onedrive",
    "Laptop": "laptop computer pc लैपटॉप कंप्यूटर कम्प्यूटर",
})  # fmt: skip
_PLACE_SOUNDS = {sound(word): place for word, place in _PLACE.items() if len(sound(word)) >= 4}
_OFTEN_MISHEARD = {"Chrome", "WhatsApp"}
_FOLDER = set("folder फोल्डर".split())
_SMALL = set(
    "please plz hey hello aarav arav zara jara bhai yaar kripya are arre arey acha accha achha suno "
    "ab abhi to toh bhi hi na jaldi mujhe mere meri mera liye apni apna apne ki ka ke ko koi kuch "
    "wali wala wale naam name named called my the a an in from on inside of for me with all sab "
    "sabhi kya hai hain ho hoon mein main mai se aur and andar jo tum aap can could will would you "
    "do dena de dijiye dijiyega kar karo karna kariye karke kr sakte sakta sakti doge hoga up app "
    "browser number no now is are i need want document hun hu let us "
    "poore pure puri poori is whole पूरे पूरी पूरा इस "
    "chahta chahti chahte चाहता चाहती चाहते "
    "आरव जरा भाई यार कृपया प्लीज अरे अच्छा सुनो अब अभी तो भी ही ना जल्दी मुझे मेरे मेरी मेरा लिए अपनी "
    "अपना अपने की का के को कोई कुछ वाली भाली वाला वाले नाम में मे से सब सभी क्या है हैं हो हूं और अंदर जो तुम "
    "आप दो देना दे दीजिए दीजिये डो कर करो करना करिए करके सकते सकता सकती दोगे मैं एप ऐप ब्राउजर नंबर "
    "हां हा जी haan han ha yes ok okay ji".split()
)


# The microphone may swallow the first letter of "Chrome kholo"
_CHROME_WITHOUT_K = re.compile(r"r[ou]+m ?k[ou]lo|र[ोूु]म्? ?क[ोु]लो")


def understand(text: str, apps: Mapping[str, Sequence[str]]) -> Request | None:
    """The request in a message, or None for ordinary chat. apps: name -> other names for it."""
    text = tidy(text)
    if _ABILITIES.match(re.sub(r"^(?:hey |hello )?(?:aarav|आरव) ", "", text)):
        return WhatCanYouDo()
    words = text.split()
    if not words or len(words) > 14:
        return None
    if words[-1] in {"na", "ना", "न"}:  # "kholo na" is a friendly please, not a no
        words.pop()
    if _NOT_A_REQUEST.intersection(words) or _forbids(words):
        return None

    if "Chrome" in apps and _CHROME_WITHOUT_K.fullmatch(" ".join(words)):
        return OpenApps(("Chrome",))
    names, rest = _take_apps(words, apps)
    place, rest = _take_place(rest)
    opening = any(_OPEN.match(w) for w in rest)
    finding = any(_FIND.match(w) for w in rest)
    wanting = any(w in _WANT for w in rest)
    kinds = frozenset(_KIND[w] for w in rest if w in _KIND)
    numbers = [ORDINALS[w] for w in rest if w in ORDINALS]
    this = any(w in _THIS for w in rest)
    known = (_SMALL, _WANT, _KIND, _FILE, ORDINALS, _THIS, _FOLDER)
    other = [
        w for w in rest
        if not any(w in group for group in known) and not _OPEN.match(w) and not _FIND.match(w)
    ]  # fmt: skip
    a_file = bool(kinds or place or any(w in _FILE or w in _FILE_NAMES for w in rest))

    if len(names) == 1 and len(rest) == 1 and re.match(r"k+l", sound(rest[0])):
        return OpenApps(names)  # "Chrome cooler" is "Chrome kholo"
    if names and opening:
        return OpenApps(names, bool(other)) if len(other) <= 3 else None
    if not names and not opening and not finding and not wanting:
        if name := _sounds_like_opening(words, apps):
            return OpenApps((name,))
        return _answer_to_a_list(rest, numbers, other)
    if opening and not finding:
        if (numbers or this) and not other and not kinds and not place:
            return OpenFound(numbers[0] if numbers else 0)
        if place and not other and not kinds:
            return OpenFolder(place)
        if a_file and len(other) <= 4:
            return FindFiles(tuple(other), kinds, place, open=True)
        at_an_end = _OPEN.match(rest[0]) or any(_OPEN.match(w) for w in rest[-3:])
        if 0 < len(other) <= 2 and len(words) <= 6 and at_an_end:
            return FindFiles(tuple(other), open=True)
        return None
    if finding and len(other) <= 4:
        return FindFiles(tuple(other), kinds, place, unsure=not a_file) if a_file or other else None
    if wanting and a_file and len(other) <= 3 and len(words) <= 8:
        return FindFiles(tuple(other), kinds, place, unsure=True)
    return None


def app_phrases(text: str, keep_small: bool = False) -> list[str]:
    """What is to be opened, for a look in the Start menu: "calculator aur paint kholo"."""
    words = tidy(text).split()
    if words and words[-1] in {"na", "ना", "न"}:
        words.pop()
    if len(words) > 9 or _NOT_A_REQUEST.intersection(words) or _forbids(words):
        return []
    if not any(_OPEN.match(w) for w in words) or any(_FIND.match(w) for w in words):
        return []
    parts = re.split(r" (?:aur|and|और) ", " ".join(words))
    phrases = [
        " ".join(w for w in part.split() if (keep_small or w not in _SMALL) and not _OPEN.match(w))
        for part in parts
    ]
    return [p for p in phrases if p]


def means_files(phrase: str) -> bool:
    """"photo" and "downloads" are files and folders, unless an app has exactly that name."""
    return any(w in group for w in phrase.split() for group in (_KIND, _PLACE, _FILE_NAMES, _FILE))


def _forbids(words: list[str]) -> bool:
    """"na kholo" and "Chrome na kholo", but not "kholo na zara"."""
    return any(w in {"na", "ना"} and _OPEN.match(after) for w, after in zip(words, words[1:], strict=False))


def _take_apps(words: list[str], apps: Mapping[str, Sequence[str]]) -> tuple[tuple[str, ...], list[str]]:
    """Find app names of one, two or three words, also when they are spelled a little wrong."""
    found: list[str] = []
    rest: list[str] = []
    i = 0
    while i < len(words):
        for size in (3, 2, 1):
            part = words[i : i + size]
            if len(part) < size or any(_OPEN.match(w) or _FIND.match(w) for w in part):
                continue  # "WhatsApp khol" is not a name
            if name := _app(" ".join(part), apps):
                found += [name] if name not in found else []
                i += size
                break
        else:
            rest.append(words[i])
            i += 1
    return tuple(found), rest


def _app(spoken: str, apps: Mapping[str, Sequence[str]]) -> str | None:
    joined = spoken.replace(" ", "")
    if len(joined) < 4:
        return None
    for name, others in apps.items():
        for called in (name, *others):
            called = tidy(called).replace(" ", "")
            if joined == called or (len(called) >= 5 and alike(joined, called) >= 0.8):
                return name
            if "\u0900" <= joined[0] <= "\u097f" and len(sound(called)) >= 3 and sound(joined) == sound(called):
                return name
    return None


def _take_place(words: list[str]) -> tuple[str, list[str]]:
    for i, word in enumerate(words):
        place = _PLACE.get(word)
        if not place and len(key := sound(word)) >= 4:
            place = next((p for s, p in _PLACE_SOUNDS.items() if alike(key, s) >= 0.85), None)
        if place:
            return place, words[:i] + words[i + 1 :]
    return "", words


def _sounds_like_opening(words: list[str], apps: Mapping[str, Sequence[str]]) -> str | None:
    """The whole sentence was heard wrong: "Grumkohler" is "Chrome kholo"."""
    if len(words) > 5:
        return None
    heard = sound(" ".join(words))
    for name in _OFTEN_MISHEARD.intersection(apps):
        app = sound(name)
        for said in (app + "kl", app + "klt", "pm" + app, app + "pmkr"):
            if len(heard) >= 5 and heard[0] == said[0] and alike(heard, said) >= 0.88:
                return name
    return None


def _answer_to_a_list(rest: list[str], numbers: list[int], other: list[str]) -> Request | None:
    """Only "pehli wali" or "haan", after AARAV showed files."""
    if other or len(rest) > 4:
        return None
    if numbers:
        return OpenFound(numbers[0], unsure=True)
    if rest and all(w in _YES for w in rest):
        return OpenFound(0, unsure=True)
    return None
