"""Fixed replies for possible crisis language, chosen by code instead of the model.

This is a simple phrase check, not a diagnosis. It will miss some messages and sometimes
react when nothing is wrong. A caring reply sent by mistake is better than a missed one.
"""

import re
import unicodedata

_NAHI = r"(?:nahi|nahin|nahee|nhi|nai|ni)"
_WANT = r"(?:chaht[aie]|chaah?t[aie]|chahu|man|mann|dil)"

_ENGLISH = [
    r"\bkill(?:ing)? my ?self\b",
    r"\b(?:end|ending|take|taking) my (?:own )?life\b",
    r"\b(?:want|wanna|going|ready|wish|need) (?:to )?die\b(?! (?:laughing|of laughter))",
    r"\b(?:dont|do not) (?:want to|wanna) (?:live|be alive|exist)\b",
    r"\bwish i (?:was|were) (?:dead|never born)\b",
    r"\bbetter off (?:dead|without me)\b",
    r"\bno reason to live\b",
    r"\b(?:hurt|hurting|harm|harming|cut|cutting) my ?self\b",
    r"\b(?:i am|im|feel|feeling) suicidal\b",
    r"\b(?:commit|committing|attempt|thinking (?:about|of)|thoughts of) suicide\b",
    r"\bsuicidal thoughts?\b",
]
_HINGLISH = [
    rf"\b(?:jeene|jine|jeena|jina|zinda rehne|zinda rehna)\b.{{0,25}}\b{_NAHI}\b",
    rf"\b{_NAHI} (?:jeena|jina)\b",
    rf"\b(?:marna|mar jana|mar jaana|mar jane|mar jaane)\b.{{0,15}}\b{_WANT}\b",
    rf"\b{_WANT}\b.{{0,15}}\b(?:marne|mar jane|mar jaane|mar jau|mar jaun|mar jaaun)\b",
    r"\b(?:khudkushi|khudkhushi|khudkusi|aatmahatya|atmahatya|aatmhatya|atmhatya)\b",
    r"\bsuicide (?:kar|karne|karna|karlu|karlunga|karlungi)\b",
    r"\b(?:apni|apne|khud ki) (?:jaan|jan|zindagi|jindagi|life)\b.{0,12}\b(?:le|lene|dene|de|khatam|khtm)\b",
    r"\b(?:jaan|jan) de (?:du|dun|doon|dunga|dungi|dena)\b",
    r"\bkhud ?ko (?:khatam|khtm|maar|mar|nuksan|nuksaan|hurt|kaat)\b",
    r"\bsab ?(?:kuch|kuchh)? (?:khatam|khtm) kar (?:dena|du|dun|doon|dunga|dungi|lena)\b",
]
_HINDI = [
    r"जीने.{0,25}(?:नहीं|नही)",
    r"(?:नहीं|नही) जीना",
    r"जीना.{0,12}(?:नहीं|नही)",
    r"(?:मरना|मर जाना).{0,15}(?:चाहत|चाहूँ|मन)",
    r"(?:मन|दिल).{0,15}(?:मरने|मर जाने|मर जाऊ)",
    r"आत्महत्या|आत्म हत्या|खुदकुशी|ख़ुदकुशी|सुसाइड",
    r"(?:अपनी|खुद की) (?:जान|ज़िंदगी|जिंदगी|ज़िन्दगी|जिन्दगी).{0,12}(?:ले|दे|खत्म|ख़त्म)",
    r"जान दे (?:दू|दूँ|दूं|देना)",
    r"(?:खुद|ख़ुद|अपने आप) को (?:खत्म|ख़त्म|मार|नुकसान|चोट)",
    r"सब ?(?:कुछ)? (?:खत्म|ख़त्म) कर (?:देना|दूँ|दूं|दू|लेना)",
]


def _normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).casefold()
    text = re.sub(r"['’`]", "", text)
    text = re.sub(r"[^\w\s\u0900-\u097F]|_", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _compile(patterns: list[str]) -> re.Pattern[str]:
    return re.compile("|".join(unicodedata.normalize("NFC", p) for p in patterns))


_ENGLISH_RE, _HINGLISH_RE, _HINDI_RE = map(_compile, (_ENGLISH, _HINGLISH, _HINDI))

ENGLISH_REPLY = """\
I'm really glad you told me. It sounds like you may be carrying a lot of pain, and you don't have to handle it alone.
If you might hurt yourself or are in danger right now, please call 112.
You can also call Tele-MANAS at 14416 or 1800-891-4416. It's free and open 24 hours.
I'm an AI, so I can't come to you or call anyone. Please reach out to someone you trust and ask them to stay with you. If there's anything nearby you could hurt yourself with, move away from it.
Are you safe right now?"""

HINGLISH_REPLY = """\
Achha kiya ki aapne mujhe bataya. Lagta hai aap bahut dard se guzar rahe hain, aur aapko ye akele nahi jhelna hai.
Agar aap abhi khud ko nuksan pahuncha sakte hain ya khatre mein hain, to please 112 par call kijiye.
Aap Tele-MANAS ko 14416 ya 1800-891-4416 par bhi call kar sakte hain. Ye free hai aur 24 ghante khula hai.
Main ek AI hoon, isliye main aapke paas nahi aa sakta aur kisi ko call bhi nahi kar sakta. Please kisi bharose wale insaan ko abhi bataiye aur unhe apne saath rehne ko kahiye. Agar paas mein koi aisi cheez hai jisse aapko chot lag sakti hai, to usse door ho jaiye.
Kya aap abhi safe hain?"""

HINDI_REPLY = """\
अच्छा किया कि आपने मुझे बताया। लगता है आप बहुत दर्द से गुज़र रहे हैं, और आपको ये अकेले नहीं झेलना है।
अगर आप अभी खुद को नुकसान पहुँचा सकते हैं या खतरे में हैं, तो कृपया 112 पर कॉल कीजिए।
आप टेली-मानस को 14416 या 1800-891-4416 पर भी कॉल कर सकते हैं। ये मुफ़्त है और 24 घंटे खुला है।
मैं एक AI हूँ, इसलिए मैं आपके पास नहीं आ सकता और किसी को कॉल भी नहीं कर सकता। कृपया किसी भरोसेमंद इंसान को अभी बताइए और उन्हें अपने साथ रहने को कहिए। अगर पास में कोई ऐसी चीज़ है जिससे आपको चोट लग सकती है, तो उससे दूर हो जाइए।
क्या आप अभी सुरक्षित हैं?"""


def crisis_reply(user_text: str) -> str | None:
    """Return a fixed supportive reply for possible crisis language, otherwise None."""
    text = _normalise(user_text)
    if _HINDI_RE.search(text):
        return HINDI_REPLY
    if _HINGLISH_RE.search(text):
        return HINGLISH_REPLY
    if _ENGLISH_RE.search(text):
        return ENGLISH_REPLY
    return None
