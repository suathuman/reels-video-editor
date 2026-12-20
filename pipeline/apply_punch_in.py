#!/usr/bin/env python3
"""Disguise jump cuts with alternating punch-in scale, per CUT-SYSTEM.md
section 3.2 ("PUNCH-IN ALTERNANSI"): a same-framing talking-head cut reads as
an obvious jump cut unless something changes. Alternating the crop/scale by
5-10% between consecutive segments reads to a viewer as "two cameras," not a
jump — cheap and effective, no B-roll/insert needed.

Operates on an ALREADY-CUT clip (e.g. clean.mp4 from video-use's render.py)
plus the EDL that produced it, splitting at the EDL's OUTPUT-timeline segment
boundaries and re-encoding each with its own scale, then re-concatenating.
Does not touch render.py itself -- this is a separate downstream pass, same
layering pattern as beautify_face.py / enhance_audio.py / grade.py.

Usage:
  python3.12 apply_punch_in.py <clean.mp4> --edl <edl.json> -o <out.mp4> \
    [--min-scale-diff 0.05] [--max-scale-diff 0.10] [--eye-line 0.35]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def segment_output_windows(edl: dict) -> list[tuple[float, float, str]]:
    """Returns [(output_start, output_end, beat_name), ...] from an EDL whose
    ranges are in RAW source time -- converts to cumulative OUTPUT time."""
    windows = []
    cum = 0.0
    for r in edl["ranges"]:
        dur = r["end"] - r["start"]
        windows.append((cum, cum + dur, r.get("beat", "")))
        cum += dur
    return windows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input", help="already-cut clip (output-timeline positions must match --edl)")
    parser.add_argument("--edl", required=True, help="the edl.json used to produce the input clip")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--min-scale-diff", type=float, default=0.05)
    parser.add_argument("--max-scale-diff", type=float, default=0.10)
    parser.add_argument("--fps", type=int, default=30, help="constant output frame rate (composition fps)")
    parser.add_argument("--eye-line", type=float, default=0.35,
                         help="vertical crop-center bias (0=top, 0.5=true center, 1=bottom); "
                              "spec default 0.35 keeps the crop anchored near eye level, not the geometric center")
    # default = the INPUT's own size (2026-12-14): a fixed 1080x1920 stretched every landscape source
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    args = parser.parse_args()
    if not args.width or not args.height:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", args.input], capture_output=True, text=True, check=True)
        w, h = (int(x) for x in r.stdout.strip().split(",")[:2])
        args.width, args.height = args.width or w, args.height or h

    edl = json.loads(Path(args.edl).read_text(encoding="utf-8"))
    windows = segment_output_windows(edl)
    if len(windows) < 2:
        # one continuous take (or a very short clip): nothing to disguise -> pass through at CFR, not an error
        print("apply_punch_in: single segment — no punch-in needed, copying at constant frame rate", file=sys.stderr)
        run(["ffmpeg", "-y", "-i", args.input, "-vf", f"scale={args.width}:{args.height},fps={args.fps}",
             "-fps_mode", "cfr", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "320k",
             args.output])
        return

    # Alternate scale: 1.00, 1.00+step, 1.00, 1.00+step2, ... clamped to [min,max] diff band.
    scales = []
    step = (args.min_scale_diff + args.max_scale_diff) / 2
    for i in range(len(windows)):
        scales.append(1.00 if i % 2 == 0 else 1.00 + step)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        seg_files = []
        for i, ((start, end, beat), scale) in enumerate(zip(windows, scales)):
            dur = end - start
            # .mov + PCM: segments keep lossless audio (a per-segment AAC encode adds ~21ms priming per
            # segment — 20 segments drifted A/V by 0.1s on raw video8, 2026-12-14); AAC once at the end.
            seg_out = tmp_path / f"seg_{i:03d}.mov"
            if scale > 1.0:
                # crop to 1/scale of the frame, biased toward eye-line vertically, then
                # scale back up to the project's fixed composition size -- net effect is
                # a punch-in on that region. trunc(.../2)*2 forces even crop dimensions
                # (libx264 requires it); the final scale is hardcoded to --width/--height
                # (not a computed iw*scale) so every segment lands on IDENTICAL output
                # dimensions -- required for the concat step below to work cleanly.
                vf = (
                    f"crop=2*trunc(iw/{scale}/2):2*trunc(ih/{scale}/2):"
                    f"(iw-2*trunc(iw/{scale}/2))/2:(ih-2*trunc(ih/{scale}/2))*{args.eye_line},"
                    f"scale={args.width}:{args.height}"
                )
            else:
                # still normalize to the fixed composition size for concat consistency
                vf = f"scale={args.width}:{args.height}"
            # constant frame rate: -ss/-t cut on arbitrary times; without fps= the concat became VFR
            # (avg 23.83 fps on raw video8). Composition fps is 30.
            vf += f",fps={args.fps}"
            run([
                "ffmpeg", "-y", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", args.input,
                "-vf", vf, "-fps_mode", "cfr", "-c:v", "libx264", "-crf", "16", "-preset", "medium",
                "-c:a", "pcm_s16le", "-ar", "48000",
                str(seg_out),
            ])
            seg_files.append(seg_out)
            print(f"  [{i:02d}] {beat or '(unnamed)':>20}  {start:6.2f}-{end:6.2f}  scale={scale:.2f}", file=sys.stderr)

        list_path = tmp_path / "list.txt"
        list_path.write_text("\n".join(f"file '{f}'" for f in seg_files), encoding="utf-8")
        run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "320k",
            args.output,
        ])

    print(f"wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
