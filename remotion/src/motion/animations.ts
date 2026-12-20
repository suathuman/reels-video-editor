import { Easing, interpolate } from "remotion";

// Shared easing/motion helpers so every mockup type in the system enters and
// exits the same way (spec section 3: "hemen hemen hiç hard cut yok").

export interface EnterExit {
  opacity: number;
  translateY: number;
  scale: number;
}

// Both helpers below were rebuilt 2026-07-17 to actually follow
// ANIMATION-SYSTEM.md's measured curve (interpolate + cubic-bezier(0.22,1,
// 0.36,1) in / cubic-bezier(0.55,0,1,0.45) out, 9-frame enter / 6-frame
// exit) instead of spring(). The spec is explicit — "spring() KULLANMA:
// spring parametreleri bu sistemin ölçülmüş eğrisinden sapar" (don't use
// spring(), its parameters deviate from this system's measured curve) — but
// every card/overlay entrance in the project (ScreenshotOverlay, InstallCard,
// AppGallery, IntegrationCards, TerminalWindow, WorkflowDiagram, all of which
// call these two helpers) was using spring() with a 14/8-frame duration that
// matches neither the measured timing nor the measured easing shape. This is
// the single shared fix for all of them at once. (`measuredEnter`/
// `measuredExit` below predate this fix and were, before it, dead code —
// built and documented but never actually wired into the default path.)
export const fadeSlideUp = (
  frame: number,
  fps: number,
  durationInFrames: number,
  distancePx = 40
): EnterExit => {
  const enter = measuredEnter(frame);
  const exit = measuredExit(frame, durationInFrames);
  const progress = Math.min(enter, exit);
  return {
    opacity: progress,
    translateY: (1 - progress) * distancePx,
    scale: 1,
  };
};

export const scaleIn = (frame: number, fps: number, durationInFrames: number): EnterExit => {
  const enter = measuredEnter(frame);
  const exit = measuredExit(frame, durationInFrames);
  const progress = Math.min(enter, exit);
  return {
    opacity: progress,
    translateY: 0,
    scale: 0.96 + progress * 0.04,
  };
};

// Per-item delay for a staggered group entrance (spec: +150-250ms per element).
export const staggerFrame = (index: number, perItemFrames = 6): number => index * perItemFrames;

// Continuous 0..1..0 pulse, used for "alive" loops (3D spin glow, node pulses).
export const pulse = (frame: number, periodFrames: number): number =>
  (Math.sin((frame / periodFrames) * Math.PI * 2) + 1) / 2;

// A dot travelling repeatedly along a normalized [0,1] path position, for the
// workflow-diagram data-flow effect.
export const flowPosition = (frame: number, periodFrames: number): number =>
  interpolate(frame % periodFrames, [0, periodFrames], [0, 1]);

// Real character-by-character typing reveal — for "the AI panel opens and
// types itself" moments (a terminal prompt, a chat input), not a whole line
// fading in at once. Returns how many characters of `text` should be shown
// at this frame, given a typing speed.
export const typedLength = (text: string, frame: number, fps: number, charsPerSecond = 26): number =>
  Math.max(0, Math.min(text.length, Math.floor((frame / fps) * charsPerSecond)));

export const typedText = (text: string, frame: number, fps: number, charsPerSecond = 26): string =>
  text.slice(0, typedLength(text, frame, fps, charsPerSecond));

// Frame (relative to some start) at which typing `text` finishes — lets a
// caller sequence "type this, then reveal the next thing" without guessing.
export const typingDurationFrames = (text: string, fps: number, charsPerSecond = 26): number =>
  Math.ceil((text.length / charsPerSecond) * fps);

// --- Measured bezier motion spec (docs/ANIMATION-SYSTEM.md reference) ---
// A second, non-spring motion language for beats that want a crisper, more
// "measured" feel than the bouncy spring-based helpers above: no overshoot,
// fixed frame counts, plain interpolate + bezier — not a replacement for
// fadeSlideUp/scaleIn (both stay the default), an alternative to opt into.
export const MEASURED_ENTER_EASING = Easing.bezier(0.22, 1, 0.36, 1); // "fast in, soft settle", ~9 frames
export const MEASURED_EXIT_EASING = Easing.bezier(0.55, 0, 1, 0.45); // "soft in, fast out", ~6-7 frames
export const MEASURED_ENTER_FRAMES = 9;
export const MEASURED_EXIT_FRAMES = 6;
export const MEASURED_MIN_GAP_FRAMES = 45; // minimum spacing between two beats, ~1.5s

export const measuredEnter = (frame: number, delayFrames = 0, durFrames = MEASURED_ENTER_FRAMES): number =>
  interpolate(frame - delayFrames, [0, durFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: MEASURED_ENTER_EASING,
  });

