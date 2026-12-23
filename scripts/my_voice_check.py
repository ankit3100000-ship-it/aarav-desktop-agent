"""Record the owner reading 12 sentences, to see how well AARAV hears this voice and microphone.

The recordings stay on this laptop, in ~/.aarav/voice-check, and can be deleted with --delete.
Usage: uv run python scripts/my_voice_check.py
"""

import json
import shutil
import sys
import wave
from pathlib import Path

import numpy as np

from aarav.core.config import load_settings
from aarav.voice.speech_input import SAMPLE_RATE, record
from aarav.voice.voice_manager import VoiceManager

SENTENCES = [
    ("Dance karo", "डांस करो"),
    ("Thoda naach ke dikhao", "थोड़ा नाच के दिखाओ"),
    ("Ek shayari sunao", "एक शायरी सुनाओ"),
    ("Main aaj bahut khush hoon", "मैं आज बहुत खुश हूँ"),
    ("Aaj office mein bahut kaam tha", "आज ऑफिस में बहुत काम था"),
    ("Tum kya kar rahe ho", "तुम क्या कर रहे हो"),
    ("Chrome kholo", "क्रोम खोलो"),
    ("Mere downloads mein resume dhoondo", "मेरे डाउनलोड्स में रिज्यूमे ढूंढो"),
    ("Awaaz kam karo", "आवाज़ कम करो"),
    ("Kal subah saat baje jaga dena", "कल सुबह सात बजे जगा देना"),
    ("Mujhe koi achhi film batao", "मुझे कोई अच्छी फिल्म बताओ"),
    ("Main thoda thak gaya hoon", "मैं थोड़ा थक गया हूँ"),
]


def save(path: Path, audio: np.ndarray) -> None:
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(SAMPLE_RATE)
        file.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    folder = settings.data_dir / "voice-check"
    if "--delete" in sys.argv:
        shutil.rmtree(folder, ignore_errors=True)
        print("Recordings delete ho gayin.")
        return
    print("12 chhote sentence aayenge. Jaise AARAV se bolte hain, waise hi boliye.")
    print(f"Recording sirf is laptop par rahegi: {folder}")
    if input("Shuru karein? (haan / nahi): ").strip().lower() not in {"haan", "han", "ha", "h", "yes", "y"}:
        print("Theek hai, kuch record nahi hua.")
        return
    folder.mkdir(parents=True, exist_ok=True)
    sounds = []
    for number, (words, _) in enumerate(SENTENCES, 1):
        input(f"\n{number}/12  Boliye:  {words}\n   Enter dabaiye, phir boliye...")
        audio = record(lambda: input("   [Mic ON] bol kar Enter dabaiye "), 15)
        save(folder / f"{number:02}.wav", audio)
        sounds.append(audio)
    print("\nMic band. Ab dekhte hain AARAV ne kya suna (pehli baar thoda time lagta hai)...\n")
    voice = VoiceManager(settings.voice, settings.data_dir / "models")
    results = []
    for (words, hindi), audio in zip(SENTENCES, sounds, strict=True):
        heard, loudness = voice.understand(audio), float(np.abs(audio).max(initial=0))
        results.append({"said": hindi, "heard": heard, "loudness": round(loudness, 3)})
        print(f"Bola: {words}\nSuna: {heard}   (awaaz {loudness:.0%})\n")
    text = json.dumps(results, ensure_ascii=False, indent=1)
    (folder / "results.json").write_text(text, encoding="utf-8")
    print("Ho gaya. Recordings hatane ke liye yahi command --delete ke saath chalaiye.")


if __name__ == "__main__":
    main()
