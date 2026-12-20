#!/usr/bin/env python3.12
"""Automatic M8 gate (2026-12-14): the top panel region must never sit still.

Nobody eyeballs a `--auto` render, so the "never static" rule (CLAUDE.md, ANIMATION-SYSTEM.md M8) is
checked on the FINISHED video:
  1. ffmpeg `freezedetect` on the top region only (y 0..SEAM, the panel area) — any freeze >= --freeze-sec
     there is a FAIL (the talking head below always moves, so a whole-frame check would miss it).
  2. per panel hold (resolved exactly like wordSync.ts): mean absolute pixel difference between a frame
     just after the entrance and one just before the next switch, on the panel region at 270 px width.
     Below --min-diff -> WARN (panel content looks the same at start and end of its hold).

  python3.12 pipeline/verify_motion_m8.py --job <job> [--video outputs/<job>.final.mp4]
Exit 1 on FAIL. Writes projects/<job>/motion_m8.json.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEAM_FRACTION = 0.4  # SplitScreenReel.tsx
W, H = 1080, 1920


def clean(s: str) -> str:
    return re.sub(r'[.,!?"„“]', "", str(s).lower())


def panel_windows(pkg: dict, duration: float) -> list[tuple[str, float, float]]:
    if pkg.get("scenes"):   # mixed edit: already resolved (scenes.py)
        return [(s.get("panel") or "speaker", s["start"], s["end"]) for s in pkg["scenes"]]
    words = pkg.get("word_timings") or []
    res = []
    for b in pkg.get("panel_beats") or []:
        m = [w for w in words if clean(b.get("word", "")) in clean(w["word"])]
        occ = int(b.get("occurrence") or 0)
        if occ < len(m):
            res.append((b.get("panel"), m[occ]["start_sec"]))
    res.sort(key=lambda x: x[1])
    out = []
    for i, (t, s) in enumerate(res):
        start = 0.0 if i == 0 else s
        end = res[i + 1][1] if i + 1 < len(res) else duration
        out.append((t, start, end))
    return out


def grab(video: str, t: float, crop_h: int):
    import numpy as np  # only in the venv; panel_windows() is also used by visual_review.py without it
    w = 270
    h = round(crop_h * w / W)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1",
                        "-vf", f"crop={W}:{crop_h}:0:0,scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True)
    return np.frombuffer(r.stdout, np.uint8).astype(float)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--video")
    ap.add_argument("--freeze-sec", type=float, default=1.5)
    ap.add_argument("--min-diff", type=float, default=1.5, help="mean abs gray diff (0-255) start vs end of a hold")
    a = ap.parse_args()
    work = Path(os.environ.get("VE_WORK", str(Path.home() / "reel-editor-work")))
    video = a.video or str(work / "outputs" / f"{a.job}.final.mp4")
    pkg = json.loads((ROOT / "projects" / a.job / "package.json").read_text())
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                               capture_output=True, text=True).stdout.strip())
    crop_h = round(H * SEAM_FRACTION)

    fd = subprocess.run(["ffmpeg", "-v", "info", "-i", video, "-vf",
                         f"crop={W}:{crop_h}:0:0,freezedetect=n=-55dB:d={a.freeze_sec}", "-map", "0:v:0", "-f", "null", "-"],
                        capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", fd)]
    ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", fd)]
    freezes = [(s, ends[i] if i < len(ends) else dur) for i, s in enumerate(starts)]

    # mixed edit: only where a graphic fills the top region; a calm wall above a talking speaker is no defect
    graphic = [s["layout"] in ("split", "full") for s in pkg.get("scenes") or []]
    wins = panel_windows(pkg, dur)
    if graphic:
        freezes = [(max(s, a0), min(e, b0)) for s, e in freezes for g, (_, a0, b0) in zip(graphic, wins)
                   if g and min(e, b0) - max(s, a0) >= a.freeze_sec]
    holds = []
    for n, (t, s, e) in enumerate(wins):
        if e - s < 1.2 or (graphic and not graphic[n]):
            continue
        a0, a1 = s + 0.55, e - 0.15
        d = float(abs(grab(video, a0, crop_h) - grab(video, a1, crop_h)).mean())
        holds.append({"panel": t, "start": round(s, 2), "end": round(e, 2), "diff": round(d, 2),
                      "ok": d >= a.min_diff})
    fail = bool(freezes)
    warn = [h for h in holds if not h["ok"]]
    report = {"video": video, "video_mtime": os.path.getmtime(video), "freezes_top_region": freezes, "holds": holds,
              "status": "FAIL" if fail else ("WARN" if warn else "PASS")}
    (ROOT / "projects" / a.job / "motion_m8.json").write_text(json.dumps(report, indent=2))
    print(f"motion M8 [{a.job}] -> {report['status']}")
    for s, e in freezes:
        print(f"  FAIL top region frozen {s:.2f}-{e:.2f}s")
    for h in holds:
        print(f"  {'ok  ' if h['ok'] else 'WARN'} {h['panel']:<15} {h['start']:6.2f}-{h['end']:6.2f}s  start-vs-end diff {h['diff']}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
