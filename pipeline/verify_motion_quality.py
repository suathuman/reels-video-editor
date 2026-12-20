#!/usr/bin/env python3
"""Static-analysis check for the Remotion motion system's card/overlay entrances,
per docs/ANIMATION-SYSTEM.md's explicit rule: "spring() KULLANMA — spring
parametreleri bu sistemin ölçülmüş eğrisinden sapar" (don't use spring(), its
parameters deviate from this system's measured curve). interpolate() + the
measured bezier (cubic-bezier(0.22,1,0.36,1) in / cubic-bezier(0.55,0,1,0.45)
out, via animations.ts's measuredEnter/measuredExit/panelEnter/fadeSlideUp/
scaleIn) is the single source for card/overlay/panel entrance-exit motion.

Why this exists: audited 2026-07-17 and found the "default" motion helpers
(fadeSlideUp/scaleIn) were built on spring() despite the spec's explicit ban,
and PanelSequencer.tsx had literally NO transition at all on panel switches —
both shipped in every job since these components were built, unnoticed because
nothing checked for it. This script is the standing guard against that class
of regression creeping back in (e.g. a new panel/beat component copy-pasting
an old pre-fix pattern, or a future edit reintroducing spring() for a card).

Not a full parser — a deliberately simple, auditable grep-based check. Two things:

  1. Every `spring(` call in remotion/src is either:
     a) in a file listed in ALLOWED_SPRING_FILES with a documented reason
        (genuinely physical secondary-motion uses: a cursor click bump, a
        laptop lid's hinge rotation, a phone's tilt-settle — spring physics
        legitimately fits inertial/physical motion, just not flat card
        entrances), or
     b) flagged as a violation.
  2. Every file in CARD_LIKE_FILES (components whose whole purpose is a
     card/overlay/panel appearing on screen) is checked for at least one
     import of `measuredEnter`, `measuredExit`, `panelEnter`, `fadeSlideUp`,
     or `scaleIn` from animations.ts — i.e. it's actually using the shared,
     spec-compliant motion primitives rather than hand-rolling its own.

Usage:
  python3.12 pipeline/verify_motion_quality.py
  # exits 1 if any violation found, 0 if clean
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REMOTION_SRC = Path(__file__).resolve().parent.parent / "remotion" / "src"

# Files where spring() is a deliberate, reasoned choice for genuinely physical
# secondary motion (not a flat card/overlay entrance) — each needs a comment
# in the file itself explaining why, this list is just the allowlist gate.
ALLOWED_SPRING_FILES = {
    "motion/CursorPointer.tsx": "click-bump ripple — a physical reaction, not a card entrance",
    "motion/LaptopMockup3D.tsx": "lid hinge rotation — physical inertia, deliberate spring use",
    "motion/PhoneMockup.tsx": "tilt-settle — physical inertia, deliberate spring use",
    "motion/BrowserShowcase.tsx": (
        "app-window launch/close growing from a bottom anchor (like a real macOS app opening) — "
        "physical window motion, deliberate per CLAUDE.md 2026-07-18; internal page scroll uses interpolate"
    ),
    "motion/ScreenshotOverlay.tsx": (
        "entrance3D hinge flip (rotateX) — physical lid-flip motion, same "
        "justification as LaptopMockup3D; the file's PRIMARY entrance "
        "(scaleIn, for every non-3D-flip card) already uses the measured "
        "curve, checked separately below"
    ),
}

# Components whose primary job is a card/panel/overlay appearing on screen —
# these should be importing the shared measured-curve helpers, not inlining
# their own ad-hoc timing.
CARD_LIKE_FILES = [
    "PanelSequencer.tsx",
    "ConceptBeats.tsx",
    "IconBeats.tsx",
    # MediaBeats.tsx deliberately excluded: it's a pure delegator with no
    # motion code of its own (resolves a word-timing window, hands off
    # entirely to ScreenshotOverlay) — checking it here would be checking
    # the wrong file. ScreenshotOverlay (below) is where the real check belongs.
    "motion/ScreenshotOverlay.tsx",
    "motion/InstallCard.tsx",
    "motion/TopCTABar.tsx",
]

MEASURED_HELPER_NAMES = ("measuredEnter", "measuredExit", "panelEnter", "fadeSlideUp", "scaleIn")


def check_spring_violations() -> list[str]:
    violations = []
    for path in REMOTION_SRC.rglob("*.tsx"):
        rel = str(path.relative_to(REMOTION_SRC))
        # `spring({` (an actual call, always followed by its config object)
        # rather than bare `spring(` — the latter also matches this script's
        # own explanatory comments/doc-strings when they mention spring().
        if "spring({" not in path.read_text(encoding="utf-8"):
            continue
        if rel in ALLOWED_SPRING_FILES:
            continue
        violations.append(
            f"{rel}: calls spring() but isn't in ALLOWED_SPRING_FILES — "
            f"either this is a flat card/overlay entrance that should use "
            f"animations.ts's measuredEnter/measuredExit instead, or it's a "
            f"genuine physical-motion use that needs to be added to "
            f"ALLOWED_SPRING_FILES with a documented reason."
        )
    return violations


def check_card_like_files_use_measured_helpers() -> list[str]:
    violations = []
    for rel in CARD_LIKE_FILES:
        path = REMOTION_SRC / rel
        if not path.exists():
            violations.append(f"{rel}: listed in CARD_LIKE_FILES but the file no longer exists — update this script.")
            continue
        text = path.read_text(encoding="utf-8")
        if not any(name in text for name in MEASURED_HELPER_NAMES):
            violations.append(
                f"{rel}: doesn't reference any of {MEASURED_HELPER_NAMES} — "
                f"check it isn't hand-rolling its own entrance/exit timing "
                f"(e.g. a raw spring() call or a bare interpolate() with "
                f"invented frame counts instead of the shared measured curve)."
            )
    return violations


def check_no_hardcoded_offspec_durations() -> list[str]:
    """Sanity check: the old bug used FADE_SLIDE_FRAMES=14 / SCALE_IN_FRAMES=8,
    which don't match the measured 9-frame enter / 6-frame exit. Flag any
    literal durationInFrames values in the 10-20 range paired with spring(
    in the same file — a likely sign of the same off-spec pattern recurring.
    """
    violations = []
    pattern = re.compile(r"spring\(\{[^}]*durationInFrames:\s*(\d+)")
    for path in REMOTION_SRC.rglob("*.tsx"):
        rel = str(path.relative_to(REMOTION_SRC))
        if rel in ALLOWED_SPRING_FILES:
            continue
        text = path.read_text(encoding="utf-8")
        for m in pattern.finditer(text):
            frames = int(m.group(1))
            if 10 <= frames <= 20:
                violations.append(
                    f"{rel}: spring() with durationInFrames={frames} — off-spec duration "
                    f"(measured spec is 9-frame enter / 6-7-frame exit); likely the same "
                    f"pre-2026-07-17 pattern recurring."
                )
    return violations


def main() -> None:
    all_violations = [
        *check_spring_violations(),
        *check_card_like_files_use_measured_helpers(),
        *check_no_hardcoded_offspec_durations(),
    ]
    if all_violations:
        print(f"FAIL — {len(all_violations)} motion-quality issue(s) found:\n", file=sys.stderr)
        for v in all_violations:
            print(f"  - {v}", file=sys.stderr)
        sys.exit(1)
    print("OK — no spring()-in-card-entrance violations, all card-like components use the measured curve.")


if __name__ == "__main__":
    main()
