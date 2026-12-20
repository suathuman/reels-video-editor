# Panel-Area Premium Motion Report: split-screen top panel (y 0–768)
Date: 2026-12-13 · Read-only research. No project files were changed and nothing was rendered.
Companion to `docs/research/2026-12-13-edit-craft-research.md` (called **ECR** below). This report does not repeat ECR §5 (transition table), §2 (caption typography) or §8 (zone table and type scale). It cites them and adds the panel-specific layer on top.

Evidence tiers follow ECR: **[P]** primary source fetched · **[C]** secondary or consensus · **[D]** my own derivation from code or arithmetic · **[CR]** inferred from reading the code, needs one rendered still to confirm.

Hard constraints respected throughout: no `spring()` in card or panel entrances (`verify_motion_quality.py`). Overshoot stays ≤ 4 %, with every bezier peak computed, not guessed. Every component keeps moving through its hold (M8 / continuous-motion law). Frame 0 of panel idx 0 is fully settled (HOOK-SYSTEM). There are no real logos and no pixel-exact third-party UI.

---

## 0. Geometry that every fix below depends on [D]

| Thing | Value | Source |
|---|---|---|
| Panel box | 1080 × 768 (`SEAM_FRACTION = 0.4`) | `SplitScreenReel.tsx` |
| Occluded by platform UI | local y 0–288 | `typography.ts` `SAFE.top` |
| Seam caption block (2 lines × 68 px × 1.08 ≈ 147 px, centred on 768) | y ≈ 695–842, so **y 695–768 of the panel is under the caption** | ECR §8 |
| **Usable panel text band** | **y 288–690 (402 px tall), x 65–960** (keep x ≤ 960; TikTok/Shorts top-right icons) | derived |
| Visual centre of usable band | **y ≈ 489** | derived |
| Where every panel currently centres | **y = 384** (flex-centre on the full 768 box), which is **105 px too high** | code |
| HookBand (frames 0 → ~3–4.6 s) | dark pill centred at y = (288+768)/2 = **528**, `backdrop-filter: blur(10px)` | `HookBand.tsx` |
| Phone scale | 1080 px canvas → ~390 pt wide phone ≈ **0.36×**, so 32 px ≈ 11.5 pt and 18 px ≈ 6.5 pt (illegible) | ECR §8 |

**Consequence:** while the HookBand is up, panel 0 is mostly covered in its centre. Panel 0 should be designed as *ambient context* (texture, motion, edge content) with no competing title for the first 3–4.6 s. Alternatively, panel 0's title can be placed deliberately in the y 300–380 strip above the hook pill, and only if the hook pill is ≤ 2 lines.

---

## 1. Critique of the 6 current panel types

### Cross-cutting problems (affect all 6)

1. **No safe frame.** Every panel lays out against the full 1080×768 box. Several critical elements sit in the occluded 0–288 strip or under the caption (details per panel below). **Fix:** one shared wrapper, `SafePanelFrame`, that every panel renders its *text/foreground* into. Backgrounds stay full-bleed.
   ```tsx
   // motion/panels/SafePanelFrame.tsx
   export const PANEL_SAFE = { top: 288, bottom: 690, left: 65, right: 960 } as const; // local px
   export const SafePanelFrame: React.FC<{children: React.ReactNode; align?: "center"|"top"}> = ({children, align="center"}) => (
     <div style={{ position:"absolute", left:PANEL_SAFE.left, top:PANEL_SAFE.top,
       width:PANEL_SAFE.right-PANEL_SAFE.left, height:PANEL_SAFE.bottom-PANEL_SAFE.top,
       display:"flex", flexDirection:"column", alignItems:"center",
       justifyContent: align==="center" ? "center" : "flex-start" }}>{children}</div>
   );
   ```
   Ambient or decorative motion may fill 0–288 and 690–768. Keep 690–768 *low-contrast* (the "quiet zone" under the caption, see §5).

2. **Hard-coded filler text identical in every video.** `LOG_LINES` ("analysiere Muster… / vergleiche Werte… / Ergebnis bestätigt ✓"), `TAG_LINES` ("im Fokus / bestätigt / aktiv"), `STRIKE TAG_LINES` ("veraltet / ersetzt / nicht mehr nötig"), `RESPONSE_LINES` ("Kommentare werden geprüft… / Datei wird vorbereitet… / Fertig ✓") and `STATUS_LINES` ("wird geladen… / rendert… / bereit ✓") are the same strings in every job. This is the single biggest *templated* tell, and it breaks the content-specific mandate in CLAUDE.md. It also adds a **third reading stream** (panel title + seam caption + cycling text) while the viewer is listening. **Fix:** (a) a per-beat `status_lines: string[]` field (written as `[]` when unused), sourced from the actual script. (b) When it is empty, use **non-verbal** idle motion (progress bar, cursor, data tick, light sweep) instead of fake words. Text that moves should be text the viewer *needs*.

3. **Glow is probably invisible on 4 of 6 panels [CR].** `GlowBackdrop` uses `zIndex: -1`. `PanelSequencer` wraps every panel in a div with `transform` (always set, even at identity), which makes *that wrapper* the stacking context. The panel root is `position:absolute` with `z-index:auto`, so it paints in the positioned layer, **after** the negative-z glow. The panel's opaque background therefore covers the glow. `ObjectShowcasePanel` is the exception: its `perspective` makes the root a stacking context, so its glow shows. **Fix:** add `isolation: "isolate"` to each panel root. Then check one still per panel; the glows may suddenly look too strong, so re-tune opacity (see §4).

4. **Ken Burns from centre on everything.** The same 1.00 → 1.05 linear zoom on 4 panel types reads as "slideshow". The fix is in §4: parallax layers drifting at different rates beat a uniform zoom.

5. **Last panel freezes.** `durationInFrames` for the last panel is a nominal 10 s. If the outro is longer, `kenBurnsScale` clamps and the panel goes static (violates M8). **Fix:** pass the real remaining composition frames (`durationInFrames - segmentStartFrame` via `useVideoConfig`).

6. **Too many accent colours.** `#d97757` (tokens.accent), `#C05A34` (lightTokens), `#C4502C` (prompt libraries), `#E3A583` (soft), plus three strike reds (`#E5342B`, `#B5271E`, `#FF5A4D`). These should be consolidated into the palette in §5.

7. **`backdropFilter` over flat gradients** (PixelTerminal subtitle pill, PromptBar card) blurs nothing visible and costs render time. Glass only reads with real detail behind it (§4).

### Per panel

Sizes are px at the 1080-wide canvas. ⚠ means < 32 px (below phone legibility floor, ECR §8). ✖ means occluded or colliding.

