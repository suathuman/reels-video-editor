#!/usr/bin/env python3
"""The creator's own screenshots and screen recordings (2026-12-16).

Put them in a folder beside the clip, named like the clip + "-ekran":
  inbox/video12.MOV
  inbox/video12-ekran/trustmrr-umsatzliste.mov
The file NAME tells the planner what it shows. Portrait clips fill the screen, landscape ones stand above the speaker;
"vollbild" in the name of a landscape clip = crop it to the whole screen (filmed footage, not a screen with text). Originals are only read: a light copy (recordings: first 10 s, no sound,
30 fps) goes to $VE_WORK/remotion-public/<job>/own/ and is offered to the planner as a ui_screenshot src.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

SUFFIX = "-ekran"
VIDEO = {".mov", ".mp4", ".m4v", ".webm", ".mkv"}
IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".heic"}
TALL = "-hoch"  # end of the file name of portrait media: the panel shows a wide window of them instead of a narrow strip
FILL = "vollbild"  # in the file name of a landscape clip: filmed footage that may be cropped to fill the whole screen
SECONDS = 10   # a panel stays 7 s at most


def folder_of(clip: Path) -> Path:
    return clip.with_name(clip.stem + SUFFIX)


def target_dir(public: Path, job: str) -> Path:
    return public / job / "own"


def listed(public: Path, job: str) -> list[str]:
    d = target_dir(public, job)
    return [f"/public/{job}/own/{p.name}" for p in sorted(d.iterdir()) if not p.name.startswith(".")] if d.is_dir() else []


def is_tall(p: Path) -> bool:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation",
                        "-of", "json", str(p)], capture_output=True, text=True)
    try:
        s = json.loads(r.stdout)["streams"][0]
        turned = any(abs(int(x.get("rotation", 0))) % 180 == 90 for x in s.get("side_data_list", []))
        return (s["width"] > s["height"]) if turned else (s["height"] > s["width"])
    except (json.JSONDecodeError, KeyError, IndexError, ValueError):
        return False


def fills_screen(name: str) -> bool:
    stem = Path(name).stem.lower()
    return stem.endswith(TALL) or FILL in stem


def collect(clip: Path, job: str, public: Path) -> tuple[list[str], list[str]]:
    """-> (srcs added now, problems). Files already taken over are left alone."""
    src = folder_of(clip)
    added, problems = [], []
    if not src.is_dir():
        return added, problems
    out = target_dir(public, job)
    for p in sorted(src.iterdir()):
        ext = p.suffix.lower()
        if p.name.startswith(".") or not p.is_file() or ext not in VIDEO | IMAGE:
            continue
        st = p.stat()
        tag = hashlib.sha256(f"{p.name}{st.st_size}{st.st_mtime_ns}".encode()).hexdigest()[:6]
        slug = re.sub(r"[^\w]+", "-", p.stem).strip("-_")[:60] or "aufnahme"
        dst = out / f"{slug}-{tag}{TALL if is_tall(p) else ''}{'.mp4' if ext in VIDEO else '.png'}"
        if dst.exists():
            continue
        out.mkdir(parents=True, exist_ok=True)
        part = dst.with_name("." + dst.stem + ".part" + dst.suffix)
        if ext in VIDEO:   # short recordings repeat, so they never end in a still picture
            cmd = ["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(p), "-t", str(SECONDS), "-an",
                   "-vf", "fps=30,scale='min(1920,iw)':-2", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart", str(part)]
        else:
            cmd = ["sips", "-s", "format", "png", "-Z", "2160", str(p), "--out", str(part)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0 or not part.exists() or not part.stat().st_size:
            problems.append(f"{p.name} could not be read: {(r.stderr.strip().splitlines() or ['no output'])[-1][:160]}")
            continue
        os.replace(part, dst)
        added.append(f"/public/{job}/own/{dst.name}")
    return added, problems
