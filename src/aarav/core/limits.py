"""Spot requests for actions AARAV cannot do yet, so the model does not promise them.

Remove an entry when a real tool for it exists (Phase 5).
"""

import re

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


def limit_hint(text: str) -> str | None:
    if _REQUESTS.search(text.lower().strip()):
        return (
            "You have no tool for this and it will not happen. Start by saying you cannot do it, "
            "then say how the user can do it themselves. Do not promise it."
        )
    return None


# Promises in AARAV's own reply. A second check, for requests the first one missed.
_PROMISES = re.compile(
    "|".join(
        [
            r"\bi(?:'ll| will| can) (?:remind|wake|call|message|text|email|open|send|set)\b",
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
