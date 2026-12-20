import { interpolate } from "remotion";
import { MEASURED_ENTER_EASING, MEASURED_EXIT_EASING } from "./motion/animations";
import { keywordWordIndexes } from "./SeamCaption";
import { ReelPackage } from "./types";

// Emphasis zoom (2026-12-14, docs/research/2026-12-14-auto-editor-techniques.md item 1; every creator
// editor ships "auto zoom on emphasis"). Deterministic and never guessed: zooms only on the PLANNED
// keywords (plan.json "keywords" -> keyword_emphasis), timed to the real spoken word.
//  - scale 1.00 -> 1.07 about the measured eye line (framing.face), so the face stays put and the head
//    top moves up only a few px (head safety: origin above mid-face, small factor)
//  - in: 9-frame measured curve starting 3 frames before the word; hold to word end + 0.6s; out: 12 frames
//  - at most one zoom per MIN_GAP_SEC, none before NO_ZOOM_BEFORE_SEC (first frame = cover, hook band)
// Stacks multiplicatively with Stage 1's punch-in alternation (that one is baked into clean.mp4 at cuts).
export const ZOOM_SCALE = 1.07;
const MIN_GAP_SEC = 4;
const NO_ZOOM_BEFORE_SEC = 2;
const HOLD_AFTER_SEC = 0.6;
const LEAD_FRAMES = 3;
const IN_FRAMES = 9;
const OUT_FRAMES = 12;

export interface ZoomWindow {
  start: number; // sec, zoom fully in at start + IN_FRAMES
  end: number; // sec, zoom-out begins
}

export const emphasisZoomWindows = (pkg: ReelPackage): ZoomWindow[] => {
  if (pkg.emphasis_zoom === false) return [];
  const words = pkg.word_timings ?? [];
  const kw = keywordWordIndexes(words, pkg.keyword_emphasis ?? []);
  const out: ZoomWindow[] = [];
  let lastStart = -Infinity;
  for (let i = 0; i < words.length; i++) {
    if (!kw.has(i) || kw.has(i - 1)) continue; // start of a keyword run
    let j = i;
    while (kw.has(j + 1)) j++;
    const start = words[i].start_sec;
    if (start < NO_ZOOM_BEFORE_SEC || start - lastStart < MIN_GAP_SEC) continue;
    out.push({ start, end: words[j].end_sec + HOLD_AFTER_SEC });
    lastStart = start;
  }
  return out;
};

export const emphasisScale = (frame: number, fps: number, windows: ZoomWindow[]): number => {
  let s = 1;
  for (const w of windows) {
    const a = w.start * fps - LEAD_FRAMES;
    const b = w.end * fps;
    if (frame < a || frame > b + OUT_FRAMES) continue;
    const inP = interpolate(frame, [a, a + IN_FRAMES], [0, 1], {
      extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: MEASURED_ENTER_EASING });
    const outP = interpolate(frame, [b, b + OUT_FRAMES], [0, 1], {
      extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: MEASURED_EXIT_EASING });
    s = Math.max(s, 1 + (ZOOM_SCALE - 1) * inP * (1 - outP));
  }
  return s;
};

// transform-origin in WINDOW coordinates (%): the face anchor mapped through framing.crop
export const zoomOrigin = (pkg: ReelPackage): string => {
  const f = pkg.framing?.face;
  const c = pkg.framing?.crop;
  if (!f || !c || !(c.w > 0) || !(c.h > 0)) return "50% 35%";
  const clamp = (v: number) => Math.min(100, Math.max(0, v));
  return `${clamp(((f.cx - c.x) / c.w) * 100).toFixed(1)}% ${clamp(((f.eye_y - c.y) / c.h) * 100).toFixed(1)}%`;
};
