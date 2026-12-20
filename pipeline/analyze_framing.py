#!/usr/bin/env python3
"""Face-aware framing for the split-screen talking-head window (added 2026-12-14).

Why: SplitScreenReel used ONE hand-measured constant (`objectPosition "center 62%"`) tuned to a single
creator's DJI framing; its own comment said it does not generalize. Any other camera distance, a
landscape clip, or a different person put the head out of frame. This measures the actual footage and
writes a crop rectangle into the package, so every clip gets its own framing.

Method: MediaPipe FaceLandmarker on frames sampled across the WHOLE clip (default every 0.4s).
Per sample: forehead (lm 10), chin (lm 152), face width (lm 234/454). Hair-top is estimated as
forehead - 0.30 * face height (forehead landmark sits at the hairline, hair volume is above it).
Robust extremes (2nd/98th percentile) instead of a single frame, because people lean and gesture.

Priority order (CLAUDE.md / head-crop memory): the whole head is ALWAYS in frame; then the neck/chin;
then as much body (hands) as fits. A too-small face (wide shot) is zoomed in up to --max-zoom so the
face is a readable size on a phone; a landscape source is cropped around the median face center.

Output (JSON, normalized to the SOURCE frame, 0..1):
  {"crop": {"x":..,"y":..,"w":..,"h":..}, "zoom":.., "face": {...stats}, "warnings": [...]}
The crop rectangle has exactly the window's aspect ratio. Remotion's SplitScreenReel reads
package.json `framing.crop` (falls back to the old constant when absent, so old jobs render unchanged).

Usage:
  $VE_PY pipeline/analyze_framing.py <clean.mp4> [--window 1080x1152] [-o framing.json]
Exit 2 = no face found in enough samples (the result then falls back to a centered crop + a warning).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
os.environ.setdefault("GLOG_minloglevel", "2")  # silence MediaPipe's C++ log spam
from mediapipe import Image, ImageFormat
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

MODEL = Path(__file__).resolve().parent / "models" / "face_landmarker.task"
# x face height (forehead lm 10 -> chin lm 152). 0.30 put the crop top ~40px (of 1920) INTO the real hair on
# video8 (pixel scan: hair-top ~576px, estimate 615px) -> 0.40. Hair volume varies; err on the high side.
HAIR_ABOVE_FOREHEAD = 0.40
# x window height above the hair-top. The seam caption (y 731-805 in the 1920 comp) covers the first ~37px
# of the 1152px window, so the margin = caption overlap (0.032) + visible air (0.035). Checked on full-res
# crops of the v8 final 2026-12-14 (0.05 let the hair touch the caption).
HEAD_MARGIN = 0.067
TARGET_FACE_FRAC = 0.24      # face height (forehead->chin) / window height we aim for at most zoom
MIN_FACE_FRAC = 0.15         # below this the face is too small on a phone -> zoom in


def probe(path: str) -> tuple[int, int, float]:
    """display size (rotation applied) + duration, via ffprobe."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:stream_side_data=rotation:format=duration", "-of", "json", path],
                       capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    st = j["streams"][0]
    w, h = int(st["width"]), int(st["height"])
    rot = next((abs(int(sd.get("rotation", 0))) for sd in st.get("side_data_list", []) if "rotation" in sd), 0)
    if rot in (90, 270):
        w, h = h, w
    return w, h, float(j.get("format", {}).get("duration") or 0)


