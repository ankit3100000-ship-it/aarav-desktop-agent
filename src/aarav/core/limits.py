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
            r"याद (?:दिला|करा)|(?:जगा|उठा) (?:देना|दो|दीजिए)|अलार्म.{0,15}(?:लगा|सेट)",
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
