#!/usr/bin/env python3
"""Sync gate (2026-12-15): is every cut segment in the finished file exactly where the word timings say?

Cross-correlates each EDL segment of the RAW sound with the finished file's sound. This is the check that was
missing while every multi-cut job shipped captions drifting up to ~0.4 s (see compose_cut.py). Works on
clean.mp4 and on the final render (no music/SFX, or quiet SFX, in this format).
  $VE_PY pipeline/verify_sync.py --edl edl_render.json --raw raw.MOV --video clean.mp4 [-o sync.json]
Exit 1 if a confidently matched segment is off by more than --max-ms, or the last segment is cut short.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 16000


def pcm(path: str) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-af", f"aresample={SR}:async=1:first_pts=0,highpass=f=120",
                        "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def segment_lag(raw: np.ndarray, out: np.ndarray, start: float, at: float, dur: float, search: float = 0.8) -> tuple[float, float]:
    a = raw[int(start * SR):int((start + dur) * SR)]
    lo = max(0, int((at - search) * SR))
    b = out[lo:int((at + dur + search) * SR)]
    if len(a) < SR // 5 or len(b) <= len(a):
        return 0.0, 0.0
    a = a - a.mean()
    n = len(a) + len(b)
    c = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)[:len(b) - len(a) + 1]
    cs = np.cumsum(np.r_[0.0, b.astype(np.float64) ** 2])
    c = c / (np.sqrt(np.maximum(cs[len(a):len(a) + len(c)] - cs[:len(c)], 1e-9)) * (np.linalg.norm(a) + 1e-9))
    k = int(np.argmax(c))
    return ((lo + k) / SR - at) * 1000, float(c[k])


def check(edl: dict, raw: str, video: str, max_ms: float) -> dict:
    r, o, t, rows, fails = pcm(raw), pcm(video), 0.0, [], []
    o = np.r_[o, np.zeros(SR, np.float32)]
    for i, x in enumerate(edl["ranges"]):
        d = x["end"] - x["start"]
        m = max(0.0, min(d - 0.06, 2.0))
        # head and tail of each segment (tail = catches speech lost at the end)
        for where, off in (("head", 0.03), ("tail", max(0.03, d - m - 0.03))):
            lag, conf = segment_lag(r, o, x["start"] + off, t + off, m)
            rows.append({"segment": i, "where": where, "at": round(t + off, 2), "lag_ms": round(lag, 1), "corr": round(conf, 2)})
            if conf >= 0.5 and abs(lag) > max_ms:
                fails.append(f"segment {i} ({where}) at {t + off:.2f}s is {lag:+.0f} ms off")
        t += d
    sure = [q for q in rows if q["corr"] >= 0.5]
    if rows and len(sure) < 0.6 * len(rows):
        fails.append(f"only {len(sure)}/{len(rows)} positions could be matched — wrong EDL for this video?")
    if rows and m > 0.3 and rows[-1]["corr"] < 0.5 and rows[-2]["corr"] >= 0.5:
        fails.append("the end of the last segment is missing from the video (speech cut off?)")
    return {"video": video, "max_abs_lag_ms": max((abs(q["lag_ms"]) for q in sure), default=None), "matched": f"{len(sure)}/{len(rows)}",
            "fail": fails, "pass": not fails, "positions": rows}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edl", required=True)
    ap.add_argument("--raw", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--max-ms", type=float, default=40.0, help="about one frame (33 ms)")
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    res = check(json.loads(Path(a.edl).read_text(encoding="utf-8")), a.raw, a.video, a.max_ms)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    print(f"verify_sync: {'PASS' if res['pass'] else 'FAIL'}  max lag {res['max_abs_lag_ms']} ms  matched {res['matched']}")
    for f in res["fail"]:
        print("  FAIL", f)
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
