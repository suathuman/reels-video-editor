# ADVANCED-MOTION-TECHNIQUES.md

Research pass, 2026-07-18, prompted by explicit feedback: "kendini bir öğrenme moduna sok,
detaylı animasyonları öğren araştır" (put yourself in a learning mode, learn and research
detailed animations). Sources: this project's own `remotion-best-practices` skill (official
Remotion animation/timing/transitions rules), the `hyperframes-animation` skill's
`techniques.md` (13 production motion-design patterns), and web research on the classical 12
principles of animation and Apple-keynote-style premium product motion. Companion to
`docs/ANIMATION-SYSTEM.md` (the measured-curve spec this project's card/panel entrances follow)
— this doc catalogs the broader technique vocabulary and says which pieces are now real
primitives in `remotion/src/motion/animations.ts` vs. which remain a deliberate future opt-in.

## What was already covered before this pass

Cross-checking against the existing system first (no point re-learning what's already built):
character-by-character typing (`typedText`), staggered group entrance (`staggerFrame`),
continuous sine pulse (`pulse`), Ken Burns (`kenBurnsScale`), a measured non-spring bezier curve
for card entrances (`measuredEnter`/`measuredExit`), panel crossfade (`panelEnter`), a cycling
typewriter idle layer (`cyclingTypedLine`), and a "count up from 70%" stat animation
(`countUpFromPartial`). Real CSS 3D transforms (`ModelViewer3D`, `LaptopMockup3D`), SVG-style
draw-in (`StrikeCardPanel`'s line), and video compositing (`ui_screenshot`'s video-loop support)
were also already in place. Genuine gaps found below, not a rebuild of any of this.

## Four gaps found, now fixed (`animations.ts`)

1. **Arcs.** Every entrance in the system moved in a dead-straight vertical line
   (`translateY` only). "Arcs make movement feel organic" is one of the 12 classical
   principles, repeatedly cited in 2026 UI-motion guides as the difference between mechanical
   and natural motion. `arcSlideIn()` follows the same measured-curve timing as `fadeSlideUp`
   but bows the path (a parabola peaking mid-travel) instead of a straight line. Opt into it
   for a beat that wants more life; `fadeSlideUp`/`scaleIn` stay the correct default for most
   cards (per the animation-diversity mandate, vary which one you reach for job to job).

2. **Motion blur on fast moves.** Every real "premium 3D product" reference (Apple keynote
   style, in particular) leans on motion blur during the fast part of a move — without it,
   even a correctly-eased transition reads a little cheap/robotic. `velocityBlurPx()` derives
   blur from an element's OWN instantaneous velocity (this frame's value vs. last frame's),
   rather than a guessed easing shape — works for any moving property, not just one curve
   family.

3. **Anticipation.** A classical principle with no equivalent anywhere in this system: a
   brief small counter-motion before the real move sells weight and intent ("wind up before
   the throw"). `anticipationOffset()` implements it. **Caught during this same pass, worth
   flagging for next time this pattern is reused:** the first cut wired anticipation's opacity
   straight from the main entrance's own opacity function, which is 0 for the entire prep
   window — so the dip happened while fully invisible and was never actually seen. Confirmed
   by rendering real frames (not just reading the code) at the prep boundary and finding a
   dead-black frame. Fix: drive opacity from a SEPARATE continuous ramp spanning the whole
   prep+entrance window, decoupled from whatever function computes position. Use sparingly —
   a hero moment once or twice a video, not on every card (reads busy otherwise).

4. **Organic (non-metronomic) idle motion.** `pulse()` is a clean sine wave — correct for a
   deliberate rhythmic pulse (a node blinking on beat) but reads as an obvious loop under a
   long static hold. `hashNoise()` is a deterministic (same frame → same value, no
   `Math.random()`/`Date.now()`, same constraint as HyperFrames' render-determinism rule)
   smoothed value-noise function — layer it under a primary animation for a subtle sway/float
   that doesn't telegraph its own period.

All four are demonstrated together in one new scene, `TechniqueShowcase.tsx` (wired into
`MotionGraphicsDemo.tsx`, the system's existing sandbox composition) — verified with real
frame extraction, not just a passing typecheck, per this project's standing "verify renders
visually" rule.

## Broader technique catalog — reference for future beats, not all wired in yet

From `hyperframes-animation`'s `techniques.md` and Remotion's own transitions package. These are
real, usable patterns; each is a deliberate future opt-in rather than a default, because they're
heavier (new deps, or only right for specific beats) — reach for the right one when a beat
actually calls for it, rather than reflexively picking the same 2-3 every job (this is exactly
the "animation diversity mandate" from the same day):

- **Clip-path reveal masks** (`clip-path: inset()`/`circle()`/`polygon()`, animated via
  `interpolate`) — a static window content slides/scales through, or an iris/wipe reveal.
  Zero new deps, pure CSS in a Remotion-safe (frame-driven, not CSS-transition) way. Good
  candidate for hook reveals or a scene-to-scene wipe that isn't a plain crossfade.
- **`@remotion/transitions`** (`TransitionSeries` + `fade`/`slide`/`wipe`/`flip`/`clockWipe`,
  `linearTiming`/`springTiming`) — a real package (not yet installed in `remotion/package.json`
  as of this pass) purpose-built for scene-to-scene transitions, richer than this system's
  hand-rolled `panelEnter` crossfade. Worth reaching for if a job wants a wipe/flip-style scene
  change rather than another crossfade — install via `npx remotion add @remotion/transitions`
  when first needed.
- **GSAP MotionPathPlugin equivalent** — Remotion has no direct port, but the same effect
  (an element travels an arbitrary SVG curve, not just a straight/arc line) is achievable with
  `path.getPointAtLength()` sampled per-frame against a `progress` value — worth building as a
  real primitive the day a beat specifically wants a custom-curve trajectory (e.g. a dot
  tracing a diagram's connector line), not speculatively now.
- **Audio-reactive intensity** — driving a small pulse/glow from the actual narration's
  amplitude/frequency bands (pre-extracted to JSON, sampled per-frame) rather than a fixed
  `pulse()` period. `hyperframes-animation`'s own guidance is explicit that this should stay
  subtle (≤5% scale, ≤30% glow on small elements) and never become an equalizer/spectrum
  visual — the audio provides timing/intensity, not the visual vocabulary itself. Worth
  building if a future job leans harder into music (most dach-reels jobs currently have no
  BGM per that format's own spec, so lower priority there than for a music-driven format).
- **Variable font axis animation** (`font-variation-settings` animated frame-by-frame) — a
  genuinely distinct look (a wordmark subtly reshaping weight/optical-size) but needs a
  variable-font asset with the right axes; opt-in the day a job's brand identity wants that
  specific effect, not a general-purpose default.
- **WebGL fragment-shader backgrounds** (domain-warped FBM noise, cosine palette coloring) —
  far richer than any CSS/Canvas approach for an ambient background, but real GPU/shader work;
  reserve for 1-3 hero beats in a job that specifically wants that look, same restraint
  `hyperframes-animation` itself recommends for its own heavier HTML-in-canvas capability.

## The 12 principles of animation, applied — quick reference

(Disney's Thomas & Johnston, cross-checked against 2026 UI-motion guidance.) Squash & stretch,
staging, straight-ahead/pose-to-pose, secondary action, timing, exaggeration, solid drawing, and
appeal are either not applicable to flat motion-graphics cards or already implicitly handled by
this system's design tokens/typography. The ones with real teeth for this project:

- **Anticipation** — now `anticipationOffset()` (see above).
- **Slow in / slow out (ease-in/ease-out)** — already the system's `measuredEnter`/
  `measuredExit` bezier curve; this was the one principle already fully correct.
- **Arcs** — now `arcSlideIn()` (see above).
- **Follow-through / overlapping action** — already implemented as the panel sub-element
  stagger (icon before text, 4-6 frames apart, from the 2026-07-17 audit) — don't rebuild,
  just keep applying it to new components.
- **Overshoot** — deliberately NOT used for primary card entrances (`ANIMATION-SYSTEM.md`'s
  explicit "spring() KULLANMA" — the measured curve has no bounce by design, confirmed from
  real reference footage). Still correctly reserved for genuinely physical secondary motion
  only (`CursorPointer`'s click-bump, `LaptopMockup3D`'s hinge, `PhoneMockup`'s tilt-settle) —
  this project's existing judgment call here was already right, this pass just confirms it
  against the classical principle rather than overriding it.

## When to reach for what (rule of thumb)

| Beat wants… | Reach for |
|---|---|
| A card entrance with more life than the default | `arcSlideIn` instead of `fadeSlideUp` |
| A fast/energetic cut or whip-pan feel | `velocityBlurPx` layered onto any moving property |
| One hero "wind up" moment (hook, key reveal) | `anticipationOffset`, once or twice a video, not more |
| A long static hold that shouldn't look frozen/looped | `hashNoise` under the primary animation |
| A wipe/iris scene reveal instead of another crossfade | clip-path reveal (see catalog above) |
| A custom-curve trajectory (not straight or a simple arc) | motion-path-via-`getPointAtLength` (build when needed) |