def keyframe_gap(path: str) -> float:
    """Longest distance between keyframes in the first 20 s (inf if unknown)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey", "-read_intervals", "%+20",
                        "-show_entries", "frame=pts_time", "-of", "csv=p=0", path], capture_output=True, text=True)
    t = [float(x.strip(",")) for x in r.stdout.split() if x.strip(",").replace(".", "", 1).isdigit()]
    return max((b - a for a, b in zip(t, t[1:])), default=float("inf"))


def _detect(lm, img: np.ndarray):
    res = lm.detect(Image(image_format=ImageFormat.SRGB, data=np.ascontiguousarray(img)))
    return res.face_landmarks[0] if res.face_landmarks else None


def detect_any(lm, frame: np.ndarray):
    """Landmarks as [(x, y)] normalized to the FULL frame. MediaPipe's face detector works on a small
    internal input, so a small face in a wide shot (person ~1/4 of the frame height) is missed on the full
    frame; then search overlapping square tiles (60% / 40% of the short side) and map the hit back."""
    h, w = frame.shape[:2]
    p = _detect(lm, frame)
    if p is not None:
        return [(q.x, q.y) for q in p]
    for frac in (0.6, 0.4):
        t = int(min(h, w) * frac)
        stride = max(1, t // 2)
        for y0 in range(0, max(1, h - t + 1), stride):
            for x0 in range(0, max(1, w - t + 1), stride):
                q = _detect(lm, frame[y0:y0 + t, x0:x0 + t])
                if q is not None:
                    return [((x0 + r.x * t) / w, (y0 + r.y * t) / h) for r in q]
    return None


def sample_faces(path: str, every: float, max_samples: int) -> tuple[list[dict], int, int, float]:
    """Decode with ffmpeg at a low resolution and a low fps in ONE pass (seeking a 4K HEVC file per sample
    with OpenCV took 104s for a 161s clip; this is a few seconds). ffmpeg applies rotation metadata."""
    sw, sh, dur = probe(path)
    step = max(every, dur / max_samples) if dur else every
    long_side = 640
    if sw >= sh:
        aw, ah = long_side, int(round(long_side * sh / sw / 2) * 2)
    else:
        ah, aw = long_side, int(round(long_side * sw / sh / 2) * 2)
    # cameras write a keyframe about every second: when samples are further apart than that, decode only those (a 3 min 4K
    # clip: 1-3 s instead of 85 s). The fps filter repeats the last one if a file has fewer.
    only_key = ["-skip_frame", "nokey"] if step >= 1.5 and keyframe_gap(path) <= step else []
    cmd = ["ffmpeg", "-v", "error", *only_key, "-hwaccel", "videotoolbox", "-i", path, "-an", "-vf", f"fps=1/{step:.4f},scale={aw}:{ah}",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    lm = FaceLandmarker.create_from_options(FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL)), running_mode=RunningMode.IMAGE, num_faces=1))
    out, i, fsize = [], 0, aw * ah * 3
    while True:
        buf = proc.stdout.read(fsize)
        if len(buf) < fsize:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(ah, aw, 3)
        p = detect_any(lm, frame)
        if p is not None:
            top, chin = p[10][1], p[152][1]
            fhgt = chin - top
            out.append({"t": round(i * step, 2), "hair": top - HAIR_ABOVE_FOREHEAD * fhgt, "chin": chin, "fh": fhgt,
                        "cx": (p[234][0] + p[454][0]) / 2, "fw": abs(p[454][0] - p[234][0])})
        i += 1
    proc.wait()
    sample_faces.n_frames = i  # type: ignore[attr-defined]
    return out, sw, sh, dur


def plan_crop(faces: list[dict], sw: int, sh: int, win_w: int, win_h: int, max_zoom: float) -> dict:
    warnings: list[str] = []
    win_aspect = win_w / win_h
    src_aspect = sw / sh
    # largest crop with the window's aspect that fits the source (zoom 1)
    if src_aspect > win_aspect:      # source wider -> full height, cut sides
        base_h, base_w = 1.0, (win_aspect * sh) / sw
    else:                            # source taller -> full width, cut top/bottom
        base_w, base_h = 1.0, (sw / win_aspect) / sh
    if not faces:
        warnings.append("no face found — centered crop; check the clip (is it a talking head?)")
        return {"crop": {"x": (1 - base_w) / 2, "y": (1 - base_h) / 2, "w": base_w, "h": base_h}, "zoom": 1.0,
                "warnings": warnings}
    hair = float(np.percentile([f["hair"] for f in faces], 2))       # highest the head goes
    chin = float(np.percentile([f["chin"] for f in faces], 98))      # lowest the chin goes
    fh = float(np.median([f["fh"] for f in faces]))
    cx = float(np.median([f["cx"] for f in faces]))
    cx_lo = float(np.percentile([f["cx"] - f["fw"] / 2 for f in faces], 2))
    cx_hi = float(np.percentile([f["cx"] + f["fw"] / 2 for f in faces], 98))

    zoom = 1.0
    face_frac = fh / base_h
    if face_frac < MIN_FACE_FRAC:
        zoom = min(max_zoom, TARGET_FACE_FRAC / face_frac)
        warnings.append(f"wide shot: face is {face_frac:.0%} of the window -> zoom {zoom:.2f}x "
                        f"(upscaled — sharper if filmed closer)")
    w, h = base_w / zoom, base_h / zoom
    # the head span (hair..chin) + margin must fit; if not, back the zoom off until it does
    need = (chin - hair) + HEAD_MARGIN * h
    if need > h:
        z2 = max(1.0, base_h / (need * 1.05))
        if z2 < zoom:
            zoom = z2
            w, h = base_w / zoom, base_h / zoom
        if (chin - hair) + HEAD_MARGIN * h > h:
            warnings.append("head is taller than the window — hair top kept, chin may be cut (filmed too close)")
    y = hair - HEAD_MARGIN * h                     # head-safety first: hair-top sits just under the top edge
    y = min(max(y, 0.0), 1.0 - h)
    if hair < y:
        warnings.append("hair-top above the frame edge in the SOURCE itself (filmed with no headroom)")
    x = cx - w / 2
    x = min(max(x, 0.0), 1.0 - w)
    if cx_lo < x or cx_hi > x + w:
        warnings.append("subject moves sideways beyond the crop in some samples (face edge cut at times)")
    face_in_win = fh / h
    if chin > 1.0:
        warnings.append("chin/neck is outside the SOURCE frame (filmed too close) — nothing to recover in the edit")
    if face_in_win > 0.5:
        warnings.append(f"very tight close-up: face fills {face_in_win:.0%} of the window (no zoom-out possible)")
    return {"crop": {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}, "zoom": round(zoom, 3),
            "face": {"median_cy": round(float(np.median([(f["hair"] + f["chin"]) / 2 for f in faces])), 4),
                     "median_fw": round(float(np.median([f["fw"] for f in faces])), 4),
                     "hair_p2": round(hair, 4), "chin_p98": round(chin, 4), "median_face_h": round(fh, 4),
                     "median_cx": round(cx, 4), "face_frac_in_window": round(face_in_win, 3)},
            "warnings": warnings}


def full_frame(faces: list[dict], sw: int, sh: int, max_zoom: float) -> dict | None:
    """The speaker filling 1080x1920 (pipeline/scenes.py): crop + the box the head can be in, hair included."""
    if not faces:
        return None
    crop = plan_crop(faces, sw, sh, 1080, 1920, max_zoom)["crop"]
    side = 0.22   # hair beyond the cheek landmarks, in face widths
    return {"crop": crop, "face": {
        "x0": round(float(np.percentile([f["cx"] - (0.5 + side) * f["fw"] for f in faces], 3)), 4),
        "x1": round(float(np.percentile([f["cx"] + (0.5 + side) * f["fw"] for f in faces], 97)), 4),
        "y0": round(float(np.percentile([f["hair"] for f in faces], 2)), 4),
        "y1": round(float(np.percentile([f["chin"] for f in faces], 98)), 4)}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--window", default="1080x1152", help="talking-head window WxH (SplitScreenReel: 1080x1152)")
    ap.add_argument("--every", type=float, default=1.0)
    ap.add_argument("--max-samples", type=int, default=150)
    ap.add_argument("--max-zoom", type=float, default=1.6)
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    ww, wh = (int(v) for v in a.window.lower().split("x"))
    faces, sw, sh, dur = sample_faces(a.video, a.every, a.max_samples)
    res = plan_crop(faces, sw, sh, ww, wh, a.max_zoom)
    res["full"] = full_frame(faces, sw, sh, 1.3)
    res["samples_total"] = getattr(sample_faces, "n_frames", None)
    res.update({"source": {"w": sw, "h": sh, "duration": round(dur, 2)}, "window": {"w": ww, "h": wh},
                "samples": len(faces), "tool": "pipeline/analyze_framing.py"})
    rate = len(faces) / max(1, getattr(sample_faces, "n_frames", 1))
    if rate < 0.5:
        res["warnings"].append(f"face found in only {rate:.0%} of samples")
    txt = json.dumps(res, indent=2, ensure_ascii=False)
    if a.out:
        Path(a.out).write_text(txt + "\n", encoding="utf-8")
    print(txt)
    return 2 if not faces else 0


if __name__ == "__main__":
    sys.exit(main())
