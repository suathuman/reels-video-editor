"""How far does the head jump at each cut? (2026-12-17)

Since the camera stands still (owner: far too much zooming) a jump of the head is in plain view: 21-41 px of 1080 in the median on five
videos, 1-2 px between two ordinary frames. Written to the range as `jump`; scenes.jump_brief() tells the planner where a graphic would
cover a big one, scenes.shots() spends its few changes of size there.
Tried and dropped the same day: sliding the cut inside its pause to the best fitting pair of frames. Only 8-13 of 21-24 cuts have any
room (about 150 ms after a word, 50 ms before the next), and the head simply sits elsewhere in the other take: median 22 -> 22, 21 -> 21, 27 -> 27 px."""
from __future__ import annotations

from pathlib import Path

import numpy as np

FPS = 30
W, H = 540, 960
MODEL = Path(__file__).resolve().parent / "models/face_landmarker.task"


def jump(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b, axis=1).mean())


def measure(ranges: list[dict], raw: Path, hdr: str | None, ff) -> list[dict]:
    import mediapipe as mp
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    det = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(base_options=mpt.BaseOptions(model_asset_path=str(MODEL))))

    def face(t: float) -> np.ndarray | None:
        vf = f"fps={FPS}:start_time=0,scale={W}:{H}" + (f",{hdr}" if hdr else "")
        r = ff(["-hwaccel", "videotoolbox", "-ss", f"{max(0.0, t):.6f}", "-i", raw, "-an", "-vf", vf + ",format=rgb24", "-frames:v", 1, "-f", "rawvideo", "-"])
        if len(r.stdout) < W * H * 3:
            return None
        im = np.frombuffer(r.stdout, np.uint8)[:W * H * 3].reshape(H, W, 3)
        d = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=im.copy()))
        return np.array([[p.x * 1080, p.y * 1920] for p in d.face_landmarks[0]]) if d.face_landmarks else None

    out = [dict(r) for r in ranges]
    for a, b in zip(out, out[1:]):
        x, y = face(a["start"] + (a["frames"] - 1) / FPS), face(b["start"])
        if x is not None and y is not None:
            b["jump"] = round(jump(x, y), 1)
    px = [r["jump"] for r in out if "jump" in r]
    if px:
        print(f"compose: head jump at {len(px)} cuts, median {np.median(px):.0f} px, over 30 px: {sum(p > 30 for p in px)}", flush=True)
    return out
