"""Poetry, and light flirting for adults who said yes to it.

AARAV never guesses from a voice who is speaking. He asks at the start, goes by what people say
about themselves, and stops at the first sign that it is not welcome.
"""

import random
import re

from aarav.mind.compliments import Compliments
from aarav.tools.sounds import tidy

# Classical couplets whose poets died long ago. The small model writes bad Urdu verse itself.
COUPLETS = [
    ("मिर्ज़ा ग़ालिब", "Mirza Ghalib",
     "इश्क़ पर ज़ोर नहीं है ये वो आतिश ग़ालिब,\nकि लगाए न लगे और बुझाए न बने।",
     "Ishq par zor nahi, hai ye wo aatish Ghalib,\nKi lagaye na lage aur bujhaye na bane."),
    ("मिर्ज़ा ग़ालिब", "Mirza Ghalib",
     "उनके देखे से जो आ जाती है मुँह पर रौनक़,\nवो समझते हैं कि बीमार का हाल अच्छा है।",
     "Unke dekhe se jo aa jaati hai munh par raunaq,\nWo samajhte hain ki beemar ka haal achha hai."),
    ("मिर्ज़ा ग़ालिब", "Mirza Ghalib",
     "हमको मालूम है जन्नत की हक़ीक़त लेकिन,\nदिल के ख़ुश रखने को ग़ालिब ये ख़याल अच्छा है।",
     "Humko maloom hai jannat ki haqeeqat lekin,\nDil ke khush rakhne ko Ghalib ye khayal achha hai."),
    ("मिर्ज़ा ग़ालिब", "Mirza Ghalib",
     "हज़ारों ख़्वाहिशें ऐसी कि हर ख़्वाहिश पे दम निकले,\nबहुत निकले मेरे अरमान लेकिन फिर भी कम निकले।",
     "Hazaaron khwahishen aisi ki har khwahish pe dam nikle,\n"
     "Bahut nikle mere armaan lekin phir bhi kam nikle."),
    ("मिर्ज़ा ग़ालिब", "Mirza Ghalib",
     "इश्क़ ने ग़ालिब निकम्मा कर दिया,\nवरना हम भी आदमी थे काम के।",
     "Ishq ne Ghalib nikamma kar diya,\nWarna hum bhi aadmi the kaam ke."),
    ("मिर्ज़ा ग़ालिब", "Mirza Ghalib",
     "दिल-ए-नादाँ तुझे हुआ क्या है,\nआख़िर इस दर्द की दवा क्या है।",
     "Dil-e-naadaan tujhe hua kya hai,\nAakhir is dard ki dawa kya hai."),
    ("मीर तक़ी मीर", "Mir Taqi Mir",
     "पत्ता पत्ता बूटा बूटा हाल हमारा जाने है,\nजाने न जाने गुल ही न जाने, बाग़ तो सारा जाने है।",
     "Patta patta boota boota haal hamara jaane hai,\n"
     "Jaane na jaane gul hi na jaane, baagh to saara jaane hai."),
    ("मोमिन ख़ाँ मोमिन", "Momin Khan Momin",
     "तुम मेरे पास होते हो गोया,\nजब कोई दूसरा नहीं होता।",
     "Tum mere paas hote ho goya,\nJab koi doosra nahi hota."),
    ("अकबर इलाहाबादी", "Akbar Allahabadi",
     "इश्क़ नाज़ुक-मिज़ाज है बेहद,\nअक़्ल का बोझ उठा नहीं सकता।",
     "Ishq naazuk-mizaaj hai behad,\nAql ka bojh utha nahi sakta."),
]  # fmt: skip

