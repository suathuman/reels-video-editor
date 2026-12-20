#!/usr/bin/env python3
"""How a video is SPOKEN, measured (2026-12-16): loudness, speed and pause of every sentence, plus the cuts in the picture.

The planner reads the words; this tells it where the speaker speeds up, gets loud or stops, i.e. where the weight lies.
Pure measurement (ffmpeg + stdlib), result cached in projects/<job>/speech.json.
"""
from __future__ import annotations

import array
import json
import math
import os
import re
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATE = 8000


def cuts_of(edl: dict) -> list[float]:
    t, out = 0.0, []
    for r in edl.get("ranges", [])[:-1]:
        t += r["end"] - r["start"]
        out.append(round(t, 3))
    return out


def jumps_of(job: str) -> dict[float, float]:
    """How far the head jumps at each cut (px of 1080, match_cuts.py); empty for clips composed before 2026-12-17."""
    p = Path(os.environ.get("VE_JOBS", "/nonexistent")) / job / "edit/edl_render.json"
    r = json.loads(p.read_text(encoding="utf-8")).get("ranges", []) if p.exists() else []
    return {t: x["jump"] for t, x in zip(cuts_of({"ranges": r}), r[1:]) if x.get("jump") is not None}


def db(samples) -> float:
    return 20 * math.log10(max(1.0, math.sqrt(sum(x * x for x in samples) / max(1, len(samples)))) / 32768)


def raw_time(t: float, ranges: list[dict], end: bool = False) -> float | None:
    """Second of the finished cut -> second of the raw clip. `end`: a word end on a cut belongs to the range before it."""
    out = 0.0
    for r in ranges:
        d = r["end"] - r["start"]
        if t < out + d - (0 if end else 1e-3) or (end and t <= out + d + 1e-3):
            return r["start"] + max(0.0, t - out)
        out += d
    return None


def real_pause(pcm, a: float | None, b: float | None, speech_db: float) -> float | None:
    """Pause as it was SPOKEN. None if unknown: other takes lie between the two words, or somebody talks in the gap."""
    if a is None or b is None or not -0.05 <= b - a <= 4:
        return None
    step = RATE // 20
    blocks = [db(pcm[k:k + step]) for k in range(int((a + 0.1) * RATE), int((b - 0.1) * RATE) - step, step)]
    if sum(x > speech_db - 14 for x in blocks) > 2:
        return None
    return round(max(0.0, b - a), 2)


def profile(words: list[dict], pcm, ranges: list[dict], usual: float | None = None) -> dict:
    """pcm = sound of the RAW clip: in the finished cut pauses are shortened and loudness is levelled, so nothing is left to measure."""
    sents, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if re.search(r"[.!?…]$", w["word"].strip()):
            sents.append(cur); cur = []
    if cur:
        sents.append(cur)
    level = {}
    for i, w in enumerate(words if pcm and ranges else []):
        a, b = raw_time(w["start_sec"], ranges), raw_time(w["end_sec"], ranges, True)
        if a is not None and b is not None and b > a:
            level[i] = db(pcm[int(a * RATE):int(b * RATE)])
    m_db = statistics.median(level.values()) if level else 0.0
    out = []
    for s in sents:
        a, b = words[s[0]]["start_sec"], words[s[-1]]["end_sec"]
        syll = sum(max(1, len(re.findall(r"[aeiouyäöü]+", words[k]["word"].lower()))) for k in s)
        spoken = sum(words[k]["end_sec"] - words[k]["start_sec"] for k in s)
        pause = real_pause(pcm, raw_time(words[s[0] - 1]["end_sec"], ranges, True), raw_time(a, ranges), m_db) if s[0] and level else None
        lv = [level[k] for k in s if k in level]
        out.append({"from": s[0], "to": s[-1], "start": round(a, 2), "end": round(b, 2), "pause_before": pause,
                    "syll_per_sec": round(syll / max(0.2, spoken), 1), "louder": round(statistics.median(lv) - m_db, 1) if lv else None})
    sp = statistics.median([x["syll_per_sec"] for x in out] or [0])
    for x in out:
        x["faster"] = round(x["syll_per_sec"] / sp, 2) if sp else 1.0
    ref = usual or sp   # against this speaker's other videos; the first one is "normal" by definition
    return {"v": 2, "syll_per_sec": sp, "pace": "fast" if sp > ref * 1.1 else "calm" if sp < ref * 0.9 else "normal",
            "measured": bool(level), "sentences": out, "cuts": cuts_of({"ranges": ranges})}


def load(job: str, root: Path = ROOT) -> dict:
    """Profile of a job, measured on its raw clip; cached in speech.json."""
    d = root / "projects" / job
    wt, p = d / "word_timings.json", d / "speech.json"
    if p.exists() and p.stat().st_mtime >= wt.stat().st_mtime:
        old = json.loads(p.read_text(encoding="utf-8"))
        if old.get("v") == 2:
            return old
    meta = json.loads((d / "job.json").read_text(encoding="utf-8")) if (d / "job.json").exists() else {}
    edl = Path(os.environ.get("VE_JOBS", "/nonexistent")) / job / "edit" / "edl_render.json"
    ranges = json.loads(edl.read_text(encoding="utf-8"))["ranges"] if edl.exists() else []
    pcm, raw = None, Path(meta.get("raw_ssd") or "/nonexistent")
    if ranges and raw.is_file() and len({r.get("source") for r in ranges}) == 1:
        b = subprocess.run(["ffmpeg", "-v", "error", "-i", str(raw), "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                           capture_output=True).stdout
        pcm = array.array("h", b[:len(b) // 2 * 2]) or None
    others = {}
    for q in (root / "projects").glob("*/speech.json"):
        if q.parent.name != job:
            o = json.loads(q.read_text(encoding="utf-8"))
            if o.get("v") == 2:
                others[str(o["sentences"][:1])] = o["syll_per_sec"]   # copies of one video count once
    res = profile(json.loads(wt.read_text(encoding="utf-8")), pcm, ranges, statistics.median(others.values()) if len(others) >= 3 else None)
    tmp = p.with_name("speech.json.tmp")
    tmp.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return res


def brief(sp: dict, words: list[dict]) -> list[str]:
    """Only what stands out is told; a table full of +-1 dB would be noise dressed up as a measurement."""
    if not sp["measured"]:
        return []
    out = []
    for x in sp["sentences"]:
        n = [f"{x['louder']:+.0f} dB"] if x["louder"] is not None and abs(x["louder"]) >= 3 else []
        if x["pause_before"] and x["pause_before"] >= 0.8:
            n.append(f"after a pause of {x['pause_before']:.1f}s")
        if x["to"] - x["from"] >= 4 and not 0.8 < x["faster"] < 1.25:
            n.append("slow" if x["faster"] < 1 else "fast")
        if n:
            head = " ".join(words[k]["word"] for k in range(x["from"], min(x["to"], x["from"] + 5) + 1))
            out.append(f"- #{x['from']}-#{x['to']}: {', '.join(n)}: {head} …")
    return ["", "## Sentences spoken differently from the rest (measured on the raw clip; a hint, the meaning decides)", *(out or ["- none, even delivery"])]
