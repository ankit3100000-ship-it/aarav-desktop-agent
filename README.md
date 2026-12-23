# AARAV

Your AI. Your Computer. Your Control. A local-first personal AI companion for Windows 11.

**Status:** Phases 1 and 2 are built and tested: terminal chat with `gemma3:4b`, and approved
memory. Hinglish is understandable but not fluent; see `docs/environment-report.md`.
No voice, window or desktop control yet.

## Run
Needs [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/).

```powershell
ollama pull gemma3:4b
uv sync
uv run aarav
```

In the chat, `/help` lists the commands. Say "yaad rakhna ki ..." or type `/remember ...` to save
something; AARAV always asks first. `/memory`, `/edit`, `/forget`, `/export` and `/private` keep you
in control. Memories are stored in `.aarav\memory.db` in your Windows user folder.
Change the model in `config/default-settings.yaml`.

## Test
`uv run pytest` for fast tests, `uv run pytest -m live` for tests with the real model.
Before changing the model, run `uv run python scripts/honesty_check.py <model>`.
