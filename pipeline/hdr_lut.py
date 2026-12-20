#!/usr/bin/env python3
"""HDR (iPhone HLG / Dolby Vision 8.4 base layer, or PQ) -> SDR BT.709 as a 3D LUT (2026-12-15).

Why: the tonemap chain in video-use's render.py and in qc_export.py needs ffmpeg's `zscale`, which the
Homebrew ffmpeg on this Mac does not have -> every default iPhone HDR clip would have crashed stage 1.
A generated .cube needs only `lut3d`, gives the same result on every machine, and is testable.

Maths: signal -> display light (HLG: inverse OETF + OOTF gamma 1.2 @1000 nit; PQ: ST 2084) -> scaled so
HDR reference white (203 nit, BT.2408) maps just under SDR white -> max-RGB shoulder (no hue shift) that
leaves everything up to KNEE untouched -> BT.2020->709 matrix -> gamma 2.4.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

KNEE, REF_WHITE, SDR_AT_REF = 0.65, 203.0, 0.90
M2020_709 = np.array([[1.660491, -0.587641, -0.072850], [-0.124550, 1.132900, -0.008349], [-0.018151, -0.100579, 1.118730]])


def hlg_to_nits(e: np.ndarray) -> np.ndarray:
    a, b, c = 0.17883277, 0.28466892, 0.55991073
    lin = np.where(e <= 0.5, e * e / 3.0, (np.exp((e - c) / a) + b) / 12.0)
    y = lin @ np.array([0.2627, 0.6780, 0.0593])
    return 1000.0 * lin * np.power(np.maximum(y, 1e-6), 0.2)[..., None]


def pq_to_nits(e: np.ndarray) -> np.ndarray:
    m1, m2, c1, c2, c3 = 2610 / 16384, 2523 / 32, 3424 / 4096, 2413 / 128, 2392 / 128
    p = np.power(np.clip(e, 0, 1), 1 / m2)
    return 10000.0 * np.power(np.maximum(p - c1, 0) / (c2 - c3 * p), 1 / m1)


def tonemap(nits: np.ndarray, peak: float) -> np.ndarray:
    x = nits / REF_WHITE * SDR_AT_REF
    m = x.max(axis=-1, keepdims=True)
    top = peak / REF_WHITE * SDR_AT_REF
    # smooth shoulder from KNEE to 1.0 at `top` (slope 1 at the knee)
    t = np.clip((m - KNEE) / (top - KNEE), 0, 1)
    k = (top - KNEE) / (1 - KNEE)
    sh = KNEE + (1 - KNEE) * (k * t) / (1 + (k - 1) * t)
    return x * np.where(m > KNEE, sh / np.maximum(m, 1e-6), 1.0)


def cube(kind: str, out_dir: Path, n: int = 49) -> Path:
    out = out_dir / f"{kind}_to_709_v1.cube"
    if out.exists():
        return out
    g = np.linspace(0, 1, n)
    b, gr, r = np.meshgrid(g, g, g, indexing="ij")  # .cube: red fastest
    rgb = np.stack([r, gr, b], -1).reshape(-1, 3)
    lin = tonemap(hlg_to_nits(rgb) if kind == "hlg" else pq_to_nits(rgb), 1000.0)
    sdr = np.power(np.clip(lin @ M2020_709.T, 0, 1), 1 / 2.4)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.6f %.6f %.6f" % tuple(v) for v in sdr) + "\n")
    os.replace(tmp, out)
    return out


KIND = {"arib-std-b67": "hlg", "smpte2084": "pq"}


def sdr_filter(transfer: str, cache: Path) -> str | None:
    """ffmpeg filter prefix turning an HDR source into BT.709 yuv420p, or None for SDR sources."""
    kind = KIND.get(transfer)
    if not kind:
        return None
    p = str(cube(kind, cache)).replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
    return (f"scale=in_color_matrix=bt2020:in_range=tv:out_range=pc,format=gbrp10le,lut3d=file='{p}':interp=tetrahedral,"
            "scale=out_color_matrix=bt709:in_range=pc:out_range=tv,format=yuv420p")
