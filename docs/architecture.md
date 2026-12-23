# Architecture

## Built today (Phases 1 to 3)

```
main.py (starts everything)
  -> core/session.py        commands, save confirmation, printing replies
  -> memory/                 SQLite storage, privacy rules, choosing relevant memories
  -> core/conversation.py   session history, kept in RAM only
  -> core/personality.py    AARAV's identity and rules
  -> core/language.py       tells the model which language to reply in
  -> core/limits.py         warns the model about actions it cannot do
  -> mind/safety.py         fixed reply for possible crisis messages, before the model
  -> voice/                  microphone, speech recognition, speech (loaded only by /voice)
  -> core/config.py         reads config/default-settings.yaml
  -> brain/ollama_client.py -> Ollama on 127.0.0.1:11434 -> model on the GPU
```

- `main.py` does not know Ollama's data format; only `ollama_client.py` does.
- The model name and limits live in the YAML file, never in code.
- Every model failure becomes a `BrainError` with a message safe to show the user.
- Failed or stopped replies are not added to the history.

## Memory
- One SQLite file with `profiles` and `memories`. Every query includes the profile id.
- Only code saves, and only after the user says yes. The model has no way to write memory.
- Memories are added to the system prompt for one message at a time, up to 800 characters:
  instructions first, then the best word match, then the newest.
- Word matching does not connect Hindi script with Hinglish ("कॉफी" and "coffee"). This matters
  only when memories exceed the limit; local embeddings (Phase 7) can replace it.
- Conversation summaries and saved workflows are not built yet.

## Voice
`Enter -> microphone -> Whisper small (CPU) -> the normal chat path -> Piper or Windows voice`

- Spoken text goes through the same crisis, memory and limit checks as typed text.
- Whisper runs on the CPU because the chat model uses about 3 GB of the 4 GB GPU. It takes about
  3 to 4 seconds per sentence.
- Hindi replies use Piper "Pratham"; English replies use the Windows voice "David", because the
  Hindi voice cannot pronounce English clearly. In voice mode Hinglish is answered in Devanagari.
- Spoken Hindi detected as Urdu is transcribed again as Hindi.

**Licences:** Piper is GPL-3.0 and the Pratham voice is non-commercial (CC BY-NC-SA). Personal use
is fine. Replace the voice, and review Piper, before selling or distributing AARAV.

## Planned modules

| Module | Phase | Technology to evaluate |
|---|---|---|
| Desktop UI | 4 | PySide6 |
| Tools and permissions | 5 | explicit tool registry |
| AARAV MIND | 6 | local retrieval, separate consented storage |
| Research | 7 | local embeddings, document parsers |

A module's folder is created only when its phase begins.
