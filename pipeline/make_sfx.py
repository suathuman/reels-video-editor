#!/usr/bin/env python3
"""Synthesise the SFX set with ffmpeg (2026-12-14) — provenance-clean: generated from noise/sine sources,
no sample library, no licence question. Written to remotion/public/sfx/*.wav (48 kHz mono, peak -1 dBFS;
the playback level is set in SfxTrack.tsx). Idempotent; an existing file is backed up, never lost.

  whoosh  0.42 s  band-limited pink noise, fade-in swell -> quick tail (panel switch)
  pop     0.09 s  short pitched blip with fast decay (emphasis zoom / text pop)
  tick    0.03 s  bright click (counters; reserved)
  thump   0.16 s  low sine knock (snap zoom; reserved)

  python3.12 pipeline/make_sfx.py [--out remotion/public/sfx]
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

RECIPES = {
    "whoosh": ("anoisesrc=c=pink:d=0.42:a=0.9:r=48000",
               "highpass=f=350,lowpass=f=5200,bandpass=f=1800:width_type=o:w=2.2,"
               "afade=t=in:st=0:d=0.30:curve=exp,afade=t=out:st=0.30:d=0.12:curve=exp"),
    "pop":    ("sine=f=740:d=0.09:r=48000",
               "vibrato=f=14:d=0.35,afade=t=in:st=0:d=0.004,afade=t=out:st=0.004:d=0.086:curve=exp,"
               "highpass=f=200"),
    "tick":   ("sine=f=2400:d=0.03:r=48000", "afade=t=in:st=0:d=0.002,afade=t=out:st=0.002:d=0.028:curve=exp"),
    "thump":  ("sine=f=85:d=0.16:r=48000", "afade=t=in:st=0:d=0.005,afade=t=out:st=0.005:d=0.155:curve=exp,"
                                           "lowpass=f=300"),
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "remotion/public/sfx"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, (src, chain) in RECIPES.items():
        dst = out / f"{name}.wav"
        if dst.exists():
            shutil.copy2(dst, dst.with_name(f"{name}.wav.bak-{dt.datetime.now():%Y%m%d-%H%M%S}"))
        tmp = dst.with_name(f"{name}.tmp.wav")
        # two-step: render, then peak-normalise to -1 dBFS (volumedetect -> volume)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-af", chain, "-ac", "1",
                        "-c:a", "pcm_s16le", tmp], check=True)
        r = subprocess.run(["ffmpeg", "-i", tmp, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        peak = next((float(l.split(":")[1].split()[0]) for l in r.stderr.splitlines() if "max_volume" in l), 0.0)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", f"volume={-1.0 - peak:.2f}dB",
                        "-c:a", "pcm_s16le", dst], check=True)
        tmp.unlink()   # our own temp file from this run, not user data
        print(f"{name}: {dst} (peak was {peak:.1f} dBFS -> -1)")


if __name__ == "__main__":
    main()
