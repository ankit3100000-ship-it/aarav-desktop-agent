# Architecture

## Built today (Phases 1 to 4)

```
main.py -> core/session.py    terminal version
ui/desktop.py                 window and tray version
  Both use the same path:
  -> core/assistant.py      one chat turn: safety, memory, model, correction
  -> memory/                 SQLite storage, privacy rules, choosing relevant memories
  -> core/conversation.py   session history, kept in RAM only
  -> core/personality.py    AARAV's identity and rules
  -> core/language.py       tells the model which language to reply in
  -> core/limits.py         warns the model about actions it cannot do
  -> mind/safety.py         fixed reply for possible crisis messages, before the model
  -> voice/                  microphone, speech recognition, speech (loaded on first use)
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
- Memories are placed next to the user's message, for that message only, up to 800 characters:
  instructions first, then the best word match, then the newest.
- Word matching does not connect a word in Hindi script with the same word in English letters. This matters
  only when memories exceed the limit; local embeddings (Phase 7) can replace it.
- Conversation summaries and saved workflows are not built yet.

## Voice
`Enter -> microphone -> Whisper small -> the normal chat path -> Piper or Windows voice`

- Spoken text goes through the same crisis, memory and limit checks as typed text.
- Whisper runs on the CPU because the chat model uses about 3 GB of the 4 GB GPU. It takes about
  3 to 4 seconds per sentence.
- Hindi replies use Piper "Pratham"; English replies use the Windows voice "David", because the
  Hindi voice cannot pronounce English clearly. In voice mode Hinglish is answered in Devanagari.
- Spoken Hindi detected as Urdu is transcribed again as Hindi.

**Licences:** AARAV is GPL-3.0-or-later, which fits Piper. Piper is GPL-3.0 and the Pratham voice is non-commercial (CC BY-NC-SA). Personal use
is fine. Replace the voice, and review Piper, before selling or distributing AARAV.

## Desktop window
- `Assistant` holds the safety and memory rules, so the window and terminal cannot differ.
- Slow work (model, recording, speech) runs in one `Worker` thread at a time. The database and
  chat history are used only in the window's thread.
- Choices from Settings are stored in `.aarav/preferences.json`, not in the project.
- The conversation is shown for the current session only and is never saved.

**Lesson:** saved notes were first placed in the system prompt, far from the question. With two
notes the model then answered "I do not know your name" 8 times out of 8. Next to the question it
was right 48 times out of 48. It still sometimes mentions a note that is not needed.

## Hands-free talk
- `voice/speech_detector.py` listens in steps of 0.1 second and gives out a sentence after 0.75
  seconds of quiet. Then Whisper runs once, so the processor is mostly free while waiting.
- Whisper uses the graphics card with the NVIDIA files that Ollama installed (about 0.4 GB). If
  they are missing or the card is full, it uses the processor, which is several times slower.
- The first sentence is spoken while the model is still writing the rest.
- Measured with a synthetic voice: first sound 2.2 to 4.8 seconds after the speaker stopped. Before
  these two changes it was about 12 seconds.

## Character
- `ui/character.py` animates one picture (`ui/assets/aarav.webp`): breathing, blinking, steam, and a
  mouth that follows the loudness of the speech. It does not match exact sounds or change pose.
- Everything is drawn on the laptop's processor; the graphics card stays free for the AI model.
- The timer stops while the window is hidden.
- Alternatives considered: a 3D or video avatar looks more real but needs graphics memory that the
  model already uses.
- Eye and mouth positions belong to this picture. A new picture needs new positions.
- The owner supplied the picture. Bank logos were removed so AARAV cannot look like a bank's app.

## 3D character on the desktop
- `ui/avatar_file.py` reads the owner's VRM file (versions 0 and 1): bones, mouth and eyelids. The
  checked copy is `.aarav/character.glb`; the file is never part of the project.
- `ui/motion.py` holds the poses and decides when he walks, sits or stands. It has no graphics, so it
  can be tested without a screen.
- `ui/companion.py` and `companion.qml` draw him with Qt Quick 3D in a small transparent window, with
  the microphone sign and a speech bubble. The bubble is used only while the chat window is hidden.
- `ui/desktop.py` stays in charge of listening, thinking and speaking. The character only shows it.
- Without a character file, or if 3D fails, the normal window opens.
- Measured: about 27 pictures a second while walking, 12 to 17% of one processor core; about 8%
  while sitting.
- If the graphics card is full the model can crash while starting. AARAV tries once more, then says why.
- Not done: hair, ears and tail do not swing by themselves. The small rectangle around him also takes
  mouse clicks.

## Apps and files (Phase 5, first part)
- `tools/requests.py` turns a sentence into a request, or says it is ordinary chat.
- `tools/desktop_tools.py` checks the owner's list, does it, and holds every sentence AARAV says about
  it. `Assistant.prepare` calls both after the crisis check and before the model.
- `gemma3:4b` does not support tool calling, and fixed rules are safer. The price: unusual wording is
  not understood, and AARAV then says how to ask.
- Whisper gets a few example commands first. Without them it heard the Hindi for "open Chrome" as "Grumkohler". With
  a synthetic Hindi voice most commands were understood, but the owner's real voice did worse.
- So the rules look for words with a meaning, in any order, and `tools/sounds.py` compares words by
  their consonants. How well it works with a real voice, only the owner can judge.

- `tools/installed.py` reads the Start menu once at the start (about 1.5 s, in the background) and
  picks the app that is meant. A search of all file names on C: takes about 0.2 s, so there is no index.
- Whisper knows the example names well (51 of 54 with a synthetic voice). Other names said in Hindi
  are heard less well; add what the bubble shows under `nicknames` in the settings.

## Poetry and flirting (`mind/charm.py`)
Couplets by poets who died long ago are stored in code, because `gemma3:4b` writes poor verse. The
rules for starting and stopping are code too. The model only gets a note about the tone.

## Alarms and reminders
`tools/spoken_time.py` finds the time, `tools/reminders.py` keeps the list in `~/.aarav/reminders.json`
and the window's timer looks every 2 seconds. A ring is sound, words, then a pause with the microphone
open, up to 12 times. More than 5 minutes late is only reported. Whisper hears sentences about time a
second time, with time words as examples; `repair()` fixes its usual spelling mistakes.

## Sound, screen, music and start-up
`tools/controls.py` understands, `tools/windows_controls.py` calls Windows (Core Audio, the LCD device,
media keys). `tools/startup.py` adds or removes one entry in the user's Run list: the Startup folder came minutes
later. If Ollama is off, `brain/ollama_client.py` starts it once and waits up to two minutes.

## Listening
`mind/support.py` finds the subject by fixed words. The first answer and all exercises are written
there; the model only listens in between. It learns only how often each exercise helped
(`~/.aarav/what_helped.json`: numbers, no words, nothing in a private chat). Crisis replies come first.

## Dance and compliments
`ui/dance.py` turns the time in beats into a pose, `ui/motion.py` blends it in, `voice/beat.py` makes the
drums. `mind/compliments.py` holds written lines, each used once before any repeats; the model gets a new
direction for every reply and no example sentences, because it copied them.

## Planned modules

| Module | Phase | Technology to evaluate |
|---|---|---|
| Moving files, with a question each time | 5 | more functions in `tools/` |
| AARAV MIND | 6 | local retrieval, separate consented storage |
| Research | 7 | local embeddings, document parsers |

A module's folder is created only when its phase begins.

## Better listening (replaces the earlier notes about Whisper small and example commands)

- On the graphics card AARAV uses Whisper large-v3-turbo (1.6 GB on disk, about 1 GB on the card, beside
  Gemma: 3.7-3.9 of 4 GB). Without the card, or when it is full, Whisper small runs on the processor.
- A sentence is first heard without example commands. Only if it looks like a command is it heard again
  with fitting examples. For other short sentences the examples may correct the spelling, but only to
  something that sounds alike. Before, ordinary talk was sometimes turned into a command.
- The slow first half of Whisper's work is done once per sentence and forgotten afterwards.
- Measured with a synthetic voice (clear, quiet, echo): ordinary talk nearly perfect 29 of 42 (before 9),
  app commands 47 of 54, sound controls 41 of 42, alarms 39 of 42, dance and compliments 12 of 12.
- On battery the card is slow: about 1.5 seconds per sentence instead of 1.

## Looking things up

- `tools/questions.py` (fixed rules) decides what may go online, `tools/lookup.py` fetches, and
  `mind/researcher.py` answers. `Assistant.prepare` only marks a question; the work runs in the worker.
- A fact takes four small steps, because gemma3:4b fails when it does two things at once: translate the
  question, name the article, answer in English, translate into Hindi. A title with words that were not
  asked about is a guess: it is read together with a search for the question itself. For "who is the
  governor / minister / president" the guess is not read at all, because the model remembers old names.
- Refused: numbers that stand in no passage, and words half in Hindi letters. Then he says he is not sure.
- News and weather are worded by code. Source text is only read; it cannot start any action.
- Wikipedia refuses more than a few requests in a short time (429). He then asks to try again in a minute.
- Trial on 26 December 2026, one question every 9 seconds, 3 to 8 seconds per answer: about 35 different fact
  questions were tried while this was built. In the last runs one was wrong (most Test wickets: Warne instead of
  Muralitharan) and about one in ten was refused by Wikipedia for asking too fast. The Hindi is sometimes clumsy.

## The whole web

- `tools/web_search.py` asks Tavily (1 credit per question, 1,000 free a month). The question goes out in English, as the
  local model translated it, and Tavily's own short answer comes back. The local model only turns it into Hindi.
- `tools/questions.py` still decides alone what may go online. Facts and prices are searched; news and weather keep
  their sources. On every error, or without a key, Wikipedia or Google News is used.
- Today's date goes along for "last", "current" and the like, otherwise an old winner is found. It is left out for
  prices, because Tavily then called an old price today's; those answers start with a warning instead.
- When Tavily says that the websites disagree, he says so and shows the links.
- "Search the internet for ..." (`search_topic`) is always obeyed, also when the words sound personal or after a sad
  moment, because the owner orders it. Not in private chat, and never with phone numbers or e-mail addresses.
- For "and how many matches did he play?" one extra step puts the name in place of "he".
- Trial on 27 December 2026: 12 different questions through the real assistant, 2 to 8 seconds each. After the fixes one
  was wrong: the Hindi word for lemon was translated as neem. Gold prices differed from website to website.
- Google was tried first: its search page may not be read by programs, the search API is closed to new customers, and
  the only Gemini model with free searches is refused for new keys (27 December 2026).
- `tools/secret_store.py` keeps the key in the Windows Credential Manager. A new key counts only after a test search.

## Hearing the owner (12 real sentences, 26 December 2026)

- 10 of 12 were right apart from spelling. The Hindi for "dance" and "open Chrome" came out as words that do not exist;
  these exact forms are now accepted. Similar sound alone is not enough: the Hindi for "do it like this" sounds like "dance".
- Voices in the background had 5 to 14 percent of the owner's loudness and kept sentences open for seconds.
  `SpeechDetector` now treats anything below 15 percent of the speaker as quiet, and for a minute after a
  sentence it ignores such voices alone.
- Louder recordings or added faint noise did not reliably help, so the sound is not changed.

## Ending the program

- After Whisper has used the graphics card, Python's normal clean-up crashes inside `ctranslate2` (reproduced on
  27 December 2026). Windows then kept the dying program for up to half a minute and a new start did nothing. So both programs
  close everything and then end with `os._exit` (`core/ending.py`). A Whisper model must also never be freed before that,
  or the crash still comes: `voice/speech_input.py` keeps every loaded one.
