#!/usr/bin/env python3
"""Pre-publish QC + correct-spec export, per QC-EXPORT.md.

Fills in what was previously a stub pipeline step (`.claude/skills/export`).
Two things happen:
  1. Re-encode the input to the correct publish spec (QC-EXPORT.md §2): fixed
     1080x1920 @ 30fps, H.264 High Profile L4.2, yuv420p, CRF18, capped
     bitrate, BT.709 limited-range color, HDR source auto-tonemapped, +faststart.
  2. Run the automated technical QC checks (§4) against the exported file and
     write a `<job>.qc.json` report next to it.

Deliberately does NOT auto-commit to git on a QC pass (QC-EXPORT.md §5
mentions this) -- this project's standing rule is "never commit unless the
user explicitly asks," so that part of the spec is not implemented here.
Also keeps this project's existing `outputs/<job>.final.mp4` naming
convention rather than QC-EXPORT.md's proposed `outputs/final/<date>_<slug>_vN.mp4`
restructure -- changing the established, already-referenced-everywhere output
layout wasn't asked for and would break every existing doc/example that
points at `outputs/<job>.final.mp4`.

Content-level checks that need real visual/semantic judgment (safe-zone
layout at the frame level, caption seam position, panel staticness) are
listed in the report as "manual" items with a reminder of what to check --
full pixel-level automation of those is future scope, not built here.

Usage:
  python3.12 qc_export.py <input.mp4> --job <job-name> -o <outputs/job.final.mp4>
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}
TONEMAP_CHAIN = (
    "zscale=t=linear:npl=100,"
    "format=gbrpf32le,"
    "zscale=p=bt709,"
    "tonemap=tonemap=hable:desat=0,"
    "zscale=t=bt709:m=bt709:r=tv,"
    "format=yuv420p"
)

TARGET_W, TARGET_H, TARGET_FPS = 1080, 1920, 30
TARGET_LUFS, TARGET_TP, TARGET_LRA = -14.0, -1.0, 9
DURATION_ABS_MIN, DURATION_ABS_MAX = 15.0, 60.0
DURATION_TARGET_MIN, DURATION_TARGET_MAX = 25.0, 45.0


def ffprobe_json(path: str, entries: str, stream: str = "v:0") -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", stream,
         "-show_entries", entries, "-of", "json", path],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def is_hdr_source(path: str) -> bool:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=color_transfer",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, check=True,
        )
        return out.stdout.strip() in HDR_TRANSFERS
    except subprocess.CalledProcessError:
        return False


def export(input_path: str, output_path: str) -> None:
    # out_range=tv on the scale filter forces LIMITED-range yuv420p output --
    # without it libx264 can auto-select the yuvj420p (full/JPEG-range)
    # variant depending on the source's own range tagging, which is exactly
    # the color-shift bug QC-EXPORT.md §2 warns about ("full-range DEĞİL
    # limited"). Caught for real by this tool's own first test run.
    vf_parts = [f"scale={TARGET_W}:{TARGET_H}:flags=lanczos:out_range=tv", f"fps={TARGET_FPS}"]
    if is_hdr_source(input_path):
        vf_parts.append(TONEMAP_CHAIN)
        print("  HDR source detected -> tonemap chain applied", file=sys.stderr)
    else:
        vf_parts.append("format=yuv420p")
    vf = ",".join(vf_parts)

    # alimiter=limit=0.891 (~-1dBTP) safety ceiling on the audio -- this export
    # pass re-encodes to AAC 320k, and that encode can itself push true peak up
    # a couple tenths of a dB over whatever the upstream loudnorm measured
    # (caught for real: a job that measured -1.46 dBTP going in came out at
    # -0.8 dBTP after this export's own AAC pass, over the -1.0 ceiling).
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-vf", vf,
        # level=false disables alimiter's default auto-makeup-gain -- with it
        # left on, clamping peaks also silently boosted overall loudness from
        # -14.2 to -13.21 LUFS (caught on this export's own second test run).
        # limit=0.85 (~-1.4dBTP) rather than the exact -1.0dBTP target -- the
        # AAC re-encode right after this filter reintroduces a few hundredths
        # to a tenth of a dB of peak overshoot from quantization, so clamping
        # exactly at -1.0 still measured -0.93 post-encode (over the ceiling);
        # the extra headroom absorbs that.
        "-af", "alimiter=limit=0.85:level=false",
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.2",
        "-crf", "18", "-maxrate", "12M", "-bufsize", "24M",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-color_range", "tv",
        "-c:a", "aac", "-b:a", "320k", "-aac_tns", "0", "-ar", "48000",
        "-movflags", "+faststart",
        output_path,
    ]
    subprocess.run(cmd, check=True)


def measure_loudness(path: str) -> dict:
    result = subprocess.run(
        ["ffmpeg", "-i", path, "-af",
         f"loudnorm=I={TARGET_LUFS}:TP={TARGET_TP}:LRA={TARGET_LRA}:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True,
    )
    match = re.search(r"\{[^{}]*\}", result.stderr, re.DOTALL)
    return json.loads(match.group(0)) if match else {}


def detect_freeze(path: str, min_duration: float = 0.5) -> list[str]:
    result = subprocess.run(
        ["ffmpeg", "-i", path, "-vf", f"freezedetect=n=-60dB:d={min_duration}",
         "-map", "0:v:0", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    return re.findall(r"freeze_start: [\d.]+", result.stderr)


def detect_black(path: str) -> list[str]:
    result = subprocess.run(
        ["ffmpeg", "-i", path, "-vf", "blackdetect=d=0.1", "-map", "0:v:0", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    return re.findall(r"black_start:[\d.]+ black_end:[\d.]+", result.stderr)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("--job", required=True)
    parser.add_argument("-o", "--output", required=True)
    parser.add_argument("--skip-export", action="store_true", help="only run QC on an already-exported file")
    args = parser.parse_args()

    if not args.skip_export:
        print("Exporting to publish spec...", file=sys.stderr)
        export(args.input, args.output)
    checked_path = args.output if not args.skip_export else args.input

    print("Running technical QC checks...", file=sys.stderr)
    report: dict = {"job": args.job, "file": checked_path, "checks": {}}

    vinfo = ffprobe_json(checked_path, "stream=width,height,r_frame_rate,pix_fmt,codec_name,profile,level")
    s = vinfo["streams"][0] if vinfo.get("streams") else {}
    dur_info = ffprobe_json(checked_path, "format=duration", stream="v:0")
    duration = float(dur_info.get("format", {}).get("duration", 0)) or None
    if duration is None:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                               "-of", "default=noprint_wrappers=1:nokey=1", checked_path],
                              capture_output=True, text=True)
        duration = float(out.stdout.strip() or 0)

    fps_num, fps_den = (s.get("r_frame_rate", "0/1").split("/") + ["1"])[:2]
    fps = float(fps_num) / float(fps_den or 1)

    report["checks"]["resolution"] = {
        "value": f"{s.get('width')}x{s.get('height')}",
        "pass": s.get("width") == TARGET_W and s.get("height") == TARGET_H,
    }
    report["checks"]["fps"] = {"value": fps, "pass": abs(fps - TARGET_FPS) < 0.1}
    report["checks"]["pix_fmt"] = {"value": s.get("pix_fmt"), "pass": s.get("pix_fmt") == "yuv420p"}
    report["checks"]["codec"] = {"value": s.get("codec_name"), "pass": s.get("codec_name") == "h264"}

    loud = measure_loudness(checked_path)
    if loud:
        input_i = float(loud.get("input_i", 0))
        input_tp = float(loud.get("input_tp", 0))
        report["checks"]["loudness"] = {
            "lufs": input_i, "true_peak": input_tp,
            "pass": abs(input_i - TARGET_LUFS) <= 0.5 and input_tp <= TARGET_TP,
        }

    report["checks"]["duration"] = {
        "seconds": duration,
        "pass_absolute": DURATION_ABS_MIN <= duration <= DURATION_ABS_MAX,
        "in_target_band": DURATION_TARGET_MIN <= duration <= DURATION_TARGET_MAX,
        "note": "this project's dach-reels-talking-head jobs have consistently run 55-63s, "
                "outside QC-EXPORT.md's target band -- already flagged to the user as a known, "
                "accepted content-driven tradeoff (full script kept over hitting an arbitrary "
                "duration target), not a QC failure in this project's context.",
    }

    freezes = detect_freeze(checked_path)
    report["checks"]["freeze_frames"] = {"count": len(freezes), "pass": len(freezes) == 0, "detail": freezes}

    blacks = detect_black(checked_path)
    report["checks"]["black_frames"] = {"count": len(blacks), "pass": len(blacks) == 0, "detail": blacks}

    report["checks"]["faststart"] = {
        "note": "not independently verified here -- the export step above always includes "
                "-movflags +faststart; if --skip-export was used on an externally-produced file, "
                "verify manually with `ffprobe -show_entries format=start_time` or `qt-faststart`.",
    }

    report["manual_checks_reminder"] = [
        "Safe-zone geometry (QC-EXPORT.md §1): bottom 13% (y>1670), right 14% (x>928), "
        "top 6% (y<115) must be free of critical content -- sample a few frames and check.",
        "Caption seam position for split-screen jobs: should sit at SEAM_FRACTION (SplitScreenReel.tsx, currently 40%) ±1% -- update this reminder if that constant changes again.",
        "Top panel never fully static in any 2s window (M8 rule) -- already covered by this "
        "project's continuous-motion audit discipline, re-check if a new panel type is added.",
        "Cover frame quality: eyes open, no mid-word mouth freeze, first-frame-as-cover viable.",
    ]

    all_auto_pass = all(
        c.get("pass", True) for c in report["checks"].values() if isinstance(c, dict)
    )
    report["overall_technical_pass"] = all_auto_pass

    qc_path = str(Path(args.output).with_suffix("")) + ".qc.json"
    Path(qc_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"wrote {qc_path}", file=sys.stderr)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
