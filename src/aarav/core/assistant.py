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
from aarav.mind.safety import crisis_reply
from aarav.mind.support import Support
from aarav.tools.controls import Controls
from aarav.tools.desktop_tools import DesktopTools, Words
from aarav.tools.reminders import Reminders

_ASKS_TO_REMEMBER = re.compile(
    r"^(?:please |aarav,? )*(?:(?:ye |yeh )?yaad (?:rakhna|rakho|rakhiye|rakhiyega|rakh lo|rakh lena)"
    r"|remember that|(?:ये |यह )?याद (?:रखना|रखो|रखिए|रख लो))[\s,:]*(?:ki |कि |की )?(?P<fact>\S.*)$",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class Turn:
    user_text: str
    messages: list[Message]
    fixed_reply: str | None = None  # crisis reply or a finished action; the model is not used
    aloud: str | None = None  # what to say instead of a long fixed reply
    summary: str | None = None  # what the chat history keeps instead of a fixed reply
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
    ) -> None:
        self.client = client
        self.memory = memory
        self._chat = conversation
        self._tools = tools
        self.reminders = reminders  # only where something can ring: the desktop window
        self.private = False
        self.controls = controls
        self.support = support or Support()
        self.charm = Charm()
        self._language = "english"

    def prepare(self, text: str, spoken: bool = False) -> Turn:
        """Decide how to answer. spoken: the reply will be read aloud."""
        if fixed := crisis_reply(text):  # never leave this to the model
            return Turn(text, [], fixed_reply=fixed)
        if match := _ASKS_TO_REMEMBER.match(text):
            return Turn(text, [], to_remember=match["fact"])
        self._language = language = language_of(text, spoken)
        # The order matters: "alarm band karo" and "awaaz band karo" must not mean "stop flirting".
        for part in (self.reminders, self.controls, self.support, self.charm):
            if part and (fixed := part.answer(text, language)):
                return Turn(text, [], fixed_reply=fixed)
        request = self._tools.understand(text) if self._tools else None
        if request and (done := self._tools.run(request, Words(language))):
            return Turn(text, [], done.text, aloud=done.aloud, summary=done.summary)
        notes = "" if self.private else self.memory.prompt_text(text)
        notes = "\n".join(n for n in (self.support.note() or self.charm.note(), notes) if n)
        return Turn(text, self._chat.messages_for(text, notes, spoken))

    def stream(self, turn: Turn) -> Iterator[str]:
        """Yield the model's reply piece by piece. Safe to run in another thread."""
        return self.client.stream_chat(turn.messages)

    def finish(self, turn: Turn, reply: str) -> str | None:
        """Remember a completed reply for this chat. Returns something to add, if any:
        a correction, or a line of poetry."""
        if turn.summary:  # file names are not put in front of the model
            reply = turn.summary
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
        if self._tools:
            self._tools.forget()

    def set_private(self, private: bool) -> None:
        """Private chat neither uses nor saves memory. Always starts a fresh chat."""
        self.private = private
        self.support.keep_results = not private
        self.new_chat()
