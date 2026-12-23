"""Holds one session's chat history. Nothing here is written to disk."""

from aarav.core.language import reply_hint
from aarav.core.limits import limit_hint

Message = dict[str, str]


class Conversation:
    def __init__(self, system_prompt: str, max_history_chars: int) -> None:
        self._system: Message = {"role": "system", "content": system_prompt}
        self._max_chars = max_history_chars
        self._history: list[Message] = []

    def messages_for(self, user_text: str, notes: str = "", spoken: bool = False) -> list[Message]:
        """Messages to send for a new user turn. History is not changed yet.

        notes: saved memories for this turn only; they are never added to the history.
        spoken: the reply will be read aloud.
        """
        hints = " ".join(h for h in (limit_hint(user_text), reply_hint(user_text, spoken)) if h)
        content = f"{user_text}\n\n({hints})" if hints else user_text
        if notes:  # small models overlook notes that are far from the question
            content = f"[{notes}]\n\n{content}"
        return [self._system, *self._history, {"role": "user", "content": content}]

    def record(self, user_text: str, reply: str) -> None:
        """Save a completed turn, dropping the oldest turns if over the limit."""
        self._history += [
            {"role": "user", "content": user_text},
            {"role": "assistant", "content": reply},
        ]
        while len(self._history) > 2 and self._size() > self._max_chars:
            del self._history[:2]

    def clear(self) -> None:
        self._history.clear()

    def _size(self) -> int:
        return sum(len(m["content"]) for m in self._history)
