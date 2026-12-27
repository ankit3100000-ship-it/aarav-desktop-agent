"""One chat turn from start to finish. Shared by the terminal and the desktop window.

Usage: prepare() -> stream() -> finish(). Only stream() is slow, so a window can run it in
another thread while the database and history stay in the main thread.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from aarav.brain.ollama_client import OllamaClient
from aarav.core.conversation import Conversation, Message
from aarav.core.language import language_of
from aarav.core.limits import promise_correction
from aarav.memory.memory_manager import MemoryManager
from aarav.mind.charm import Charm
from aarav.mind.researcher import Researcher
from aarav.mind.safety import crisis_reply
from aarav.mind.support import Support
from aarav.tools.controls import Controls
from aarav.tools.desktop_tools import DesktopTools, Words
from aarav.tools.questions import Question, as_place
from aarav.tools.questions import understand as understand_question
from aarav.tools.reminders import Reminders

_ASKS_TO_REMEMBER = re.compile(
    r"^(?:please |aarav,? )*(?:(?:ye |yeh )?yaad (?:rakhna|rakho|rakhiye|rakhiyega|rakh lo|rakh lena)"
    r"|remember that|(?:ये |यह )?याद (?:रखना|रखो|रखिए|रख लो))[\s,:]*(?:ki |कि |की )?(?P<fact>\S.*)$",
    re.IGNORECASE | re.DOTALL,
)


_DANCE = re.compile(
    r"\bdance\b|\bdans\b|\bnaach|\bnach(?:o|na|ke|kar)?\b|moon ?walk|michael jackson|[डदतट](?:ां|ाँ|ान्?|ैं|ाउ|ाउन्)स(?!्)"
    r"|^\W*जा[ंँ]?स कर(?:ो|के)?\b|नाच|^\W*ना ?चा?[ओो]\W*$|नाज (?:के|कर) [दल]िखा|मूनवॉक|मून वॉक|माइकल जैक्सन",
    re.IGNORECASE,
)
_NO_DANCE = re.compile(  # talk about dancing, and "stop dancing"
    r"\b(?:mat|nahi|nahin|not|don'?t|stop|band|kya hota|who|kaun|kab|sikh\w*|pasand|hoon|hun|tha|thi|video|gaya|gayi"
    r"|like|love|class|youtube|kholo)\b|मत|नहीं|बंद|कौन|सीख|पसंद|हूँ|हूं|था|थी|वीडियो|यूट्यूब|खोल",
    re.IGNORECASE,
)
_WHY_NO_DANCE = re.compile(  # "dance kyun nahi kar rahe" asks for a dance
    r"\bky(?:u|o)\w*.*\bnah?in?\b|\bnah?in? kar\w* (?:kya|kyu\w*)|\bwhy\b.*(?:not|n't)|क्य[ोूु]\S*.*नहीं",
    re.IGNORECASE,
)


def wants_dance(text: str) -> bool:
    if not _DANCE.search(text) or len(text.split()) > 9:
        return False
    return not _NO_DANCE.search(text) or bool(_WHY_NO_DANCE.search(text))


_DANCE_WORDS = {
    True: ("Watch this!", "Lo phir, dekho!", "लो फिर, देखो!"),
    False: (
        "I can only dance as the 3D character on the desktop. Switch him on in the menu.",
        "Dance main sirf desktop wale 3D roop mein kar sakta hoon. Menu se use chalu kijiye.",
        "डांस मैं सिर्फ डेस्कटॉप वाले थ्री डी रूप में कर सकता हूँ। मेन्यू से उसे चालू कीजिए।",
    ),
}


@dataclass(frozen=True)
class Turn:
    user_text: str
    messages: list[Message]
    fixed_reply: str | None = None  # crisis reply or a finished action; the model is not used
    aloud: str | None = None  # what to say instead of a long fixed reply
    summary: str | None = None  # what the chat history keeps instead of a fixed reply
    dance: bool = False  # the window lets the 3D character dance after the reply
    question: Question | None = None  # look this up first; messages are for when that finds nothing
    to_remember: str | None = None  # ask the user before saving this; the model is not used


class Assistant:
    def __init__(
        self,
        client: OllamaClient,
        conversation: Conversation,
        memory: MemoryManager,
        tools: DesktopTools | None = None,
        reminders: Reminders | None = None,
        controls: Controls | None = None,
        support: Support | None = None,
        researcher: Researcher | None = None,
    ) -> None:
        self.client = client
        self.memory = memory
        self._chat = conversation
        self._tools = tools
        self.can_dance = False  # the window says so when the 3D character is there
        self.reminders = reminders  # only where something can ring: the desktop window
        self.private = False
        self.controls = controls
        self.support = support or Support()
        self.charm = Charm()
        self.researcher = researcher
        self.online = True  # the owner can switch looking up off
        self._language = "english"

    def prepare(self, text: str, spoken: bool = False) -> Turn:
        """Decide how to answer. spoken: the reply will be read aloud."""
        if fixed := crisis_reply(text):  # never leave this to the model
            return Turn(text, [], fixed_reply=fixed)
        if match := _ASKS_TO_REMEMBER.match(text):
            return Turn(text, [], to_remember=match["fact"])
        self._language = language = language_of(text, spoken)
        if wants_dance(text):
            words = _DANCE_WORDS[self.can_dance][("english", "hinglish", "hindi").index(language)]
            return Turn(text, [], fixed_reply=words, dance=self.can_dance)
        # The order matters: "alarm band karo" and "awaaz band karo" must not mean "stop flirting".
        for part in (self.reminders, self.controls, self.support, self.charm):
            if part and (fixed := part.answer(text, language)):
                return Turn(text, [], fixed_reply=fixed)
        request = self._tools.understand(text) if self._tools else None
        if request and (done := self._tools.run(request, Words(language))):
            return Turn(text, [], done.text, aloud=done.aloud, summary=done.summary)
        notes = "" if self.private else self.memory.prompt_text(text)
        notes = "\n".join(n for n in (self.support.note() or self.charm.note(), notes) if n)
        messages = self._chat.messages_for(text, notes, spoken)
        return Turn(text, messages, question=self._question(text))

    def _question(self, text: str) -> Question | None:
        """What to look up online. Never in private chat or while someone talks about a hard moment."""
        if not self.researcher or not self.online or self.private or self.support.active:
            return None
        asked_city, self.researcher.asked_city = self.researcher.asked_city, False
        if asked_city and (place := as_place(text)):
            return Question("weather", text, place)
        return understand_question(text)

    @property
    def source(self) -> str:
        """Where the last answer came from, or ""."""
        return self.researcher.source if self.researcher else ""

    def stream(self, turn: Turn) -> Iterator[str]:
        """Yield the model's reply piece by piece. Safe to run in another thread."""
        if self.researcher:
            self.researcher.source = ""
        if turn.question:
            column = ("english", "hinglish", "hindi").index(self._language)
            for piece in self.researcher.answer(turn.question, column):
                yield piece
            if self.researcher.finished:
                return
        yield from self.client.stream_chat(turn.messages)

    def finish(self, turn: Turn, reply: str) -> str | None:
        """Remember a completed reply for this chat. Returns something to add, if any:
        a correction, or a line of poetry."""
        if turn.summary:  # file names are not put in front of the model
            reply = turn.summary
        if turn.question and self.source:
            if self.researcher.from_google:  # Google does not allow giving its answers to another model
                reply = "(I answered this with Google Search.)"
            self._chat.record(turn.user_text, reply)
            return None
        correction = None if turn.fixed_reply else promise_correction(reply)
        if not turn.fixed_reply and not correction:
            correction = (
                self.support.after_reply()
                if self.support.active
                else self.charm.after_reply(self._language)
            )
        self._chat.record(turn.user_text, f"{reply}\n{correction}" if correction else reply)
        return correction

    def new_chat(self) -> None:
        self._chat.clear()
        self.charm.reset()
        self.support.reset()
        if self.researcher:
            self.researcher.reset()
        if self._tools:
            self._tools.forget()

    def set_private(self, private: bool) -> None:
        """Private chat neither uses nor saves memory. Always starts a fresh chat."""
        self.private = private
        self.support.keep_results = not private
        self.new_chat()