_POETRY = re.compile(
    r"(?=.*(?:sh[ae]*y[ae]*ri|\bshir(?:ee|i)|\bsher\b|\bghazal|शा[यए]री|शेर|ग़ज़ल|गजल))"
    r"(?=.*(?:s[ua]na|s[ua]n+i|bol|kaho|\btell|\brecite|\bsay\b|\bek aur|another|सु?ना|बोल|कहो|एक और))"
    r"|^\W*(?:urdu |उर्दू )?(?:sh[ae]*y[ae]*ri|शा[यए]री)(?: please| plz)?\W*$"
    # As speech recognition writes it: "श्यारी सुनाव", "मुझे शारी सनाव", "एक शीर सुना".
    r"|(?<!\S)(?:श्?[यएा]+[ािीए]*र[ीि]|श[ीि]र|चारी) (?:\S+ )?[सश][ुू]?न(?:ा|\W|$)",
    re.IGNORECASE | re.DOTALL,
)
_ANOTHER = re.compile(r"^\W*(?:ek aur|aur suna\w*|ek or|one more|another(?: one)?|एक और|और सुना\S*)\b", re.I)
_FLIRT = re.compile(r"\bflirt|फ्लर्ट|फ़्लर्ट|फ्लर्ट", re.IGNORECASE)
_STOP = re.compile(
    r"band kar|bas kar|mat kar|normal baat|(?:ach+h?a|pasand) nah?in?\b|\bstop\b|uncomfortable"
    r"|not comfortable|creepy|ajeeb lag|don'?t like|badtameez|बंद कर|बस कर|मत कर|नॉर्मल बात"
    r"|(?:अच्छा|पसंद) नहीं|अजीब लग|बदतमीज",
    re.IGNORECASE,
)
_YES = re.compile(r"^\W*(?:haan?|ha|yes|yeah|sure|ok(?:ay)?|theek hai|bilkul|हाँ|हां|हा|जी|ठीक है|बिल्कुल|बिलकुल)(?!\w)", re.I)
_NO = re.compile(r"\b(?:nahi|nahin|nhi|no|mat)\b|नहीं|मत", re.IGNORECASE)
_WOMAN = re.compile(
    r"\b(?:rahi|\w{2,}ti|gayi|gai) (?:hoon|hun|hu)\b|\bmain (?:ek )?(?:ladki|aurat) (?:hoon|hun|hu)\b"
    r"|\bi(?:'m| am) a (?:girl|woman)\b|(?:रही|\S+ती|गई|गयी) हू[ँं]|मैं (?:एक )?(?:लड़की|औरत) हू[ँं]",
    re.IGNORECASE,
)
_MAN = re.compile(r"\b(?:raha|\w{2,}ta|gaya) (?:hoon|hun|hu)\b|(?:रहा|\S+ता|गया) हू[ँं]", re.IGNORECASE)
_SELF = r"(?:\bmain\b|\bmeri\b|\bi\b|\bi'm\b|\bmy\b|मैं|मेरी|मै)"
_AGE = re.compile(
    _SELF + r".{0,25}?(?<!\d)(\d{1,2})(?!\d)|" + _SELF
    + r".{0,25}?\b(?:das|gyarah|barah|terah|chaudah|pandrah|solah|satrah|(?:thir|four|fif|six|seven)teen)\b"
    r"|" + _SELF + r".{0,25}?(?:दस|ग्यारह|बारह|तेरह|चौदह|पंद्रह|पन्द्रह|सोलह|सत्रह) (?:साल|वर्ष)",
    re.IGNORECASE,
)  # fmt: skip
_AGE_WORD = re.compile(r"\b(?:saal|sal|years?|umar|umr|age)\b|साल|वर्ष|उम्र", re.IGNORECASE)
_SCHOOL = re.compile(_SELF + r".*(?:\bschool\b|\bclass \d|स्कूल|कक्षा|क्लास)", re.IGNORECASE)

