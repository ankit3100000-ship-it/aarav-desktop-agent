"""Careful listening for hard moments. Not therapy, and never a diagnosis.

The model only listens and asks. The small exercises are written here, from widely used methods, so
that the small model cannot invent advice. AARAV learns one thing only: how often each exercise
helped. What was said is never written to disk.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from aarav.tools.sounds import tidy


@dataclass(frozen=True)
class Exercise:
    english: str
    hinglish: str
    hindi: str


EXERCISES = {
    "breathing": Exercise(
        "Let us breathe slowly. In through the nose for 4 counts, out through the mouth for 6. "
        "The longer breath out calms the body. Do it five times, then come back to me.",
        "Chaliye dheere saans lete hain. Naak se 4 ginti tak andar, munh se 6 ginti tak bahar. Lambi "
        "saans chhodne se shareer shaant hota hai. Paanch baar kijiye, phir mujhe bataiye.",
        "चलिए धीरे साँस लेते हैं। नाक से चार गिनती तक अंदर, मुँह से छह गिनती तक बाहर। लंबी साँस छोड़ने से शरीर "
        "शांत होता है। पाँच बार कीजिए, फिर मुझे बताइए।",
    ),
    "senses": Exercise(
        "Look around you. Name 5 things you see, 4 you can touch, 3 you hear, 2 you smell and 1 you "
        "taste. It brings the mind back from worries to this moment.",
        "Aas-paas dekhiye. 5 cheezein jo dikh rahi hain, 4 jo chhoo sakte hain, 3 aawazein, 2 khushbu "
        "aur 1 swaad pehchaniye. Isse mann chinta se nikal kar abhi ke pal mein aata hai.",
        "आसपास देखिए। पाँच चीज़ें जो दिख रही हैं, चार जो छू सकते हैं, तीन आवाज़ें, दो ख़ुशबू और एक स्वाद "
        "पहचानिए। इससे मन चिंता से निकलकर अभी के पल में आता है।",
    ),
    "small_step": Exercise(
        "Pick one very small thing you can do in 5 minutes: a short walk, a bath, or tidying one "
        "corner. Mood often follows action, not the other way round. Which one will you pick?",
        "Ek bahut chhota kaam chuniye jo 5 minute mein ho jaye: thoda tehelna, nahana, ya ek kona saaf "
        "karna. Aksar mann kaam ke baad badalta hai, pehle nahi. Aap kaunsa chunenge?",
        "एक बहुत छोटा काम चुनिए जो पाँच मिनट में हो जाए: थोड़ा टहलना, नहाना, या एक कोना साफ़ करना। अक्सर मन "
        "काम के बाद बदलता है, पहले नहीं। आप कौन सा चुनेंगे?",
    ),
    "write_worry": Exercise(
        "Write the worry down in one line. Under it write: what is in my hands, and what is not. Then "
        "do only the first small thing that is in your hands.",
        "Chinta ko ek line mein kaagaz par likhiye. Uske neeche do hisse: kya mere haath mein hai, aur "
        "kya nahi. Phir sirf wo pehla chhota kaam kijiye jo aapke haath mein hai.",
        "चिंता को एक लाइन में काग़ज़ पर लिखिए। उसके नीचे दो हिस्से: क्या मेरे हाथ में है, और क्या नहीं। फिर सिर्फ "
        "वो पहला छोटा काम कीजिए जो आपके हाथ में है।",
    ),
    "friend": Exercise(
        "Imagine your best friend said this about themselves. What would you tell them? Now say the "
        "same words to yourself. We are often harder on ourselves than on anyone else.",
        "Sochiye aapka sabse achha dost apne baare mein yahi baat kehta. Aap use kya kehte? Ab wahi baat "
        "khud se kahiye. Hum aksar khud par sabse zyada sakht hote hain.",
        "सोचिए आपका सबसे अच्छा दोस्त अपने बारे में यही बात कहता। आप उसे क्या कहते? अब वही बात खुद से कहिए। हम "
        "अक्सर खुद पर सबसे ज़्यादा सख़्त होते हैं।",
    ),
    "pause": Exercise(
        "Before you answer anyone, take ten minutes away from it: walk, or drink some water. Then say "
        "it this way: when this happened, I felt hurt, and I would like this instead.",
        "Kisi ko jawab dene se pehle das minute door ho jaiye: tehel lijiye ya paani pijiye. Phir baat "
        "aise kahiye: jab aisa hua to mujhe bura laga, aur main ye chahta ya chahti hoon.",
        "किसी को जवाब देने से पहले दस मिनट दूर हो जाइए: टहल लीजिए या पानी पीजिए। फिर बात ऐसे कहिए: जब ऐसा हुआ "
        "तो मुझे बुरा लगा, और मैं ये चाहता या चाहती हूँ।",
    ),
    "reach_out": Exercise(
        "Think of one person you feel at ease with. Send just one line: I was thinking of you, do you "
        "have time to talk? It need not be a big conversation.",
        "Ek aise insaan ko yaad kijiye jiske saath aap sahaj rehte hain. Bas ek line bhejiye: tumhari "
        "yaad aayi, baat karne ka time hai? Badi baat karna zaroori nahi.",
        "एक ऐसे इंसान को याद कीजिए जिसके साथ आप सहज रहते हैं। बस एक लाइन भेजिए: तुम्हारी याद आई, बात करने का "
        "टाइम है? बड़ी बात करना ज़रूरी नहीं।",
    ),
    "remember": Exercise(
        "Grief has no timetable. If you like, tell me one good memory, or write them a short letter "
        "with what stayed unsaid. You do not have to be strong right now.",
        "Gham ka koi time-table nahi hota. Mann ho to unki ek achhi yaad mujhe bataiye, ya unke naam ek "
        "chhoti chitthi likhiye jisme ankahi baat ho. Abhi mazboot banna zaroori nahi.",
        "ग़म का कोई टाइम-टेबल नहीं होता। मन हो तो उनकी एक अच्छी याद मुझे बताइए, या उनके नाम एक छोटी चिट्ठी "
        "लिखिए जिसमें अनकही बात हो। अभी मज़बूत बनना ज़रूरी नहीं।",
    ),
    "sleep": Exercise(
        "If sleep does not come in about 20 minutes, get up and do something quiet in dim light, then "
        "go back when sleepy. Keep the phone away, and wake up at the same time every day.",
        "Agar kareeb 20 minute mein neend na aaye, to uth kar dheemi roshni mein kuch shaant kaam "
        "kijiye, aur neend aane par hi letiye. Phone door rakhiye aur roz ek hi time par uthiye.",
        "अगर क़रीब बीस मिनट में नींद न आए, तो उठकर धीमी रोशनी में कुछ शांत काम कीजिए, और नींद आने पर ही लेटिए। "
        "फ़ोन दूर रखिए और रोज़ एक ही टाइम पर उठिए।",
    ),
}

# What people say -> how to listen, and which exercises fit. The first match counts.
_TOPICS = [
    ("grief", r"guzar ga|mar ga(?:ya|yi|ye)|nahi rah[aei]|passed away|\bdied|गुजर ग|मर ग|नहीं रहे|देहांत",
     "They lost someone. Do not cheer them up or explain. Name the loss gently.",
     ("remember", "reach_out")),
    ("panic", r"ghabra|panic|anxi|dar lag|bechain|\bchinta|घबरा|पैनिक|डर लग|बेचैन|चिंता",
     "They are anxious. Speak calmly in short sentences. Do not say there is nothing to fear.",
     ("breathing", "senses", "write_worry")),
    ("sleep", r"neend nah|neend nhi|can t sleep|insomnia|नींद नहीं",
     "They cannot sleep. Ask what goes through their mind at night.",
     ("sleep", "breathing", "write_worry")),
    ("breakup", r"break ?up|chhod (?:diya|kar)|chhor diya|dhokha|dil toot|ब्रेकअप|छोड दिया|छोडकर|धोखा|दिल टूट",
     "Someone left or hurt them. Do not blame either side. The pain is real and allowed.",
     ("reach_out", "small_step", "friend")),
    ("anger", r"gussa|angry|jhagd|\bladai|fight with|गुस्सा|झगड|लडाई",
     "They are angry or had a fight. Accept the feeling without judging anyone.",
     ("pause", "breathing")),
    ("stress", r"stress|tension|pressure|exam ka|pareshan|overwhelm|thak ga(?:ya|yi) hoon sab|टेंशन|स्ट्रेस|प्रेशर|परेशान|तनाव",
     "They are under pressure. Ask which one thing weighs most.",
     ("write_worry", "breathing", "small_step")),
    ("lonely", r"\bakel(?:a|i|e|apan) (?:lag|mehsoos|feel|pad|hoon|hu)|akelapan|feel(?:ing)? alone|lonely|koi nahi hai mera|mera koi nahi|अकेला लग|अकेली लग|अकेला महसूस|अकेली महसूस|अकेलापन|अकेला हूं|अकेली हूं|मेरा कोई नहीं",
     "They feel alone. Do not say that others have it worse. Show interest in their day.",
     ("reach_out", "small_step")),
    ("worth", r"main (?:kisi kaam ka|bekaar|fail|nakam)|useless|worthless|i am a failure|confidence|kuch nahi kar sakt|किसी काम का नहीं|बेकार हूं|फेल हो|कॉन्फिडेंस",
     "They judge themselves harshly. Do not argue with the facts. Ask what happened.",
     ("friend", "small_step")),
    ("sad", r"udaas|udas|\bsad\b|dukhi|\bdukh\b|\brona|\bro rah|\bcry|low feel|feeling low|mann nahi lag|bura lag rah|उदास|दुखी|दुख|रोना|रो रह|मन नहीं लग|बुरा लग रह",
     "They are sad. Do not cheer them up quickly. Stay with the feeling.",
     ("small_step", "friend", "reach_out")),
]  # fmt: skip
_TOPICS = [(name, re.compile(pattern), how, ways) for name, pattern, how, ways in _TOPICS]
# The first answer is written here: it matters most, and the small model often gets it wrong.
_OPENINGS = {
    "grief": ("I am so sorry. Losing someone leaves an empty place that words cannot fill. Would you like to tell me about them?",
              "Mujhe bahut afsos hai. Kisi apne ke jaane se jo khaali jagah banti hai, use shabd nahi bhar sakte. Unke baare mein kuch batana chahenge?",
              "मुझे बहुत अफ़सोस है। किसी अपने के जाने से जो ख़ाली जगह बनती है, उसे शब्द नहीं भर सकते। उनके बारे में कुछ बताना चाहेंगे?"),
    "panic": ("That sounds frightening, and your body is on high alert. I am here, there is no hurry. What is worrying you most right now?",
              "Aisi ghabrahat sach mein bhaari lagti hai. Main yahin hoon, koi jaldi nahi. Abhi sabse zyada kis baat ki fikr hai?",
              "ऐसी घबराहट सच में भारी लगती है। मैं यहीं हूँ, कोई जल्दी नहीं। अभी सबसे ज़्यादा किस बात की फ़िक्र है?"),
    "sleep": ("Lying awake is exhausting, and the night makes everything feel bigger. What goes through your mind when you lie down?",
              "Neend na aana bahut thaka deta hai, aur raat mein har baat badi lagti hai. Letne par mann mein kya chalta hai?",
              "नींद न आना बहुत थका देता है, और रात में हर बात बड़ी लगती है। लेटने पर मन में क्या चलता है?"),
    "breakup": ("That hurts, because it mattered to you. You do not have to be fine quickly. What hurts the most right now?",
                "Ye dard hona banta hai, kyunki wo rishta aapke liye maayne rakhta tha. Jaldi theek hona zaroori nahi. Abhi sabse zyada kya chubh raha hai?",
                "ये दर्द होना बनता है, क्योंकि वो रिश्ता आपके लिए मायने रखता था। जल्दी ठीक होना ज़रूरी नहीं। अभी सबसे ज़्यादा क्या चुभ रहा है?"),
    "anger": ("Anger often shows that something important to you was hurt. I am listening. What happened?",
              "Gussa aksar tab aata hai jab koi zaroori baat dukhti hai. Main sun raha hoon. Hua kya tha?",
              "ग़ुस्सा अक्सर तब आता है जब कोई ज़रूरी बात दुखती है। मैं सुन रहा हूँ। हुआ क्या था?"),
    "stress": ("That is a lot to carry at once, no wonder it feels heavy. Which one thing weighs on you the most?",
               "Itna bojh ek saath ho to pareshan hona samajh mein aata hai. Inme se sabse bhaari kaunsi ek baat lag rahi hai?",
               "इतना बोझ एक साथ हो तो परेशान होना समझ में आता है। इनमें से सबसे भारी कौन सी एक बात लग रही है?"),
    "lonely": ("Feeling alone hurts, and it is good that you said it. When does it feel strongest?",
               "Akelapan sach mein chubhta hai, achha kiya jo aapne keh diya. Ye sabse zyada kab mehsoos hota hai?",
               "अकेलापन सच में चुभता है, अच्छा किया जो आपने कह दिया। ये सबसे ज़्यादा कब महसूस होता है?"),
    "worth": ("That is a hard thing to feel about yourself. One bad stretch is not the whole of you. What happened that made you feel this way?",
              "Apne baare mein aisa lagna bahut bhaari hota hai. Ek bura waqt aapki poori pehchaan nahi hai. Aisa kya hua ki ye lagne laga?",
              "अपने बारे में ऐसा लगना बहुत भारी होता है। एक बुरा वक़्त आपकी पूरी पहचान नहीं है। ऐसा क्या हुआ कि ये लगने लगा?"),
    "sad": ("I hear you. You do not have to hide it or be cheerful here. Did something happen, or has it been building up slowly?",
            "Main sun raha hoon. Yahan khush dikhne ki zaroorat nahi. Kuch hua hai, ya ye dheere dheere jama ho raha tha?",
            "मैं सुन रहा हूँ। यहाँ ख़ुश दिखने की ज़रूरत नहीं। कुछ हुआ है, या ये धीरे-धीरे जमा हो रहा था?"),
}  # fmt: skip
# "mera dost udaas hai", "chinta mat karo", "are you sad?": the written opening would not fit.
_NOT_ME = re.compile(
    r"(?<!\S)(?:mat|don t|not|dost|friend|bhai|behen|sister|brother|usk[aeio]|usne|unk[aeio]|he|she|they|tum|tumhe"
    r"|aap|aapko|you|movie|film|gaana|मत|दोस्त|भाई|बहन|उसका|उसकी|उसके|उसको|उसने|वो|तुम|तुम्हें|आप|आपको|फिल्म)(?!\S)"
)
_NAHI = r"(?:nahin?|nhi|नहीं|नही)"
_AM = r"(?:hoon|hun|hu|hai|हूं|हू|है|raha|rahi|रहा|रही)"
_FEELING = (
    r"(?:dukhi|dukh|udaa?s|pareshaa?n|sad|tension|stress|gussa|akel[aie]|chinta|lonely|angry|worried"
    r"|दुखी|दुख|उदास|परेशान|टेंशन|स्ट्रेस|गुस्सा|अकेला|अकेली|चिंता)"
)
# "main dukhi nahi hoon", "no tension", "I am not sad": the feeling is denied.
_DENIED = re.compile(
    rf"(?<!\S){_FEELING} (?:(?:to|ab|bilkul|तो|अब|बिल्कुल) )?{_NAHI}(?= {_AM}(?!\S)|$)"
    rf"|(?<!\S)(?:not|no|no longer)(?: (?:so|very|really|at all))? {_FEELING}(?!\S)"
)
# Speech recognition often writes कुश or खूश for खुश.
_GLAD_WORD = r"(?:khush|happy|मस्त|mast|[खक][ुू][शष]|खुशी|khushi)"
_HAPPY = re.compile(
    rf"(?<!\S){_GLAD_WORD}(?!\S)|(?<!\S)(?:theek|thik|ठीक|better|behtar|बेहतर|achha|acha|अच्छा) (?:lag |लग |feel )?{_AM}(?!\S)"
)
_UNHAPPY = re.compile(rf"(?<!\S){_GLAD_WORD} {_NAHI}|(?<!\S)not happy|unhappy|na ?khush|नाखुश")
_NOW_HAPPY = (
    "That is lovely to hear! What made the difference?",
    "Arre waah, ye sunkar bahut achha laga! Kis baat se khushi mili?",
    "अरे वाह, ये सुनकर बहुत अच्छा लगा! किस बात से ख़ुशी मिली?",
)
_ABOUT_OTHERS = re.compile(r"\b(?:what is|kya hota|kya hoti|kise kehte|meaning of)\b|क्या होता|क्या होती|किसे कहते")
_LONG = re.compile(
    r"(?:hafte|hafton|mahine|mahino|weeks?|months?|kai din|saal) (?:se|for)|for (?:\w+ )?(?:weeks|months|years)"
    r"|(?:हफ्ते|हफ्तों|महीने|महीनों|कई दिन|साल|सालों) से"
)
_YES = re.compile(r"^(?:haan?|ha|yes|yeah|sure|ok|okay|ji|theek hai|bilkul|batao|bataiye|try|हां|हा|जी|ठीक है|बिल्कुल|बिलकुल|बताओ|बताइए)(?!\S)")
_BETTER = re.compile(r"(?<!\S)(?:halka|behtar|better|achha|accha|acha|thoda|helped|हल्का|बेहतर|अच्छा|थोडा|आराम)(?!\S)")
_NO = re.compile(r"(?<!\S)(?:nahi|nahin|nhi|no|not|mat|नहीं|मत|ना)(?!\S)")

# No example sentences here: the small model copied them word for word.
_LISTEN = (
    "This is a hard moment for the person. {how} {language} Reply in at most 2 short, simple sentences. "
    "First show that you understood their last message, keeping straight who did what. Then ask one "
    "gentle question about exactly that message. Use only facts that they told you. No advice, no lists, no "
    "jokes, no 'everything will be fine', never name an illness."
)
_LANGUAGE = (
    "Answer in English.",
    "Answer only in Hinglish: Hindi words in English letters, no English sentences.",
    "Answer only in simple Hindi, in Devanagari letters.",
)
_OFFER = (
    "Shall we try something small that often helps? Just say yes, or keep talking. I do not save this talk.",
    "Ek chhoti si cheez aazmayein jo aksar kaam aati hai? Haan boliye, ya bas apni baat kehte rahiye. Ye "
    "baatein main kahin save nahi karta.",
    "एक छोटी सी चीज़ आज़माएँ जो अक्सर काम आती है? हाँ बोलिए, या बस अपनी बात कहते रहिए। ये बातें मैं कहीं सेव "
    "नहीं करता।",
)
_DID_IT_HELP = (
    "Afterwards tell me: did it feel a little lighter?",
    "Karne ke baad bataiyega: thoda halka laga?",
    "करने के बाद बताइएगा: थोड़ा हल्का लगा?",
)
_GLAD = (
    "I am glad. You did that yourself. I am here if you want to go on talking.",
    "Achha laga sunkar. Ye aapne khud kiya hai. Aur baat karni ho to main yahin hoon.",
    "अच्छा लगा सुनकर। ये आपने खुद किया है। और बात करनी हो तो मैं यहीं हूँ।",
)
_NOT_YET = (
    "That is all right, not everything suits everyone. Tell me more, I am listening.",
    "Koi baat nahi, har cheez sabke liye nahi hoti. Aap bataiye, main sun raha hoon.",
    "कोई बात नहीं, हर चीज़ सबके लिए नहीं होती। आप बताइए, मैं सुन रहा हूँ।",
)
_HELPERS = (
    "Since this has lasted a while, a trained person can help more than I can. In India you can call "
    "Tele-MANAS free on 14416, day or night.",
    "Ye kaafi samay se chal raha hai, isliye ek trained insaan mujhse behtar madad kar sakta hai. "
    "Tele-MANAS 14416 par din-raat muft baat ho sakti hai.",
    "ये काफ़ी समय से चल रहा है, इसलिए एक ट्रेंड इंसान मुझसे बेहतर मदद कर सकता है। टेली-मानस 14416 पर दिन-रात "
    "मुफ़्त बात हो सकती है।",
)


class Support:
    def __init__(self, file: Path | None = None) -> None:
        self._file = file  # only numbers: {"breathing": [helped, tried]}
        self._results = self._load()
        self.keep_results = True  # off in a private chat
        self.reset()

    def reset(self) -> None:
        self._topic = None
        self._turns = 0  # how long he still listens in this careful way
        self._heard = 0
        self._offered = False
        self._long = self._told_helpers = False
        self._waiting = ""  # "offer" or the name of the exercise just given
        self._given: set[str] = set()
        self._column = 0

    @property
    def active(self) -> bool:
        return self._turns > 0

    def answer(self, text: str, language: str) -> str | None:
        """A written answer, or None when the model should listen and reply."""
        self._column = ("english", "hinglish", "hindi").index(language)
        plain = tidy(text)
        waiting, self._waiting = self._waiting, ""
        short = len(plain.split()) <= 6
        topic = None if _ABOUT_OTHERS.search(plain) else self._find(plain)
        denied = bool(_DENIED.search(plain))
        if waiting == "offer" and short and _YES.match(plain) and not _NO.search(plain):
            return self._exercise()
        if waiting in EXERCISES and short and not topic:
            if _NO.search(plain):
                self._learn(waiting, helped=False)
                return _NOT_YET[self._column]
            if _YES.match(plain) or _BETTER.search(plain):
                self._learn(waiting, helped=True)
                return _GLAD[self._column]
        if not topic and self.active and (denied or _HAPPY.search(plain)):
            self.reset()  # the hard moment is over: no more careful questions
            self._column = ("english", "hinglish", "hindi").index(language)
            return _NOW_HAPPY[self._column] if short else None
        self._turns = max(0, self._turns - 1)
        if topic and self.active and topic[0] != "grief":
            topic = self._topic  # "papa gussa karenge" does not make it a talk about anger
        if topic:
            fresh = not self.active or (topic[0] == "grief" and self._topic[0] != "grief")
            if fresh:
                self._heard, self._offered = 0, False
            self._topic, self._turns = topic, 4
            others = _NOT_ME.search(plain) and topic[0] not in ("grief", "breakup")
            if fresh and not others and len(plain.split()) <= 25:
                self._heard = 1
                self._long = bool(_LONG.search(plain))
                extra = self.after_reply()
                opening = _OPENINGS[topic[0]][self._column]
                return f"{opening}\n{extra}" if extra else opening
        if self.active:
            self._heard += 1
            self._long = self._long or bool(_LONG.search(plain))
        return None

    def note(self) -> str:
        if not self.active:
            return ""
        return _LISTEN.format(how=self._topic[2], language=_LANGUAGE[self._column])

    def after_reply(self) -> str | None:
        """First listen. From the second message on, offer something."""
        if not self.active:
            return None
        if self._long and not self._told_helpers:
            self._told_helpers = True
            return _HELPERS[self._column]
        if self._heard >= 2 and not self._offered and self._next():
            self._offered = True
            self._waiting = "offer"
            return _OFFER[self._column]
        return None

    @staticmethod
    def _find(plain: str):
        if _UNHAPPY.search(plain):
            return next(topic for topic in _TOPICS if topic[0] == "sad")
        plain = _DENIED.sub(" ", plain)
        return next((topic for topic in _TOPICS if topic[1].search(plain)), None)

    def _next(self) -> str | None:
        """The exercise for this topic that has helped most often so far."""
        left = [way for way in self._topic[3] if way not in self._given]
        return max(left, key=self._chance, default=None)  # equal: the order written above

    def _chance(self, way: str) -> float:
        helped, tried = self._results.get(way, (0, 0))
        return (helped + 1) / (tried + 2)  # one answer alone must not decide much

    def _exercise(self) -> str:
        way = self._next()
        self._given.add(way)
        self._waiting = way
        self._turns = 4
        text = EXERCISES[way]
        words = (text.english, text.hinglish, text.hindi)[self._column]
        return f"{words}\n{_DID_IT_HELP[self._column]}"

    def _learn(self, way: str, helped: bool) -> None:
        self._heard, self._offered = 0, False  # after more talk he may offer another one
        if not self.keep_results or not self._file:
            return
        good, tried = self._results.get(way, (0, 0))
        self._results[way] = (good + helped, tried + 1)
        try:
            self._file.write_text(json.dumps(self._results), encoding="utf-8")
        except OSError:
            pass  # learning is nice to have; the talk matters

    def _load(self) -> dict[str, tuple[int, int]]:
        try:
            rows = json.loads(self._file.read_text(encoding="utf-8"))
            return {k: (int(v[0]), int(v[1])) for k, v in rows.items() if k in EXERCISES}
        except (OSError, ValueError, TypeError, AttributeError, IndexError):
            return {}
