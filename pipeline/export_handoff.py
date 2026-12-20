#!/usr/bin/env python3.12
"""Hand-off package for MANUAL fine-tuning in any editor (OpenCut, Premiere, Resolve, CapCut).

Why: the pipeline is fully automatic, but a creator sometimes wants to nudge one caption or a cut by
hand. OpenCut (opencut-app/opencut-classic, MIT) imports `.srt` and `.ass` (subtitles/srt.ts, ass.ts)
but has no project-file import, so the robust bridge is plain files, not its IndexedDB schema
(31 versions and counting -- see docs/research/2026-12-14-opencut-integration.md).

Writes  $VE_WORK/outputs/<job>-handoff/ :
  clean.mp4            the Stage-1 cut (face/audio/grade done, no overlays)        -- link to it
  final.mp4            the finished render, if it exists                           -- link to it
  captions.srt         phrase captions (same grouping rule as the seam captions: <=4 words,
                       break on sentence punctuation or a >=0.45 s pause)
  captions.ass         same phrases, 1080x1920, karaoke-timed per word (\\kf) -- editors that
                       ignore karaoke tags still get correct phrase timing
  words.srt            one cue per word (for editors that do their own word animation)
  markers.csv / .json  panel switch times (name, start, end, panel type, title) -> timeline markers
  README.txt           what is what

Never overwrites or moves anything: if the hand-off folder exists, a new one with a timestamp
suffix is created next to it.

  python3.12 pipeline/export_handoff.py --job <job>
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_WORDS = 4
PAUSE_BREAK_SEC = 0.45
SENTENCE_END = re.compile(r"[.!?…:;]$")


def ts_srt(t: float) -> str:
    ms = max(0, int(round(t * 1000)))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def ts_ass(t: float) -> str:
    cs = max(0, int(round(t * 100)))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def group_words(words: list[dict]) -> list[list[dict]]:
    groups, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt["start_sec"] - w["end_sec"]) if nxt else 99
        if len(cur) >= MAX_WORDS or SENTENCE_END.search(w["word"]) or gap >= PAUSE_BREAK_SEC or nxt is None:
            groups.append(cur)
            cur = []
    return groups


def write_srt(path: Path, cues: list[tuple[float, float, str]]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for i, (a, b, text) in enumerate(cues, 1):
            f.write(f"{i}\n{ts_srt(a)} --> {ts_srt(b)}\n{text}\n\n")


def write_ass(path: Path, groups: list[list[dict]]) -> None:
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Seam,Inter Black,78,&H0000E5FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    # Alignment 5 = middle-centre; \pos puts it on the split-screen seam (SEAM_FRACTION 0.4 -> y=768).
    lines = [head]
    for g in groups:
        a, b = g[0]["start_sec"], g[-1]["end_sec"]
        parts = []
        for j, w in enumerate(g):
            end = g[j + 1]["start_sec"] if j + 1 < len(g) else w["end_sec"]
            parts.append(f"{{\\kf{max(1, round((end - w['start_sec']) * 100))}}}{w['word']}")
        lines.append(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},Seam,,0,0,0,,{{\\pos(540,768)}}{' '.join(parts)}\n")
    path.write_text("".join(lines), encoding="utf-8")


def resolve_beats(pkg: dict, words: list[dict], duration: float) -> list[dict]:
    """Same rule as Remotion's findWordWindow: case-insensitive substring, Nth occurrence."""
    clean = lambda x: re.sub(r'[.,!?"„“]', "", str(x).lower())
    if pkg.get("scenes"):
        return [{"panel": s.get("panel") or s["layout"], "title": s.get("title") or s.get("brand_name") or "", "trigger": s["layout"], "occurrence": 0,
                 "start_sec": s["start"], "end_sec": s["end"]} for s in pkg["scenes"]]
    out = []
    for b in pkg.get("panel_beats", []):
        matches = [w for w in words if clean(b.get("word", "")) in clean(w["word"])]
        occ = int(b.get("occurrence", 0) or 0)  # 0-based, exactly like wordSync.ts
        t = matches[occ]["start_sec"] if occ < len(matches) else None
        out.append({"panel": b.get("panel"), "title": b.get("title") or b.get("brand_name") or "",
                    "trigger": b.get("word"), "occurrence": occ, "start_sec": t})
    if out:
        out[0]["start_sec"] = 0.0  # first panel covers from t=0 (PanelSequencer rule)
    for i, m in enumerate(out):
        m["end_sec"] = out[i + 1]["start_sec"] if i + 1 < len(out) else duration
    return out


def probe_duration(path: Path) -> float | None:
    if not path.exists():
        return None
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def link_or_copy(src: Path, dst: Path) -> str:
    try:
        os.link(src, dst)
        return "hardlink"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    a = ap.parse_args()
    work = Path(os.environ.get("VE_WORK", str(Path.home() / "reel-editor-work")))
    proj = ROOT / "projects" / a.job
    pkg = json.loads((proj / "package.json").read_text())
    words = json.loads((proj / "word_timings.json").read_text())
    out = work / "outputs" / f"{a.job}-handoff"
    if out.exists():
        out = work / "outputs" / f"{a.job}-handoff-{time.strftime('%Y%m%d-%H%M%S')}"
    out.mkdir(parents=True)

    report = {}
    src_rel = str(pkg.get("talking_head_src", "")).removeprefix("/public/")
    for cand in (work / "remotion-public" / src_rel, ROOT / "remotion" / "public" / src_rel):
        if src_rel and cand.exists():
            report["clean.mp4"] = link_or_copy(cand.resolve(), out / "clean.mp4")
            break
    final = work / "outputs" / f"{a.job}.final.mp4"
    if final.exists():
        report["final.mp4"] = link_or_copy(final.resolve(), out / "final.mp4")

    groups = group_words(words)
    write_srt(out / "captions.srt", [(g[0]["start_sec"], g[-1]["end_sec"], " ".join(w["word"] for w in g)) for g in groups])
    write_srt(out / "words.srt", [(w["start_sec"], w["end_sec"], w["word"]) for w in words])
    write_ass(out / "captions.ass", groups)

    duration = probe_duration(out / "clean.mp4") or float(pkg.get("duration_target_sec") or 0)
    markers = resolve_beats(pkg, words, duration)
    (out / "markers.json").write_text(json.dumps(markers, ensure_ascii=False, indent=2))
    with (out / "markers.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["name", "start", "end", "panel", "trigger"])
        for i, m in enumerate(markers, 1):
            wr.writerow([f"P{i} {m['title']}".strip(), ts_srt(m["start_sec"] or 0), ts_srt(m["end_sec"] or 0), m["panel"], m["trigger"]])

    (out / "README.txt").write_text(
        f"Hand-off for job '{a.job}'.\n"
        "clean.mp4 = cut + face + audio + grade, NO overlays. final.mp4 = finished automatic render.\n"
        "OpenCut: import clean.mp4, then Assets > Captions > import captions.srt or captions.ass.\n"
        "Premiere/Resolve: import captions.srt as a caption track; markers.csv lists the panel switches.\n"
        "captions.ass is positioned on the split-screen seam (y=768 of 1920) with per-word karaoke timing.\n"
        "Edits made by hand here do NOT flow back into the pipeline; for a pipeline change use\n"
        "pipeline/revise.py --job <job> \"...\" instead.\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "files": sorted(p.name for p in out.iterdir()), "media": report,
                      "caption_groups": len(groups), "words": len(words), "markers": len(markers)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
