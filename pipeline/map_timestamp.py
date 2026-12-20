#!/usr/bin/env python3
"""Map a timestamp from the RAW source clip to its position in the CUT output timeline.

Why this exists: once video-use's Stage 1 cut removes filler words/dead air, the
output timeline is shorter and shifted relative to the raw clip. An overlay (proof
cutaway, top inset panel, status badge, list-overlay item) must line up with what's
actually being said at that moment in the FINAL video — not with the timestamp of the
same words in the raw recording. Guessing this by eye is exactly the kind of error the
user explicitly does not want.

Implements the same mapping video-use's own Hard Rule 5 uses for subtitles
(output_time = word.start - segment_start + segment_offset), generalized to any
timestamp, reading video-use's own edl.json format.

Usage:
  python3.12 pipeline/map_timestamp.py --edl projects/<job>/raw/edit/edl.json --raw-sec 12.4
  python3.12 pipeline/map_timestamp.py --edl ... --raw-range 12.4 14.1   # start+end -> output start_sec/duration_sec
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load_ranges(edl_path: Path, source: str | None) -> list[dict]:
    edl = json.loads(edl_path.read_text(encoding="utf-8"))
    ranges = edl["ranges"]
    sources = {r["source"] for r in ranges}
    if source is None and len(sources) > 1:
        raise SystemExit(
            f"EDL has multiple sources ({sorted(sources)}) — pass --source to disambiguate"
        )
    if source is not None:
        ranges = [r for r in ranges if r["source"] == source]
    return ranges


def map_timestamp(ranges: list[dict], raw_sec: float) -> float | None:
    cumulative = 0.0
    for r in ranges:
        start, end = r["start"], r["end"]
        if start <= raw_sec <= end:
            return cumulative + (raw_sec - start)
        cumulative += end - start
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edl", required=True, help="path to video-use's edl.json")
    parser.add_argument("--source", help="source clip id, only needed if the EDL has multiple sources")
    parser.add_argument("--raw-sec", type=float, help="a single raw-timeline timestamp to map")
    parser.add_argument(
        "--raw-range",
        type=float,
        nargs=2,
        metavar=("START", "END"),
        help="a raw-timeline start/end pair -> prints output start_sec and duration_sec",
    )
    args = parser.parse_args()

    if args.raw_sec is None and args.raw_range is None:
        parser.error("pass --raw-sec or --raw-range")

    ranges = load_ranges(Path(args.edl), args.source)

    if args.raw_sec is not None:
        mapped = map_timestamp(ranges, args.raw_sec)
        if mapped is None:
            print(
                f"error: raw timestamp {args.raw_sec}s falls in a CUT segment (filler/dead-air) — "
                "it doesn't exist in the output. Pick a timestamp inside a kept range.",
                file=sys.stderr,
            )
            sys.exit(1)
        print(f"{mapped:.3f}")

    if args.raw_range is not None:
        raw_start, raw_end = args.raw_range
        mapped_start = map_timestamp(ranges, raw_start)
        mapped_end = map_timestamp(ranges, raw_end)
        if mapped_start is None or mapped_end is None:
            print(
                f"error: range {raw_start}-{raw_end}s isn't fully inside a single kept segment — "
                "check the EDL, or split this into per-segment lookups.",
                file=sys.stderr,
            )
            sys.exit(1)
        print(f"start_sec={mapped_start:.3f} duration_sec={mapped_end - mapped_start:.3f}")


if __name__ == "__main__":
    main()
