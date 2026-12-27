# AARAV

<img src="src/aarav/ui/assets/aarav.webp" alt="AARAV, an illustrated man with glasses, sitting behind a laptop" width="300" align="right">

**Your AI. Your Computer. Your Control.**

AARAV is a personal AI companion for Windows 11. He walks on your desktop as a 3D character, listens, and talks
back in Hindi, Hinglish or English. The AI model, the hearing and the voice run on your own laptop, with no paid services.

*AARAV aapke laptop par rehne wala AI saathi hai. Boliye, wo sunta hai, jawab deta hai aur kaam karta hai.*

**Status:** a personal learning project that works on the author's laptop. It has not been tested on other computers.

<br clear="right">

## What AARAV can do

| | Say or type | What he does |
|---|---|---|
| 💬 **Talks** | anything, with Hands-free on | Listens and replies aloud, without a button |
| 🌐 **Answers questions** | "Taj Mahal kisne banwaya tha?" | Looks in Wikipedia and shows the source |
| 🔎 **Searches the web** | "Internet par search karo Virat Kohli" | Searches the whole web and shows links (needs your own free key) |
| 📰 **News and weather** | "Aaj ki khabar sunao", "Kal Delhi ka mausam kaisa rahega" | Reads headlines and the forecast |
| 📂 **Opens apps and files** | "Chrome kholo", "Mera resume kholo" | Opens apps from the Start menu; finds and opens documents, pictures, music and videos |
| ⏰ **Alarms and reminders** | "Kal subah 6 baje jaga dena" | Rings while he is running and the laptop is awake |
| 🔊 **Sound, screen, music** | "Awaaz kam karo", "Brightness badhao", "Agla gaana" | Changes volume, brightness and the song |
| 🧠 **Remembers** | "Yaad rakhna ki mujhe chai pasand hai" | Saves it only after you say yes; you can see, change and delete it |
| 🤝 **Listens when you are low** | "Main bahut dukhi hoon" | Listens first, then offers one small exercise |
| 🎭 **Has fun** | "Shayari sunao", "Dance karo" | Recites a couplet, or dances for 24 seconds |
| 👋 **Greets you** | "Start with Windows" in his menu | Starts with the laptop and greets by the time of day |

Light flirting is part of him too. It is for adults, ends with "band karo", and can be switched off in the menu.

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
