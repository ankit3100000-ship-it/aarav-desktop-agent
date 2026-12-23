# AARAV

Your AI. Your Computer. Your Control. A local-first personal AI companion for Windows 11.

**Status:** Phases 1 to 3 are built: terminal chat with `gemma3:4b`, approved memory, and
push-to-talk voice. Voice is tested with computer-made speech; it still needs a test with a real
person and microphone. No window or desktop control yet.

## Run
Needs [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/).

```powershell
ollama pull gemma3:4b
uv sync
uv run python scripts/download_voice_models.py
uv run aarav
```

In the chat, `/help` lists the commands. Say "yaad rakhna ki ..." or type `/remember ...` to save
something; AARAV always asks first. `/memory`, `/edit`, `/forget`, `/export` and `/private` keep you
in control. Memories are stored in `.aarav\memory.db` in your Windows user folder.

**Voice:** type `/voice`. Then press Enter on an empty line, speak, and press Enter again. Any key
stops AARAV while it is speaking. The microphone is closed at all other times.

Change the model in `config/default-settings.yaml`.

## Test
`uv run pytest` for fast tests, `uv run pytest -m live` for tests with the real model.
`uv run python scripts/voice_check.py` checks speech without using the microphone or speaker.
Before changing the model, run `uv run python scripts/honesty_check.py <model>`.
