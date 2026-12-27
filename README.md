# AARAV

Your AI. Your Computer. Your Control. A local-first personal AI companion for Windows 11.

**Status:** Phases 1 to 4 are built: local chat with `gemma3:4b`, approved memory, push-to-talk
voice, and a desktop window with tray icon. He can also open approved apps and find files (first part
of Phase 5).

## Run
Needs [Ollama](https://ollama.com) and [uv](https://docs.astral.sh/uv/).

```powershell
ollama pull gemma3:4b
uv sync
uv run python scripts/download_voice_models.py
uv run aarav-app
```

`uv run aarav` starts the older terminal version.

**Hands-free:** turn on Hands-free and just speak. Press Stop listening to close the microphone.

**3D character:** export a character from VRoid Studio (Export VRM), then right-click the A icon near
the clock and choose *Change 3D character...*. He walks on the desktop without a window. Click the
sign above him to open or close the microphone, click him to stop his speech, drag him to move him,
and right-click him for Chat, Memory, Settings and Quit.

**Apps and files:** say or type "Chrome kholo", "Downloads mein resume dhoondo", then "pehli wali
kholo". "Mera resume kholo" opens the file at once
if there is only one. The speech bubble shows what he heard. Any app from the Start menu opens, and
files are found on the whole laptop. What must stay closed is under `tools` in
`config/default-settings.yaml`.

**Knowledge:** ask "Taj Mahal kisne banwaya tha?", "aaj ki khabar sunao" or "kal Delhi ka mausam kaisa rahega".
He looks in Wikipedia, Google News or Open-Meteo (free, no account), answers in Hindi or English and shows the
source. Only the question's search words and a city name are sent; never voice, memories, files, personal talk or
anything from private chat. Right-click > "Look things up online" switches it off. The small model can still
misread a source, above all "the most / the longest" questions: check what matters.

**The whole web (optional):** right-click > "Web search key..." takes your own free Tavily key from app.tavily.com
(1,000 searches a month, no card, 18+). Facts and prices are then searched on the whole web and the websites are shown as
links; Wikipedia takes over when that does not work. Only the question goes out, but Tavily may use parts of it to improve
its service and may pass it to another search company. "Search the whole web" switches it off.
Order a search with "internet par search karo ..."; "internet se search karke batao" alone searches the question before.

**Alarms and reminders (desktop app):** "kal subah 6 baje jaga dena", "10 minute baad paani yaad
dilana", "roz subah 6 baje alarm lagao", "mere alarm dikhao", "sab alarm hata do". Stop with "band
karo" or a click on him. They ring only while AARAV runs and the laptop is awake.

**Sound, screen and music:** "awaaz kam karo", "awaaz 50 karo", "brightness badhao" (the laptop's own
screen, never below 10%), "gaana roko", "agla gaana". Windows has one key for play and pause.

**Start with Windows:** right-click him, "Start with Windows". He greets by the time of day.

**Listening:** when someone is sad, worried or angry he first listens, then offers one small exercise
and asks whether it helped. He is not a therapist and does not diagnose.

**Dance:** "dance karo". 24 seconds with moonwalk, spins and kicks, to a beat made by the code. Click him
to stop.

**Desktop icon:** `scripts/make_shortcut.ps1` creates it.

**Poetry and light flirting:** "shayari sunao" gives a classical couplet. At the start he asks
"Aap ladki hain ya ladka?" and to be told if you are under 18. "Ladki" switches light flirting on;
"band karo" or an age under 18 ends it. If a woman starts talking later, he offers it once. Right-click > "Light flirting" switches it off.

**Window:** the AARAV character shows when he is listening, thinking or speaking. Press Talk, speak, then press Done. Stop or Esc interrupts thinking and speaking.
Closing the window keeps AARAV in the tray; right-click the A icon to quit, or change this in
Settings.

**Terminal:** `/help` lists the commands. Say "yaad rakhna ki ..." or type `/remember ...` to save
something; AARAV always asks first. `/memory`, `/edit`, `/forget`, `/export` and `/private` keep you
in control. Memories are stored in `.aarav\memory.db` in your Windows user folder.

**Terminal voice:** type `/voice`. Then press Enter on an empty line, speak, and press Enter again. Any key
stops AARAV while it is speaking. The microphone is closed at all other times.

Change the model in `config/default-settings.yaml`.

## Test
`uv run pytest` for fast tests, `uv run pytest -m live` for tests with the real model.
`uv run python scripts/voice_check.py` checks speech without using the microphone or speaker.
`uv run python scripts/my_voice_check.py` listens to you reading 12 sentences (no key needed) and shows what AARAV heard. The
recordings stay in `~/.aarav/voice-check`; add `--delete` to remove them.
Before changing the model, run `uv run python scripts/honesty_check.py <model>`.
