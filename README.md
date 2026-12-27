# AARAV

<img src="src/aarav/ui/assets/aarav.webp" alt="AARAV, an illustrated man with glasses, sitting behind a laptop" width="300" align="right">

**Your AI. Your Computer. Your Control.**

AARAV is a personal AI companion for Windows 11. He walks on your desktop as a 3D character, listens, and talks
back in Hindi, Hinglish or English. The AI model, the hearing and the voice run on your own laptop, with no paid services.

**Status:** a personal learning project that works on the author's laptop. It has not been tested on other computers.

<br clear="right">

## What AARAV can do

He understands these in English, Hindi and Hinglish (Hindi in English letters). That is why the code and its tests
contain Hindi words: they are what he listens for and what he says.

| | Say or type | What he does |
|---|---|---|
| 💬 **Talks** | anything, with Hands-free on | Listens and replies aloud, without a button |
| 🌐 **Answers questions** | "Who built the Taj Mahal?" | Looks in Wikipedia and shows the source |
| 🔎 **Searches the web** | "Search the internet for Virat Kohli" | Searches the whole web and shows links (needs your own free key) |
| 📰 **News and weather** | "Tell me the latest news", "What is the weather in Delhi tomorrow?" | Reads headlines and the forecast |
| 📂 **Opens apps and files** | "Open Chrome", "Open my resume" | Opens apps from the Start menu; finds and opens documents, pictures, music and videos |
| ⏰ **Alarms and reminders** | "Wake me up at 6 tomorrow morning" | Rings while he is running and the laptop is awake |
| 🔊 **Sound, screen, music** | "Turn the volume down", "Increase the brightness", "Next song" | Changes volume, brightness and the song |
| 🧠 **Remembers** | "Remember that I like tea" | Saves it only after you say yes; you can see, change and delete it |
| 🤝 **Listens when you are low** | "I am very sad" | Listens first, then offers one small exercise |
| 🎭 **Has fun** | "Recite a shayari", "Dance for me" | Recites an Urdu couplet, or dances for 24 seconds |
| 👋 **Greets you** | "Start with Windows" in his menu | Starts with the laptop and greets by the time of day |

Light flirting is part of him too. It is for adults, ends with "stop flirting", and can be switched off in the menu.

**What he does not do:** he never deletes, moves or sends files, writes messages, spends money or runs commands. He sees
file names, not what is inside. He is not a therapist or a doctor, and a small AI model can be wrong, so check what matters.

## Privacy
- Chat, voice and memories stay on your computer. Recordings are not saved.
- Only when he looks something up do the question's words or a city name go out, to Wikipedia, Google News, Open-Meteo, or Tavily if you add a key.
  "Look things up online" in the menu switches this off.
- Hands-free is off until you switch it on, and a red sign shows when the microphone is open.

More in [the security model](docs/security-model.md).

## Install
You need Windows 11, about 8 GB of free disk space, [Git](https://git-scm.com), [Ollama](https://ollama.com) and
[uv](https://docs.astral.sh/uv/). It was built on a laptop with 16 GB RAM and an NVIDIA RTX 2050 (4 GB).

```powershell
git clone https://github.com/ankit3100000-ship-it/aarav-desktop-agent.git
cd aarav-desktop-agent
ollama pull gemma3:4b
uv sync
uv run python scripts/download_voice_models.py
uv run aarav-app
```

The model is about 3.4 GB and the speech files about 2.2 GB, downloaded once. Without a 3D character of your own he appears as a
picture in a window; see "3D character" below.

## Details

`uv run aarav` starts the older terminal version.

**Hands-free:** turn on Hands-free and just speak. Press Stop listening to close the microphone.

**3D character:** export a character from VRoid Studio (Export VRM), then right-click the A icon near
the clock and choose *Change 3D character...*. He walks on the desktop without a window. Click the
sign above him to open or close the microphone, click him to stop his speech, drag him to move him,
and right-click him for Chat, Memory, Settings and Quit.

**Apps and files:** say or type "Open Chrome", "Find my resume in Downloads", then "Open the first
one". "Open my resume" opens the file at once
if there is only one. The speech bubble shows what he heard. Any app from the Start menu opens, and
files are found on the whole laptop. What must stay closed is under `tools` in
`config/default-settings.yaml`.

**Knowledge:** ask "Who built the Taj Mahal?", "Tell me the latest news" or "What is the weather in Delhi tomorrow?".
He looks in Wikipedia, Google News or Open-Meteo (free, no account), answers in Hindi or English and shows the
source. Only the question's search words and a city name are sent; never voice, memories, files, personal talk or
anything from private chat. Right-click > "Look things up online" switches it off. The small model can still
misread a source, above all "the most / the longest" questions: check what matters.

**The whole web (optional):** right-click > "Web search key..." takes your own free Tavily key from app.tavily.com
(1,000 searches a month, no card, 18+). Facts and prices are then searched on the whole web and the websites are shown as
links; Wikipedia takes over when that does not work. Only the question goes out, but Tavily may use parts of it to improve
its service and may pass it to another search company. "Search the whole web" switches it off.
Order a search with "Search the internet for ..."; "Search the internet" alone searches the question before.

**Alarms and reminders (desktop app):** "Wake me up at 6 tomorrow morning", "Remind me to drink water in
10 minutes", "Set an alarm for 6 am every day", "Show my alarms", "Delete all alarms". Stop with "stop" or a click on him. They ring only while AARAV runs and the laptop is awake.

**Sound, screen and music:** "Turn the volume down", "Set the volume to 50", "Increase the brightness" (the laptop's own
screen, never below 10%), "Pause the music", "Next song". Windows has one key for play and pause.

**Start with Windows:** right-click him, "Start with Windows". He greets by the time of day.

**Listening:** when someone is sad, worried or angry he first listens, then offers one small exercise
and asks whether it helped. He is not a therapist and does not diagnose.

**Dance:** "Dance for me". 24 seconds with moonwalk, spins and kicks, to a beat made by the code. Click him
to stop.

**Desktop icon:** `scripts/make_shortcut.ps1` creates it.

**Poetry and light flirting:** "Recite a shayari" gives a classical Urdu couplet. At the start he asks
"Are you a girl or a boy?" and to be told if you are under 18. "Girl" switches light flirting on;
"stop flirting" or an age under 18 ends it. If a woman starts talking later, he offers it once. Right-click > "Light flirting" switches it off.

**Window:** the AARAV character shows when he is listening, thinking or speaking. Press Talk, speak, then press Done. Stop or Esc interrupts thinking and speaking.
Closing the window keeps AARAV in the tray; right-click the A icon to quit, or change this in
Settings.

**Terminal:** `/help` lists the commands. Say "Remember that ..." or type `/remember ...` to save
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

## License
Copyright (C) 2026 Ankit Chaudhary

AARAV's code is free software under the [GNU General Public License, version 3](LICENSE) or, at your option, any later
version. You may use, change and share it, also for money. If you share it or a changed version, keep the copyright
notice and give others the source code under the same licence. It comes without any warranty.

Not covered by this licence:
- **The character picture and the icon** (`src/aarav/ui/assets/aarav.webp`, `assets/aarav.ico`): please use your own
  picture in your version.
- **What you download separately:** Gemma has Google's own terms, and the Hindi voice "Pratham" is for
  non-commercial use only (CC BY-NC-SA). The Whisper models, Ollama and the Python packages have their own licences.
