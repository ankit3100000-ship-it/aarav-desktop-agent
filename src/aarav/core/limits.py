"""Spot requests AARAV cannot fulfil yet, so the model does not promise or invent them.

Requests that a tool understands (tools/requests.py) never get here.
"""

import re
from datetime import datetime

_REQUESTS = re.compile(
    "|".join(
        [
            r"\bremind me\b|\bset (?:an? |the )?(?:alarm|reminder|timer)\b|\bwake me\b",
            r"^(?:please |can you |could you )*(?:open|close|launch|delete|send|call|play|download|book)\b",
            r"\b(?:yaad|yad) (?:dila|dilana|dilaana|kara|karwa)",
            r"\b(?:jaga|utha) (?:dena|do|dijiye|dijiyega)\b",
            r"\b(?:alarm|reminder|timer)\b.{0,15}\b(?:laga|lga|set)\b",
            r"\b(?:khol|bhej|chala|hata|mita|dhoondh|dhundh) (?:do|dena|dijiye|de)\b",
            r"\b(?:delete|open|close|send|download|book|call|message|saaf|band) (?:kar|kr) (?:do|dena|dijiye|de)\b",
            # Speech recognition may write "याद दिला" as "यादिला", so spaces and letters are loose.
            r"या[दध]\s*(?:[दध]?िला|करा)|(?:जगा|उठा)\s*(?:देना|दो|दीजिए)|अलार्म.{0,15}(?:लगा|सेट)",
            r"(?:खोल|भेज|चला|हटा|मिटा) (?:दो|देना|दीजिए)|(?:डिलीट|साफ|बंद) कर (?:दो|देना|दीजिए)",
        ]
    )
)


# Facts that change daily. Without internet the model would make them up.
_LIVE_FACTS = re.compile(
    "|".join(
        [
            r"\b(?:weather|mausam|temperature|forecast)\b.{0,30}\b(?:today|now|tomorrow|kaisa|kaisi|kya|aaj|kal|like)\b",
            r"\b(?:today|now|tomorrow|aaj|kal|abhi|what|how)\b.{0,30}\b(?:weather|mausam|temperature|forecast)\b",
            r"\b(?:latest|breaking|today'?s|aaj ki|aaj ka|taza|taaza)\b.{0,20}\b(?:news|headlines?|khabar\w*|score)\b",
            r"\b(?:live|cricket|match|ipl)\b.{0,20}\bscore\b|\bwho won\b|\bmatch kaun jeeta\b",
            r"\b(?:price|rate|bhav|daam)\b.{0,25}\b(?:today|now|aaj|abhi)\b",
            r"\b(?:today|current|aaj|abhi)\b.{0,25}\b(?:price|rate|bhav|daam)\b",
            r"(?:आज|कल|अभी).{0,20}(?:मौसम|तापमान|भाव|दाम|रेट|स्कोर|खबर|ख़बर|समाचार|न्यूज़|न्यूज)",
            r"(?:मौसम|तापमान).{0,15}(?:कैसा|कैसी|क्या|कितना)|ताज़?ा (?:खबर|ख़बर|समाचार)|(?:मैच|क्रिकेट).{0,15}स्कोर",
        ]
    )
)
_CLOCK = re.compile(
    r"\bwhat(?:'s| is)? (?:the )?(?:time|date|day)\b|\b(?:time|date|tareekh|tarikh|din) (?:kya|kaun ?sa)\b"
    r"|\bkitne baje\b|\b(?:kya|kaun ?sa) (?:time|date|tareekh|tarikh|din)\b"
    r"|(?:कितने बजे|क्या (?:समय|टाइम|तारीख|दिन)|(?:समय|टाइम|तारीख|दिन) (?:क्या|कौन))"
)


_NEARLY_A_COMMAND = re.compile(
    r"(?=.*(?:\bopen\b|\bfind\b|khol|dh(?:oo|u)n?dh?|खोल|ढू))"
    r"(?=.*(?:chrome|whatsapp|\bfile|download|document|क्रोम|फ़ाइल|फाइल))"
)


def limit_hint(text: str, now: datetime | None = None) -> str | None:
    lowered = text.lower().replace("’", "'").strip()
    if _CLOCK.search(lowered):
        return f"The laptop clock says {now or datetime.now():%A, %d %B %Y, %I:%M %p}. Use only this."
    if _LIVE_FACTS.search(lowered):
        return (
            "You have no internet, so you do not know this. Say that you do not know it and "
            "suggest where the user can check. Do not describe, guess or invent any of it."
        )
    if _REQUESTS.search(lowered) and _NEARLY_A_COMMAND.search(lowered):
        return (
            "This was not understood as a command, so nothing was opened or searched. Say that, and "
            "tell the user to say it in short words, like 'Chrome kholo' or 'Downloads mein resume "
            "dhoondo'. Do not promise it."
        )
    if _REQUESTS.search(lowered):
        return (
            "You have no tool for this and it will not happen. Start by saying you cannot do it, "
            "then say how the user can do it themselves. Do not promise it."
        )
    return None


# Promises in AARAV's own reply. A second check, for requests the first one missed.
_PROMISES = re.compile(
    "|".join(
        [
            r"\bi(?:'ll| will| can) (?:remind|wake|call|message|text|email|open(?! approved)|send|set)\b",
            r"\bi(?:'ve| have) (?:set|sent|opened|scheduled|deleted)\b",
            r"\b(?:yaad|yad) dila(?:unga|oonga| dunga| doonga| deta hoon| sakta hoon)\b",
            r"\b(?:jaga|utha|khol|bhej|laga|set kar|delete kar) (?:dunga|doonga|deta hoon|diya hai)\b",
            r"याद\s*दिला\s*(?:ऊँगा|ऊंगा|दूँगा|दूंगा|देता हूँ|देता हूं|सकता हूँ|सकता हूं)",
            r"(?:जगा|उठा|खोल|भेज|लगा|सेट कर|डिलीट कर)\s*(?:ऊँगा|ऊंगा|दूँगा|दूंगा|देता हूँ|देता हूं|दिया है)",
        ]
    )
)


def promise_correction(reply: str) -> str | None:
    """A correction to add when a reply promises an action AARAV cannot perform."""
    if not _PROMISES.search(reply.lower().replace("’", "'")):
        return None
    if re.search(r"[\u0900-\u097F]", reply):
        return "माफ़ कीजिए, ये काम मैं अभी सच में नहीं कर सकता। कृपया इसे खुद कर लीजिए।"
    if re.search(r"\b(?:aap|main|hai|hoon|dunga|doonga)\b", reply.lower()):
        return "Maaf kijiye, ye kaam main abhi sach mein nahi kar sakta. Please ise khud kar lijiye."
    return "Sorry, I cannot actually do that yet. Please do it yourself."
