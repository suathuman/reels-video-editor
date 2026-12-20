#!/usr/bin/env python3
"""Subtle eye-contact correction: nudges the visible iris upward toward the
camera lens, for the common case of reading a script/phone placed below the
webcam. Uses MediaPipe FaceMesh (iris landmarks) to find each eye's iris
center and eye-corner span per frame, then applies a small localized warp
(Gaussian-feathered vertical pixel shift, sampled via cv2.remap) confined to
the eye region — not a learned gaze-redirection model, not a full-face warp.

This is a bounded, small-angle correction: it can make a modest downward gaze
look more like eye contact, but will look artificial if pushed too far or if
the real gaze deviation is large. --strength controls how much; always
self-review a render before trusting it.

Usage: python3.12 correct_gaze.py <input> -o <output> [--strength 0.12] [--max-frames N]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

MODEL_PATH = Path(__file__).resolve().parent / "models" / "face_landmarker.task"

# MediaPipe's 478-point refined face mesh: iris centers + eye-corner indices
# used to measure eye width (so the shift/radius scale with the actual eye
# size in each frame, not a fixed pixel count).
LEFT_IRIS_CENTER = 468
RIGHT_IRIS_CENTER = 473
LEFT_EYE_CORNERS = (33, 133)
RIGHT_EYE_CORNERS = (362, 263)


def build_shift_maps(shape, iris_centers, eye_widths, strength):
    h, w = shape[:2]
    map_x, map_y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))

    for (cx, cy), eye_w in zip(iris_centers, eye_widths):
        if eye_w <= 0:
            continue
        sigma = eye_w * 0.42
        radius = eye_w * 1.05
        shift_px = eye_w * strength

        x0 = max(0, int(cx - radius - 2))
        x1 = min(w, int(cx + radius + 2))
        y0 = max(0, int(cy - radius - 2))
        y1 = min(h, int(cy + radius + 2))
        if x1 <= x0 or y1 <= y0:
            continue

        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
        weight = np.exp(-dist2 / (2 * sigma * sigma))
        weight[dist2 > radius * radius] = 0
        map_y[y0:y1, x0:x1] += shift_px * weight

    return map_x, map_y


def correct_frame(frame, landmarker, strength):
    h, w = frame.shape[:2]
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = landmarker.detect(mp_image)
    if not result.face_landmarks:
        return frame, False

    lm = result.face_landmarks[0]

    def pt(i):
        return lm[i].x * w, lm[i].y * h

    left_iris = pt(LEFT_IRIS_CENTER)
    right_iris = pt(RIGHT_IRIS_CENTER)
    left_w = np.hypot(*(np.subtract(pt(LEFT_EYE_CORNERS[0]), pt(LEFT_EYE_CORNERS[1]))))
    right_w = np.hypot(*(np.subtract(pt(RIGHT_EYE_CORNERS[0]), pt(RIGHT_EYE_CORNERS[1]))))

    map_x, map_y = build_shift_maps(frame.shape, [left_iris, right_iris], [left_w, right_w], strength)
    warped = cv2.remap(frame, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return warped, True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--strength", type=float, default=0.12, help="fraction of eye width to shift the iris upward")
    parser.add_argument("--max-frames", type=int, default=None, help="only process the first N frames (quick preview)")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.input)
    if not cap.isOpened():
        sys.exit(f"error: could not open {args.input}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if args.max_frames:
        total = min(total, args.max_frames)

    silent_path = Path(args.output).with_suffix(".silent.mp4")
    writer = cv2.VideoWriter(str(silent_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

    landmarker = FaceLandmarker.create_from_options(
        FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )
    )

    n = 0
    detected = 0
    while n < total:
        ok, frame = cap.read()
        if not ok:
            break
        out, found = correct_frame(frame, landmarker, args.strength)
        if found:
            detected += 1
        writer.write(out)
        n += 1
        if n % 60 == 0:
            print(f"  {n}/{total} frames ({detected} with a detected face)", file=sys.stderr)

    cap.release()
    writer.release()
    print(f"processed {n} frames, face detected in {detected} ({detected/max(n,1)*100:.0f}%)", file=sys.stderr)

    # Re-mux with the original audio (only meaningful for full-length runs).
    has_audio = args.max_frames is None
    if has_audio:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(silent_path), "-i", args.input,
             "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "copy", "-c:a", "aac", "-shortest", args.output],
            check=True,
        )
        silent_path.unlink()
    else:
        silent_path.rename(args.output)

    print(f"wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
