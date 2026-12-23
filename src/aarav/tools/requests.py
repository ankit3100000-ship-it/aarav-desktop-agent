"""Understands requests such as "Chrome kholo" or "Downloads mein resume dhoondo".

Fixed rules, not the AI model, decide what is a request. Anything unclear is ordinary chat, so
nothing can be opened by a misunderstanding of the model.
"""

import difflib
import re
import unicodedata
from dataclasses import dataclass, field


@dataclass(frozen=True)
class OpenApps:
    names: tuple[str, ...]


@dataclass(frozen=True)
class FindFiles:
    words: tuple[str, ...]
    kinds: frozenset[str] = field(default_factory=frozenset)  # "pdf", "photo", ...
    folder: str = ""  # empty = every allowed folder


@dataclass(frozen=True)
class OpenFound:
    number: int  # 0 = "this one", -1 = the last one


@dataclass(frozen=True)
class WhatCanYouDo:
    pass


Request = OpenApps | FindFiles | OpenFound | WhatCanYouDo

_ABILITIES = re.compile(
    r"^(?:what (?:all )?can you do(?: for me| on my (?:laptop|computer|pc))?|what are your abilities"
    r"|(?:tum |aap )?(?:mere liye )?(?:kya |kya kya |kya kuch )kar (?:sakte|sakta) (?:ho|hain|hai)"
    r"|(?:तुम |आप )?(?:मेरे लिए )?(?:क्या |क्या क्या |क्या कुछ )कर (?:सकते|सकता) (?:हो|हैं|है))$"
)

_FILLER = re.compile(
    r"\b(?:please|plz|hey|hello|aarav|arav|zara|jara|bhai|yaar|kripya|mere liye|mujhe|for me)\b"
    r"|(?<!\S)(?:आरव|जरा|भाई|यार|कृपया|प्लीज|मेरे लिए|मुझे)(?!\S)"
)
_CANNOT_BE_A_REQUEST = re.compile(
    r"\b(?:mat|nahi|nahin|nhi|na|not|don t|dont|never|kaise|kyu|kyun|kab|how|why|when)\b"
    r"|(?<!\S)(?:मत|नहीं|ना|न|कैसे|क्यों|कब)(?!\S)"
)
_DO = (
    r"(?:o|na|iye|iyega| do| dena| dijiye| dijiyega| de| sakte ho| sakte hain| sakte hai| doge)?"
)
_DO_HINDI = r"(?: दो| देना| दीजिए| दीजिये| दे| सकते हो| सकते हैं| दोगे)"
_KAR = rf"(?:kar(?:o|na|iye| do| dena| dijiye| sakte ho| sakte hain)|कर(?:ो|ना|िए|{_DO_HINDI}))"
_OPEN_LAST = re.compile(
    rf"^(?:kya )?(?:tum |aap |क्या )?(?:तुम |आप )?(?P<what>.+?) (?:ko |को )?"
    rf"(?:khol{_DO}|chala (?:do|dena|dijiye)|(?:open|start|chalu|launch|ओपन|चालू|स्टार्ट) {_KAR}"
    rf"|खोल(?:ो|ना|िए|िये|{_DO_HINDI})?|चला (?:दो|देना|दीजिए))$"
)
_OPEN_FIRST = re.compile(
    r"^(?:(?:can|could|will|would) you )?(?:open|launch|start) (?:up )?(?:the |my )?(?P<what>.+)$"
)
_FIND_LAST = re.compile(
    rf"^(?:kya )?(?:tum |aap |क्या )?(?:तुम |आप )?(?P<what>.+?) (?:ko |को )?"
    rf"(?:dh(?:oo|u)n?dh?{_DO}|khoj{_DO}|(?:search|find|talash|सर्च|फाइंड) {_KAR}"
    rf"|ढ[ूु]ंढ(?:ो|ना|िए|िये|{_DO_HINDI})?|ढ[ूु]ंड(?:ो|ना|िए|{_DO_HINDI})|खोज(?:ो|ना|िए|{_DO_HINDI}))$"
)
_FIND_FIRST = re.compile(
    r"^(?:(?:can|could|will|would) you )?(?:find|search for|search|look for) (?P<what>.+)$"
)

_ORDINALS = {
    1: "1 one first 1st pehli pehla pahli pahla ek पहली पहला पहले तहली एक १",
    2: "2 two second 2nd doosri dusri doosra dusra do दूसरी दूसरा तुस्री तुस्ली दूसली दुसरी दो २",
    3: "3 three third 3rd teesri tisri teesra teen तीसरी तीसरा तीन ३",
    4: "4 four fourth 4th chauthi chothi chautha char चौथी चौथा चार ४",
    5: "5 five fifth 5th paanchvi panchvi paanchva paanch पांचवी पांचवीं पांचवा पांच ५",
    -1: "last aakhri akhri आखिरी आखरी",
    0: "ise isko ye yeh wo woh use usko it this that इसे इसी इसको ये यह वो वह उसे उसको",
}
_NUMBER = {word: number for number, words in _ORDINALS.items() for word in words.split()}
_NUMBER_NOISE = set("the number no wali wala one file document नंबर वाली वाला फाइल".split())