#### P1 `pixel_terminal` (PixelTerminalPanel)
| Element | Size | Position (computed) | Verdict |
|---|---|---|---|
| traffic-light dots | 12 px | y ≈ 76–88 | ✖ occluded (and decorative "macOS window" cliché) |
| subtitle pill | **20 px** ⚠ | y ≈ 116–158 | ✖ occluded |
| **title (PixelifySans)** | 82 px | **y ≈ 186–272 (1 line)** | ✖ **the headline is under the platform header** |
| log line | **24 px** ⚠ | y ≈ 300+ | visible but filler text |

Why: `inset: -40` with `padding: "10% 8%"`. CSS % padding resolves against **width** (1160 px), so top padding is ≈ 116 px, putting the stack start at ≈ y 76.
**Templated/cheap:** pixel font + 2° tilt + traffic lights + scanline is the most recognisable "AI-tutorial reel" look. Terracotta `#C05A34` title on `#1E1B18` is only **3.88:1** and reads muddy.
**Fix:** move everything into `SafePanelFrame` (title block top-aligned at y ≈ 320). Title 72–88 px in **JetBrains Mono 700 or Inter 800**. Keep PixelifySans only for jobs whose topic is genuinely retro/pixel (K4). Title colour on dark → `#F08A63` (7.47:1) or `#E3A583` (8.14:1). Drop the traffic lights; use a single 1 px top hairline as the "window". Subtitle ≥ 36 px. Tilt 2° → 0° (or ≤ 1° with matching perspective, §4). Replace the fake log with the real command from the script (`prompt_text`), typed at 30–35 cps.

#### P2 `brand_card` (BrandCardPanel)
| Element | Size | Verdict |
|---|---|---|
| icon tile | 68 px, initial 30 px | too small to carry the panel; reads as a favicon |
| brand name | 64 px | OK; **no fit-to-width**. A long German product/compound name (> ~14 chars with the icon) overflows 895 px |
| status tag | **18 px** ⚠ | illegible, filler text |