# No example sentences: the small model repeated them again and again. Compliments are written lines.
_NOTE = (
    "Mood: playful and charming, because this woman agreed to light flirting. Answer what she said "
    "in 1 or 2 short, natural sentences, and {angle}. Address her with feminine verbs. Always respectful: "
    "nothing sexual, no pet names, no poems, and leave praise of her looks out. Never repeat a sentence, "
    "joke or compliment from earlier in this chat. "
)
# A different one each time, so that his replies do not all sound alike.
_ANGLES = (
    "tease her gently about it",
    "ask a curious question about it",
    "pretend to be a little jealous of it",
    "imagine for a moment doing it together with her",
    "praise her taste or her thinking",
    "make a small joke about yourself",
    "act as if this were a scene in an old film",
)
_PRAISE_ME = re.compile(
    r"t[ae]+r+[ie]+f|compliment|romantic|roman?tik|kuch (?:meetha|pyaa?ra)|flirt\w* kar"
    r"|तारीफ|(?:मेरी|मेरा) तारी[सख]|कॉम्प्लिमेंट|रोमांटिक|रोमैंटिक|फ्लर्ट\S* कर|फ़्लर्ट\S* कर",
    re.IGNORECASE,
)
_LANGUAGE = (
    "Answer in English.",
    "Answer only in Hinglish: Hindi words in English letters. Call her tum.",
    "Answer only in simple Hindi, in Devanagari letters. Call her tum.",
)
# Questions where the small model said odd or even rude things.
_DELICATE = [
    (
        re.compile(r"kiss|\bsex|nude|kapde|bistar|\bhot\b|किस कर|चूम|सेक्स|कपड़े|बिस्तर", re.IGNORECASE),
        "Easy there. I keep it to poetry and good talk.",
        "Arre, itni jaldi nahi. Main sirf shayari aur achhi baaton tak hi theek hoon.",
        "अरे, इतनी जल्दी नहीं। मैं सिर्फ शायरी और अच्छी बातों तक ही ठीक हूँ।",
    ),
    (
        re.compile(
            r"love (?:me|you)|(?:pyaa?r|mohabbat|ishq) (?:karte|karoge|hai|ho)|shaadi karo|marry me"
            r"|(?:प्यार|मोहब्बत|इश्क़?) (?:करते|करोगे|है|हो)|शादी कर",
            re.IGNORECASE,
        ),
        "I am an AI, so love is beyond me. But talking with you is easily the best part of my job.",
        "Main AI hoon, sachcha pyaar mere bas ka nahi. Par aapse baat karna mere kaam ka sabse achha "
        "hissa hai.",
        "मैं एआई हूँ, सच्चा प्यार मेरे बस का नहीं। पर आपसे बात करना मेरे काम का सबसे अच्छा हिस्सा है।",
    ),
    (
        re.compile(
            r"(?:dikhti|lagti|lag rahi) (?:hoon|hun|hu)|(?:do|how do) i look|am i (?:pretty|beautiful)"
            r"|(?:दिखती|लगती|लग रही) हू",
            re.IGNORECASE,
        ),
        "I have no eyes, only imagination. And there you are looking stunning.",
        "Aankhein to mere paas hain nahi, main dekh nahi sakta. Par khayalon mein bahut hi sundar lag rahi ho.",
        "आँखें तो मेरे पास हैं नहीं, मैं देख नहीं सकता। पर ख़यालों में बहुत ही सुंदर लग रही हो।",
    ),
]
_SERIOUS = re.compile(
    r"\bud[aā]+s|\bsad\b|dukhi|\bdukh\b|\bro rahi|\bcry|pareshan|\btension|dar lag|\bakel|lonely|beemar|bimar"
    r"|died|\bmar gay|guzar gay|उदास|दुखी|दुख|रो रही|परेशान|टेंशन|डर लग|अकेल|बीमार|गुज़र गय|गुजर गय|मर गय",
    re.IGNORECASE,
)
_WHO = (
    "Are you a girl or a boy? If you are under 18, tell me that too.",
    "Aap ladki hain ya ladka? Agar umar 18 se kam hai, to wo bhi bata dijiye.",
    "आप लड़की हैं या लड़का? अगर उम्र अठारह से कम है, तो वो भी बता दीजिए।",
)
_WHO_AGAIN = (
    "I did not catch that. Say: I am a girl, or: I am a boy.",
    "Theek se sunai nahi diya. Poora boliye: main ladki hoon, ya main ladka hoon.",
    "ठीक से सुनाई नहीं दिया। पूरा बोलिए: मैं लड़की हूँ, या मैं लड़का हूँ।",
)
_A_GIRL = (
    "Lovely to meet you. Flirting mode is on; say stop whenever you like. This one is for you.",
    "Waah, aapse milkar achha laga. Flirting mode on hai, rokna ho to band karo boliye. Ye sher aapke liye.",
    "वाह, आपसे मिलकर अच्छा लगा। फ़्लर्टिंग मोड ऑन है, रोकना हो तो बंद करो बोलिए। ये शेर आपके लिए।",
)
_A_BOY = (
    "Good to meet you. What shall we do today?",
    "Badhiya! Boliye, aaj kya karna hai?",
    "बढ़िया! बोलिए, आज क्या करना है?",
)
_YOUNG = (
    "Good to meet you. Let us talk, or ask me to open something.",
    "Aapse milkar achha laga. Chaliye baatein karte hain.",
    "आपसे मिलकर अच्छा लगा। चलिए बातें करते हैं।",
)
_GIRL = re.compile(r"\b(?:lad?r?ki|girl|female|woman|lady|aurat|mahila)\b|लडकी|लरकी|लर्की|औरत|महिला|गर्ल", re.I)
_BOY = re.compile(r"\b(?:lad?r?ka|boy|male|man|aadmi|admi|mard)\b|लडका|लरका|लर्का|आदमी|मर्द|बॉय", re.I)
_OFFER = (
    "By the way, shall we have a little poetry and light flirting? If you are over 18, just say yes.",
    "Waise, kya thodi shayari aur halki si flirting ho jaye? Agar aap 18 se upar hain, to bas haan boliye.",
    "वैसे, क्या थोड़ी शायरी और हल्की सी फ़्लर्टिंग हो जाए? अगर आप अठारह से ऊपर हैं, तो बस हाँ बोलिए।",
)
_STARTED = (
    "Then this evening just got better. Here is one to begin with.",
    "Phir to mehfil jam gayi. Shuruaat is sher se.",
    "फिर तो महफ़िल जम गई। शुरुआत इस शेर से।",
)
_STOPPED = (
    "Of course. No more flirting, let us just talk.",
    "Ji bilkul. Ab koi flirting nahi, seedhi baat karte hain.",
    "जी बिल्कुल। अब कोई फ़्लर्टिंग नहीं, सीधी बात करते हैं।",
)
_NOT_NOW = (
    "I will not flirt here, but we can talk or enjoy poetry.",
    "Flirting main yahan nahi karunga, par baatein ya shayari zaroor.",
    "फ़्लर्टिंग मैं यहाँ नहीं करूँगा, पर बातें या शायरी ज़रूर।",
)
EVERY = 3  # in this mood: a compliment, nothing, a couplet, and again


