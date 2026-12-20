#!/usr/bin/env python3
"""Clean up a talking-head clip's audio: full voice chain per AUDIO-SYSTEM.md §1.

Chain (video stream untouched, -c:v copy), applied ONCE to raw audio (never
re-applied per-segment after cutting -- double-compression pumps audibly):
  highpass=80    — cuts low-frequency wind/handling rumble
  afftdn         — FFT-based broadband noise reduction (no external model needed)
  deesser        — tames sibilant "s/ş" energy in the 5-8kHz band (--no-deesser to skip)
  acompressor    — 3:1 ratio, gentle attack/release, evens out speech dynamics
  equalizer/treble — warmth (150Hz), clarity (3kHz), air (10kHz shelf) coloring
  alimiter       — -1.5dB safety ceiling before the final loudnorm master limiter
  loudnorm       — EBU R128 loudness normalization, TWO-PASS, targets IG/TikTok's
                   -14 LUFS / -1.0 dBTP / LRA 9 (AUDIO-SYSTEM.md §5 master spec --
                   matches what QC-EXPORT.md's checklist actually verifies, so this
                   is the one stage that must land on the true final numbers)

Two-pass loudnorm (measure, then apply a linear gain) is the correct approach for
post-production — single-pass is for live streaming and makes on-the-fly dynamic
adjustments that can audibly pump. This runs ffmpeg twice: pass 1 measures loudness
stats (discarding output), pass 2 applies them linearly to the real output.

Uses ffmpeg's built-in afftdn rather than the arnndn (RNNoise) filter because arnndn
requires an external .rnnn model file we don't vendor; afftdn ships with ffmpeg and
needs nothing extra.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

TARGET_I = -14
TARGET_TP = -1.0
TARGET_LRA = 9


def run_ffmpeg(args: list[str]) -> subprocess.CompletedProcess:
    result = subprocess.run(["ffmpeg", *args], capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr, file=sys.stderr)
        sys.exit(1)
    return result


def measure_loudness(input_path: str, denoise_filters: str) -> dict:
    filter_chain = f"{denoise_filters},loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:print_format=json"
    result = run_ffmpeg(["-i", input_path, "-af", filter_chain, "-f", "null", "-"])
    match = re.search(r"\{[^{}]*\}", result.stderr, re.DOTALL)
    if not match:
        print("warning: could not parse loudnorm measurement, falling back to single-pass", file=sys.stderr)
        return {}
    return json.loads(match.group(0))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="input video path")
    parser.add_argument("-o", "--output", required=True, help="output video path")
    parser.add_argument(
        "--noise-reduction",
        type=float,
        default=12.0,
        help="afftdn noise_reduction, 0.01-97 (default 12, moderate)",
    )
    parser.add_argument(
        "--highpass-hz", type=float, default=80.0, help="highpass cutoff for wind/rumble (default 80Hz)"
    )
    parser.add_argument(
        "--denoise", choices=["afftdn", "rnnoise", "none"], default="afftdn",
        help="noise reducer: afftdn (FFT, default) or rnnoise (ffmpeg arnndn + RNNoise 'sh' model for "
             "recorded speech in a room, pipeline/models/sh.rnnn — a neural speech denoiser, usually "
             "cleaner on room/fan noise; added 2026-12-13, A/B by ear on a real clip before making it default)")
    parser.add_argument("--rnnoise-mix", type=float, default=0.85,
                        help="arnndn dry/wet mix (default 0.85 — keeps a little natural room so it never sounds gated)")
    parser.add_argument("--expander", action="store_true",
                        help="soft downward expander before the compressor (opt-in, 2026-12-13): on a TTS + constant "
                             "pink-noise fixture it made real silences 5.8 dB cleaner than the old chain with speech "
                             "level unchanged — but on real, varying room tone an expander can audibly 'pump' around "
                             "words, so A/B it by ear on a real clip before making it the default")
    parser.add_argument("--no-deesser", action="store_true", help="skip the de-esser stage")
    parser.add_argument("--no-compressor", action="store_true", help="skip the compressor stage")
    parser.add_argument("--no-eq", action="store_true", help="skip the EQ coloring stage")
    args = parser.parse_args()

    chain_parts = [f"highpass=f={args.highpass_hz}"]
    if args.denoise == "afftdn":
        chain_parts.append(f"afftdn=nr={args.noise_reduction}")
    elif args.denoise == "rnnoise":
        from pathlib import Path
        model = Path(__file__).resolve().parent / "models" / "sh.rnnn"
        if not model.exists():
            sys.exit(f"RNNoise model missing: {model}")
        # ffmpeg filter-arg escaping: the repo path contains no ':' but may contain spaces/umlauts — quote it
        esc = str(model).replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
        chain_parts.append(f"arnndn=m='{esc}':mix={args.rnnoise_mix}")
    if not args.no_deesser:
        # 5-8kHz sibilance, gentle (i=intensity 0-1); Turkish/German both have
        # dense s/ş/sch sounds, so this stays on by default per AUDIO-SYSTEM.md §1.3.
        chain_parts.append("deesser=i=0.4:f=0.5")
    if not args.no_compressor and args.expander:
        # 2026-12-13: a 3:1 compressor + loudness pass inherently lifts the room noise between words.
        # A soft downward expander BEFORE the compressor pulls only the sub-speech floor down
        # (below -48 dBFS ~ -12 dB, soft knee, 250 ms decay so word tails/breaths are not chopped —
        # never a hard gate). Measured on the TTS+pink-noise fixture with real 2-3 s silences:
        # silence -59.9 dB (old chain) -> -65.7 dB, speech level unchanged.
        # (agate was tried first and had no measurable effect here.)
        chain_parts.append("compand=attacks=0.01:decays=0.25:points=-90/-102|-48/-60|-38/-38|0/0:soft-knee=6")
    if not args.no_compressor:
        # ratio 3:1, threshold ~-20dB, attack 15ms, release 120ms, makeup gain
        # to land speech RMS around -18dB -- AUDIO-SYSTEM.md §1.4.
        # 2026-12-13: ffmpeg's acompressor `makeup` is a LINEAR factor (1-64), not dB — the old
        # `makeup=4` was x4 = +12 dB (intent per AUDIO-SYSTEM.md: +4 dB) and pushed the signal into the
        # alimiter past 0 dBFS (measured +0.43 dBTP pre-limiter). loudnorm sets the final level anyway,
        # so makeup=1. Measured SNR on real fixture silences was NOT worse with the old value (47.6 vs
        # 43.8 dB) — this is a headroom/correctness fix, not yet heard on a real voice.
        chain_parts.append("acompressor=threshold=-20dB:ratio=3:attack=15:release=120:makeup=1")
    if not args.no_eq:
        # warmth (150Hz), clarity (3kHz), air (10kHz shelf) -- AUDIO-SYSTEM.md §1.5.
        # Deliberately modest gains; more than this starts to sound processed.
        chain_parts.append("equalizer=f=150:t=q:w=1:g=1.5")
        chain_parts.append("equalizer=f=3000:t=q:w=1:g=1.5")
        chain_parts.append("treble=g=1:f=10000")
    # Safety ceiling before the master loudnorm limiter -- AUDIO-SYSTEM.md §1.6.
    chain_parts.append("alimiter=limit=0.841")
    denoise_filters = ",".join(chain_parts)

    print("Pass 1/2: measuring loudness...", file=sys.stderr)
    stats = measure_loudness(args.input, denoise_filters)
    # silent / near-silent track (mic off, wrong input, muted clip): loudnorm reports -inf and pass 2
    # dies with a cryptic "Result too large". Fail with a message a user can act on (2026-12-14).
    try:
        measured = float(stats["input_i"]) if stats else None
    except (KeyError, ValueError):
        measured = None
    if stats and (measured is None or measured != measured or measured < -60):
        sys.exit(f"error: the audio track is silent or nearly silent (measured {stats.get('input_i')} LUFS) — "
                 "no usable voice to master. Check that the microphone was on / the right audio track was recorded.")

    if stats:
        loudnorm = (
            f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}:"
            f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
            f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        loudnorm = f"loudnorm=I={TARGET_I}:TP={TARGET_TP}:LRA={TARGET_LRA}"

    print("Pass 2/2: applying...", file=sys.stderr)
    run_ffmpeg(
        [
            "-y",
            "-i",
            args.input,
            "-c:v",
            "copy",
            # 2026-12-13: was ffmpeg's default AAC (~70 kbps here) — a lossy, low-bitrate generation
            # that also overshot the -1 dBTP ceiling by ~1.2 dB. 320k AAC is near-transparent.
            # .wav output (compose_cut.py): stay lossless, the one AAC encode happens at the final mux
            *(["-c:a", "pcm_s24le", "-ar", "48000"] if args.output.endswith(".wav") else ["-c:a", "aac", "-b:a", "320k", "-aac_tns", "0"]),
            "-af",
            # final true-peak safety: linear loudnorm can push peaks over -1 dBTP (measured +0.6 dBFS).
            # -1.6 dBFS brickwall: PCM lands at ~-1.6, AAC encoding adds a few tenths -> stays < -1.0 dBTP.
            f"{denoise_filters},{loudnorm},alimiter=limit=0.83:attack=3:release=60:level=false",
            args.output,
        ]
    )
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