export const measuredExit = (
  frame: number,
  durationInFrames: number,
  durFrames = MEASURED_EXIT_FRAMES
): number =>
  1 -
  interpolate(frame - (durationInFrames - durFrames), [0, durFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: MEASURED_EXIT_EASING,
  });

// Linear Ken Burns across a panel's *entire* visible duration (M8: top-region
// panels are never fully static) — direction alternates per panel so
// consecutive panels don't all zoom the same way.
export const kenBurnsScale = (
  frame: number,
  durationInFrames: number,
  direction: 1 | -1,
  from = 1.0,
  to = 1.05
): number => {
  const progress = durationInFrames > 0 ? Math.min(1, Math.max(0, frame / durationInFrames)) : 0;
  return direction === 1 ? from + (to - from) * progress : to - (to - from) * progress;
};

// Panel-switch crossfade entrance — implements ANIMATION-SYSTEM.md's M3 rule
// EXACTLY (measured from real footage: 9-frame entrance, translateY +32px→0,
// opacity 0→1, scale 0.96→1.00, cubic-bezier(0.22,1,0.36,1)). Added 2026-07-17
// after auditing PanelSequencer.tsx and finding panel switches had ZERO
// transition at all — an instant swap, the single most-repeated hard cut in
// every job (panels are the default top-region content for every new video).
// Deliberately reuses measuredEnter (the same bezier) rather than spring() —
// ANIMATION-SYSTEM.md explicitly says "spring() KULLANMA" because spring
// parameters deviate from this measured curve; this was being violated by
// every other entrance in the system before this pass (fadeSlideUp/scaleIn
// both use spring()), which is why motion still didn't read as fully premium
// despite each individual panel's internal motion (Ken Burns, pulse) being
// solid on its own.
export const PANEL_ENTER_FRAMES = MEASURED_ENTER_FRAMES; // 9 frames, ~300ms
export const PANEL_ENTER_DISTANCE_PX = 32;
export const PANEL_ENTER_SCALE_FROM = 0.96;

export const panelEnter = (localFrame: number): EnterExit => {
  const progress = measuredEnter(localFrame, 0, PANEL_ENTER_FRAMES);
  return {
    opacity: progress,
    translateY: (1 - progress) * PANEL_ENTER_DISTANCE_PX,
    scale: PANEL_ENTER_SCALE_FROM + progress * (1 - PANEL_ENTER_SCALE_FROM),
  };
};

// Continuously-cycling typewriter line — type in, hold, erase, next line,
// repeat forever. Added 2026-07-17 after explicit feedback that panels felt
// static once their one-shot entrance settled ("sürekli hareket... sürekli
// bişeyler giren çıkan yazan animasyonlar istiyorum" — constant motion,
// things constantly entering/exiting/being written). Slow ambient motion
// (Ken Burns, a scanline sweep, a blinking cursor) technically satisfies the
// M8 never-fully-static rule but doesn't read as ACTIVE the way this does —
// use this for the "always something happening" layer on any panel/card
// that has room for a small secondary text readout, not as a replacement
// for the panel's own primary content/entrance.
export const cyclingTypedLine = (
  lines: string[],
  frame: number,
  fps: number,
  opts?: { charsPerSecond?: number; holdFrames?: number; eraseFrames?: number; gapFrames?: number }
): string => {
  const cps = opts?.charsPerSecond ?? 22;
  const hold = opts?.holdFrames ?? 36;
  const erase = opts?.eraseFrames ?? 10;
  const gap = opts?.gapFrames ?? 8;

  const durations = lines.map((line) => typingDurationFrames(line, fps, cps) + hold + erase + gap);
  const total = durations.reduce((a, b) => a + b, 0);
  if (total <= 0) return "";

  let t = frame % total;
  for (let i = 0; i < lines.length; i++) {
    const dur = durations[i];
    if (t < dur) {
      const typeFrames = typingDurationFrames(lines[i], fps, cps);
      if (t < typeFrames) return typedText(lines[i], t, fps, cps);
      if (t < typeFrames + hold) return lines[i];
      if (t < typeFrames + hold + erase) {
        const eraseProgress = (t - typeFrames - hold) / erase;
        const keep = Math.max(0, Math.round(lines[i].length * (1 - eraseProgress)));
        return lines[i].slice(0, keep);
      }
      return "";
    }
    t -= dur;
  }
  return "";
};

// A big stat number that counts up from ~70% of its target rather than 0 —
// reads as fast/premium rather than a slow full count (e.g. 22000 → 31247,
// not 0 → 31247). `frame` is local to when the counter starts.
export const countUpFromPartial = (target: number, frame: number, fps: number, durationSec = 0.66): number => {
  const start = target * 0.7;
  const progress = Math.min(1, Math.max(0, frame / (fps * durationSec)));
  const eased = MEASURED_ENTER_EASING(progress);
  return Math.round(start + (target - start) * eased);
};