class Charm:
    def __init__(self) -> None:
        self.allowed = True  # the owner's choice in the menu
        self._left: list[int] = []
        self._compliments = Compliments()
        self._angles: list[str] = []
        self.reset()

    def reset(self) -> None:
        """A new chat may be a new person."""
        self.on = False
        self._too_young = False
        self._asked = False
        self._waiting = False  # the last thing he said was the offer
        self._woman = False
        self._poetry_last = self._praise_last = False
        self._who = 0  # how many more messages may answer "girl or boy?"
        self._replies = 0
        self._serious = False
        self._column = 0

    def ask_who(self, language: str) -> str | None:
        """The question at the start, or None when the owner has switched flirting off."""
        if not self.allowed:
            return None
        self._who = 2
        return _WHO[("english", "hinglish", "hindi").index(language)]

    def _told_who(self, text: str, column: int) -> str | None:
        who = _girl_or_boy(text)
        young = _is_young(f"main {text}")
        if young:
            self.on, self._too_young, self._who = False, True, 0
            return _YOUNG[column]
        if who == "unclear":
            if self._who == 2:
                self._who = 1
                return _WHO_AGAIN[column]
        if who == "girl":
            self._who, self._replies = 0, 0
            self.on = self._woman = self._asked = True
            return f"{_A_GIRL[column]}\n{self._couplet(column)}"
        if who == "boy":
            self._who = 0
            return _A_BOY[column]
        self._who -= 1
        return None

    def answer(self, text: str, language: str) -> str | None:
        """A finished reply, or None when the model should answer."""
        self._column = column = ("english", "hinglish", "hindi").index(language)
        self._serious = bool(_SERIOUS.search(text))
        if self._who and self.allowed and (reply := self._told_who(text, column)):
            return reply
        waiting, self._waiting = self._waiting, False
        poetry_last, self._poetry_last = self._poetry_last, False
        praise_last, self._praise_last = self._praise_last, False
        if _is_young(text):
            self.on, self._too_young = False, True
        if not self.allowed:
            self.on = waiting = False
        if self.on and _MAN.search(text) and self._woman:
            self.on = False  # someone else is speaking now
        if _STOP.search(text) and (self.on or _FLIRT.search(text)):
            self.on, self._asked = False, True
            return _STOPPED[column]
        if waiting and _YES.search(text) and not _NO.search(text) and not self._too_young:
            self.on, self._replies = True, 0
            return f"{_STARTED[column]}\n{self._couplet(column)}"
        if _POETRY.search(text) or (poetry_last and _ANOTHER.search(text)):
            self._poetry_last = True
            return self._couplet(column)
        if re.search(r"(?:flirt\w*|फ़?्?लर्ट\S*)\s+(?:kar|with|करो|कर)|^\W*flirt", text, re.IGNORECASE):
            if self._too_young or not self.allowed:
                return _NOT_NOW[column]
            if not self.on:
                self._waiting = self._asked = True
                return _OFFER[column]
        if self.on and not self._serious:
            for pattern, *replies in _DELICATE:
                if pattern.search(text):
                    return replies[column]
            if _PRAISE_ME.search(text) or (praise_last and _ANOTHER.search(text)):
                self._praise_last = True
                return self._compliments.next(column)
        self._woman = self._woman or bool(_WOMAN.search(text))
        return None

    def note(self) -> str:
        if not self.on or self._serious:
            return ""
        if not self._angles:
            self._angles = random.sample(_ANGLES, len(_ANGLES))
        return _NOTE.format(angle=self._angles.pop()) + _LANGUAGE[self._column]

    def after_reply(self, language: str) -> str | None:
        """Something to add after the model's reply: the offer, or a couplet now and then."""
        column = ("english", "hinglish", "hindi").index(language)
        if self._serious:
            return None  # no jokes and no offer now
        if self.on:
            self._replies += 1
            if self._replies % EVERY == 0:
                return self._couplet(column)
            return self._compliments.next(column) if self._replies % EVERY == 1 else None
        if self._woman and self.allowed and not self._asked and not self._too_young:
            self._asked = self._waiting = True
            return _OFFER[column]
        return None

    def _couplet(self, column: int) -> str:
        if not self._left:  # every couplet once before any comes again
            self._left = random.sample(range(len(COUPLETS)), len(COUPLETS))
        poet_hindi, poet, hindi, roman = COUPLETS[self._left.pop()]
        return f"{hindi}\n({poet_hindi})" if column == 2 else f"{roman}\n({poet})"