Group ≈ 172 px tall, centred at 384, so y ≈ 298–470. It just clears 288, but it is visually high (sits 105 px above the band centre).
**Templated:** monogram-in-gradient-square + wordmark + breathing glow can't tell one tool from another; every brand looks the same.
**Fix:** icon tile 120–144 px (radius 32, the iOS-icon proportion ≈ 22 % of size), initial 64 px. Name via `fitSize(name, 895-icon-gap, 72, 48)`. Tag → ≥ 32 px or removed. Centre at y 489. Make it *content-bearing*: show **what the tool does** as a 40 px one-liner under the name (`subtitle`, sourced from the script). Better still, upgrade to `tool_stack` (§6 #10) when 2–4 tools are named.

#### P3 `strike_card` (StrikeCardPanel)
- Same size issues as P2 (icon 68/30, name 64, tag **18 px** ⚠).
- **Strike geometry is not tied to the text.** It uses a fixed `viewBox="-40 -40 680 200"` line from (0,160) to (600,−40) stretched to the row's box. A short name gets a strike that overshoots wildly; a long one gets an under-length strike.
- `id="strikeGradient"` is duplicated if two strike cards crossfade into each other (identical defs, so mostly harmless, but invalid SVG).
- `#E5342B` on cream = **3.77:1** (fails small text).
- Post-draw glow pulse on the strike line reads as "neon".
**Fix:** measure the name's width (`estimateWidth` or a DOM ref). Draw the strike as an SVG line with `pathLength={1}` spanning `x: −4 % → 104 %` of the name, slightly rising (−6°). Use a stroke width of 0.11 × font size (≈ 8 px at 72 px). Timing per §3 strike-through, `#B5271E` (5.59:1 on cream). Remove the glow pulse and instead **dim the struck name** to 45 % opacity after the strike lands (f +4, 6 f). Then bring in the correction (`subtitle`), see `mistake_card` in §2/§6. Unique gradient ids via `useId()`.

#### P4 `ui_screenshot` (UIScreenshotPanel)
- Full-bleed `objectFit: cover` into 1080×768. A 9:16 source (all `shared-mockups/videos/*.mp4` loops are vertical) shows only its middle **40 %**. The top 288 px of that is hidden, so effectively **~25 % of the source frame** is seen.
- Pan is −3 % linear + scale 1.06. That is fine, but it is the *only* treatment.
- The placeholder text is Turkish ("ui_screenshot: assets/ eksik") at 18 px ⚠ and would ship if an asset is missing.
**Fix:** two modes. (a) **`fill`**: `objectPosition: "center 70%"` so the interesting middle lands in the visible band. (b) **`framed`** (default for UI screenshots): device- or window-framed card 820 px wide inside `SafePanelFrame`, rotateX 8° → 0° settle on entrance (§4), slow scroll of the screenshot *inside* the frame (translateY 0 → −(imgH − frameH) over the hold, `Easing.bezier(0.45,0,0.55,1)`). The placeholder must say in German/English "Asset fehlt" **and** fail `verify_word_beats`/QC so it can never ship.

#### P5 `prompt_bar` (PromptBarPanel)
- Bar text 32 px (borderline OK). "denkt…" **22 px** ⚠. Response lines **22 px** ⚠.
- **Layout jump [D]:** the column is `justifyContent: center`, so when the "denkt…" line appears, disappears, and the 3 response lines arrive, **the input bar re-centres and shifts upward** each time. That is a visible reflow, the opposite of premium.
- Typing at `CHARS_PER_FRAME = 2` is **60 cps**: an 80-char prompt finishes in 1.3 s and can't be read.
- Ignores `skipEntranceStagger`: as panel idx 0, frame 0 shows an empty bar (breaks first-frame-as-cover).
- Long prompts: 32 px mono ≈ 19 px/char in ≈ 847 px, so ≈ 44 chars/line. 2 lines + 3 responses ≈ 300 px centred at 384 means the top is clipped into the occluded zone.
**Fix:** absolute slots: input bar pinned top-of-band (y 300). Response area below it with **reserved height** (nothing reflows). Bar text 40 px. Responses 32 px. Typing 30–35 cps (`typedText(text, f, fps, 32)`). When `skipEntranceStagger`, render the completed prompt plus first response. Response lines must come from `status_lines` (content), not the hard-coded "Kommentare werden geprüft…".

#### P6 `object_showcase` (ObjectShowcasePanel)
- Status line at `top: 10%` = y ≈ 77 ✖ occluded; **18 px** ⚠.
- Label pill at `bottom: 8%`: its bottom edge is at y ≈ 706 and its top at ≈ 660 ✖ **collides with the seam caption** (695+); **20 px** ⚠.
- The object is a generic orange cuboid, the same in every video and meaningless for any topic. Its 6 face colours are **static as it rotates**, so the "lit" face stays lit while facing away (the main reason CSS 3D looks fake). Continuous 360° linear spin every 6 s reads as a screensaver.
**Fix:** retire as a default. If kept: (a) shade faces from their normal vs. a fixed key light: `brightness = 0.55 + 0.45 * max(0, cos(faceAngle − lightAngle))` applied as `filter: brightness()`. (b) Replace endless spin with a **turntable oscillation** ±25° (`Math.sin`, period 5–6 s) + `hashNoise` sway ≤ 2°. (c) Put a *topic-specific* face texture on the front face (screenshot, icon, number). (d) Label ≥ 36 px inside the band at y ≈ 600.

---

## 2. Motion vocabulary

### 2.1 Curve palette (all 30 fps)

Design-system references: IBM Carbon (fetched [P]) separates *productive* (efficient, UI) from *expressive* (occasional important moments) curves. Carbon also says duration should scale with distance travelled and that large transitions need a **continuous element** to guide the eye. Fluent 2 tokens (fetched from `@fluentui/tokens` source [P]) and Fluent guidance [P]: stagger with short offsets and **shorten offsets for large groups**; important elements get more prominent and longer motion; linear only for constant-rate things like rotation. Material 3 emphasized curves are [C] (secondary sources only). Apple HIG publishes no curves, so none are invented here.

| Token (new names) | cubic-bezier | Peak | Use | Reference |
|---|---|---|---|---|
| `enter` (existing `MEASURED_ENTER_EASING`) | (0.22, 1, 0.36, 1) | 1.000 | every entrance (unchanged default) | ANIMATION-SYSTEM M3 |
| `exit` (existing) | (0.55, 0, 1, 0.45) | — | every exit | M3 |
| `move` (on-screen reposition/resize, element stays visible) | (0.4, 0.14, 0.3, 1) | 1.000 | shared-element morphs, card resize, list reflow | Carbon *expressive standard* [P] |
| `move-quick` | (0.2, 0, 0.38, 0.9) | — | small UI moves ≤ 120 px (toggle, chip slide) | Carbon *productive standard* [P] |
| `decel-max` | (0.1, 0.9, 0.2, 1) | 1.000 | "arrives fast, lands soft": hero number landing, big title | Fluent `curveDecelerateMax` [P] |
| `sweep` | (0.65, 0, 0.35, 1) | — | highlight sweeps, strike draw, wipes (symmetric, so it reads as a deliberate *stroke*) | easeInOutCubic-like [D] |
| `accent` (only allowed overshoot) | **(0.25, 1.3, 0.4, 1)** | **1.030 (3.0 % overshoot)** | checkmark land, stat land, chip pop. ≤ 1 element per panel | computed [D], inside M-global 4 % |
| `linear` | (0,0,1,1) | — | Ken Burns, rotation, progress, scroll | M4, Fluent [P] |

Computed peaks [D]: (0.34,1.56,0.64,1) "easeOutBack" = **9.8 % overshoot, forbidden**. (0.3,1.35,0.45,1) = 4.1 %, just over the limit. (0.25,1.3,0.4,1) = 3.0 % ✔. (0.2,1.1,0.3,1) = 0.24 %, invisible, so don't bother. Note that overshoot is a % of the *travel*: a 3 % overshoot on a 0.85 → 1.0 scale is 0.45 % scale, which is barely visible. Overshoot only reads on **position/rotation travel ≥ 60 px or 15°**, so use `accent` on travel, not on tiny scales.

### 2.2 Duration scales with travel distance (Carbon principle → frames) [D]
| Travel / change | Enter | Exit | Example |
|---|---|---|---|
| opacity-only / colour flip | 5–6 f | 4 f | M6 dot colour (5 f) |
| ≤ 40 px or scale ≤ 5 % | 7 f | 5 f | sub-element stagger items |
| 40–200 px (default card) | **9 f** | 6 f | M3 measured value |
| 200–600 px | 12 f | 8 f | push transition, card morph |
| full panel width (1080) | 14–16 f | 10 f | directional push, wipe |

Exit ≈ ⅔ of enter (exits are less important than arrivals; Carbon/Fluent convention [P/C]).

### 2.3 Intra-panel choreography template ("C-P-S-A-I")
Every panel builds the same way, so it never pops in as one sprite:

| Phase | Starts at (local frame) | Duration | Curve | What |
|---|---|---|---|---|
| **C**ontainer | 0 | 9 f | `enter` | card/frame/background element (translateY 32→0, scale 0.96→1; the existing `panelEnter`) |
| **P**rimary | 3 | 9 f | `enter` | the ONE thing to read: number / title / main visual |
| **S**econdary | P + 4 … 6 | 7–9 f | `enter` | subtitle, labels, list items (stagger, see below) |
| **A**ccent | last S + 4 | 6–8 f | `accent` or `sweep` | checkmark, highlight sweep, strike, delta chip (M3: "accent value comes 4 frames after the last line") |
| **I**dle | ≈ 24 f onward | rest of hold | `linear` / `hashNoise` | parallax drift + one content-relevant ongoing motion |

**Settle budget ≤ 24 f (0.8 s)**, so a 3–6 s panel dwell (ECR §7) gives ≥ 2.2 s of readable hold.
**Stagger offset** = `min(6, floor(18 / (n − 1)))` frames, so the total stagger window is ≤ 18 f. That gives 4 items → 6 f, 6 items → 3 f, 10 items → 2 f (Fluent: shorten offsets for big groups [P]).
**Panel idx 0:** everything renders at its settled pose (`skipEntranceStagger`). Only phase I runs.

Shared helper sketch:
```ts
// animations.ts
export const choreo = (frame: number, startF: number, durF = 9, curve = MEASURED_ENTER_EASING, skip = false) =>
  skip ? 1 : interpolate(frame - startF, [0, durF], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: curve });
export const ACCENT_EASING = Easing.bezier(0.25, 1.3, 0.4, 1);  // 3.0 % peak — the only overshoot allowed
export const MOVE_EASING   = Easing.bezier(0.4, 0.14, 0.3, 1);
export const SWEEP_EASING  = Easing.bezier(0.65, 0, 0.35, 1);
export const DECEL_MAX     = Easing.bezier(0.1, 0.9, 0.2, 1);
export const staggerOffset = (n: number) => Math.min(6, Math.floor(18 / Math.max(1, n - 1)));
```
Add `choreo` to `verify_motion_quality.py`'s "uses measured helpers" allowlist.

### 2.4 Panel-to-panel transitions mapped to *relationship* between beats
ECR §5 defines the transition types and frame counts (crossfade 9, push 10–12, mask 10–14, scale-through 8–10, glitch 4–6). The missing piece is **when** to use each. Pick by the narrative relationship of beat N → N+1, not at random:

| Relationship N → N+1 | Transition | Extra choreography |
|---|---|---|
| New topic / unrelated | crossfade 9 f (default) | — |
| **Same family, next item** (step 2 → step 3, tool A → tool B) | **shared-container morph** 12 f `move`: the card *stays*; its size/position animate (FLIP) while the inner content crossfades (old content exit 6 f, new content enter 9 f starting f 3) | persistent element = Carbon "continuous element" [P]. This is the single strongest "Apple keynote" cue: **containers persist, contents change** |
| Sequence / "next / dann / danach" | directional push 12 f, x −100 % / +100 %, `move`, `velocityBlurPx` ≤ 12 | step counter stays fixed and its digit rolls (§3.4) |
| Zoom into detail ("genauer", "hier") | scale-through 10 f (out 1.0→1.15 + fade, in 0.92→1.0) | — |
| Reveal result / after | mask wipe 12 f `sweep`, `clip-path: inset(0 X% 0 0)` left→right | wipe edge carries a 2 px accent line |
| Problem → mistake / warning | **hard cut 0 f** to the mistake panel, then strike draws at f 9 | no shake: M-global forbids oscillation ("asla salınım") |
| Number / stat | crossfade 6 f (faster), count-up starts f 3 | — |
| **Theme flip** (light ↔ dark) | crossfade **12 f** or mask wipe, never 9 f | a cream (L≈0.86) ↔ black luminance swap in 9 f reads as a flash [D]. Max 1 theme flip per ~3 panels, ideally on a narrative turn (problem → solution) |

Data: add `transition?: "auto" | "crossfade" | "morph" | "push" | "scale" | "wipe" | "cut"` (default `auto` = choose from the table using `panel` types of N and N+1, e.g. same `panel` type → `morph`).

### 2.5 Content-type recipes (intra-panel, exact frames)

**List (3–5 items)**: container f0–9 · heading f3–12 · items stagger `staggerOffset(n)`, each: translateX −24→0 + opacity, 7 f `enter` · number badge per item (circle 56 px) scale 0.6→1, 7 f `accent` on its own item start + 2 · **better: each item triggered by its own spoken word** (sub-beat via `items[].word`), so the list fills *as the speaker says it*. Idle: active-item bar (4 px accent, left edge) tracks the most recent item, `move` 9 f.

**Comparison (A vs B)**: container f0 · left column f3 (x −40→0) · right column f7 (x +40→0) · "vs" divider draws vertically 8 f `sweep` at f9 · winner side: background tint `interpolateColors` 6 f at f14, loser dims to 55 % opacity · idle: winner's key value gently glows (1 sweep every 4 s).

**Number / stat**: container f0 · number f3, count-up M5 (70 % → 100 %, 20 f, `enter`), tabular nums, fixed-width box · unit/label f7 · delta chip (▲ +38 %) f23 with `accent` (translateY 16→0) · idle: sparkline draws once over 24 f after f23, then a slow tick dot travels it (`linear`, 3 s).

**Tool / brand**: tile f0 (scale 0.9→1, 9 f) · name f4 · "what it does" line f9 · idle: a *function-specific* micro-loop (for a scheduler, a clock hand; for an AI tool, a typing caret in a mini input; for an automation tool, a node pulse), never a generic breathe.

**Process / steps**: nodes appear left→right, stagger 6 f · connector between node i and i+1 draws 8 f `sweep` starting when node i+1 has *arrived* · active-node ring follows speech via sub-beats · idle: a "data packet" dot travels the connectors at `linear` 1.2 s per hop.

**Before / after**: "before" state f0 (desaturated `filter: saturate(0.3) brightness(0.95)`) · on the trigger word for "after", wipe 12 f `sweep` reveals full-colour "after"; the wipe edge has a 2 px accent line + 24 px soft shadow · labels "Vorher" / "Nachher" 36 px swap at wipe midpoint (hard swap, matching M1 language).

**Warning / mistake (`mistake_card`)**: hard cut · claim text f0 settled · strike draws f9–17 (`sweep`, 8 f) · claim dims to 45 % f17–23 · correction text enters below f21 (translateY 24→0, 9 f) with a green-ink ✓ at f30 (`accent`) · idle: none on the struck text (it should feel dead); the correction gets the light sweep once.

---

## 3. Typography motion (German-aware)

General rules [D, from ECR §2 German findings]:
- **Animate by word or line, never by character, for German body text.** A 25-char compound typed char-by-char is unreadable until complete. Char typing is reserved for *terminal/prompt* contexts, at 30–35 cps.
- **Never break a compound across lines.** Fit first: `fitSize(text, maxW, px, minPx)` (already in `typography.ts`) sizes to the **longest word**. If the floor is still too wide, allow a *manual* soft hyphen placed at the compound joint at package-generation time (`"Kunden­akquise"`) with `hyphens: "manual"`. Don't use `hyphens: auto` (headless Chrome dictionary not guaranteed, ECR §2).
- Panel titles sentence case (noun capitalisation is a parsing cue). ALL CAPS only for ≤ 2-word labels; ß then becomes "SS", so avoid caps on ß words.
- Max ~22 chars per title line at 72 px Inter 800 in 895 px [D: 0.56 em × 72 ≈ 40 px/char].

### 3.1 Line-mask reveal (premium default for titles)
Each line sits in an `overflow: hidden` box. Text slides up from 100 % → 0 % of its line height, 9 f `enter`, lines staggered 4 f. Reads as "typeset", not "faded".
```tsx
const LineReveal: React.FC<{lines: string[]; frame: number; start?: number; skip?: boolean}> = ({lines, frame, start = 3, skip}) => (
  <>{lines.map((l, i) => {
    const p = choreo(frame, start + i * 4, 9, MEASURED_ENTER_EASING, skip);
    return <div key={i} style={{ overflow: "hidden", lineHeight: 1.08, paddingBottom: "0.08em" /* keeps descenders (g, p) visible */ }}>
      <div style={{ transform: `translateY(${(1 - p) * 105}%)` }}>{l}</div></div>;
  })}</>
);
```

### 3.2 Word stagger (subtitles, one-liners)
Words: opacity 0→1 + translateY 12→0, 7 f, offset 2 f per word, capped at 14 f total. Use `whiteSpace: "nowrap"` per word span so compounds never split.

### 3.3 Compound assembly (German-specific signature, use ≤ 1×/video)
For a key compound term ("Kundenakquise", "Automatisierungsworkflow"): parts enter as two chips ("Kunden" | "akquise") 40 px apart (f0–9). At f14 the gap closes over 10 f with `move` while the chip backgrounds fade out over 6 f, leaving one word. Data: `compound_parts: ["Kunden","akquise"]`. It illustrates *the actual word being explained*, so it is content-specific by construction.

### 3.4 Number count-up and digit roll
- M5 stays authoritative: start at 70 %, 20 f, `enter`, **constant font size**. Add `fontVariantNumeric: "tabular-nums"` and a fixed-width box sized to the final string, so digits don't jitter.
- German formatting: `n.toLocaleString("de-DE")` → "31.247"; percent as `"14 %"` (space before %, Duden + Netflix DE [P via ECR]); currency `"1.250 €"`. Intl in headless Chrome is deterministic for de-DE [C]; fall back to manual formatting if a render ever shows "31,247".
- **Odometer roll** (for small integers like step counters 1→2→3 or "3 Fehler"): each digit is a vertical strip 0–9 inside `overflow:hidden`; translateY to the target digit over 12 f `move`, digits landing right→left 2 f apart.
```tsx
const Digit: React.FC<{d: number; p: number; h: number}> = ({d, p, h}) => (
  <span style={{display:"inline-block", height:h, overflow:"hidden", verticalAlign:"top"}}>
    <span style={{display:"block", transform:`translateY(${-d * h * p}px)`}}>
      {Array.from({length:10},(_,i)=><span key={i} style={{display:"block", height:h, lineHeight:`${h}px`}}>{i}</span>)}
    </span></span>);
```

### 3.5 Highlight sweep (marker behind a key word)
A rounded rectangle behind the word, 0.42 em tall, bottom-aligned at 0.12 em, grows left→right over 8 f `sweep`, starting **on the spoken word's frame** (from word_timings) or 4 f after the line settles. Colour: accent at 28 % opacity on light (`rgba(192,90,52,0.28)`), 35 % on dark. Never yellow (`#FFD84D` is reserved for the caption's active word, §5).
```tsx
<span style={{ position: "relative", whiteSpace: "nowrap" }}>
  <span style={{ position:"absolute", left:"-0.08em", right:"-0.08em", bottom:"0.12em", height:"0.42em",
    borderRadius:"0.12em", background:"rgba(192,90,52,0.28)",
    transformOrigin:"left center", transform:`scaleX(${choreo(frame, hlStart, 8, SWEEP_EASING)})` }} />
  <span style={{ position: "relative" }}>{word}</span>
</span>
```

