#!/usr/bin/env python3
"""The speaker of the first seconds as a transparent layer, so the hook text can stand BEHIND the head (2026-12-17).

MODNet (Apache 2.0, Xenova/modnet on Hugging Face, 25 MB, in $VE_WORK/vendor/modnet/) on the CPU: about 0.4 s per frame.
Returns None when the model or the room above the head is missing; the hook text then stands in front, as before.

  "$VE_PY" pipeline/person_layer.py --clip clean.mp4 --out person.webm --sec 4.8
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

MODEL = Path(os.environ.get("VE_WORK", "/nonexistent")) / "vendor/modnet/model.onnx"


def build(clip: Path, out: Path, sec: float) -> Path | None:
    if not MODEL.exists() or not clip.exists():
        return None
    if out.exists() and out.stat().st_mtime > clip.stat().st_mtime and out.stat().st_size > 10_000:
        return out
    import cv2
    import numpy as np
    import onnxruntime as ort
    net = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    name = net.get_inputs()[0].name
    cap = cv2.VideoCapture(str(clip))
    fps, w, h = cap.get(cv2.CAP_PROP_FPS), int(cap.get(3)), int(cap.get(4))
    k = 512 / min(w, h)
    size = tuple(int(round(v * k / 32)) * 32 for v in (w, h))
    tmp = out.with_suffix(".tmp.webm")
    out.parent.mkdir(parents=True, exist_ok=True)
    # only the matte comes from here; the colours come straight from the clip, so the layer has the colours of the picture below it
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-t", f"{sec:.3f}", "-i", str(clip), "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", f"{fps}", "-i", "-",
                           "-filter_complex", "[0:v]format=yuv420p[c];[1:v]format=gray[a];[c][a]alphamerge,format=yuva420p", "-an", "-c:v", "libvpx-vp9", "-crf", "14", "-b:v", "0",
                           "-cpu-used", "4", "-row-mt", "1", "-auto-alt-ref", "0", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(tmp)],
                          stdin=subprocess.PIPE)
    old = None
    for _ in range(int(round(sec * fps))):
        ok, im = cap.read()
        if not ok:
            break
        x = cv2.resize(im, size, interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 127.5 - 1
        a = net.run(None, {name: x.transpose(2, 0, 1)[None]})[0][0, 0]
        old = a if old is None else np.where(np.abs(a - old) < 0.12, 0.5 * a + 0.5 * old, a)   # calm edge while the head stands still
        ff.stdin.write((((cv2.resize(old, (w, h), interpolation=cv2.INTER_CUBIC) - 0.42) / 0.5).clip(0, 1) * 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    if ff.wait():
        return None
    os.replace(tmp, out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clip", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sec", type=float, default=4.8)
    a = ap.parse_args()
    r = build(a.clip, a.out, a.sec)
    print(r or "no person layer")
    sys.exit(0 if r else 1)
