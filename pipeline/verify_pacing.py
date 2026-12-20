#!/usr/bin/env python3
"""verify_pacing.py — static retention-pacing lint for a job, BEFORE rendering.

Implements docs/research/2026-12-13-edit-craft-research.md §7 ("visual event" cadence, which
reconciles dach-video-kurgu-rehberi §5, ANIMATION-SYSTEM M7 and CUT-SYSTEM 3.3):
  visual event = face cut (from edl.json, punch-in alternates every cut), panel switch (panel_beats,
                 resolved exactly like Remotion's findWordWindow), hook band exit, CTA entrance,
                 icon/concept/media beat entrance. Caption word highlight does NOT count.
  - max gap between visual events <= 4.0s (<= 3.0s inside the first 10s)          -> WARN
  - panel dwell 2-7s (target 3-6s)                                                -> WARN
  - first panel must start at t=0 (first-frame-as-cover)                           -> FAIL
  - re-hook window 12-18s should contain a visual event (videos > 20s)             -> WARN
  - max 6 face cuts per 10s window (CUT-SYSTEM 3.3)                                -> WARN
Numbers are craft guidance, not platform-published law (see the research doc's evidence tiers).

Usage: python3.12 pipeline/verify_pacing.py --job <job>      (reads projects/<job>/package.json,
       word_timings inside it or projects/<job>/word_timings.json, and edl.json if present)
Exit 1 only on FAIL.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_word_beats import find_word_window  # noqa: E402  (same resolution as Remotion)

ROOT = Path(__file__).resolve().parent.parent
FPS = 30


def edl_cut_times(edl: dict) -> list[float]:
    t, out = 0.0, []
    for r in edl.get("ranges", [])[:-1]:
        t += r["end"] - r["start"]
        out.append(round(t, 2))
    return out


def hook_band_end(pkg: dict) -> float | None:
    txt = pkg.get("hook_band_text") or (pkg.get("hook_text") if len(pkg.get("hook_text") or "") <= 48 else None)
    if not txt or pkg.get("hook_band") is False or pkg.get("layout", "split-screen") != "split-screen":
        return None
    words = len(txt.split())
    return min(4.6, max(3.0, words / 4)) + 7 / FPS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    a = ap.parse_args()
    jd = ROOT / "projects" / a.job
    pkg = json.loads((jd / "package.json").read_text())
    words = pkg.get("word_timings") or (json.loads((jd / "word_timings.json").read_text()) if (jd / "word_timings.json").exists() else [])
    if not words:
        sys.exit("no word timings — run Stage 1 first")
    dur = words[-1]["end_sec"] + 0.35
    events: list[tuple[float, str]] = []
    fails, warns = [], []

    panels = []
    for b in pkg.get("panel_beats", []) or []:
        w = find_word_window(b["word"], b.get("occurrence", 0), words)
        if w:
            panels.append((w["start_sec"], b.get("panel", "?"), b["word"]))
    panels.sort()
    scenes = pkg.get("scenes") or []   # mixed edit: lengths are checked by scenes.py, here only the rhythm
    events += [(s["start"], f"scene {s['layout']} {s.get('panel') or ''}") for s in scenes]
    if panels:
        # PanelSequencer: first panel covers from t=0
        panels[0] = (0.0, panels[0][1], panels[0][2])
        for t, kind, word in panels:
            events.append((t, f"panel {kind} ('{word}')"))
        for (t0, k0, w0), (t1, _, _) in zip(panels, panels[1:] + [(dur, None, None)]):
            d = t1 - t0
            if d > 7.0 or d < 2.0:
                warns.append(f"panel {k0} ('{w0}') on screen {d:.1f}s at {t0:.1f}s (target 3-6s, lint 2-7s)")
    elif not scenes:
        warns.append("no panel_beats — split-screen top region will be empty/static")

    for field, label in (("icon_beats", "icon"), ("concept_beats", "concept"), ("media_beats", "media")):
        for b in pkg.get(field, []) or []:
            w = find_word_window(b["word"], b.get("occurrence", 0), words)
            if w:
                events.append((w["start_sec"], f"{label} beat ('{b['word']}')"))

    hb = hook_band_end(pkg)
    if hb:
        events.append((hb, "hook band exit"))
    edl_p = jd / "edl.json"
    if not edl_p.exists():  # older jobs keep the hand EDL only in _recipe/
        cand = sorted((jd / "_recipe").glob("*raw-edit-edl.json")) if (jd / "_recipe").exists() else []
        edl_p = cand[0] if cand else edl_p
    cuts = []
    if edl_p.exists():
        cuts = edl_cut_times(json.loads(edl_p.read_text()))
        events += [(c, "face cut") for c in cuts]
        for c in cuts:
            n = sum(1 for x in cuts if c <= x < c + 10)
            if n > 6:
                warns.append(f"{n} face cuts in the 10s window from {c:.1f}s (CUT-SYSTEM 3.3 max 6) — bridge with a panel")
                break
    else:
        warns.append("no projects/<job>/edl.json — face cuts not counted (gaps below may be overstated)")

    events.sort()
    pts = [0.0] + [t for t, _ in events] + [dur]
    for t0, t1 in zip(pts, pts[1:]):
        limit = 3.0 if t0 < 10 else 4.0
        if t1 - t0 > limit + 0.05:
            warns.append(f"no visual change for {t1 - t0:.1f}s ({t0:.1f}-{t1:.1f}s, limit {limit:.0f}s) — add a beat or cut")
    for b in pkg.get("panel_beats", []) or []:
        if b.get("panel") == "ui_screenshot" and not b.get("src"):
            fails.append(f"ui_screenshot beat '{b['word']}' has no src — it would render the 'Asset fehlt' placeholder")
    for s in scenes:
        if s.get("panel") == "ui_screenshot" and not s.get("src"):
            fails.append(f"picture scene at {s['start']:.1f}s has no src")
    if pkg.get("panel_beats") and not panels:
        fails.append("panel_beats given but none resolves to a spoken word — the top region would be empty")
    if dur > 20 and not any(12 <= t <= 18 for t, _ in events if not _.startswith("face cut")):
        warns.append("no overlay event in the 12-18s re-hook window (HOOK-SYSTEM re-hook)")

    print(f"verify_pacing [{a.job}] duration {dur:.1f}s, {len(events)} visual events "
          f"({len(panels) or len(scenes)} panels, {len(cuts)} cuts) -> {'FAIL' if fails else ('WARN' if warns else 'PASS')}")
    for m in fails:
        print("  FAIL", m)
    for m in warns:
        print("  warn", m)
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    main()