### 3.6 Strike-through (dependency-free `evolvePath` equivalent)
`@remotion/paths` is **not installed** (only cli, lottie, tailwind-v4, core). Remotion docs [P via Context7]: `evolvePath(progress, d)` returns `{strokeDasharray, strokeDashoffset}`. The same effect with zero deps: `pathLength={1}`, `strokeDasharray={1}`, `strokeDashoffset={1 − p}`.
```tsx
const p = choreo(frame, 9, 8, SWEEP_EASING);           // after the card has arrived (existing 9 f delay)
<svg style={{position:"absolute", inset:0, overflow:"visible"}} viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
  <path d={`M ${-0.04*w} ${h*0.62} L ${1.04*w} ${h*0.42}`} pathLength={1}
        stroke="#B5271E" strokeWidth={Math.round(fontPx*0.11)} strokeLinecap="round" fill="none"
        strokeDasharray={1} strokeDashoffset={1 - p} vectorEffect="non-scaling-stroke" />
</svg>
```
`w`/`h` = measured text box (`estimateWidth(name, px, 0.56)` × `px*1.1`). For a hand-drawn feel, use a 2-segment path with a slight kink at 55 %. If `@remotion/paths` is installed later, **pin exactly 4.0.489** to match `remotion`.

### 3.7 Text masks and light sweep on type
- **Clip-path wipe reveal** for a hero line: `clipPath: inset(0 ${(1-p)*100}% 0 0)`, 10 f `sweep`. Use it for "result" words.
- **Gradient light sweep across a headline** (once, at settle + 6 f, 24 f): `backgroundImage: linear-gradient(100deg, ink 0%, ink 40%, #fff 50%, ink 60%, ink 100%)`, `backgroundSize: "250% 100%"`, `backgroundPosition: ${interpolate(p,[0,1],[100,0])}% 0`, `WebkitBackgroundClip: "text"`, `color: "transparent"`. On light theme, sweep colour = accent-soft, not white. Once per panel max. A *looping* sweep is the gimmick version.

