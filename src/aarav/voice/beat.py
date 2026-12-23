"""A drum and bass loop for the dance, made by this code. It is no existing song."""

import numpy as np

RATE = 22050


def drum_loop(beats: int, beats_a_minute: float) -> np.ndarray:
    beat = 60 / beats_a_minute
    out = np.zeros(int((beats * beat + 0.4) * RATE), np.float32)
    noise = np.random.default_rng(7)

    def add(at: float, sound: np.ndarray) -> None:
        start = int(at * beat * RATE)
        part = sound[: len(out) - start]
        out[start : start + len(part)] += part

    def time(seconds: float) -> np.ndarray:
        return np.arange(int(seconds * RATE)) / RATE

    t = time(0.22)
    kick = np.sin(2 * np.pi * (48 * t + 6 * (1 - np.exp(-t * 28)))) * np.exp(-t * 16)
    t = time(0.17)
    snare = (noise.normal(0, 0.4, len(t)) + 0.4 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 24)
    t = time(0.05)
    hat = np.diff(noise.normal(0, 0.2, len(t) + 1)) * np.exp(-t * 90)
    t = time(0.21)
    notes = {n: np.tanh(2 * np.sin(2 * np.pi * 55 * 2 ** (n / 12) * t)) * np.exp(-t * 9) for n in (0, 3, 5, 7, 10)}
    bass = [(0, 0), (0.75, 0), (1.5, 3), (2, 5), (2.75, 7), (3.5, 10)]
    for number in range(beats):
        add(number, 0.8 * kick if number % 2 == 0 else 0.55 * snare)
        add(number, 0.5 * hat)
        add(number + 0.5, 0.35 * hat)
        if number % 4 == 0:
            for at, note in bass:
                if number + at < beats:
                    add(number + at, 0.32 * notes[note])
    add(beats - 0.01, 0.8 * kick)
    return (0.6 * out / np.abs(out).max()).astype(np.float32)
