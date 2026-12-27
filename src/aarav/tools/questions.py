"""Decides with fixed rules whether a question may be looked up online, and what kind it is."""

import re
from dataclasses import dataclass

from aarav.tools.sounds import tidy


@dataclass(frozen=True)
class Question:
    kind: str  # "fact", "news" or "weather"
    text: str
    about: str = ""  # the place, or the topic of the news
    tomorrow: bool = False
    strict: bool = False  # who, when, where, how many: never answered from the model's memory
    live: bool = False  # a price or a score of today


def _word(words: str) -> re.Pattern:
    return re.compile(rf"(?<!\S)(?:{words})(?!\S)")


# The model knows these itself, better than an encyclopedia explains them.
_CODING = _word(
    r"python|java|javascript|code|coding|program\w*|loops?|function|variable|html|css|sql|excel|formula|bug|error"
    r"|पाइथन|पायथन|कोड|कोडिंग|प्रोग्राम\S*|लूप|फंक्शन|एक्सेल"
)
_START = re.compile(  # "acha mujhe batao ki", "kya tum bata sakte ho", "aarav"
    r"^(?:(?:aarav|arav|acha|achha|suno|please|plz|to|ok|hey|can you|could you|tell me"
    # Only in "mujhe batao" and "mujhe ... ke baare mein": "mujhe neend kyun nahi aati" is personal
    r"|(?:mujhe|muje|hame|humko)(?= (?:(?:ye|yeh|zara) )?bata| .*(?:ba+re |samjha))"
    r"|(?:मुझे|हमें)(?= (?:(?:ये|यह|जरा) )?बता| .*(?:बारे |समझा))"
    r"|(?:kya )?(?:tum|aap) (?:mujhe )?bata sakte (?:ho|hain)|(?:ye|yeh|zara|ek baat)? ?bata(?:o|iye|na|do)|ki"
    r"|आरव|अच्छा|सुनो|प्लीज|तो|(?:क्या )?(?:तुम|आप) (?:मुझे )?बता सकते (?:हो|हैं)"
    r"|(?:ये|यह|जरा|एक बात)? ?बता(?:ओ|इए|ना|दो)|कि) )+"
)
# About the user or AARAV: never sent anywhere.
_PERSONAL = _word(
    r"i|i'm|my|mine|we|our|you|your|yours|main|mai|apna|apne|apni|mera|meri|mere|mujhe|mujhko|mujhse|maine|hum|hamara|hamari"
    r"|hamare|humne|tum|tumhara|tumhari|tumhare|tumhe|tumne|tu|tera|teri|tere|tujhe|aap|aapka|aapki|aapke|aapko|aapne"
    r"|muje|hame|humko|हमें|अपना|अपने|अपनी|मैं|मेरा|मेरी|मेरे|मुझे|मुझको|मुझसे|मैंने|हम|हमारा|हमारी|हमारे|हमने|तुम|तुम्हारा|तुम्हारी|तुम्हारे|तुम्हें|तुमने"
    r"|तू|तेरा|तेरी|तेरे|तुझे|आप|आपका|आपकी|आपके|आपको|आपने"
)
_PRIVATE = re.compile(r"\S@\S|\d[\d\s-]{5,}\d")
_SMALL_TALK = re.compile(
    r"(?<!\S)me$|kitn[aei] (?:pya|sund|ach|khoob|mast|cute|ajeeb)|कितन[ाेी] (?:प्या|सुं|अच|खूब|मस्त)"
    r"|kya (?:haal|hal|chal|hua|kar|bola|kaha|baat)|kais[ei] (?:ho|hai|hain)$|how are|what'?s up|kya scene"
    r"|क्या (?:हाल|चल|हुआ|कर|बोला|कहा|बात)|कैस[ेी] (?:हो|है|हैं)$|^(?:kya|kyu|kyun|kyon|kaise|kaun|क्या|क्यों|कैसे|कौन)$"
)
_STRICT = _word(
    r"kaun|kon|kaunsa|kaunsi|konsa|konsi|kab|kahan|kaha|kidhar|kitn[aei]|kis|kisne|kiske|kiska|kiski|kisko"
    r"|who|whose|when|where|which|how (?:many|much|old|tall|far|big|long|high)|capital|rajdhani"
    r"|कौन|कौनसा|कौनसी|कब|कहां|कहा|कितन[ाेी]|किस|किसने|किसके|किसका|किसकी|किसको|राजधानी"
)
_ASKS = _word(
    r"kya|kyu|kyun|kyon|kaise|what|what's|why|how|explain|define|meaning|matlab|(?:ke|k) b[ae]+re (?:me|mein|main)"
    r"|samjhao|about|क्या|क्यों|क्यूं|कैसे|मतलब|के बारे में|समझाओ"
)
_NEWS = _word(r"news|khabar\w*|headlines?|samachar|खबर\S*|समाचार|न्यूज|हेडलाइन\S*")
_LIVE = _word(r"score|bhav|daam|price|rate|स्कोर|भाव|दाम|रेट|कीमत")
_NOW = _word(r"aaj|abhi|today|now|latest|current|live|आज|अभी|ताजा")
_TELL = _word(r"bata\w*|kya|what|tell|बता\S*|क्या")
_WEATHER = _word(r"weather|mausam|temperature|tapman|taapman|barish|baarish|rain|forecast|मौसम|तापमान|बारिश|टेंपरेचर")
_TOMORROW = _word(r"kal|tomorrow|कल")
_FILLER = _word(  # what is left is the topic or the place
    r"aaj|abhi|kal|ki|ka|ke|k|mein|me|main|kya|kais[aei]|kitna|kitni|hai|hain|h|ho|hogi|hoga|raheg[ai]|rahi|raha|batao|bataiye|sunao|dikhao"
    r"|badi|bada|koi|taza|taaza|latest|today|today's|tomorrow|now|current|live|the|in|of|at|is|it|what|what's|whats|how|will|like"
    r"|about|tell|give|show|any|for|bare|baare|ko|se|kuch|do|nayi|naya|aur|chal|कैस[ाीे]|कितन[ाी]|आज|अभी|कल|की|का|के|में|मे"
    r"|क्या|है|हैं|हो|होगी|होगा|रहेगा|रहेगी|रही|रहा|बताओ|बताइए|सुनाओ|दिखाओ|बडी|बडा|कोई|ताजा|बारे|को|से|कुछ|दो|नई|नया|और|चल|सुना"
)