---

## 4. Depth and material

Viewing condition: the panel is ~390 × 277 pt on a phone, viewed at arm's length, recompressed by Instagram/TikTok. Subtle effects under ~2 px at the 1080 canvas vanish; heavy effects read as filters. [D]

### 4.1 What reads premium vs gimmicky at this size
| Reads premium | Reads gimmicky / cheap |
|---|---|
| 2–3-layer soft shadow with a tight contact shadow | single hard drop-shadow, or a coloured neon glow on cream |
| perspective ≤ 12° tilt that **settles** (8° → 0° or → 3°) | constant 3D spin, > 20° tilt, rotating cube "screensaver" |
| parallax: 2–3 depth layers drifting at different rates | uniform Ken Burns on everything |
| 1 light sweep on entrance | looping shine, lens flare, chromatic aberration, RGB split |
| glass over **real detail** (screenshot/video behind) | glass over a flat gradient (invisible) |
| 3 % monochrome grain as gradient dither | visible animated film grain, VHS, scanlines (unless topic = retro) |
| one accent glow behind the hero object at ≤ 25 % | multiple glows, glow on every element |

### 4.2 Exact values

**Shadows (light theme, card on cream):**
```css
box-shadow:
  0 1px 2px rgba(29,35,51,0.08),          /* contact */
  0 8px 24px -4px rgba(29,35,51,0.12),    /* key */
  0 32px 64px -24px rgba(29,35,51,0.22);  /* ambient lift */
border: 1px solid rgba(29,35,51,0.06);
```
**Shadows (dark theme):**
```css
box-shadow:
  0 1px 0 rgba(255,255,255,0.06) inset,   /* top edge highlight — the "material" cue */
  0 2px 4px rgba(0,0,0,0.40),
  0 24px 56px -16px rgba(0,0,0,0.65);
border: 1px solid rgba(255,255,255,0.08);
```
Shadow *during entrance*: blur and y-offset grow with progress (start at 40 %), so the card appears to lift as it lands.

