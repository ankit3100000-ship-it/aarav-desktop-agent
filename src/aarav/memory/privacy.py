"""Rules for what must not go into ordinary memory."""

import re

from aarav.mind.safety import crisis_reply

_SECRET_WORD = re.compile(
    r"\b(?:password|passcode|passwd|otp|cvv|upi pin|atm pin|pin (?:number|code|is|hai)|"
    r"api key|secret key|private key|aadhaa?r|pan (?:card|number))\b|पासवर्ड|ओटीपी|आधार",
    re.IGNORECASE,
)
_LONG_NUMBER = re.compile(r"(?:\d[ -]?){11,18}\d")  # cards, Aadhaar, bank accounts
_MENTAL_HEALTH = re.compile(
    r"\b(?:depress\w*|anxiety|panic attacks?|bipolar|ptsd|ocd|trauma\w*|therap(?:y|ist)|"
    r"psychiatrist|psychologist|self harm|mental health|antidepressants?)\b|डिप्रेशन|अवसाद",
    re.IGNORECASE,
)


def reason_not_to_save(text: str) -> str | None:
    """Explain why a text cannot be saved, or None when it can."""
    if _SECRET_WORD.search(text) or _LONG_NUMBER.search(text):
        return "This looks like a password, PIN or ID/card number. AARAV never stores those."
    if crisis_reply(text) or _MENTAL_HEALTH.search(text):
        return (
            "This looks like private mental-health information. It needs separate, "
            "protected storage that AARAV does not have yet, so it was not saved."
        )
    return None
