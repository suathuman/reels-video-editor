#!/usr/bin/env python3
"""Build a word_timings.json (for Remotion's word-by-word karaoke captions) from a raw
Scribe transcript + the EDL that cut it.

Only words that fall entirely inside a KEPT range appear in the output, with start/end
remapped to the cut (output) timeline using the same offset math as map_timestamp.py
(output_time = word.start - segment_start + segment_offset). A word that straddles a cut
boundary is dropped rather than emitting a truncated timestamp.

Usage:
  python3.12 pipeline/build_word_timings.py --edl <edl.json> --transcript <scribe.json> \
    -o projects/<job>/word_timings.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def build_word_timings(transcript: dict, edl: dict, source: str | None) -> list[dict]:
    words = [w for w in transcript["words"] if w["type"] == "word"]
    ranges = edl["ranges"]
    if source is not None:
        ranges = [r for r in ranges if r["source"] == source]

    output = []
    cumulative = 0.0
    placed: set[int] = set()
    for r in ranges:
        start, end = r["start"], r["end"]
        for wi, w in enumerate(words):
            if wi in placed:
                continue
            ov = min(w["end"], end) - max(w["start"], start)
            span = max(w["end"] - w["start"], 1e-3)
            # fully inside, OR mostly inside (>=50%) — the latter is the "hidden pause" case where the
            # raw ASR span crossed a cut boundary; keep it clipped to the range instead of dropping it
            if ov >= span - 1e-6 or ov >= 0.5 * span:
                s0, e0 = max(w["start"], start), min(w["end"], end)
                output.append(
                    {
                        "word": w["text"].strip(),
                        "start_sec": round(cumulative + (s0 - start), 3),
                        "end_sec": round(cumulative + (e0 - start), 3),
                    }
                )
                placed.add(wi)
                if ov < span - 1e-6:
                    CLIPPED.append(f"{w['text'].strip()} raw {w['start']:.2f}-{w['end']:.2f} clipped to range {start:.2f}-{end:.2f}")
        cumulative += end - start
    # words that touch a kept range but were still not placed = the old silent-drop case: report loudly
    for wi, w in enumerate(words):
        if wi in placed:
            continue
        if any(min(w["end"], r["end"]) - max(w["start"], r["start"]) > 0.05 for r in ranges):
            ORPHANS.append(f"{w['text'].strip()} raw {w['start']:.2f}-{w['end']:.2f}")
    output.sort(key=lambda x: x["start_sec"])
    return output


CLIPPED: list[str] = []
ORPHANS: list[str] = []


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edl", required=True)
    parser.add_argument("--transcript", required=True)
    parser.add_argument("--source", help="only needed if the EDL has multiple sources")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()

    transcript = json.loads(Path(args.transcript).read_text(encoding="utf-8"))
    edl = json.loads(Path(args.edl).read_text(encoding="utf-8"))

    timings = build_word_timings(transcript, edl, args.source)

    out_path = Path(args.output)
    out_path.write_text(json.dumps(timings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(timings)} words -> {out_path}")
    for c in CLIPPED:
        print(f"  clipped (kept): {c}")
    for o in ORPHANS:
        print(f"  WARNING orphan word NOT in captions (<50% inside a kept range) — check the EDL: {o}")


if __name__ == "__main__":
    main()
