#!/usr/bin/env python3
"""Lay a quiet room-tone bed under a cut talking-head clip, per CUT-SYSTEM.md
§3.1 / AUDIO-SYSTEM.md §4: even with clean cuts, two segments' ambient noise
floor can differ by just 10-15ms of level and still read as an audible "air
change" at each cut. A very quiet (-38dB) looped ambient bed taken from the
clip's OWN quietest moment, mixed under the whole track, acoustically glues
cuts together without being consciously audible.

Only worth running on jobs with a real cut density (CUT-SYSTEM.md's own
guidance: apply "if a job's cut density warrants it" -- a 2-3 cut video
doesn't need this, a 15+ cut video benefits).

Usage:
  python3.12 add_room_tone.py <input.mp4> -o <output.mp4> [--level -38dB] \
    [--silence-source <quiet-region.wav>]
  # if --silence-source is omitted, auto-finds the quietest ~0.5s window in
  # the input itself via ffmpeg's silencedetect.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def find_quietest_window(input_path: str, min_duration: float = 0.5) -> tuple[float, float] | None:
    result = subprocess.run(
        ["ffmpeg", "-i", input_path, "-af",
         f"silencedetect=noise=-35dB:d={min_duration}", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", result.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", result.stderr)]
    if not starts or not ends:
        return None
    # pair them up, prefer the longest silent window
    windows = list(zip(starts, ends[: len(starts)]))
    windows.sort(key=lambda w: w[1] - w[0], reverse=True)
    return windows[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--level", default="-38dB", help="room tone mix level (default -38dB, per spec)")
    parser.add_argument("--silence-source", help="optional: use this file's audio as the loop source instead of auto-detecting a quiet window in the input")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        loop_src = args.silence_source

        if not loop_src:
            window = find_quietest_window(args.input)
            if window is None:
                print("warning: no silent window >=0.5s found in input; skipping room tone, copying input as-is", file=sys.stderr)
                subprocess.run(["cp", args.input, args.output], check=True)
                return
            start, end = window
            dur = end - start
            print(f"  using quietest window {start:.2f}-{end:.2f} ({dur:.2f}s) as room tone source", file=sys.stderr)
            loop_src = str(tmp_path / "roomtone_src.wav")
            subprocess.run(
                ["ffmpeg", "-y", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", args.input,
                 "-vn", loop_src],
                check=True,
            )

        subprocess.run(
            [
                "ffmpeg", "-y", "-i", args.input,
                "-stream_loop", "-1", "-i", loop_src,
                "-filter_complex",
                # normalize=0 is mandatory: ffmpeg's amix defaults to normalize=1,
                # which auto-attenuates ALL inputs by ~1/N regardless of their
                # actual level (silently undoing enhance_audio.py's -14 LUFS
                # loudnorm pass -- caught for real when a job's post-room-tone
                # measurement came back at -19.95 LUFS despite measuring -14.07
                # immediately before this step).
                f"[1:a]volume={args.level}[rt];[0:a][rt]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]",
                # .wav -> .wav (compose_cut.py) stays lossless; video input keeps its picture
                *(["-map", "[aout]", "-c:a", "pcm_s24le"] if args.output.endswith(".wav") else
                  ["-map", "0:v:0", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k"]),
                args.output,
            ],
            check=True,
        )
    print(f"wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
