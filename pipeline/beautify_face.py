#!/usr/bin/env python3
"""Subtle, conservative skin/face smoothing for a talking-head clip.

Uses ffmpeg's edge-aware `smartblur` (blurs flat areas like skin, leaves edges/hair/eyes
sharp), then `maskedmerge`s it back over the original using a soft elliptical mask
centered where a face sits in a typical medium-shot talking-head frame (per the guide:
static tripod, medium/close-up framing, subject roughly centered). This keeps the
smoothing off the background — a global blend would soften walls/windows/text too,
which reads as low-quality. This is a geometric approximation, not real face detection;
if the subject isn't roughly centered, pass --center-x/--center-y to recenter the mask.

`--strength` 0.0-1.0 scales the mask (and therefore the blend amount) — 0.3 default is
deliberately conservative. Raise it only if asked; a heavy hand here reads as fake.
"""
from __future__ import annotations

import argparse
import subprocess
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="input video path")
    parser.add_argument("-o", "--output", required=True, help="output video path")
    parser.add_argument(
        "--strength",
        type=float,
        default=0.3,
        help="mask/blend strength, 0.0-1.0 (default 0.3, subtle)",
    )
    parser.add_argument(
        "--center-x", type=float, default=0.5, help="mask center, fraction of width (default 0.5)"
    )
    parser.add_argument(
        "--center-y",
        type=float,
        default=0.42,
        help="mask center, fraction of height (default 0.42 — a bit above frame middle, where a "
        "face sits in a medium/close-up talking-head shot)",
    )
    parser.add_argument(
        "--radius-x", type=float, default=0.30, help="mask horizontal radius, fraction of width"
    )
    parser.add_argument(
        "--radius-y", type=float, default=0.24, help="mask vertical radius, fraction of height"
    )
    args = parser.parse_args()

    if not 0.0 <= args.strength <= 1.0:
        parser.error("--strength must be between 0.0 and 1.0")

    mask_expr = (
        f"(255*{args.strength})*exp(-4*(pow((X-W*{args.center_x})/(W*{args.radius_x}),2)"
        f"+pow((Y-H*{args.center_y})/(H*{args.radius_y}),2)))"
    )

    # 2026-12-14 graph fix (measured, docs/research/2026-12-14-*): the old graph reused the [orig] label
    # twice and built the mask as format=gray; maskedmerge then got a mismatched format and the mask had
    # NO spatial effect (identical output for any centre/radius, only re-encode noise) — so the step was
    # effectively a no-op on every earlier job. Now: 3-way split, mask in the SAME yuv420p format with the
    # expression on all three planes (geq scales X/Y/W/H per plane, so chroma follows the same oval).
    filter_graph = (
        "format=yuv420p,split=3[orig][masksrc][toblur];"
        # smartblur semantics: strength < 0 sharpens, threshold < 0 filters EDGES, > 0 flat areas. The old
        # ls=-0.3/lt=-1 was a faint edge sharpen. Now: blur flat areas (skin), keep edges (eyes, hair).
        "[toblur]smartblur=lr=1.6:ls=0.85:lt=12:cr=1.6:cs=0.85:ct=12[blurred];"
        f"[masksrc]geq=lum='{mask_expr}':cb='{mask_expr}':cr='{mask_expr}'[mask];"
        "[orig][blurred][mask]maskedmerge"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        args.input,
        "-filter_complex",
        filter_graph,
        # 2026-12-14: no video codec was given -> ffmpeg default libx264 CRF 23, a visible quality step
        # in the middle of the chain (everything around it is CRF 16-18).
        "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a",
        "copy",
        args.output,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        sys.exit(1)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