**Perspective:** parent `perspective: 1600px` (≈ 1.5× panel width; < 1000 px distorts at this size). Entrance tilt `rotateX(8deg) → 0`, 12 f `move`, `transformOrigin: "50% 100%"`. Hero devices may rest at `rotateX(6deg) rotateY(-10deg)`. Max resting tilt 12°.

**Parallax (replaces uniform Ken Burns):** 3 layers over the panel's hold, linear. Background texture/gradient translate 0 → 10 px, scale 1.00 → 1.02. Mid (card) 0 → 18 px. Foreground (chip/cursor/accent) 0 → 30 px. Direction alternates per panel (existing `zoomDirection`). Add `hashNoise(frame, seed, 0.02) * 3px` on the foreground only, so it doesn't read as a metronome.

**Glass (only over real imagery/video):**
```css
background: rgba(255,255,255,0.10);            /* dark contexts */  /* light: rgba(255,255,255,0.55) */
backdrop-filter: blur(24px) saturate(140%);
border: 1px solid rgba(255,255,255,0.18);
box-shadow: inset 0 1px 0 rgba(255,255,255,0.25), 0 20px 40px -12px rgba(0,0,0,0.45);
```
`backdrop-filter` is expensive in headless Chrome. Use ≤ 1 glass surface per panel. **[CR]** Verify render time on one job before making it a default.

