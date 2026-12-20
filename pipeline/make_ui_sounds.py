#!/usr/bin/env python3
"""The sounds of the mixed edit (2026-12-17), computed, no sample library: keys (soft typing), send (a click that opens upwards),
impact (a deep, short push under one huge word). Played by SfxTrack.tsx only if the video has sfx = true. Never overwrites a file.

  $VE_PY pipeline/make_ui_sounds.py [--out remotion/public/sfx]"""
import argparse
import wave
from pathlib import Path

import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def band(n: int, lo: float, hi: float) -> np.ndarray:
    f = np.fft.rfftfreq(n, 1 / SR)
    x = np.fft.rfft(rng.standard_normal(n)) * np.exp(-((np.log(np.maximum(f, 1)) - np.log((lo * hi) ** 0.5)) / (np.log(hi / lo) / 2)) ** 2)
    x = np.fft.irfft(x, n)
    return x / np.abs(x).max()


def decay(n: int, ms: float) -> np.ndarray:
    return np.minimum(1, np.arange(n) / (SR * 0.0008)) * np.exp(-np.arange(n) / (SR * ms / 1000))


def keys(sec: float = 2.4) -> np.ndarray:
    out, t = np.zeros(int(sec * SR)), 0.01
    while t < sec - 0.09:
        n, g = int(0.07 * SR), rng.uniform(0.55, 1)
        k = band(n, 1500, 4200) * decay(n, rng.uniform(5, 9)) + 0.5 * band(n, 180, 420) * decay(n, 16)   # the cap and the case under it
        i = int(t * SR)
        out[i:i + n] += g * k
        t += rng.uniform(0.062, 0.115)
    return out


def send() -> np.ndarray:
    n = int(0.24 * SR)
    t = np.arange(n) / SR
    f = 420 + 420 * np.minimum(1, t / 0.07)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * decay(n, 45) + 0.35 * band(n, 1800, 5000) * decay(n, 8)


def impact() -> np.ndarray:
    n = int(0.75 * SR)
    t = np.arange(n) / SR
    f = 46 + 60 * np.exp(-t / 0.045)
    body = np.tanh(1.8 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * decay(n, 170)   # the overtones make it audible on a phone
    knock = np.sin(2 * np.pi * np.cumsum(260 + 240 * np.exp(-t / 0.03)) / SR) * decay(n, 70)
    return 0.5 * body + 0.8 * knock + 0.7 * band(n, 300, 1400) * decay(n, 55)   # a phone plays nothing below about 250 Hz


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "remotion/public/sfx")
    a = ap.parse_args()
    for name, x in (("keys", keys()), ("send", send()), ("impact", impact())):
        p = a.out / f"{name}.wav"
        if p.exists():
            print(f"{p} exists, kept"); continue
        x[-480:] *= np.linspace(1, 0, 480)
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((x / np.abs(x).max() * 0.89 * 32767).astype("<i2").tobytes())
        print(p, f"{len(x) / SR:.2f}s")
