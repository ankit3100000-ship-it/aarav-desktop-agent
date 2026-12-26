"""Record the owner reading 12 sentences, to see how well AARAV hears this voice and microphone.

The recordings stay on this laptop, in ~/.aarav/voice-check, and can be deleted with --delete.
Usage: uv run python scripts/my_voice_check.py
"""

import json
import shutil
import sys
import time
import wave
from pathlib import Path

import numpy as np

from aarav.core.config import load_settings
from aarav.voice.speech_input import SAMPLE_RATE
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


def listen(voice: VoiceManager) -> np.ndarray | None:
    """One sentence, caught the same way as in hands-free talk. None after 12 seconds without one."""
    end = time.monotonic() + 12
    return voice.wait_for_sentence(lambda: time.monotonic() > end)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    folder = settings.data_dir / "voice-check"
    if "--delete" in sys.argv:
        shutil.rmtree(folder, ignore_errors=True)
        print("Recordings delete ho gayin.")
        return
    print("12 chhote sentence aayenge. Jaise AARAV se bolte hain, waise hi boliye.")
    print("Har baar SIRF >>> ke aage wala sentence boliye. Enter dabane ki zaroorat nahi,")
    print("chup hote hi agla aa jayega. AARAV khula hai to pehle use Quit kijiye.")
    print(f"Recording sirf is laptop par rahegi: {folder}")
    if input("Shuru karein? (haan / nahi): ").strip().lower() not in {"haan", "han", "ha", "h", "yes", "y"}:
        print("Theek hai, kuch record nahi hua.")
        return
    print("Taiyaari ho rahi hai, thoda rukiye...")
    voice = VoiceManager(settings.voice, settings.data_dir / "models")
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for number, (words, hindi) in enumerate(SENTENCES, 1):
        print(f"\n{number}/12   >>> {words}")
        audio = listen(voice)
        if audio is None:
            print("   Awaaz nahi aayi. Ek baar phir boliye.")
            audio = listen(voice)
        if audio is None:
            audio = np.zeros(0, np.float32)
        save(folder / f"{number:02}.wav", audio)
        heard, loudness = voice.understand(audio), float(np.abs(audio).max(initial=0))
        results.append({"said": hindi, "heard": heard, "loudness": round(loudness, 3)})
        print(f"   Suna: {heard or '(kuch nahi)'}   (awaaz {loudness:.0%})")
    print("\nMic band.")
    text = json.dumps(results, ensure_ascii=False, indent=1)
    (folder / "results.json").write_text(text, encoding="utf-8")
    print("Ho gaya. Recordings hatane ke liye yahi command --delete ke saath chalaiye.")


if __name__ == "__main__":
    main()