_KINDS = {
    "pdf": "pdf pdfs पीडीएफ",
    "photo": "photo photos image images picture pictures pic tasveer फोटो पोटो तस्वीर इमेज",
    "video": "video videos वीडियो विडियो",
    "word": "docx वर्ड",
    "excel": "excel xlsx एक्सेल",
    "music": "song songs gaana gaane mp3 गाना गाने",
}
_KIND = {word: kind for kind, words in _KINDS.items() for word in words.split()}
_FILE_WORDS = set("file files document documents फाइल फाइलें फाइले डॉक्यूमेंट".split())
_SMALL_WORDS = _FILE_WORDS | set(
    "meri mera mere apni apna apne ki ka ke ko koi wali wala wale naam name named called my the a an "
    "in from on inside of folder with all sab sabhi kya hai hain mein me main se aur and andar "
    "मेरी मेरा मेरे अपनी अपना की का के को कोई वाली वाला वाले नाम फोल्डर में मे से सब सभी और अंदर है".split()
)
# Places people name that may not be on the owner's list.
PLACES = {
    "Downloads": "downloads download डाउनलोड डाउनलोड्स डाउनलोडस",
    "Documents": "documents document डॉक्यूमेंट डॉक्यूमेंट्स डॉक्युमेंट्स डाक्यूमेंट्स दोक्यूमेंस दोक्युमन्स",
    "Desktop": "desktop डेस्कटॉप",
    "Pictures": "pictures gallery पिक्चर्स गैलरी",
    "Music": "music म्यूजिक",
    "Videos": "videos",
    "OneDrive": "onedrive",
}
_PLACE = {word: place for place, words in PLACES.items() for word in words.split()}
_HERE = r"(?:folder |फोल्डर )?(?:mein|me|main|mai|se|ke andar|में|मे|से|के अंदर)"
_FOLDER_BEFORE = re.compile(rf"(?:^|(?<=\s))(\S+) {_HERE}(?=\s|$)")
_FOLDER_AFTER = re.compile(r"\b(?:in|from|inside) (?:the |my )?(\w+)(?: folder)?$")


def tidy(text: str) -> str:
    """Lower case, one way of writing Hindi letters, and no punctuation."""
    text = unicodedata.normalize("NFKD", text.lower()).replace("\u093c", "").replace("ँ", "ं")
    text = "".join(c for c in text if c in "ंः" or unicodedata.category(c) != "Mn" or c > "\u08ff")
    text = re.sub(r"[^\w\s\u0900-\u0963]", " ", text)
    return " ".join(text.split())


def _repair_hearing(text: str) -> str:
    """Speech recognition often writes the short command words a little wrong."""
    text = re.sub(r"(?<!\S)ख[ुू]ल(?=[ोन ]|$)", "खोल", text)
    text = re.sub(r"खोल ड(?:ो|ेना)$", "खोल दो", text)
    text = re.sub(r"(?<!\S)[खक][ुू]ल्दो$", "खोल दो", text)
    return re.sub(r"(?<!\S)द[ूु](?:ं ?[तटडढद]|न|ल)[ोू]$", "ढूंढो", text)


def understand(text: str) -> Request | None:
    """The request in a message, or None for ordinary chat."""
    if len(text) > 120:
        return None
    text = tidy(text)
    if _ABILITIES.match(re.sub(r"^(?:hey |hello )?(?:aarav|आरव) ", "", text)):
        return WhatCanYouDo()
    if _CANNOT_BE_A_REQUEST.search(text):
        return None
    text = _repair_hearing(" ".join(_FILLER.sub(" ", text).split()))
    if match := _FIND_LAST.match(text) or _FIND_FIRST.match(text):
        return _find(match["what"])
    if match := _OPEN_LAST.match(text) or _OPEN_FIRST.match(text):
        return _open(match["what"])
    return None


def _open(what: str) -> Request | None:
    words = [word for word in what.split() if word not in _NUMBER_NOISE] or what.split()
    if len(words) == 1 and words[0] in _NUMBER:
        return OpenFound(_NUMBER[words[0]])
    names = [n.strip() for n in re.split(r" (?:aur|and|or|और) ", what)]
    names = [re.sub(r"(?: app| ऐप| एप)$", "", name) for name in names]
    if any(not name or len(name.split()) > 3 for name in names):
        return None
    return OpenApps(tuple(names))


def _find(what: str) -> Request | None:
    folder = ""
    for pattern in (_FOLDER_BEFORE, _FOLDER_AFTER):
        match = pattern.search(what)
        near = match and difflib.get_close_matches(match[1], _PLACE, 1, 0.75)
        if near:
            folder = _PLACE[near[0]]
            what = f"{what[: match.start()]} {what[match.end() :]}"
            break
    words = what.split()
    kinds = frozenset(_KIND[word] for word in words if word in _KIND)
    about_files = folder or kinds or any(word in _FILE_WORDS for word in words)
    if not about_files:  # "mere liye naukri dhoondo" is not about files
        return None
    names = tuple(w for w in words if w not in _KIND and w not in _SMALL_WORDS)
    return FindFiles(names, kinds, folder)
