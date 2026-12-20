#!/usr/bin/env python3
"""Opening check (2026-12-16, HOOK-SYSTEM.md 'first frame = cover'): eyes open and speech starting right away.

  $VE_PY pipeline/verify_opening.py --video clean.mp4 --words word_timings.json [-o opening.json]

Advice only (exit 0 also with findings; 2 = could not measure). The first frame is what people see before they decide to
stay and what Instagram may pick as the cover; a half-closed eye or a silent half second costs viewers.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BLINK = 0.2         # MediaPipe eyeBlink score. Measured here (glasses, looking slightly down): open 0.03-0.06, half shut 0.25, shut 0.47
FIRST_WORD = 0.35   # s


def judge(blinks: list[float | None], first_word: float) -> list[str]:
    out = []
    if not blinks or blinks[0] is None:
        out.append("no face found in the first frame")
    elif blinks[0] > BLINK:
        n = next((i for i, b in enumerate(blinks) if b is not None and b <= BLINK), None)
        out.append("eyes (half) closed in the first frame" + (f", open from frame {n}" if n else ""))
    if first_word > FIRST_WORD:
        out.append(f"first word only after {first_word:.2f}s")
    return out


def blink_scores(video: str, frames: int) -> list[float | None]:
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    opt = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(Path(__file__).parent / "models/face_landmarker.task")),
                                       output_face_blendshapes=True, num_faces=1)
    cap, out = cv2.VideoCapture(video), []
    with vision.FaceLandmarker.create_from_options(opt) as lm:
        for _ in range(frames):
            ok, img = cap.read()
            if not ok:
                break
            r = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
            s = {c.category_name: c.score for c in r.face_blendshapes[0]} if r.face_blendshapes else {}
            out.append(round(min(s["eyeBlinkLeft"], s["eyeBlinkRight"]), 2) if s else None)
    cap.release()
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--words", required=True)
    ap.add_argument("--frames", type=int, default=15)
    ap.add_argument("-o", "--out")
    a = ap.parse_args()
    try:
        blinks = blink_scores(a.video, a.frames)
        first = json.loads(Path(a.words).read_text(encoding="utf-8"))[0]["start_sec"]
    except Exception as e:  # noqa: BLE001
        print(f"opening: not measured ({type(e).__name__}: {e})")
        return 2
    res = {"findings": judge(blinks, first), "blink": blinks, "first_word_sec": first}
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print("opening: " + ("; ".join(res["findings"]) or "OK") + f"  (blink {blinks[0] if blinks else None}, first word {first:.2f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
