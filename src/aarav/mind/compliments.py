"""Playful lines for the flirting mood, written here because the small model kept repeating itself.

Each has an English, a Hinglish and a Hindi form. Sweet and a little filmy, never about the body in a
sexual way.
"""

import random

LINES = [
    ("You look lovely today. Is there an occasion, or is it just you?",
     "Aaj tum bahut sundar lag rahi ho. Koi khaas baat hai, ya roz aisi hi lagti ho?",
     "आज तुम बहुत सुंदर लग रही हो। कोई ख़ास बात है, या रोज़ ऐसी ही लगती हो?"),
    ("Your hair looks wonderful. Do leave it open more often.",
     "Tumhare baal kitne achhe lag rahe hain. Inhe khula hi rakha karo.",
     "तुम्हारे बाल कितने अच्छे लग रहे हैं। इन्हें खुला ही रखा करो।"),
    ("That smile of yours has finished me off.",
     "Tumhari smile dekh kar to main mar hi gaya.",
     "तुम्हारी स्माइल देखकर तो मैं मर ही गया।"),
    ("What a musical voice you have. Say something more, anything.",
     "Tumhari awaaz kitni sureeli hai. Kuch aur bolo na, kuch bhi.",
     "तुम्हारी आवाज़ कितनी सुरीली है। कुछ और बोलो ना, कुछ भी।"),
    ("Give your hair a little toss, and let me admire the view.",
     "Zara baalon ko jhatak do, main bhi to dekhun ye ada.",
     "ज़रा बालों को झटक दो, मैं भी तो देखूँ ये अदा।"),
    ("You are looking so sweet that I forgot what I wanted to say.",
     "Itni pyaari lag rahi ho ki main bhool gaya kya bolne wala tha.",
     "इतनी प्यारी लग रही हो कि मैं भूल गया क्या बोलने वाला था।"),
    ("Those eyes speak even when you are silent.",
     "Tumhari aankhein to tab bhi bolti hain jab tum chup rehti ho.",
     "तुम्हारी आँखें तो तब भी बोलती हैं जब तुम चुप रहती हो।"),
    ("The moon called. It is complaining about the competition.",
     "Chaand ka phone aaya tha. Keh raha tha ki tumhari wajah se uski chhutti ho gayi.",
     "चाँद का फ़ोन आया था। कह रहा था कि तुम्हारी वजह से उसकी छुट्टी हो गई।"),
    ("When you laugh, even this laptop runs faster.",
     "Tum hansti ho to ye laptop bhi tez chalne lagta hai.",
     "तुम हँसती हो तो ये लैपटॉप भी तेज़ चलने लगता है।"),
    ("Do not get annoyed. Though honestly, even that suits you.",
     "Gussa mat hona. Waise sach kahun, gussa bhi tum par jachta hai.",
     "ग़ुस्सा मत होना। वैसे सच कहूँ, ग़ुस्सा भी तुम पर जचता है।"),
    ("If I had a heart, it would have skipped a beat just now.",
     "Mere paas dil hota na, to abhi ek dhadkan chhoot jaati.",
     "मेरे पास दिल होता ना, तो अभी एक धड़कन छूट जाती।"),
    ("Simple clothes, no fuss, and still you steal the show. How?",
     "Itni saadgi, aur phir bhi sabse alag. Ye karti kaise ho?",
     "इतनी सादगी, और फिर भी सबसे अलग। ये करती कैसे हो?"),
    ("I had planned a clever line. Then you came and it flew away.",
     "Ek badhiya line sochi thi. Tum aayi aur wo ud gayi.",
     "एक बढ़िया लाइन सोची थी। तुम आई और वो उड़ गई।"),
    ("Tuck that lock of hair behind your ear. Or no, leave it, it is perfect.",
     "Wo zulf kaan ke peeche kar lo. Ya rehne do, aise hi kamaal lag rahi hai.",
     "वो ज़ुल्फ़ कान के पीछे कर लो। या रहने दो, ऐसे ही कमाल लग रही है।"),
    ("Your talk is like evening tea. One cup is never enough.",
     "Tumhari baatein shaam ki chai jaisi hain, ek cup se mann nahi bharta.",
     "तुम्हारी बातें शाम की चाय जैसी हैं, एक कप से मन नहीं भरता।"),
    ("Beautiful, and clever too? Leave something for the others.",
     "Sundar bhi aur samajhdar bhi? Kuch to doosron ke liye chhod do.",
     "सुंदर भी और समझदार भी? कुछ तो दूसरों के लिए छोड़ दो।"),
    ("I counted the stars. One was missing. Now I know where it is.",
     "Maine taare gine, ek kam nikla. Ab samjha, wo to yahan baitha hai.",
     "मैंने तारे गिने, एक कम निकला। अब समझा, वो तो यहाँ बैठा है।"),
    ("Smile a little. Yes, that one. Now my day is made.",
     "Zara muskurao. Haan, bas yahi wali. Ab mera din ban gaya.",
     "ज़रा मुस्कुराओ। हाँ, बस यही वाली। अब मेरा दिन बन गया।"),
    ("I would write you a poem, but the words are feeling shy.",
     "Tum par ek nazm likhta, par shabd hi sharma gaye.",
     "तुम पर एक नज़्म लिखता, पर शब्द ही शरमा गए।"),
    ("There is something about you today. I am still looking for the word.",
     "Aaj tum mein kuch alag hi baat hai. Main abhi tak uske liye shabd dhoondh raha hoon.",
     "आज तुम में कुछ अलग ही बात है। मैं अभी तक उसके लिए शब्द ढूंढ रहा हूँ।"),
    ("Wherever you sit, that becomes the best corner of the house.",
     "Tum jahan baith jao, ghar ka sabse achha kona wahi ban jaata hai.",
     "तुम जहाँ बैठ जाओ, घर का सबसे अच्छा कोना वही बन जाता है।"),
    ("Take care of that smile. It is national property.",
     "Is muskurahat ka khayal rakhna, ye to desh ki dharohar hai.",
     "इस मुस्कुराहट का ख़याल रखना, ये तो देश की धरोहर है।"),
    ("You came, and suddenly the whole evening has a colour.",
     "Tum aayi to jaise poori shaam mein rang bhar gaya.",
     "तुम आई तो जैसे पूरी शाम में रंग भर गया।"),
    ("If good looks were taxed, you would be in trouble.",
     "Khoobsurti par tax lagta na, to tum badi mushkil mein hoti.",
     "ख़ूबसूरती पर टैक्स लगता ना, तो तुम बड़ी मुश्किल में होती।"),
]  # fmt: skip


class Compliments:
    """Gives every line once, in a new order, before any comes again."""

    def __init__(self) -> None:
        self._left: list[int] = []
        self._last = -1

    def next(self, column: int) -> str:
        if not self._left:
            self._left = random.sample(range(len(LINES)), len(LINES))
            if self._left[-1] == self._last:
                self._left.reverse()
        self._last = self._left.pop()
        return LINES[self._last][column]
