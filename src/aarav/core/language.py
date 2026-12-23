"""Guess the language of a message so the model replies in the same one."""

import re

_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
# Common Hinglish words that are not also ordinary English words.
_HINGLISH = set(
    "hai hain hoon hu ho tha thi kya kyu kyun kaise kaisa kaisi kab kahan kaun mujhe mera meri mere "
    "tum tumhe tera teri aap aapka aapki apna apni nahi nahin nhi haan yaar bhai karo karna karta "
    "karti raha rahi rahe gaya gayi aaj kal abhi bahut thoda accha achha acha theek thik batao bata "
    "koi sunao batayein samjhao samajh chahiye chahta chahti matlab lekin aur wala wali kuch sab ko ki ka ke se".split()
)


def reply_hint(text: str, spoken: bool = False) -> str | None:
    """A short instruction for the model, or None when the text is too short to tell.

    spoken: the reply will be read aloud. The Hindi voice needs Devanagari, not Hinglish.
    """
    if _DEVANAGARI.search(text):
        return "Reply only in simple Hindi, in Devanagari."
    words = re.findall(r"[a-z]+", text.lower())
    if any(word in _HINGLISH for word in words):
        if spoken:
            return "Reply only in simple everyday Hindi, in Devanagari."
        return "Reply only in natural Hinglish, in English letters."
    if len(words) >= 3:
        return "Reply only in English, even if the notes are in Hindi."
    return None
