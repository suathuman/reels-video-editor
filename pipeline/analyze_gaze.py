#!/usr/bin/env python3
"""Detect look-away (off-camera gaze) windows in a talking-head clip.

Unlike correct_gaze.py (which nudges the iris pixel-wise, a bounded cosmetic
fix), this is a pure ANALYSIS pass: for each frame, compute a normalized
horizontal gaze ratio per eye (0 = looking toward one corner, 1 = the other,
~0.5 = centered/toward camera) using the same MediaPipe iris landmarks, then
report contiguous time windows where gaze deviates from center beyond
--threshold. Used to find real look-away moments that might be genuinely
CUTTABLE (during a speech pause) versus ones that only correcting can help
with (mid-sentence, cutting would remove spoken words).

Usage:
  python3.12 analyze_gaze.py <video> --threshold 0.18 -o windows.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

MODEL_PATH = Path(__file__).resolve().parent / "models" / "face_landmarker.task"

LEFT_IRIS_CENTER = 468
RIGHT_IRIS_CENTER = 473
LEFT_EYE_CORNERS = (33, 133)
RIGHT_EYE_CORNERS = (362, 263)


def gaze_ratio_pair(frame, landmarker):
    """Returns (left_ratio, right_ratio) or None. Each eye has its own natural
    baseline (camera angle / face asymmetry shift it away from a clean 0.5),
    so callers should compare against THIS clip's own per-eye mean/std, not
    an absolute center."""
    h, w = frame.shape[:2]
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = landmarker.detect(mp_image)
    if not result.face_landmarks:
        return None

    lm = result.face_landmarks[0]

    def pt(i):
        return np.array([lm[i].x * w, lm[i].y * h])

    out = []
    for iris_idx, corners in ((LEFT_IRIS_CENTER, LEFT_EYE_CORNERS), (RIGHT_IRIS_CENTER, RIGHT_EYE_CORNERS)):
        iris = pt(iris_idx)
        c0, c1 = pt(corners[0]), pt(corners[1])
        span = c1 - c0
        span_len = np.linalg.norm(span)
        if span_len < 1e-3:
            out.append(None)
            continue
        t = np.dot(iris - c0, span) / (span_len * span_len)
        out.append(float(t))

    if out[0] is None or out[1] is None:
        return None
    return out[0], out[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("--std-threshold", type=float, default=2.2, help="how many std-devs from this clip's own per-eye baseline counts as look-away")
    parser.add_argument("--min-window-sec", type=float, default=0.15, help="drop flagged windows shorter than this (noise)")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--sample-every", type=int, default=1, help="analyze every Nth frame (1=every frame)")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"error: could not open {args.video}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    landmarker = FaceLandmarker.create_from_options(
        FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
    )

    per_frame = []
    n = 0
    while n < total:
        ok, frame = cap.read()
        if not ok:
            break
        if n % args.sample_every == 0:
            r = gaze_ratio_pair(frame, landmarker)
            per_frame.append((n / fps, r))
        n += 1
        if n % 300 == 0:
            print(f"  {n}/{total}", file=sys.stderr)
    cap.release()

    valid = [(t, r) for t, r in per_frame if r is not None]
    left_vals = np.array([r[0] for _, r in valid])
    right_vals = np.array([r[1] for _, r in valid])
    left_mean, left_std = left_vals.mean(), left_vals.std()
    right_mean, right_std = right_vals.mean(), right_vals.std()
    print(f"  baseline: left mean={left_mean:.3f} std={left_std:.3f} | right mean={right_mean:.3f} std={right_std:.3f}", file=sys.stderr)

    # Build contiguous look-away windows: BOTH eyes must deviate beyond
    # std-threshold from this clip's own per-eye baseline (eyes move together;
    # requiring both cuts down on single-eye landmark noise).
    windows = []
    cur_start = None
    last_t = per_frame[-1][0] if per_frame else 0
    for t, r in per_frame:
        if r is None:
            is_away = False
        else:
            left_dev = abs(r[0] - left_mean) / max(left_std, 1e-6)
            right_dev = abs(r[1] - right_mean) / max(right_std, 1e-6)
            is_away = left_dev > args.std_threshold and right_dev > args.std_threshold
        if is_away and cur_start is None:
            cur_start = t
        elif not is_away and cur_start is not None:
            if t - cur_start >= args.min_window_sec:
                windows.append({"start_sec": round(cur_start, 3), "end_sec": round(t, 3)})
            cur_start = None
    if cur_start is not None and last_t - cur_start >= args.min_window_sec:
        windows.append({"start_sec": round(cur_start, 3), "end_sec": round(last_t, 3)})

    json.dump({
        "fps": fps, "std_threshold": args.std_threshold,
        "baseline": {"left_mean": float(left_mean), "left_std": float(left_std),
                     "right_mean": float(right_mean), "right_std": float(right_std)},
        "windows": windows,
    }, open(args.output, "w"), indent=2)
    print(f"analyzed {len(per_frame)} sampled frames, found {len(windows)} look-away windows", file=sys.stderr)
    for w in windows:
        print(f"  {w['start_sec']:.2f} - {w['end_sec']:.2f}  ({w['end_sec']-w['start_sec']:.2f}s)", file=sys.stderr)


if __name__ == "__main__":
    main()
