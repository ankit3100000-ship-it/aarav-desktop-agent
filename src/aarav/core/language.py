"""Guess the language of a message so the model replies in the same one."""

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_HINDI_ONLY = (
    "Reply only in simple everyday Hindi. Write every word in Devanagari (देवनागरी), "
    "with no English letters. जवाब सिर्फ़ देवनागरी में लिखिए।"
)
# Common Hinglish words that are not also ordinary English words.
_HINGLISH = set(
    "hai hain hoon hu ho tha thi kya kyu kyun kaise kaisa kaisi kab kahan kaun kisne kiska kiske kiski kisko kitna kitne kitni mujhe mera meri mere "
    "tum tumhe tera teri aap aapka aapki apna apni nahi nahin nhi haan yaar bhai karo karna karta "
    "karti raha rahi rahe gaya gayi aaj kal abhi bahut thoda accha achha acha theek thik batao bata "
    "koi sunao batayein samjhao samajh chahiye chahta chahti matlab lekin aur wala wali kuch sab ko ki ka ke se".split()
)


_HINGLISH_COMMAND = re.compile(
    r"\b(?:khol\w*|dh(?:oo|u)n?dh?\w*|khoj\w*|chala|karo|kar|mein|pehli|dusri|doosri|teesri|wali)\b"
)


def language_of(text: str, spoken: bool = False) -> str:
    """"hindi", "hinglish" or "english", for replies that are written in code."""
    hint = reply_hint(text, spoken) or ""
    if hint != _HINDI_ONLY and _HINGLISH_COMMAND.search(text.lower()):  # "Chrome kholo" is short
        return "hindi" if spoken else "hinglish"
    return "hindi" if hint == _HINDI_ONLY else "hinglish" if "Hinglish" in hint else "english"


def reply_hint(text: str, spoken: bool = False) -> str | None:
    """A short instruction for the model, or None when the text is too short to tell.

    spoken: the reply will be read aloud. The Hindi voice needs Devanagari, not Hinglish.
    """
    if _DEVANAGARI.search(text):
        return _HINDI_ONLY
    words = re.findall(r"[a-z]+", text.lower())
    if any(word in _HINGLISH for word in words):
        if spoken:
            return _HINDI_ONLY
        return "Reply only in natural Hinglish, in English letters."
    # Speech recognition writes Hindi in Devanagari, so spoken English letters mean English.
    if len(words) >= 3 or (spoken and words):
        return "Reply only in English, even if the notes are in Hindi."
    return None
