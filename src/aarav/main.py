"""Starts AARAV in the terminal."""

import sqlite3
import sys

from aarav.brain.ollama_client import BrainError, OllamaClient
from aarav.core.assistant import Assistant
from aarav.core.config import ConfigError, load_settings
from aarav.core.conversation import Conversation
from aarav.core.ending import leave
from aarav.core.personality import SYSTEM_PROMPT
from aarav.core.session import ChatSession
from aarav.memory.database import MemoryDatabase
from aarav.memory.memory_manager import MemoryManager
from aarav.tools.desktop_tools import DesktopTools


def main() -> None:
    leave(run())


def run() -> int:
    # Windows may default to an old code page that cannot show Hindi.
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    client = database = None
    try:
        settings = load_settings()
        client = OllamaClient(settings.brain)
        client.check_ready()
        database = MemoryDatabase(settings.data_dir / "memory.db")
        memory = MemoryManager(database, "default", settings.max_memory_chars)
        print(
            f"AARAV is ready ({settings.brain.model}, running locally). "
            f"{len(memory.all())} memories saved. Type /help for commands."
        )
        conversation = Conversation(SYSTEM_PROMPT, settings.max_history_chars)

        def load_voice():
            from aarav.voice.voice_manager import VoiceManager

            return VoiceManager(settings.voice, settings.data_dir / "models")

        assistant = Assistant(client, conversation, memory, DesktopTools.from_settings(settings))
        ChatSession(assistant, settings.data_dir, load_voice).run()
        return 0
    except (ConfigError, BrainError) as exc:
        print(f"[Problem] {exc}")
        return 1
    except (sqlite3.Error, OSError) as exc:
        print(f"[Problem] Memory storage failed: {exc}")
        return 1
    finally:
        if client:
            client.close()
        if database:
            database.close()


if __name__ == "__main__":
    main()
