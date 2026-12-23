"""Understands "awaaz kam karo", "brightness 70 karo" and "gaana roko", and does it."""

import re

from aarav.tools import windows_controls
from aarav.tools.sounds import tidy
from aarav.tools.spoken_time import NUMBER

STEP = 15  # percent, for "a little more" and "a little less"
DARKEST = 10  # below this the screen may look switched off


def _word(words: str) -> re.Pattern:
    return re.compile(rf"(?<!\S)(?:{words})(?!\S)")


_VOLUME = _word(r"a+wa+[jz]|a+va+[jz]|volume|sound|आवाज\S*|अवाज|आवास|वॉल्यूम|वॉल्युम|वोल्यूम|वाल्यूम|साउंड")
_BRIGHT = _word(r"brightness|bright|roshni|roshani|ब्राइटनेस|ब्राईटनेस|ब्राइटनैस|ब्राइट\S*|रोशनी|रौशनी")
_MEDIA = _word(r"ga+na|ga+ne|song|songs|music|video|गाना|गाने|म्यूजिक|संगीत|वीडियो|विडियो")
_UP = _word(r"badha\w*|bada do|barha\w*|zyada|jyada|tez|up|increase|raise|louder|brighter|more|बढा\S*|बड़ा\S*|बडा\S*|ज्यादा|तेज")
_DOWN = _word(r"kam|ghata\w*|dheem[aei]|dheere|halk[ai]|down|decrease|lower|reduce|less|कम|घटा\S*|धीमा|धीमी|धीमे|धीरे|हल्का|हल्की")
_MOST = _word(r"full|poor[aie]|puri|max|maximum|फुल|पूरा|पूरी")
_HALF = _word(r"aadh[aie]|half|आधा|आधी|आधे")
_OFF = _word(r"band|bandh|mute|off|बंद|बन्द|म्यूट")
_ON = _word(r"chalu|unmute|on|wapas|shuru|चालू|अनम्यूट|वापस|शुरू")
_PAUSE = _word(r"roko|rok|ruko|pause|stop|band|bandh|रोको|रोक|रुको|पॉज|बंद|बन्द|स्टॉप")
_PLAY = _word(r"chala\w*|play|resume|chalu|चलाओ|चला|चालू|प्ले")
_NEXT = _word(r"agla|agle|agli|next|अगला|अगले|नेक्स्ट")
_PREVIOUS = _word(r"pichhla|pichla|pichhle|previous|पिछला|पिछले")
# Talk about sound, not an order: "awaaz kam aa rahi hai", "teri awaaz achhi hai".
_TALK = _word(
    r"hai|hain|tha|thi|raha|rahi|mat|nahi|nahin|not|don|kaise|kyu\w*|why|how|teri|tumhari|aapki|suna\w*"
    r"|youtube|you|folder|file|khol\w*|यूट्यूब|फोल्डर|फाइल|खोल\S*"
    r"|है|हैं|था|थी|रहा|रही|मत|नहीं|कैसे|क्यों|तेरी|तुम्हारी|आपकी|सुना\S*"
)


_REPAIRS = [  # what speech recognition wrote -> what was said
    (re.compile(r"(?<!\S)[आअ][बव] ?[आा][सजश]़?(?!\S)"), "आवाज"),
    (re.compile(r"(?<!\S)ब्राइ\S*(?: न[िे]स)?"), "ब्राइटनेस"),
    (re.compile(r"(?<!\S)[वब][ॉुोा]?ल[्ि]यू?[मं](?!\S)"), "वॉल्यूम"),
    (re.compile(r"(?<!\S)तीज(?!\S)"), "तेज"),
    (re.compile(r"(?<!\S)(?:बरह|बढ|बड|बर्ह|बहाड)\S*"), "बढाओ"),
    (re.compile(r"(?<!\S)(?:बन्[दतध]|बंद|बंध)\S*"), "बंद"),
    (re.compile(r"(?<!\S)(?:सतर|सबतर)(?!\S)"), "सत्तर"),
    (re.compile(r"(?<!\S)गान(?!\S)"), "गाना"),
]