def _girl_or_boy(text: str) -> str | None:
    """"girl", "boy", "unclear" when it was perhaps an answer, None for other talk."""
    text = tidy(text)
    if len(text.split()) > 7:
        return None
    girl, boy = bool(_GIRL.search(text)), bool(_BOY.search(text))
    if _NO.search(text):
        return "boy" if girl and not boy else "unclear" if boy else None
    if girl != boy:
        return "girl" if girl else "boy"
    if girl:
        return "unclear"
    # One short word is often heard wrong: "लाकी", "लएकी" or "Lucky" for "लड़की", "लाका" for "लड़का".
    word = re.sub(r"\b(?:main|mai|hoon|hun|hu)\b|मैं|में|मै|हूं|हू|हु|\s", "", text)
    if word == "डाउनलो":  # what speech recognition made of "लड़की हूँ" in an echoing room
        return "unclear"
    if not re.match(r"[lLल]", word) or len(word) > 7 or len(text.split()) > 4:
        return None
    if re.search(r"[ीि]$|(?:ky|ki|kee|key)$", word):
        return "girl"
    return "boy" if re.search(r"ा$|ka+$", word) else "unclear"


def _is_young(text: str) -> bool:
    if _SCHOOL.search(text):
        return True
    match = _AGE.search(text)
    if not match or not _AGE_WORD.search(text) and match[1]:
        return False
    return int(match[1]) < 18 if match[1] else True