**Grain (gradient dither, not "film look"):** an SVG `feTurbulence` overlay over the background layer only (not text):
```tsx
<svg style={{position:"absolute", inset:0, opacity:0.035, mixBlendMode:"overlay", pointerEvents:"none"}}>
  <filter id={gid}><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed={Math.floor(frame/2)} stitchTiles="stitch"/>
  <feColorMatrix type="saturate" values="0"/></filter><rect width="100%" height="100%" filter={`url(#${gid})`}/></svg>
```
Purpose: breaks up 8-bit banding in the large soft radial gradients, which platform H.264 re-encodes turn into visible contour rings [D]. Re-seed every 2 frames (15 fps grain), or keep static if a QC still shows bitrate blowup. Keep opacity ≤ 4 %.

**Light sweep (on a card/device, once on entrance):** an overlay div, `background: linear-gradient(115deg, transparent 35%, rgba(255,255,255,0.22) 50%, transparent 65%)`, `backgroundSize: "300% 100%"`, position 100 % → 0 % over 20 f `sweep`, starting at C + 12 f, `mixBlendMode: "soft-light"` (light) / `"screen"` at 0.12 (dark). Optional repeat every ≥ 5 s during long holds. Never loop continuously.

**Glow (after the `isolation: isolate` fix):** one glow behind the hero only, opacity 0.18–0.25 on dark, **0 on cream** (a terracotta blob on cream reads as a stain; use the shadow stack instead).

---

## 5. Colour

### 5.1 Contrast numbers (WCAG 2.x, computed [D])
| Pair | Ratio | Verdict |
|---|---|---|
| Caption white fill vs its black stroke | 21.0 | the caption carries its own contrast |
| Black stroke vs cream `#F3EFE7` | 18.3 | ✔. White-with-stroke works on cream, but only because of the stroke |
| White vs cream (no stroke) | **1.15** | ✖ never put unstroked white text on a cream panel |
| `#FFD84D` (caption highlight) vs cream | **1.21** | ✖. Yellow must never appear as panel text/fill on cream |
| Ink `#1D2333` on cream | 13.66 | ✔ primary text, light theme |
| Ink 68 % (`#62646F` effective) on cream | 5.13 | ✔ secondary text ≥ 32 px |
| Terracotta `#C05A34` on cream | 3.85 | only for text ≥ 56 px bold (large-text 3:1) |
| `#C4502C` on cream | 4.04 | same |
| `#d97757` on cream | **2.72** | ✖ fills/decoration only |
| `#E3A583` on cream | **1.84** | ✖ decoration only |
| **Dark terracotta `#9E3F1F` on cream** | **5.75** | ✔ accent text at any size, light theme |
| White on `#C05A34` fill | 4.42 | ✔ for ≥ 32 px bold (chips/badges) |
| `#C05A34` on `#1E1B18` (current P1 title) | **3.88** | weak, so replace |
| `#F08A63` on `#141414` | 7.47 | ✔ accent text, dark theme |
| `#E3A583` on `#1E1B18` | 8.14 | ✔ accent text, dark theme |
| Text `#F5F2EE` on `#16171A` | 16.06 | ✔ primary text, dark theme |
| Strike red `#E5342B` on cream | 3.77 | ✖ for thin strokes/text |
| **Strike red `#B5271E` on cream** | 5.59 | ✔ |
| `#FF6B5E` on `#141414` | 6.59 | ✔ strike/danger on dark |
| Success `#3A5A34` on `#DCE8D8` | 6.16 | ✔ |
| Danger `#8A3A2A` on `#EFD9D3` | 5.71 | ✔ |

### 5.2 Consolidated panel palette (proposal; replaces 4 terracottas + 3 reds)
| Role | Light theme | Dark theme |
|---|---|---|
| Background | `#F3EFE7` → radial to `#ECE6D9` | `#111214` → `#16171A` |
| Surface (card) | `#FFFFFF` | `#1C1D21` |
| Text primary | `#1D2333` | `#F5F2EE` |
| Text secondary | `rgba(29,35,51,0.68)` | `rgba(245,242,238,0.64)` |
| Accent fill (chips, bars, nodes) | `#C05A34` | `#C05A34` |
| Accent text | `#9E3F1F` | `#F08A63` |
| Accent tint (highlight sweep, active row) | `rgba(192,90,52,0.28)` | `rgba(240,138,99,0.35)` |
| Positive | `#3A5A34` on `#DCE8D8` | `#7FBF7A` on `rgba(127,191,122,0.14)` |
| Danger / strike | `#B5271E` | `#FF6B5E` |
| **Reserved, never in panels** | `#FFD84D` (caption active word) | same |

(The prompt libraries' `#C4502C/#4A7C59` stay locked *inside generated video clips* per their own rules. UI chrome around those clips uses the table above.)

### 5.3 Rules
1. **One accent per panel.** Accent occupies ≤ 10 % of panel area (60-30-10 rule [C]). Positive/danger colours only where the content is literally positive/negative.
2. **Caption quiet zone y 690–768:** no text, no high-frequency detail, no pure-white blobs on dark panels, no pure-black blobs on light panels. On *light* panels, darken the bottom 120 px very slightly (`linear-gradient(to bottom, transparent, rgba(29,35,51,0.06))`) and add a seam hairline `rgba(29,35,51,0.10)`. The stroked caption then sits on a uniform tone instead of chopping across card edges.
3. **Theme grouping:** don't alternate light/dark every panel. Flip on narrative turns (problem → solution, before → after), max 1 flip per ~3 panels, with 12 f crossfade or wipe (§2.4).
4. **Light vs dark by content type (default):** code/terminal/AI chat/dashboards → dark. Lists, comparisons, stats, key rules, tool stacks → light (cream). It matches the talking-head's room tone better and keeps luminance varied without flicker.
5. Keep yellow for captions only, so the active spoken word is always the single yellow thing on screen.

---

## 6. Ten new or upgraded panel types (prioritised)

Data-model note (applies to all): the 11-field pipe CLI (`--panel-beat WORD|PANEL|…|DARK`) is at its limit. Add `package_generator.py --panel-beats-json projects/<job>/panel_beats.json` and give `PanelBeat` a nested `data` object plus `theme?: "light"|"dark"`, `transition?`, `status_lines?: string[]`. All new fields snake_case. **Every list is written as `[]`, never omitted** (standing rule). The `defaultProps` shallow-merge risk only bites if `panel_beats` itself is omitted, since the array is replaced whole, but run `verify_word_beats.py` with sub-beat words too (extend it to check `data.items[].word`, `data.steps[].word` in strictly increasing order). Several entries **wire existing components** (`StepGuide`, `WorkflowDiagram`, `ClaudeCodePanel`, `BrowserShowcase`, `IntegrationCards`). These are currently overlay-only with 12–24 px text and not registered in `PANEL_COMPONENTS`, so they are the cheapest wins: refit to `SafePanelFrame` + type floor + C-P-S-A-I, then register.

### 1. `stat_counter`: number/stat (ads CPC, MRR, agency revenue, time saved)
- **Layout:** light. Hero number 168 px Inter 800 tabular, centred y ≈ 450. Label 40 px below. Optional "vorher" ghost value 48 px, struck, above-left. Delta chip 36 px.
- **Motion:** C f0 · number f3 count-up 20 f (M5) · label f7 · delta chip f23 `accent` · sparkline draws f23–47 `sweep` · idle: dot travels sparkline 3 s linear + parallax.
- **Data:** `data: { value: 3.4, decimals: 1, prefix: "", suffix: " €", label: "Kosten pro Klick", delta: "-62 %", delta_positive: true, from_value: 8.9, series: [] }`

### 2. `checklist`: list with spoken sub-beats
- **Layout:** light card 895 × ≤ 400. Heading 44 px. 3–5 rows at 40 px with 56 px numbered circles, row height 72.
- **Motion:** C f0 · heading f3 · each row on **its own spoken word** (translateX −24→0, 7 f) · check ✓ draws 8 f `sweep` + circle fills `accent` · idle: active-row accent bar follows the newest row (`move` 9 f).
- **Data:** `data: { heading: "3 Fehler bei Ads", items: [{ text: "Kein Pixel", word: "Pixel", occurrence: 0 }] }`

### 3. `step_flow`: process (automation workflows, Claude Code steps); wires `WorkflowDiagram`/`StepGuide`
- **Layout:** dark. 3–4 nodes horizontally in 895 px (node 120 px tile + 36 px label below), connectors 4 px.
- **Motion:** nodes stagger 6 f · connector i draws 8 f after node i+1 arrives · active ring moves per spoken step word (`move` 9 f) · idle: packet dot travels the connectors, 1.2 s/hop linear, with a 2-frame flash on arrival at each node.
- **Data:** `data: { steps: [{ label: "Trigger", icon: "webhook", word: "Formular" }], loop: false }` (icons from the project's own `icons.tsx`, no real logos).

### 4. `compare_split`: comparison and before/after
- **Layout:** two columns of 430 px each with a 35 px gutter. Column title 40 px, value 72 px, 2–3 bullet lines at 32 px. Mode `wipe` = single frame with draggable-looking divider.
- **Motion:** columns enter left f3 / right f7 · divider draws f9 · winner tint f14, loser dims 55 % · `wipe` mode: divider travels on the "after" trigger word, 12 f `sweep`, then idles ±8 px `hashNoise`.
- **Data:** `data: { mode: "columns" | "wipe", left: { title: "Agentur", value: "4.000 €", points: [] }, right: {...}, winner: "right", after_word: "danach" }`

### 5. `terminal_session`: Claude Code / CLI; upgrades `ClaudeCodePanel` + replaces `pixel_terminal` default
- **Layout:** dark window 895 × 390 inside the band, 1 px hairline top bar (no traffic lights), JetBrains Mono. Command 36 px, output 30 px (both ≥ the 28 px mono floor), max 6 visible lines, older lines scroll up (`move` 7 f).
- **Motion:** command types 32 cps · "⏺" tool-call lines reveal 6 f apart · diff lines: `+` green tint / `−` red tint row backgrounds sweep in 8 f · final ✓ line `accent` · idle: blinking block caret (16 f period) + new output lines on sub-beats.
- **Data:** `data: { command: "claude \"baue mir eine Landingpage\"", lines: [{ text: "Erstelle index.html", kind: "tool", word: "Datei" }], show_diff: true }` (generic CLI chrome, not a pixel copy of any product UI).

### 6. `chat_exchange`: AI tools
- **Layout:** light or dark. User bubble right-aligned (max 640 px, 34 px text). AI bubble left (max 760 px, 34 px), generic sparkle avatar 56 px.
- **Motion:** user bubble f0–9 (scale 0.92→1 from its bottom-right origin) · typing dots 3 × 10 f · AI bubble grows height via `move` 12 f while text reveals by **word** (2 f/word) · key phrase gets a highlight sweep on its spoken word · idle: avatar subtle `hashNoise` float 3 px.
- **Data:** `data: { user_text: "", ai_text: "", highlight: "", highlight_word: "" }`

### 7. `browser_build`: websites; wires `BrowserShowcase`
- **Layout:** browser frame 860 × 420 (generic chrome: 3 neutral dots allowed here *only* as a browser cue, plus a URL pill 28 px → raise to 30 px). `perspective 1600`, resting rotateX 6°.
- **Motion:** frame rises rotateX 14° → 6°, 12 f `move` · either (a) **wireframe → filled**: grey blocks (hero, 3 cards, CTA) stagger in 4 f, then each fills with real screenshot slices via clip wipe 10 f, or (b) real screenshots scroll inside, 0 → −(imgH−frameH) over 3 s `Easing.bezier(0.45,0,0.55,1)`, then crossfade to the next site · light sweep once.
- **Data:** `data: { sites: [{ src: "/public/<job>/site1.png", url_text: "deine-firma.de" }], mode: "assemble" | "scroll" }`

### 8. `metric_dashboard`: ads/CPC/ROAS, SaaS metrics
- **Layout:** dark card with 3 KPI tiles in a row (each 280 × 150: label 30 px, value 56 px tabular) and a line/area chart below (895 × 170).
- **Motion:** tiles stagger 4 f · each value counts up (M5) · chart line draws 24 f `sweep`, area fill fades 9 f after · one KPI flagged with an accent ring `accent` at f30 · idle: last data point pulses (`pulse` 40 f) + chart crosshair drifts linearly.
- **Data:** `data: { kpis: [{ label: "CPC", value: 0.42, suffix: " €" }], series: [12, 15, 14, 22, 31], highlight_kpi: 0 }`

### 9. `revenue_ledger`: SaaS ideas / agency pricing / "so viel verdient man"
- **Layout:** light receipt-like card 640 × 400. Line items at 34 px (label left, amount right, tabular). Divider. Total 64 px.
- **Motion:** line items drop in 4 f apart (translateY −12→0) · each amount ticks 70→100 % in 12 f · divider draws 8 f · total counts up 20 f, then `accent` scale lands · idle: a soft paper-sheen light sweep every 5 s.
- **Data:** `data: { items: [{ label: "Setup", amount: 1500 }], currency: "€", total_label: "pro Monat", period_word: "" }`

### 10. `headline_kinetic` + `tool_stack` + `mistake_card` (upgrades of P1/P2/P3)
- **`headline_kinetic`** (key rule / insight sentence): light. 2–3 lines at 72–88 px Inter 800 via line-mask reveal (§3.1), one highlighted word (§3.5) synced to its spoken word, optional compound assembly (§3.3). Idle: parallax + one light sweep. Data: `data: { lines: [], highlight: "", highlight_word: "", compound_parts: [] }`
- **`tool_stack`** (replaces brand_card when ≥ 2 tools): 2–4 monogram tiles 140 px in a row (generic, never real logos), names 34 px, "what it does" 30 px → raise to 32 px. Tiles stagger 6 f; connector "+" or "→" draws between them; idle: function-specific micro-loop per tile. Data: `data: { tools: [{ name: "", initial: "", role: "" }] }`. Wires `IntegrationCards`.
- **`mistake_card`** (replaces strike_card): claim text 64 px → strike (§3.6) → dim → correction 44 px + ✓ (recipe §2.5). Data: `data: { claim: "", correction: "", correction_word: "" }`

---

## 7. Top 10 changes ranked by visual impact per effort

| # | Change | Impact | Effort |
|---|---|---|---|
| 1 | **`SafePanelFrame`** (text band y 288–690, x 65–960, visual centre 489). Fixes P1's headline under the platform header, P6's occluded status + caption-colliding label, and P5 clipping | very high | low |
| 2 | **Type floor + accent contrast**: all panel text ≥ 32 px (titles ≥ 56, mono ≥ 28/30). P1 title → `#F08A63`. Small accent text on cream → `#9E3F1F`. Strike → `#B5271E`/`#FF6B5E`. Yellow banned in panels | high | low |
| 3 | **Remove hard-coded filler lines** (`LOG_LINES`, `TAG_LINES`, `RESPONSE_LINES`, `STATUS_LINES`). Add per-beat `status_lines` from the script, else non-verbal idle motion | high (kills the #1 templated tell) | low |
| 4 | **`isolation: isolate` on panel roots** (glow currently paints under the background, [CR]) + glow 0 on cream, ≤ 0.25 on dark. Confirm with 1 still per panel | medium | trivial |
| 5 | **PromptBar fixes**: absolute slots (no re-centring jump), 32 cps typing, honour `skipEntranceStagger`, 40/32 px | medium-high | low |
| 6 | **C-P-S-A-I choreography helper** (`choreo`, `staggerOffset`, `ACCENT_EASING` 3 % peak, `MOVE`/`SWEEP`/`DECEL_MAX`) applied to all panels; settle ≤ 24 f | high | low-medium |
| 7 | **`stat_counter` + `headline_kinetic`** (M5 count-up with tabular nums/de-DE formatting, line-mask reveal, word-synced highlight sweep) | very high for ads/SaaS/agency topics | medium |
| 8 | **Word-triggered sub-beats** (`checklist`, `step_flow` wiring existing `StepGuide`/`WorkflowDiagram`) + `verify_word_beats.py` extension | high (panels move *with* speech) | medium |
| 9 | **Relationship-driven transitions + shared-container morph** for consecutive same-family panels; 12 f theme-flip crossfade; `transition` field with `auto` | high (the "keynote" feel) | medium |
| 10 | **Material pass**: shadow tokens, settle-tilt perspective 1600 px, 3-layer parallax replacing uniform Ken Burns, 1 light sweep per entrance, 3.5 % grain as gradient dither, last-panel duration fix, retire/rebuild `object_showcase` (face shading from light angle, turntable ±25° instead of spin) | medium-high | medium |

Verification for any of these (project rules): extract frames at panel start, settle (+24 f) and end of hold, and confirm they visibly differ (continuous-motion law). Check one still with a safe-zone overlay. Run `verify_motion_quality.py` (no new `spring()`). Run `verify_word_beats.py`.

---

## Sources
- IBM Carbon, Motion overview (fetched [P]): https://carbondesignsystem.com/elements/motion/overview/ (productive/expressive curves; durations 70/110/150/240/400/700 ms; duration scales with distance; continuous elements in large transitions; expressive reserved for important moments)
- Fluent 2 motion (fetched [P]): https://fluent2.microsoft.design/motion (stagger with short offsets, shorten for large groups; hierarchy; linear for rotation)
- Fluent UI tokens, curves (fetched [P]): https://github.com/microsoft/fluentui/blob/master/packages/tokens/src/global/curves.ts (`curveDecelerateMax` 0.1,0.9,0.2,1 etc.)
- Material 3 emphasized curves (0.05,0.7,0.1,1 / 0.3,0,0.8,0.15), [C], secondary only: https://camoa.github.io/dev-guides/css/css-craft/motion-design-tokens , https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md
- Remotion `evolvePath` / `noise2D` (Context7, remotion.dev docs [P]): https://www.remotion.dev/docs/paths/evolve-path , https://www.remotion.dev/docs/noise/noise-2d
- WCAG 2.x contrast formula (ratios computed locally [D]): https://www.w3.org/TR/WCAG21/#dfn-contrast-ratio
- Companion: `docs/research/2026-12-13-edit-craft-research.md` (safe zones, caption typography, transition table, type scale, German typography sources incl. Netflix DE guide)
