"""One terminal session: handles commands, memory approval and replies."""

from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from aarav.brain.ollama_client import BrainError
from aarav.core.assistant import Assistant, Turn
from aarav.memory.memory_manager import MemoryRefused

if TYPE_CHECKING:  # the voice libraries are slow to load, so only /voice imports them
    from aarav.voice.voice_manager import VoiceManager

HELP = """\
/voice              turn voice on or off. When on: Enter = talk, any key = stop AARAV speaking
/remember <text>    save something (you can add a type, e.g. /remember preference: chai pasand hai)
/memory             see everything saved
/edit <no.> <text>  change a memory
/forget <no.>       delete one memory, or /forget all
/export             write your memories to a file
/private            turn private chat on or off (memory is neither used nor saved)
/profile <name>     switch to another person's separate memory
/new                fresh chat        /exit  quit        Ctrl+C  stop a reply"""

_YES = {"y", "yes", "haan", "han", "ha", "haa", "ji", "haan ji", "हाँ", "हां", "जी"}


class ChatSession:
    def __init__(
        self,
        assistant: Assistant,
        export_dir: Path,
        load_voice: Callable[[], "VoiceManager"],
    ) -> None:
        self._assistant = assistant
        self._memory = assistant.memory
        self._export_dir = export_dir
        self._load_voice = load_voice
        self._voice: VoiceManager | None = None

    def run(self) -> None:
        while True:
            try:
                text = input(self._prompt()).strip()
                if text.lower() in {"/exit", "/quit"}:
                    break
                if text:
                    self.handle(text)
                elif self._voice:
                    self._talk()
            except (EOFError, KeyboardInterrupt):
                break
        print("\nAARAV: Phir milte hain!")

    def _prompt(self) -> str:
        return "\nYou (type, or Enter to talk): " if self._voice else "\nYou: "

    def _talk(self) -> None:
        try:
            text = self._voice.listen()
        except Exception as exc:
            print(f"[Voice problem] {exc}")
            return
        if text:
            print(f"You said: {text}")
            self.handle(text)
        else:
            print("I did not hear any words. Press Enter to try again.")

    def _say(self, text: str) -> None:
        if self._voice:
            try:
                self._voice.say(text)
            except Exception as exc:  # the text is already on screen, so keep chatting
                print(f"[Voice problem] {exc}")

    def _toggle_voice(self, _: str) -> None:
        if self._voice:
            self._voice = None
            print("Voice is OFF.")
            return
        print("Loading voice...")
        try:
            self._voice = self._load_voice()
        except Exception as exc:
            print(f"[Voice problem] {exc}")
            return
        print("Voice is ON. The microphone opens only after you press Enter on an empty line.")

    def handle(self, text: str) -> None:
        if text.startswith("/"):
            name, _, argument = text.partition(" ")
            command = {
                "/help": lambda _: print(HELP),
                "/voice": self._toggle_voice,
                "/new": self._new,
                "/remember": self._remember,
                "/memory": self._show,
                "/edit": self._edit,
                "/forget": self._forget,
                "/export": self._export,
                "/private": self._toggle_private,
                "/profile": self._switch_profile,
            }.get(name.lower())
            if command is None:
                print(f"Unknown command {name}. Type /help.")
                return
            try:
                command(argument.strip())
            except MemoryRefused as exc:
                print(f"[Not done] {exc}")
            return
        turn = self._assistant.prepare(text, spoken=self._voice is not None)
        if turn.fixed_reply:
            print(f"AARAV: {turn.fixed_reply}")
            self._assistant.finish(turn, turn.fixed_reply)
            self._say(turn.aloud or turn.fixed_reply)
        elif turn.to_remember:
            try:
                self._remember(turn.to_remember)
            except MemoryRefused as exc:
                print(f"[Not saved] {exc}")
        else:
            self._answer(turn)

    def _answer(self, turn: Turn) -> None:
        """Print one reply. Only finished replies are added to the history."""
        print("AARAV: ", end="", flush=True)
        parts: list[str] = []
        try:
            for piece in self._assistant.stream(turn):
                parts.append(piece)
                print(piece, end="", flush=True)
            print()
            reply = "".join(parts)
            if correction := self._assistant.finish(turn, reply):
                print(f"AARAV: {correction}")
                reply = f"{reply}\n{correction}"
            self._say(reply)
        except BrainError as exc:
            print(f"\n[Problem] {exc}")
        except KeyboardInterrupt:
            print("\n[Stopped]")

    def _new(self, _: str) -> None:
        self._assistant.new_chat()
        print("Fresh chat started. Saved memories are kept.")

    def _remember(self, text: str) -> None:
        if self._assistant.private:
            raise MemoryRefused("Private chat is on. Turn it off with /private first.")
        category, content = self._memory.check(text)
        if not _confirm(f'Save to memory ({category}): "{content}"?'):
            print("Not saved.")
        elif self._memory.save(text):
            print("Saved. See everything with /memory.")
        else:
            print("This was already saved.")

    def _show(self, _: str) -> None:
        memories = self._memory.all()
        print(f"Profile '{self._memory.profile}': {len(memories)} saved.")
        for m in memories:
            print(f"  {m.id}. [{m.category}] {m.content}  (changed {m.updated_at[:10]})")

    def _edit(self, argument: str) -> None:
        number, _, text = argument.partition(" ")
        if self._memory.edit(_number(number), text):
            self._assistant.new_chat()
            print("Changed. A fresh chat was started so the old version is not used.")
        else:
            print("Nothing changed: no memory with that number, or the same text exists.")

    def _forget(self, argument: str) -> None:
        if argument.lower() == "all":
            count = len(self._memory.all())
            if not count or not _confirm(f"Permanently delete all {count} memories?"):
                print("Nothing deleted.")
                return
            self._memory.forget_all()
        elif not self._memory.forget(_number(argument)):
            print("No memory with that number.")
            return
        self._assistant.new_chat()
        print("Deleted. A fresh chat was started so it is not used any more.")

    def _export(self, _: str) -> None:
        name = f"aarav-memory-{self._memory.profile}-{datetime.now():%Y%m%d-%H%M%S}.json"
        path = self._export_dir / name
        count = self._memory.export(path)
        print(f"Wrote {count} memories to {path}\nThe file is not encrypted. Keep it safe.")

    def _toggle_private(self, _: str) -> None:
        self._assistant.set_private(not self._assistant.private)
        state = "ON: memory is not used or saved" if self._assistant.private else "OFF"
        print(f"Private chat is {state}. Fresh chat started.")

    def _switch_profile(self, name: str) -> None:
        if name:
            self._memory.switch_profile(name)
            self._assistant.new_chat()  # one person's chat must not reach another
        print(f"Current profile: {self._memory.profile}")


def _confirm(question: str) -> bool:
    return input(f"{question} (yes/no): ").strip().lower() in _YES


def _number(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise MemoryRefused("Give the memory's number, as shown by /memory.") from None