// --- 2026-07-18 research pass: 12-principles-of-animation gaps ---
// See docs/ADVANCED-MOTION-TECHNIQUES.md for the full writeup. Four gaps
// found in this system's motion vocabulary, each fixed by one primitive
// below: everything travels in dead-straight lines (no arcs), nothing gets
// motion blur on fast moves (every "premium 3D product" reference uses it),
// there's no anticipation beat, and the only organic-idle helper (`pulse`)
// is a clean sine — reads as a metronome on close inspection, not "alive."

export interface ArcEnterExit {
  opacity: number;
  translateX: number;
  translateY: number;
  scale: number;
}

// Arc entrance — same measured-curve timing as fadeSlideUp, but travels
// along a slight bow (parabolic lift mid-transition) instead of a
// dead-straight vertical line. Opt into this instead of fadeSlideUp when a
// beat wants more life; both stay valid, this isn't a replacement.
export const arcSlideIn = (
  frame: number,
  durationInFrames: number,
  distanceX = 50,
  distanceY = 40,
  arcHeight = 18
): ArcEnterExit => {
  const enter = measuredEnter(frame);
  const exit = measuredExit(frame, durationInFrames);
  const progress = Math.min(enter, exit);
  const t = 1 - progress;
  const bow = 4 * progress * (1 - progress); // 0 at both ends, peaks mid-travel
  return {
    opacity: progress,
    translateX: distanceX * t,
    translateY: distanceY * t - bow * arcHeight,
    scale: 1,
  };
};

// Motion blur derived from an element's OWN instantaneous velocity (compare
// this frame's value to the previous frame's), not guessed from an easing
// shape — works for any moving property (position, scale) and matches how a
// real camera captures fast motion, sharp once it settles. Feed the return
// value straight into `filter: blur(${px}px)`.
export const velocityBlurPx = (valueThisFrame: number, valuePrevFrame: number, maxBlurPx = 10, sensitivity = 1): number =>
  Math.min(maxBlurPx, Math.abs(valueThisFrame - valuePrevFrame) * sensitivity);

// Anticipation — a brief small motion in the OPPOSITE direction just before
// the main entrance ("wind up before the throw"), then the main entrance
// proceeds as normal. Use sparingly (a hero moment, once or twice a video,
// on the hook or a key reveal) — on every card this reads busy, not premium.
// Caller delays their main enter's start by `prepFrames` and adds this
// offset (in the backward direction) for the frames before that.
export const anticipationOffset = (frame: number, prepFrames = 5, prepDistancePx = 6): number => {
  if (frame < 0 || frame >= prepFrames) return 0;
  const t = frame / prepFrames;
  return Math.sin(Math.PI * t) * prepDistancePx;
};

// Deterministic hash-noise in [-1, 1] — same frame always renders the same
// value (required: no Math.random()/Date.now() in this render-determinism
// system), but doesn't repeat on a clean fixed period the way `pulse()`
// does. Layer this UNDER a primary animation for subtle organic idle motion
// (a float/sway that shouldn't read as a perfect metronome loop) — not a
// replacement for `pulse()`, an alternative for when the loop itself would
// be noticeable (long static holds, ambient background elements).
const hash1 = (n: number): number => {
  const x = Math.sin(n * 127.1) * 43758.5453123;
  return x - Math.floor(x);
};

export const hashNoise = (frame: number, seed = 0, scale = 0.05): number => {
  const t = frame * scale + seed * 1000;
  const i = Math.floor(t);
  const f = t - i;
  const u = f * f * (3 - 2 * f); // smoothstep between two lattice points
  const a = hash1(i);
  const b = hash1(i + 1);
  return (a + (b - a) * u) * 2 - 1;
};

// --- Named easing presets (2026-12-14). Curve values are the generic CSS/Material/easeOutBack
// constants, the same set OpenCut-classic (MIT) ships in graph-editor/easing-presets.ts.
// POP_EASING is a NON-spring overshoot (~10% past target, then settles) -- use it for one
// "supersize word" / icon pop, not for flat card entrances (those stay on MEASURED_ENTER_EASING).
export const POP_EASING = Easing.bezier(0.175, 0.885, 0.32, 1.275);
export const MATERIAL_IN_OUT_EASING = Easing.bezier(0.4, 0, 0.2, 1);
export const popIn = (frame: number, delayFrames = 0, durFrames = 10): number =>
  interpolate(frame - delayFrames, [0, durFrames], [0, 1], {
    easing: POP_EASING,
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
