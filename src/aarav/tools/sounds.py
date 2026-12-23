"""Compares words by how they sound, because speech recognition often spells them wrong."""

import difflib
import re
import unicodedata

# English words that speech recognition writes in Hindi letters, as they appear in file names.
_ENGLISH = {
    "रिज्यूम": "resume", "रिज्यूमे": "resume", "रेज्यूमे": "resume", "रिजूमे": "resume",
    "रेज्युमे": "resume", "सीवी": "cv", "आधार": "aadhaar", "पैन": "pan", "कार्ड": "card",
    "बिल": "bill", "टिकट": "ticket", "रिपोर्ट": "report", "मार्कशीट": "marksheet",
    "सर्टिफिकेट": "certificate", "इनवॉइस": "invoice", "स्टेटमेंट": "statement",
    "प्रोजेक्ट": "project", "लेटर": "letter", "फॉर्म": "form", "नोट्स": "notes",
}  # fmt: skip
_VOWELS = dict(zip(
    "अआइईउऊएऐओऔऑािीुूेैोौॉृंः",
    "a a i i u u e ai o au o a i i u u e ai o au o ri n h".split(), strict=True,
))  # fmt: skip
_CONSONANTS = dict(zip(
    "कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह",
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split(),
    strict=True,
))  # fmt: skip


def tidy(text: str) -> str:
    """Lower case, one way of writing Hindi letters, and no punctuation."""
    text = unicodedata.normalize("NFKD", text.lower()).replace("\u093c", "").replace("ँ", "ं")
    text = "".join(c for c in text if unicodedata.category(c) != "Mn" or c > "\u08ff")
    text = re.sub(r"[^\w\s\u0900-\u0963]", " ", text)
    return " ".join(text.split())


_ENGLISH = {tidy(hindi): english for hindi, english in _ENGLISH.items()}


def latin(word: str) -> str:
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


# Letters in one group are often heard as each other.
_GROUPS = {"k": "कखगघ", "t": "टठडढतथदध", "p": "पफबभव", "s": "चछजझशषस", "m": "मनणङञं", "l": "ल", "r": "र"}
_GROUPS_LATIN = {"k": "kgqcx", "t": "td", "p": "pbfvw", "s": "sjz", "m": "mn", "l": "l", "r": "r"}
_SOUND = {letter: key for key, letters in _GROUPS.items() for letter in letters}
_SOUND |= {letter: key for key, letters in _GROUPS_LATIN.items() for letter in letters}


def sound(text: str) -> str:
    """The skeleton of consonants: "क्रोम", "chrome" and "ग्रुम" all give "krm"."""
    result = ""
    for letter in tidy(text):
        key = _SOUND.get(letter, "")
        if key and not result.endswith(key):
            result += key
    return result


def alike(first: str, second: str) -> float:
    """From 0 to 1. For sounds or for spellings."""
    return difflib.SequenceMatcher(None, first, second).ratio()
