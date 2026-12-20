#!/usr/bin/env python3
"""Panel motion test (2026-12-16): render every panel type once for 7 s and measure that none of them ever sits still.

  python3.12 pipeline/verify_panel_motion.py            # ~1 min; exit 1 if a panel stands still
  python3.12 pipeline/verify_panel_motion.py --reuse    # measure the last rendered sheet again

Why: the M8 gate checks finished videos. A panel type that freezes is only found when a customer video fails on it
(brand_card without a logo, 11.6-13.6 s, found by replaying a clip from scratch). Run this after touching a panel.
Two numbers per panel, on the readable band only (the decoration at the top must not be what saves a panel):
  still  = longest stretch in which the band does not visibly change, limit --max-still
  median = median frame-to-frame change, for comparing panels
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 768, 30
BAND = (248, 720)        # PANEL_SAFE in panelKit.tsx
ENTRANCE = 1.2           # s; every panel moves while it arrives
VISIBLE = 0.2            # mean abs grey change of the band between frames 0.2 s apart. Calibrated on the brand_card that
                         # failed the M8 gate in a real video: 0.14-0.16; a counter with a light across it: 2-3


def longest_still(diffs: list[float], fps: float, limit: float) -> float:
    best = run = 0
    for d in diffs:
        run = run + 1 if d < limit else 0
        best = max(best, run)
    return best / fps


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--reuse", action="store_true")
    ap.add_argument("--max-still", type=float, default=0.8)
    a = ap.parse_args()
    if "VE_WORK" not in os.environ:
        print("error: source pipeline/ssd_env.sh first", file=sys.stderr)
        return 1
    import numpy as np
    out = Path(os.environ["VE_TESTS"]) / "panel-motion.mp4"
    names = re.findall(r'\{ name: "([^"]+)", C:', (ROOT / "remotion/src/motion/panels/PanelGallery.tsx").read_text(encoding="utf-8"))
    if not (a.reuse and out.exists()):
        r = subprocess.run(["npx", "remotion", "render", "PanelGallery", str(out), "--props", json.dumps({"plain": True}),
                            f"--public-dir={os.environ['VE_WORK']}/remotion-public", "--gl=angle", "--concurrency=4", "--crf=16",
                            "--scale=0.5", "--muted"], cwd=ROOT / "remotion", capture_output=True, text=True)
        if r.returncode:
            print((r.stdout + r.stderr)[-1500:])
            return 1
    w, h, rows = W // 2, H // 2, -(-len(names) // 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-vf", f"fps={FPS // 3}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, rows * h, 2 * w).astype(np.int16)
    fps, bad = FPS / 3, 0
    print(f"{'panel':<22}{'still s':>8}{'median':>8}")
    for i, n in enumerate(names):
        y, x = (i // 2) * h, (i % 2) * w
        c = v[int(ENTRANCE * fps):, y + BAND[0] // 2:y + BAND[1] // 2, x:x + w]
        d = [float(abs(c[k + 2] - c[k]).mean()) for k in range(len(c) - 2)]
        s = longest_still(d, fps, VISIBLE)
        ok = s <= a.max_still
        bad += not ok
        print(f"{n:<22}{s:8.1f}{float(np.median(d)):8.2f}  {'ok' if ok else 'STANDS STILL'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