# "internet par search karo", "google karke batao", "search the web for"
_THE_WEB = r"(?:internet|inter net|net|google|gugal|web|online|इंटरनेट|इन्टरनेट|नेट|गूगल|गुगल|वेब|ऑनलाइन)"
_TO_SEARCH = (
    r"(?:search|serch|surch|dhoo?nd\w*|dhundh?\w*|khoj\w*|dekh(?:o|ke|kar|na|iye)|pata|find|look up"
    r"|सर्च|सरच|ढूं?ढ\S*|ढूंड\S*|खोज\S*|देख(?:ो|के|कर|ना|िए)|पता)"
)
_DOING = r"(?: (?:kar(?:o|ke|na|kar|iye|do)?|kijiye|laga(?:o|ke|kar)?|कर(?:ो|के|ना|िए|कर|दो)?|कीजिए|लगा(?:ओ|के|कर)))*"
_WITH_IT = r"(?: (?:se|par|pe|pr|per|me|mein|main|ka|ki|से|पर|पे|में|मे|का|की))?"
_ORDER = re.compile(
    rf"(?<!\S)(?:{_THE_WEB}{_WITH_IT} {_TO_SEARCH}{_DOING}|google (?:kar(?:o|ke|na|iye)|kijiye)|(?:गूगल|गुगल) कर(?:ो|के|ना|िए)"
    rf"|{_TO_SEARCH}{_DOING} {_THE_WEB}{_WITH_IT}|(?:search|find|look up) (?:on |in )?(?:the )?{_THE_WEB}(?: for)?"
    rf"|(?:search|सर्च) (?:karke|kar ke|करके|कर के))(?!\S)"
)
_AROUND = re.compile(  # words around the order that are not the topic
    r"^(?:(?:mujhe|muje|zara|jara|please|plz|aarav|arav|tum|aap|to|aur|ki|ke|for|bata\w*|मुझे|जरा|प्लीज|आरव|तुम|आप|तो|और|कि|बता\S*) )+"
    r"| (?:mujhe|please|bata(?:o|iye|na|do)|मुझे|बता(?:ओ|इए|ना|दो)|aur|और|ki|कि)$"
)


def search_topic(text: str) -> str | None:
    """What the owner orders to be searched on the internet. "" when he does not say what, None without an order."""
    plain = tidy(text)
    topic, orders = _ORDER.subn(" ", plain)
    if not orders or re.search(r"(?<!\S)(?:mat|nahin?|मत|नहीं)(?!\S)", _ORDER.split(plain)[-1][:12]):
        return None
    topic = " ".join(topic.split()) + " "
    while (shorter := _AROUND.sub("", topic).strip() + " ") != topic:
        topic = shorter
    return topic.strip()


def ordered_question(topic: str) -> Question | None:
    """The owner says himself that this may go online, so it is only checked for numbers and addresses."""
    if len(topic) > 200 or _PRIVATE.search(topic):
        return None
    usual = understand(topic)
    return usual if usual and usual.kind != "fact" else Question("fact", topic, strict=True)


def _rest(text: str, *patterns: re.Pattern) -> str:
    for pattern in (*patterns, _FILLER):
        text = pattern.sub(" ", text)
    return " ".join(text.split())


def understand(text: str) -> Question | None:
    if len(text) > 200 or _PRIVATE.search(text):
        return None
    plain = _START.sub("", tidy(text.replace("’", "'").replace("'s", "s")) + " ").strip()
    if not plain or _PERSONAL.search(plain) or _SMALL_TALK.search(plain) or _CODING.search(plain):
        return None
    if _WEATHER.search(plain) and (
        _NOW.search(plain) or _TOMORROW.search(plain) or _STRICT.search(plain)
        or re.search(r"kais|weather in|hogi|कैस|होगी", plain) or len(plain.split()) <= 3
    ):  # fmt: skip
        place = _rest(plain, _WEATHER)
        if len(place.split()) <= 3:
            return Question("weather", text, place, bool(_TOMORROW.search(plain)))
    if _NEWS.search(plain):
        return Question("news", text, _rest(plain, _NEWS))
    if _LIVE.search(plain) and (_NOW.search(plain) or _STRICT.search(plain) or _TELL.search(plain)):
        return Question("news", text, _rest(plain), live=True)
    if _STRICT.search(plain):
        return Question("fact", text, strict=True) if len(plain.split()) >= 3 else None
    if _ASKS.search(plain) and len(plain.split()) >= 2:
        return Question("fact", text)
    return None


def as_place(text: str) -> str:
    """The answer to "which city?": "Jaipur ka", or "" when it is something else."""
    place = _rest(tidy(text))
    return place if 0 < len(place.split()) <= 2 and not _PERSONAL.search(tidy(text)) else ""