def understand(text: str) -> tuple[str, str | int] | None:
    """("volume", "up"), ("brightness", 70), ("media", "next") ... or None for other talk."""
    text = tidy(text)
    for pattern, right in _REPAIRS:
        text = pattern.sub(right, text)
    if len(text.split()) > 8 or _TALK.search(text):
        return None
    what = "volume" if _VOLUME.search(text) else "brightness" if _BRIGHT.search(text) else None
    if what:
        if (percent := _percent(text)) is not None:
            # "20 percent kam karo" is a step, "kam karke 20 karo" and "20 par karo" are a target
            if step := re.search(r"\d+(?: (?:percent|per cent|pratishat|परसेंट|प्रतिशत|फीसदी))? (\S+)", text):
                if _DOWN.fullmatch(step[1]):
                    return what, f"-{percent}"
                if _UP.fullmatch(step[1]):
                    return what, f"+{percent}"
            return what, percent
        for pattern, how in ((_MOST, 100), (_HALF, 50), (_UP, "up"), (_DOWN, "down")):
            if pattern.search(text):
                return what, how
        if what == "volume" and _OFF.search(text):
            return what, "off"
        if what == "volume" and _ON.search(text):
            return what, "on"
        return None
    if _MEDIA.search(text):
        for pattern, key in ((_NEXT, "next"), (_PREVIOUS, "previous"), (_PAUSE, "pause"), (_PLAY, "play")):
            if pattern.search(text):
                return "media", key
    return None


def _percent(text: str) -> int | None:
    for word in text.split():
        value = int(word) if word.isdecimal() else NUMBER.get(word)
        # "do" is "please" far more often than "two"
        if value is not None and word not in {"do", "दो", "no", "ek", "एक"} and value <= 100:
            return value
    return None


class Controls:
    def __init__(self, windows=windows_controls) -> None:
        self._windows = windows

    def answer(self, text: str, language: str) -> str | None:
        request = understand(text)
        if not request:
            return None
        pick = ("english", "hinglish", "hindi").index(language)
        what, how = request
        try:
            if what == "media":
                return self._media(how)[pick]
            return (self._volume(how) if what == "volume" else self._brightness(how))[pick]
        except OSError:
            return (
                "Windows did not let me change that.",
                "Windows ne ye badalne nahi diya.",
                "विंडोज़ ने ये बदलने नहीं दिया।",
            )[pick]

    def _volume(self, how: str | int) -> tuple[str, str, str]:
        if how == "off":
            self._windows.set_muted(True)
            return ("Sound is off.", "Awaaz band kar di.", "आवाज़ बंद कर दी।")
        now, _ = self._windows.volume()
        self._windows.set_muted(False)
        if how != "on":
            self._windows.set_volume(_target(now, how, 0))
        level, _ = self._windows.volume()  # what it really is now
        return (f"Volume is {level} percent.", f"Awaaz ab {level} percent hai.", f"आवाज़ अब {level} प्रतिशत है।")

    def _brightness(self, how: str | int) -> tuple[str, str, str]:
        target = _target(self._windows.brightness(), how, DARKEST)
        self._windows.set_brightness(target)
        return (
            f"Brightness set to {target} percent.",
            f"Brightness {target} percent kar di.",
            f"ब्राइटनेस {target} प्रतिशत कर दी।",
        )

    def _media(self, how: str) -> tuple[str, str, str]:
        # Windows has one key for play and pause and does not say whether something is playing.
        self._windows.press("play_pause" if how in ("pause", "play") else how)
        if how in ("pause", "play"):
            return ("I pressed play/pause.", "Play/pause button daba diya.", "प्ले-पॉज़ बटन दबा दिया।")
        if how == "next":
            return ("I pressed next.", "Agla wala button daba diya.", "अगला वाला बटन दबा दिया।")
        return ("I pressed previous.", "Pichhla wala button daba diya.", "पिछला वाला बटन दबा दिया।")

    def make_audible(self, least: int = 40) -> None:
        """For an alarm: a silent alarm is useless."""
        try:
            level, muted = self._windows.volume()
            if muted:
                self._windows.set_muted(False)
            if level < least:
                self._windows.set_volume(least)
        except OSError:
            pass


def _target(now: int, how: str | int, least: int) -> int:
    if isinstance(how, str) and how[0] in "+-":
        return max(least, min(100, now + int(how)))
    wanted = now + STEP if how == "up" else now - STEP if how == "down" else int(how)
    return max(least, min(100, wanted))
