#!/usr/bin/env python3
"""verify_cut.py — measure a finished Stage-1 cut instead of trusting the plan.

Checks (all on the REAL rendered file):
  - dead air: every silence > --max-gap (default 0.45s) inside the speech span, with its position
    and the words around it (from word_timings.json) — this is how hidden-pause bugs that slipped
    through show up ("Jetzt" 11.6s shipped twice before this existed)
  - caption coverage: speech regions with no word_timings word over them (dropped/orphaned words)
  - loudness: integrated LUFS + true peak vs the -14 / -1.0 spec
  - A/V duration mismatch > 1 frame
Exit code 1 if any hard failure, so run_stage1.py stops on it.

Gap detection uses Silero VAD when run with the video-use venv ($VE_PY), else a floor-relative threshold.
Usage: $VE_PY pipeline/verify_cut.py clean.mp4 --word-timings projects/<job>/word_timings.json [-o report.json]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


def ff(args: list[str]) -> str:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-f", "null", "-"], capture_output=True, text=True)
    return r.stderr


def probe_dur(path: str, stream: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    try:
        return float(r.stdout.strip().splitlines()[0])
    except (ValueError, IndexError):
        return float("nan")


def silences(path: str, noise_db: float, min_d: float) -> list[tuple[float, float]]:
    log = ff(["-i", path, "-af", f"silencedetect=noise={noise_db}dB:d={min_d}", "-vn"])
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    return list(zip(starts, ends + [float("inf")] * (len(starts) - len(ends))))


def vad_gaps(path: str, min_d: float) -> list[tuple[float, float]] | None:
    """Non-speech stretches between Silero-VAD speech regions. Immune to room-tone level — an absolute
    silencedetect threshold misses pauses when the (compressed + normalised) room sits above it:
    a 2.5s pause in pink noise was reported as 0 gaps by the -38 dB version (negative test 2026-12-13)."""
    try:
        from faster_whisper.audio import decode_audio
        from faster_whisper.vad import VadOptions, get_speech_timestamps
    except Exception:
        return None
    sr = 16000
    a = decode_audio(path, sampling_rate=sr)
    ts = get_speech_timestamps(a, VadOptions(threshold=0.4, min_silence_duration_ms=int(min_d * 1000 * 0.8),
                                             speech_pad_ms=30, min_speech_duration_ms=60))
    reg = [(t["start"] / sr, t["end"] / sr) for t in ts]
    return [(e0, s1) for (_, e0), (s1, _) in zip(reg, reg[1:]) if s1 - e0 >= min_d]


SPEECH_LIKE_DB = 12.0


def mean_volume_db(path: str, start: float, dur: float) -> float:
    log = ff(["-ss", f"{start:.3f}", "-t", f"{max(0.05, dur):.3f}", "-i", path, "-vn", "-af", "volumedetect"])
    m = re.search(r"mean_volume: (-?[\d.]+) dB", log)
    return float(m.group(1)) if m else -99.0


def noise_floor_db(path: str) -> float:
    log = ff(["-i", path, "-af", "astats=metadata=1:reset=0.05,ametadata=print:key=lavfi.astats.Overall.RMS_level", "-vn"])
    vals = sorted(float(x) for x in re.findall(r"RMS_level=(-?[\d.]+)", log) if x not in ("-inf",))
    return vals[len(vals) // 10] if vals else -60.0


def loudness(path: str) -> tuple[float, float]:
    log = ff(["-i", path, "-af", "ebur128=peak=true", "-vn"])
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
    return (float(i[-1]) if i else float("nan"), float(tp[-1]) if tp else float("nan"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--word-timings")
    ap.add_argument("--max-gap", type=float, default=0.45)
    ap.add_argument("--noise-db", type=float, default=-38)
    ap.add_argument("-o", "--output")
    a = ap.parse_args()

    words = json.loads(Path(a.word_timings).read_text()) if a.word_timings else []
    first = words[0]["start_sec"] if words else 0.0
    last = words[-1]["end_sec"] if words else float("inf")
    fails, warns = [], []

    raw_gaps = vad_gaps(a.video, a.max_gap)
    method = "silero-vad"
    if raw_gaps is None:   # no faster-whisper in this interpreter -> relative threshold: floor + 8 dB
        floor = noise_floor_db(a.video)
        thr = max(a.noise_db, floor + 8)
        raw_gaps = silences(a.video, thr, a.max_gap)
        method = f"silencedetect @ {thr:.0f} dB (floor {floor:.0f} dB)"
    gaps = [(s, e) for s, e in raw_gaps if s > first + 0.05 and e < last - 0.05]
    overall_db = mean_volume_db(a.video, 0, probe_dur(a.video, "a:0") or 9999)
    for s, e in gaps:
        before = next((w["word"] for w in reversed(words) if w["end_sec"] <= s + 0.15), "?")
        after = next((w["word"] for w in words if w["start_sec"] >= e - 0.15), "?")
        msg = f"dead air {e - s:.2f}s at {s:.2f}-{e:.2f} between `{before}` and `{after}`"
        stretched = [w for w in words if w["start_sec"] < e and w["end_sec"] > s and w["end_sec"] - w["start_sec"] > 0.8]
        if stretched:  # the classic shipped bug: an ASR word span hiding the pause (CLAUDE.md "Mandatory check")
            msg += " — hidden pause inside " + ", ".join(f"`{w['word']}` ({w['end_sec'] - w['start_sec']:.2f}s)" for w in stretched)
        # energy cross-check (2026-12-13), RELATIVE to this file's own level: on real shipped voices Silero
        # called soft speech "non-speech" (gap 3-8 dB below the file's mean); a loud room-noise pause sat 18 dB
        # below, true dead air 30+ dB below. Within SPEECH_LIKE_DB of the mean = listen-check note, not FAIL.
        level = mean_volume_db(a.video, s, e - s)
        if method == "silero-vad" and level > overall_db - SPEECH_LIKE_DB:
            warns.append(f"VAD found no speech at {s:.2f}-{e:.2f} ({e - s:.2f}s) but it is audible ({level:.0f} dB) — "
                         f"soft speech/breath/laugh? listen before cutting")
            continue
        msg += f" [{level:.0f} dB]"
        (fails if e - s > 0.9 else warns).append(msg)

    if words:
        for prev, nxt in zip(words, words[1:]):
            hole = nxt["start_sec"] - prev["end_sec"]
            if hole > 1.0 and not any(s <= prev["end_sec"] + 0.2 and e >= nxt["start_sec"] - 0.2 for s, e in gaps):
                warns.append(f"caption hole {hole:.2f}s after `{prev['word']}` @ {prev['end_sec']:.2f}s with audible audio — "
                             f"a word may be missing from word_timings")

    lufs, tp = loudness(a.video)
    if not (-15.0 <= lufs <= -13.0):
        fails.append(f"loudness {lufs:.2f} LUFS (spec -14 ±1)")
    if tp > -0.9:
        fails.append(f"true peak {tp:.2f} dBTP (spec <= -1.0)")
    vd, ad = probe_dur(a.video, "v:0"), probe_dur(a.video, "a:0")
    if abs(vd - ad) > 1 / 30 + 0.02:
        warns.append(f"A/V duration mismatch: video {vd:.3f}s vs audio {ad:.3f}s")

    rep = {"video": a.video, "gap_method": method, "lufs": lufs, "true_peak": tp, "video_dur": vd, "audio_dur": ad,
           "gaps_over_threshold": [[round(s, 2), round(e, 2)] for s, e in gaps], "fail": fails, "warn": warns,
           "pass": not fails}
    if a.output:
        Path(a.output).write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n")
    print(f"verify_cut: {'PASS' if not fails else 'FAIL'}  LUFS {lufs:.2f}  TP {tp:.2f}  gaps>{a.max_gap}s: {len(gaps)}  [{method}]")
    for m in fails:
        print("  FAIL", m)
    for m in warns:
        print("  warn", m)
    raise SystemExit(0 if not fails else 1)


if __name__ == "__main__":
    main()
