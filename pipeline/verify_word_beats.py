#!/usr/bin/env python3
"""Verify that a list of (word, occurrence) beat triggers resolves to the intended,
chronologically-ordered moments in word_timings.json — BEFORE rendering.

Why this exists: Remotion's findWordWindow() (wordSync.ts) resolves a beat's trigger
time via a case-insensitive SUBSTRING match against word_timings.json, in chronological
order, taking the Nth occurrence. This silently breaks whenever a chosen trigger word is
itself a substring of an earlier, unrelated word — e.g. "Datei" matching inside the
earlier "Skill-Datei", or "beschreib" matching inside the earlier "beschreiben". The
beat then renders at the wrong point in the video, well before the word it was meant to
sync with — a class of bug that has recurred multiple times across multiple jobs
(documented in project memory as "Genau"/"Szene"/"Datei"/"beschreib") because it's easy
to miss by eye and only shows up after a full render.

This script reimplements that exact same resolution logic in Python and checks:
  1. every (word, occurrence) pair actually resolves to a word (no IndexError in
     Remotion at render time)
  2. the resolved timestamps are strictly increasing in the order given — if beats are
     listed in their intended narrative order (as they should be) but resolve
     out-of-order, that's a substring collision, not a real content ordering choice

Usage:
  python3.12 pipeline/verify_word_beats.py --word-timings projects/<job>/word_timings.json \\
    --beat "Die|0" --beat "Skill-Datei|0" --beat "vergisst|0" ...

  Or read straight from a package.json's panel_beats / icon_beats / concept_beats /
  media_beats (uses each entry's "word" + "occurrence" fields):
  python3.12 pipeline/verify_word_beats.py --word-timings projects/<job>/word_timings.json \\
    --package projects/<job>/package.json --field panel_beats

Exits non-zero and prints the first offending pair if anything fails — run this before
every render that uses word-timing-driven beats, not just when something looks wrong.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def find_word_window(word: str, occurrence: int, words: list[dict]) -> dict | None:
    needle = word.lower()
    matches = [w for w in words if needle in w["word"].lower()]
    if occurrence >= len(matches):
        return None
    return matches[occurrence]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--word-timings", required=True, help="path to word_timings.json")
    parser.add_argument("--beat", action="append", default=[], help="WORD|OCCURRENCE, repeatable")
    parser.add_argument("--package", help="path to package.json to read beats from instead of --beat")
    parser.add_argument(
        "--field",
        default="panel_beats",
        help="which package.json array to read (panel_beats/icon_beats/concept_beats/media_beats), default panel_beats",
    )
    args = parser.parse_args()

    words = json.loads(Path(args.word_timings).read_text(encoding="utf-8"))

    pairs: list[tuple[str, int]] = []
    for raw in args.beat:
        parts = raw.split("|")
        word = parts[0]
        occurrence = int(parts[1]) if len(parts) > 1 and parts[1] else 0
        pairs.append((word, occurrence))

    if args.package:
        data = json.loads(Path(args.package).read_text(encoding="utf-8"))
        for entry in data.get(args.field, []):
            pairs.append((entry["word"], entry.get("occurrence", 0)))

    if not pairs:
        parser.error("no beats given — use --beat or --package/--field")

    print(f"{'word':<20} {'occ':>3}  {'resolved_sec':>12}  matched_text")
    resolved: list[float | None] = []
    ok = True
    prev_sec: float | None = None
    for word, occurrence in pairs:
        m = find_word_window(word, occurrence, words)
        sec = m["start_sec"] if m else None
        resolved.append(sec)
        flag = ""
        if m is None:
            flag = "  <-- NO MATCH (occurrence out of range)"
            ok = False
        elif prev_sec is not None and sec < prev_sec:
            flag = f"  <-- OUT OF ORDER (prev was {prev_sec:.2f}s) - likely substring collision"
            ok = False
        print(f"{word!r:<20} {occurrence:>3}  {sec if sec is not None else 'None':>12}  {m['word'] if m else ''}{flag}")
        if sec is not None:
            prev_sec = sec

    print()
    if ok:
        print(f"OK: all {len(pairs)} beats resolve correctly and in chronological order.")
    else:
        print("FAILED: see flagged rows above. Fix by changing the word or bumping occurrence, then re-run.")
        sys.exit(1)


if __name__ == "__main__":
    main()
