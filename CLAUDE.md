# Video Editör

Automated video-editing pipeline: same 7 steps run for every job, raw clip to shipped output. Each step is a Claude Code Skill under `.claude/skills/<step>/`.

## Pipeline (7 steps)

1. **Intake** (`.claude/skills/intake`) — copy raw clip into `projects/<job>/raw/`, write `projects/<job>/job.json`. **Working.**
2. **Rough cut** (`.claude/skills/rough-cut`) — transcribe, kill filler, polish audio, produce a script. Engine: vendored `video-use` (ElevenLabs Scribe transcription). Has a dashed "Premiere Pro" off-ramp for manual editing outside this pipeline. Stub — needs `video-use` deps + API key set up first.
3. **Graphics** (`.claude/skills/graphics-plan`) — plan beats, then build graphics via vendored HyperFrames, driven by `video-use`'s animation-overlay workflow. **Format-specific**: reads `gfx` field from `formats/<variant>.json`. Stub.
4. **Second pass** — manual review (job status → `awaiting-review`), incremental re-composite. No script; human-in-the-loop only.
5. **Captions** (`.claude/skills/embedded-captions`) — short-form only, burn-in on-beat. **This is directly the vendored HyperFrames `embedded-captions` skill** (36 caption identities, matte occlusion, runs fully locally — transcribes + mattes itself, no API key). Our earlier hand-written stub got superseded when `skills add` installed it (same skill name collided) — that's fine, it's strictly more capable. **Format-specific**: map `cap` field from `formats/<variant>.json` to one of its identities (e.g. `short-tiktok-raw`'s "under-face, low" → a rail-style identity from its catalog).
6. **Background music** (`.claude/skills/background-music`) — optional, sidechain duck, re-normalize. Stub. Full spec for when a future format wants it: `AUDIO-SYSTEM.md` §2 (BPM bands, instrumental-only, ducking curve, beat-alignment to the hook) — **not applicable to `dach-reels-talking-head`**, which explicitly has no music by the user's own choice (see that format's section below).
7. **Export** (`.claude/skills/export`) — finalize/prune, promote to `outputs/<job>.final.mp4`. No longer just a stub in substance — `pipeline/qc_export.py` (added 2026-07-16, implements `QC-EXPORT.md`) does the correct-spec re-encode (1080x1920/30fps/H.264 High L4.2/yuv420p **limited-range**/CRF18/BT.709/`+faststart`, HDR auto-tonemap) plus automated technical QC (resolution/fps/codec/pix_fmt, LUFS/TP via loudnorm, freeze-frame + black-frame detection, duration bands) written to a `<job>.qc.json` report. Not yet wired as a formal `.claude/skills/export` skill wrapper — invoke the script directly for now: `python3.12 pipeline/qc_export.py outputs/<job>.final.mp4 --job <job> -o outputs/<job>.final.mp4`. Two things from `QC-EXPORT.md` deliberately NOT implemented: its proposed `outputs/final/<date>_<slug>_vN.mp4` file-naming restructure (keeps this project's existing, already-referenced-everywhere `outputs/<job>.final.mp4` convention instead) and its auto-git-commit-on-QC-pass step (conflicts directly with this project's standing "never commit unless explicitly asked" rule — declined, not silently dropped).

## Format variants

Steps 3 and 5 change per variant (plus the whole engine, for `dach-reels-talking-head`). Configs live in `formats/`:

| variant | fmt | gfx | cap | thumb | engine |
|---|---|---|---|---|---|
| `short-explainer` | 9:16 1080x1920 | top-half cards | centered, locked | usually skip | HyperFrames |
| `short-tiktok-raw` | 9:16 1080x1920 | hook card → raw | under face, low | skip | HyperFrames |
| `long-form-youtube` | 16:9 1920x1080 | glass + zoom | none (YouTube CC) | always | HyperFrames |
| `dach-reels-talking-head` | 9:16 1080x1920 | talking-head hybrid, hook/body/bridge/CTA | burned-in German, sentence-sync | always | **Remotion** |

### dach-reels-talking-head (first real, concrete format — see `.claude/skills/dach-reels`)

DACH-market Instagram Reels/YouTube Shorts, calm expert talking-head style (style/tone reference only —
never scrape or reuse any real account's actual media). Full editorial spec:
`docs/dach-video-kurgu-rehberi.md`. Unlike the other 3 variants, this one uses **Remotion**
(`remotion/`), not HyperFrames.

**Pipeline** — this is the "kusursuz editör" (flawless editor) path the user asked for. Stage 1 has
six sub-steps (all real, working tools — see `.claude/skills/dach-reels/SKILL.md` for full detail):

1. **1a. Cut** — `video-use` transcribes the raw clip (ElevenLabs Scribe, word-level), Claude reads
   the transcript to build an EDL removing filler words/dead air AND collapsing false starts (keep
   only the corrected take when the user re-said a misspoken sentence). Word-boundary-snapped, 30ms
   audio fades, self-eval pass before moving on.
   **Mandatory check before finalizing any EDL: scan every word's `end - start` duration in the raw
   Scribe JSON for outliers (`>0.8s` for an ordinary short word is a red flag).** Scribe sometimes
   reports a single word's boundary stretching across a long hesitation/pause that follows it —
   e.g. "Jetzt" reported as 11.6s, "Sticht" as 3.1s, "Dann" as 1.9s, all in the same raw clip — and
   if that word's full reported span is naively kept in the EDL, the hidden pause rides along
   invisibly and shows up as dead air in the final cut. Caught for real 2026-07-16 on
   `stitch-design-bridge`: only 1 of 3 such outliers was caught on the first pass (via manual word
   inspection), the other 2 shipped and the user (rightly) called the cut messy — found on re-audit
   by running `python3 -c "... dur = w['end']-w['start']; if dur > 0.8: print(...)"` across the WHOLE
   transcript, not just eyeballing segments. Confirm each outlier visually with `timeline_view.py` on
   the RAW source clip before deciding the real cut point (don't guess from neighboring word
   durations alone) — split that segment into two EDL ranges around the hidden pause. Note this also
   requires manually re-inserting the affected word into `word_timings.json` afterward (see
   `build_word_timings.py`'s doc comment: a word whose full raw span crosses a new cut boundary gets
   silently dropped from captions/panel-beat triggers, since it no longer fits entirely inside either
   kept range) — compute its real output-timeline position from the EDL segment offsets and append it
   by hand. **Do this outlier scan as a standard step for every future job, not just when a complaint
   comes in.**

   **`CUT-SYSTEM.md` — the user's own detailed cutting methodology,
   added 2026-07-16, standing reference for building every future EDL, not a one-off.** Core
   philosophy ("görünmez el" — invisible hand): a good cut is a cut the viewer never notices as a
   cut; it should feel fast and fluid, never like a machine-gunned transcript. Concrete rules that
   change how EDLs get built from here on (this project's cuts so far did NOT follow these — apply
   them going forward):
   - **Silence is graduated-shrunk, never binary kept/deleted.** A gap of 0-0.35s: leave untouched
     (natural rhythm). 0.35-0.70s: shrink by 50%, don't delete outright. 0.70-1.50s: shrink to
     0.25s. `>1.50s`: shrink to 0.30s — **never all the way to zero**, since a zero-gap glues two
     sentences together and reads as a hard cut. Exception: a deliberate dramatic pause (set up by
     something like "look," "let me say this") may be kept up to 0.9s. Exception: the first 0.20s
     after a sentence's last word (the word's natural tail/falling intonation) is always protected.
   - **Filler-word detection list** (German, since that's this project's primary language): "ähm",
     "äh", "ehm", "halt" (in filler position), "quasi", "sozusagen", "ja also" (sentence-initial).
     A filler + its surrounding gaps are cut as ONE segment (cutting just the word and leaving the
     gaps creates a "ghost pause"); the cut boundary starts 60ms after the previous word ends and
     ends 60ms before the next word starts (neighboring words' own tails/heads are never shaved).
   - **False-start / retake selection** (already broadly this project's practice, now with explicit
     tie-break criteria): if the same sentence/idea is said 2+ times, keep the best take by (1)
     fewest fillers/hesitations, (2) most grammatically complete, (3) — on a tie — the LATER take
     (the speaker is usually warmed up by then), (4) — still tied — the shorter one. Two similar
     sentences that carry genuinely different information (one's an example, one's a definition)
     are NOT a retake pair — keep both.
   - **Punch-in scale alternation disguises same-framing jump cuts** — `pipeline/apply_punch_in.py`
     (new 2026-07-16, implements CUT-SYSTEM.md section 3.2). A hard cut between two segments of the
     same continuous take reads as a jarring jump UNLESS something visibly changes; alternating a
     5-10% crop/scale punch-in between consecutive segments reads to a viewer as "two cameras," not
     a jump cut — no B-roll or insert needed. Run on the Stage-1-cut clip after `render.py`, before
     `beautify_face.py`:
     ```
     python3.12 pipeline/apply_punch_in.py projects/<job>/raw/edit/clean.mp4 \
       --edl projects/<job>/raw/edit/edl.json -o projects/<job>/raw/edit/clean.mp4
     ```
     Crops are biased toward eye-line (`--eye-line 0.35`, not geometric center 0.5) so the face
     doesn't drift oddly during the punch; output dimensions are hardcoded to `--width`/`--height`
     (default 1080x1920) so every segment lands on identical dimensions — required for the concat
     step, don't compute scaled dimensions per-segment. **This is a NEW standing step for every
     future job's Stage 1** — it was never applied to jobs built before 2026-07-16.
   - **Room tone bed**: if a job has many cuts, layer a very quiet (-38dB) looped ambient-noise bed
     (taken from an actual silent region of the source) under the whole track — masks small
     room-tone/level differences between cut segments that would otherwise read as a subtle "air
     change" at each cut. Not yet built as a script; apply via a simple `amix` ffmpeg pass if a job's
     cut density warrants it.
   - **Rhythm ceiling**: max 6 cuts per any 10-second window; if content genuinely needs more,
     that's exactly where a proof-cutaway/panel-beat insert bridges the cut instead of another hard
     jump. Avoid 3+ same-length segments in a row (reads mechanical) unless one is a deliberate
     dramatic-pause exception.
   - **Self-eval addition**: after any EDL build, compute `total_cut_duration / raw_duration` — it
     should land in the 15-40% range. Far outside that band (especially `>40%` cut) usually means
     the cut got too aggressive; re-check the `protected`-worthy exceptions (dramatic pauses,
     laughs/emotional sounds — CUT-SYSTEM.md section 2.5 — never cut those, they're the speaker's
     personality) before finalizing.
2. **1b. Face smoothing** — `pipeline/beautify_face.py` (edge-aware `smartblur`, masked to a soft
   centered oval so background/UI doesn't get blurred too — subtle by default, `--strength 0.3`,
   never crank this up without being asked).
   **Corrected 2026-12-14: this step was a silent no-op on every job before that date** (filter-graph
   bug: reused `[orig]` label + gray mask → no spatial effect; `smartblur ls=-0.3 lt=-1` is actually a
   faint edge sharpen). Fixed and verified on lossless frames; the oval is now centred on the measured
   face. Details: `.claude/skills/dach-reels/SKILL.md` "Third round".
2b. **Eye-contact correction (optional, subtle)** — `pipeline/correct_gaze.py`, run on the graded
   output (`graded.mp4` → `gazed.mp4`, then re-encoded to h264 before copying to `remotion/public/`
   since `cv2.VideoWriter`'s `mp4v` output isn't reliably browser/Remotion-playable). Uses MediaPipe
   FaceLandmarker (`pipeline/models/face_landmarker.task`, downloaded once from Google's model
   storage) to find each eye's iris + corners per frame, then nudges the visible iris upward via a
   small Gaussian-feathered `cv2.remap` warp — **not** a learned gaze-redirection model. Tested at
   strength 0.12/0.20/0.25/0.40 and confirmed (via before/after cropped-frame comparison) that
   anything strong enough to be clearly visible also visibly warps the eyelid/glasses-frame region —
   there's no setting that's both meaningfully corrective AND undetectable with this technique. The
   user explicitly chose to ship it anyway at a conservative `--strength 0.15` (barely-there but
   safe) over dropping the feature — don't quietly increase that default without re-testing frame
   comparisons, and don't oversell this to a user as full eye-contact correction; it's a small nudge
   for minor teleprompter-reading deviation, not NVIDIA-Broadcast-grade redirection (that needs a
   learned model and Windows+NVIDIA GPU, not available here).

2c. **Gaze-away CUTTING (optional, distinct from 2b's pixel nudge)** — `pipeline/analyze_gaze.py`,
   added 2026-07-16 after an explicit request to literally remove look-away moments via editing,
   not just nudge them, while never breaking speech. Same MediaPipe landmark infra as
   `correct_gaze.py` but pure analysis: computes a horizontal iris-position ratio per eye per frame,
   then flags contiguous windows where BOTH eyes deviate beyond `--std-threshold` standard
   deviations from **this clip's own per-eye mean** (not a fixed 0.5 center — each eye has its own
   natural baseline from camera angle/face asymmetry; a fixed-center threshold found zero windows on
   the first attempt on real footage, recalibrating to per-clip stats found 3 real ones,
   std-threshold ~2.0-2.2 worked well). Run on the Stage-1-cut `clean.mp4` (same file already used
   for `word_timings.json`, so its output-timeline seconds line up directly):
   ```
   python3.12 pipeline/analyze_gaze.py remotion/public/<job>/clean.mp4 --std-threshold 2.0 \
     -o gaze_windows.json
   ```
   **Always visually confirm each flagged window with a real frame extraction before acting on it**
   (landmark noise happens) — every window found on `stitch-design-bridge` was confirmed real this
   way.
   **Cross-reference every window against `word_timings.json` before deciding whether it's cuttable:**
   a window that overlaps NO word (or only a tiny edge-fringe of one) sits in a natural speech pause
   and can be cut cleanly; a window that overlaps the MIDDLE of a spoken word cannot be cut without
   losing part of that word and must be left alone (the standing "never break speech to fix
   something else" rule applies here same as everywhere). On `stitch-design-bridge`, 2 of 3 flagged
   windows were pause-only and got cut; the third overlapped the tail of an actively-spoken word and
   was left as-is.
   **Splitting an EDL segment to excise a look-away pause needs asymmetric padding**, not the
   standard `PAD_PRE`/`PAD_POST` applied to both new edges: the OUTER edges (next to a real word)
   still get normal word-boundary padding, but the INNER split point (the cut itself, sitting inside
   silence) must NOT get outward padding — applying it there shrinks or even inverts the gap being
   cut. Mistake caught and fixed for real this session before it shipped.
   **Splitting a segment can orphan a word from `word_timings.json`** the same way the "hidden pause"
   EDL fixes did (see the "Mandatory check before finalizing any EDL" note above) — if a word's raw
   ASR span crosses the NEW cut boundary, `build_word_timings.py` silently drops it; re-check and
   manually re-insert as needed, same procedure.
3. **1c. Audio cleanup** — `pipeline/enhance_audio.py`, extended 2026-07-16 to the full voice chain
   per `AUDIO-SYSTEM.md` §1 (was previously just highpass→afftdn→loudnorm): `highpass=80` (wind/
   rumble) → `afftdn` (noise reduction, no external model) → `deesser` (5-8kHz sibilance, `--no-deesser`
   to skip) → `acompressor` (3:1 ratio, evens out dynamics, `--no-compressor` to skip) → `equalizer`/
   `treble` coloring (150Hz warmth, 3kHz clarity, 10kHz air shelf, `--no-eq` to skip) → `alimiter`
   (-1.5dB safety ceiling) → `loudnorm` (**two-pass**, measure then apply — single-pass is for live
   streaming, not post-production). **Master loudness target corrected to the widely used IG/TikTok
   convention** (research 2026-12-14: neither platform publishes an official target; −14 is the convention): `-14 LUFS / -1.0 dBTP / LRA 9` (was `-16/-1.5/11`, an internal inconsistency
   nobody had caught — `render.py`'s own Stage-1-cut loudnorm pass already targeted -14 and its log
   even prints "social-ready (-14 LUFS...)", but this script's SEPARATE later pass was silently
   re-normalizing everything down to -16, so every job's real final loudness was -16, not the -14
   every log message implied). Confirmed the new target lands correctly via `qc_export.py`'s own
   loudness check. **Jobs built before 2026-07-16 (e.g. `stitch-design-bridge`) were processed with
   the old -16 target and will show `qc_export.py`'s loudness check as failing (-15.95 measured) —
   this is real and correct, not a false positive; re-running Stage 1c + everything downstream would
   fix it, not yet done since it wasn't asked for.**
   Chain is applied ONCE to the raw cut audio — never re-run per-segment after cutting, which would
   double-compress and audibly pump (AUDIO-SYSTEM.md §1 closing rule).
4. **1d. Color grade** — video-use's `grade.py`, `neutral_punch` preset by default.
5. **1e. Upscale** (optional) — Higgsfield `upscale_video` (topaz, 1080p), only if source quality is low.
5b. **1e-bis. Room tone (optional)** — `pipeline/add_room_tone.py` (new 2026-07-16, implements
   CUT-SYSTEM.md §3.1 / AUDIO-SYSTEM.md §4): auto-finds the clip's own quietest ≥0.5s window via
   `silencedetect` (or takes `--silence-source` explicitly), loops it as a very quiet (-38dB) bed
   under the whole track via `amix`. Only worth it on a job with real cut density — a 2-3 cut video
   doesn't need it, per the spec's own guidance; skip for low-cut-count jobs.
6. **1f.** Copy the result to `remotion/public/<job>/clean.mp4` for Stage 2.

**Stage 2 (overlay)** — `pipeline/package_generator.py` turns a user-supplied script + topic (+ the
clean cut's path) into `projects/<job>/package.json` (schema: `hook_text`, `full_script`,
`duration_target_sec`, `talking_head_src`, `shooting_notes`, `keyword_emphasis`, `proof_cutaways`,
`list_overlay`, `top_inset_panels`, `status_badges`). Then:
```
cd remotion && npx remotion render DachReel ../outputs/<job>.final.mp4 --props=../projects/<job>/package.json
```
Timing math (hook 0-3s fixed, body→70%, bridge→90%, CTA→100%) lives in `remotion/src/timing.ts`.
Automatic **micro jump-cut framing** (crop/scale change every 5s during body, `Body.tsx`'s
`MicroJumpCutFraming`) simulates the guide's framing-change rule on a single continuous take — no
multiple takes needed. `ListChip.tsx` handles the "Frontend/Backend/Analyse"-style overlay tags.
`TopInsetPanel.tsx` (extended split-screen: top ~38% shows a screenshot/diagram/logo/title-card,
face keeps playing underneath) and `StatusBadge.tsx` (small rounded label pill) were added after the
user shared reference screenshots of a style they liked — these are **original components with our
own typography/colors**, built from the general layout pattern only, not a copy of that account's
specific designs, fonts, or footage.

**Motion-graphics system (`remotion/src/motion/`)** — a reusable library of overlay components
(`ScreenshotOverlay` with `none`/`browser`/`terminal`/`logo-card` chrome, `InstallCard`,
`WorkflowDiagram`, `ModelViewer3D`, plus `CTABand`/`MascotBadge` as optional layers) modeled on the
user's own past tech-content reels (frame-by-frame inspected with their confirmation these were
their own videos, not scraped). First pass over-designed 7 bespoke "mockup type" components from a
speculative spec; re-inspecting the real reference clips showed the actual repeating pattern is much
simpler — a real screenshot/logo fading+scaling over the talking head (no persistent top CTA band or
corner badge in practice, no dramatic slide-in) — so `ScreenshotOverlay` is the one that matters most
and the elaborate types are kept only as speculative extras for topics without a literal screen
recording yet. Wired into the main pipeline as `media_beats` (`remotion/src/MediaBeats.tsx`,
`pipeline/package_generator.py --media-beat WORD|SRC[|OCCURRENCE[|CHROME[|POSITION[|TITLE]]]]`),
sibling to `icon_beats` — same word-timing-driven, never-guessed timing rule.

**Concept beats — real animation, never a static image (`concept_beats`, `remotion/src/ConceptBeats.tsx`
+ `remotion/src/motion/concepts/`).** These are the standing rules for *every* future job, not a
one-off fix — baked into the component code itself, not something to re-specify per job:
- When a beat illustrates an abstract idea (a system, a sequence, a file, an order, an insight — vs.
  a literal screenshot, which is `media_beats`' job), it must be a small hand-built, code-driven
  animation (`GearSpin`, `SequencePanels`, `SceneGrid`, `FileWrite`, `OrderFlow`, `LightbulbSpark` —
  add more concepts here as needed), never a static Higgsfield-generated picture popping in and out.
  A first pass used static SVGs for these and the user explicitly rejected it — Higgsfield/AI image
  generators are for stills; motion for a flat vector concept (a gear spinning, panels lighting up
  in sequence) belongs in Remotion's own frame-driven code, not baked into a generated asset.
- `ConceptBeats` **automatically alternates vertical position** per beat index (`POSITION_VARIANTS`:
  upper/hairline vs. lower/chest) so a beat never lands on the same spot — specifically never
  parked dead-center on the speaker's eyes every time. This is automatic in the component; no
  per-job configuration needed.
- Wired via `pipeline/package_generator.py --concept-beat WORD|CONCEPT[|OCCURRENCE]`, same
  word-timing-driven, never-guessed rule as `icon_beats`/`media_beats`.

**Shared mockup assets (`remotion/public/shared-mockups/`) + measured motion spec
(`docs/ANIMATION-SYSTEM.md`).** Original AI-generated mockup images/loop clips (no real person, no
scraped screenshot) live in `remotion/public/shared-mockups/` (not in the repo). The spec's timing
technique (frame counts, easing curves, a "hard swap, no bounce" motion language) is available in
`remotion/src/motion/animations.ts` as `measuredEnter`/`measuredExit` (9-frame in / 6-frame out,
no spring/overshoot) and `countUpFromPartial` (a stat counts up from ~70% of its target, not 0) —
an alternative to the spring-based `fadeSlideUp`/`scaleIn` for a crisper feel.

**Top CTA band (`TopCTABar.tsx`) is timed, not persistent, and must be given literal, correctly-
localized text.** An earlier version rendered it for the *entire* video with a hard-coded Turkish
template ("Yorumlara X yaz") regardless of the video's actual language — wrong on both counts. It's
now rendered only inside the CTA `Sequence` (a few seconds, at the end, matching when the CTA line
is actually spoken) and takes a full literal `cta_text` string from `package_generator.py
--cta-text` (must be in the video's own language, e.g. German: `--cta-text 'Schreib "VIDEO" in die
Kommentare ✅'`) — never assume a template phrase for a job without checking what language that
job's script is actually in. `--cta-keyword` still exists but is deprecated (it was the source of
the Turkish-template bug).

> **Superseded 2026-12-16 (owner):** new videos are MIXED edits, not split screen from start to end. The "sequential coverage
> from t=0", "top region never empty" and "8-11 panel beats" rules below only describe profile style `classic` and the split
> parts of a mixed edit. See "Mixed edits" further down and `pipeline/scenes.py`.

**Split-screen layout (`SplitScreenReel.tsx`) is the DEFAULT for every new dach-reels-talking-head
job — not an optional alternative to `DachReel.tsx`.** Added 2026-07-16 per an explicit new spec:
top region (0-48% height) is a continuously-filled content panel, bottom region (48-100%) is the
talking head, caption sits exactly on the seam (y=48%) with **hard swap** (no fade/slide —
`SeamCaption.tsx`, per `docs/ANIMATION-SYSTEM.md`'s M1 rule).
**Corrected the same day, second time this exact mistake happened:** a new job was first built
with the older `DachReel` + `--proof-cutaway` overlay system, purely out of habit/precedent, even
though split-screen was already the established expectation — the user had to explicitly point
this out and ask for a full re-render, and does not want to keep re-explaining it. **Standing rule
going forward: build every new job with `--layout split-screen` + `--panel-beat` (8-11 beats,
sequential coverage across the FULL duration, first beat at t=0) and render `SplitScreenReel`, by
default, without being asked each time.** Only reach for `DachReel` + `--proof-cutaway`/
`--concept-beat`/`--icon-beat` if the user explicitly asks for the plain overlay-card style instead.
`npx remotion render SplitScreenReel ../outputs/<job>.final.mp4 --props=...` (package_generator.py
prints this reminder automatically when `--layout split-screen` is passed).
- **6 panel types** in `remotion/src/motion/panels/`: `pixel_terminal` (dark terminal, 2° rotation,
  real open-source pixel font — `PixelifySans`, OFL-licensed, from the canvas-design skill's
  bundled fonts, loaded via a plain injected `@font-face` in `panels/fonts.ts` — **not**
  `@remotion/fonts`'s `loadFont`, which threw a `NetworkError` in this environment's render
  pipeline and was reverted), `brand_card` (generic icon+name, never a real logo), `strike_card`
  (brand_card + a red diagonal line that draws itself in over 8 frames), `ui_screenshot` (a real
  asset — if none is given it renders an explicit placeholder rather than faking one, verified via
  render), `prompt_bar` (typewriter + blinking cursor), `object_showcase` (the same 6-face shaded
  cuboid technique as `ModelViewer3D`, continuously rotating).
  **`ui_screenshot` also accepts a real VIDEO asset** (`.mp4`/`.mov`/`.webm` in `src`, detected
  automatically), not just a still image — wrapped in Remotion's `<Loop>` (`UIScreenshotPanel.tsx`,
  `VIDEO_LOOP_SEC` constant) so it plays back seamlessly for however long the beat's hold window
  actually is, regardless of the source clip's own length. Added 2026-07-16 after the user asked
  for genuinely continuous motion rather than a still-image-plus-Ken-Burns-zoom simulation of it —
  when a Higgsfield-generated premium loop clip exists for a beat's concept (see
  `remotion/public/shared-mockups/videos/`), prefer it over generating a new static image.
- **M8 rule — the top region is never fully static.** `kenBurnsScale()` in `animations.ts` gives
  pixel_terminal/brand_card/object_showcase a linear 1.00→1.05 (or reverse) scale across the panel's
  *entire* visible duration, alternating direction each panel switch; ui_screenshot gets a slow
  vertical pan instead; prompt_bar's typing+cursor-blink is inherently in motion; strike_card
  reverts to brand_card's idle after its line finishes drawing.
- **Sequential coverage, not isolated beats.** Unlike `icon_beats`/`concept_beats` (pop-in → hold →
  pop-out islands), `panel_beats` (`PanelSequencer.tsx`) are *sequential*: panel N covers the
  timeline from its own trigger word to the next panel's trigger (or to the end, for the last one),
  and the **first** panel_beat covers from t=0 — this is what keeps the top region full almost the
  entire video, per spec, rather than leaving gaps between isolated islands.
- Wired via `pipeline/package_generator.py --layout split-screen --panel-beat
  WORD|PANEL|OCCURRENCE|TITLE|SUBTITLE|BRAND_NAME|BRAND_INITIAL|SRC|PROMPT_TEXT|OBJECT_LABEL|DARK`
  (pipe-delimited, trailing-optional, same convention as `--media-beat`) — same word-timing-driven,
  never-guessed rule as every other beat system. Verified end-to-end (CLI → package.json →
  render → frame-by-frame check) for all 6 panel types before being considered done.
- The reference material for this layout (15 Higgsfield-generated card mockups + this spec) was
  inspected and found legitimate — see the "No scraped content" memory / the shared-mockups note
  above.

**Premium motion layer (`remotion/src/motion/`)** — added after the "AI panel açılıp klavyeden
yazıyor gibi olsun" feedback and the explicit ask to give 3D mockups more weight in future videos:
- `ClaudeCodePanel.tsx` — a believable CLI/chat panel where the prompt actually types character by
  character (`typedText`/`typingDurationFrames` in `animations.ts`), then a "Thought for Xs" line,
  then tool-call output lines reveal in sequence. Wire via `ScreenshotOverlay`'s `content.claudePanel`.
- `GlowBackdrop.tsx` — soft blurred color glow behind floating cards (glassmorphism depth); applied
  by default via `ConceptBeats`, opt-in elsewhere via `content.glow`/rendered directly.
- `CursorPointer.tsx` — a cursor that glides to a point and "clicks" (ripple), via
  `ScreenshotOverlay`'s `content.cursorClick`.
- `ModelViewer3D.tsx` — a real 6-face shaded cuboid (not a flat 4-panel loop), continuous idle bob
  with a ground shadow that breathes with it — this is now the system's flagship "3D mockup", give
  it real screen time in future videos rather than treating it as a rare/speculative extra.
- `LaptopMockup3D.tsx` (new) — a laptop that actually opens: the lid rotates from a shared hinge
  line with the base (both start at the same angle when "closed"), screen content fades in once
  mostly open. Base tilt is intentionally shallow (55°) so the deck reads as a visible surface
  rather than a foreshortened sliver — don't crank that angle back up without checking a render.
- `PhoneMockup.tsx`'s `tilt` option now animates in (spring, flat → tilted) rather than starting
  pre-tilted, keeps a small continuous idle sway so it's never fully static, and has a diagonal
  glass-reflection gradient over the screen.
- `ScreenshotOverlay`'s `entrance3D` option flips a card down from a top hinge (rotateX) instead of
  a flat fade+scale, for a "more advanced 3D" entrance on any screenshot/browser/terminal beat.

**Continuous-motion rule — no component may go static for any part of its hold duration, standing
law for every future component.** Prompted by explicit feedback ("hiç kesilmeden sabit görüntü
olmadan sürekli akicak animasyonlar olmali" — must flow continuously, never a static image, not
just during entrance) after the entrance/reveal-only motion of the first pass was judged not
animated enough. An entrance animation (fade/scale/spring/typing) is not sufficient by itself —
once it settles, the component must keep visibly changing for as long as it stays on screen.
Concretely, every component in `remotion/src/motion/` and `remotion/src/motion/concepts/` follows
one of these continuous-motion patterns (pick whichever fits the component, mix as needed):
- **Looping cycle** via `frame % PERIOD_FRAMES` (e.g. `SceneGrid`'s active-cell index, `FileWrite`/
  `OrderFlow`'s full write→hold→reset loop) — for components whose whole animation is short enough
  to just replay.
- **Post-reveal continuation** — once the one-shot entrance/reveal finishes, switch to a secondary
  looping motion for the remaining hold (`PromptBarPanel`'s post-typing "thinking" dots → staggered
  response-line reveal, `ClaudeCodePanel`'s post-tool-output blinking ready-prompt caret,
  `InstallCard`'s caret that keeps blinking after the command finishes typing, `CheckmarkPop`'s
  looping "success ping" ring, `SequencePanels`' post-completion chase highlight).
- **Ambient loop layered under the main motion** — breathing/pulse (`BrandCardPanel`/`StrikeCardPanel`
  icon and glow pulse via `pulse()`), scanline sweep + cursor blink (`PixelTerminalPanel`), glare
  sweep + blinking caret (`LaptopMockup3D`, once the lid finishes opening), continuous Ken Burns on
  the media itself, separate from the outer entrance scale (`ScreenshotOverlay`'s inner
  `kenBurnsScale` on the image/video, via `animations.ts`).
Before considering any new or edited motion component done, extract frames near the START and near
the END of its hold window and confirm they visibly differ — the project's standing
"verify renders visually" discipline applied specifically to this rule, since a component can look
fine in isolation at frame 0 and still freeze for the last several seconds of its actual on-screen
time.

**Panel-switch crossfade + measured-curve enforcement — standing rule, 2026-07-17 audit.** A deep
motion-quality pass (several hours, at the user's explicit request — "no deadline, perfect it,
turn yourself into a continuously-learning system on animation") found `PanelSequencer.tsx`
(panel_beats, the default split-screen content system) had **zero transition on panel switches** —
an instant, hard swap every time, the single most-repeated motion defect in every job since panels
became the default. Separately, `docs/ANIMATION-SYSTEM.md`'s own measured curve
(`measuredEnter`/`measuredExit`, 9-frame in / 6-frame out, cubic-bezier — reference footage says
**"spring() KULLANMA"**, don't use spring()) had been built but never actually wired into any
real component; every card/overlay entrance in the system (`fadeSlideUp`/`scaleIn`, the
project-wide default helpers, plus `ConceptBeats`/`IconBeats`/`TopCTABar`/`StatusBadge`/
`ListChip`'s own inline calls) was using spring() with off-spec durations instead. Both fixed:
- `PanelSequencer.tsx` now crossfades — the outgoing panel holds steady underneath while the
  incoming one eases in on top over 9 frames (`panelEnter` in `animations.ts`), guaranteeing full
  opacity coverage at every frame (no black/blank flash) without a separately choreographed exit.
  The first panel of a video (idx 0) skips this entirely and renders fully-formed from frame 0,
  per HOOK-SYSTEM.md's first-frame-as-cover rule.
- Panel components (`BrandCardPanel`, `StrikeCardPanel`, `PixelTerminalPanel`,
  `ObjectShowcasePanel`) now stagger their OWN internal sub-elements too (icon before text, dots
  before subtitle before title, 4-6 frames apart) rather than fading in as one rigid block — this
  is `ANIMATION-SYSTEM.md` M3's "satırlar 6 frame arayla belirir" rule, genuinely implemented for
  the first time. A `skipEntranceStagger` prop (threaded from `PanelSequencer`) suppresses this
  for the video's first panel, same first-frame reasoning as above. `StrikeCardPanel`'s strike-line
  draw now waits ~9 frames (until the card itself has arrived) before drawing across it, instead of
  running simultaneously with the card's own entrance — a "here's the thing, now it's crossed out"
  two-beat reveal instead of a muddled one.
- `fadeSlideUp`/`scaleIn` and every component's inline spring() call were converted to the measured
  bezier curve. `CaptionTrack.tsx` (the sentence-level fallback caption path) went from a
  near-instant spring to a true zero-frame hard swap, matching M1's literal "Fade YOK, slide YOK"
  and `SeamCaption.tsx`'s (the split-screen caption path) already-correct behavior. A short list of
  genuinely physical secondary-motion spring() uses were deliberately kept as-is (`CursorPointer`'s
  click-bump, `LaptopMockup3D`'s hinge rotation, `PhoneMockup`'s tilt-settle, `ScreenshotOverlay`'s
  `entrance3D` hinge-flip) — spring physics legitimately fits inertial motion, just not flat card
  entrances.
- **`pipeline/verify_motion_quality.py`** (new) — a static-analysis guard against this exact class
  of regression creeping back in silently (which is how it shipped everywhere for weeks
  unnoticed). Greps `remotion/src` for `spring({` calls outside an explicit allowlist, and checks
  that every card/panel/overlay-sequencer file actually references the shared measured-curve
  helpers rather than hand-rolling its own timing. Run it after adding or editing any motion
  component: `python3.12 pipeline/verify_motion_quality.py` (exits 1 with a listed reason on any
  violation). Added to `docs/ANIMATION-SYSTEM.md`'s self-eval checklist as item 6.
- All 4 existing jobs at the time (`hook-cpc-ads`, `produktvideo-5szenen`, `skill-datei-automation`,
  `stitch-design-bridge`) were re-rendered and re-QC'd with these fixes — confirmed via real frame
  extraction on at least two different jobs/panel-type combinations that the crossfade and stagger
  actually render correctly, not just compile. QC failures on the 3 older jobs are loudness-only
  (pre-existing -16-vs-14 LUFS gap, already documented in Stage 1c above, unrelated to this pass).

**Animation diversity mandate — standing rule, 2026-07-18 feedback.** The user flagged that motion
graphics across jobs looked too samey — the same handful of panel types/prompts/techniques
recurring job after job despite `PREMIUM-MOTION-LIBRARY.md` (150 prompts × CAM/ATMO variation
engine = 500+ combos) and `outputs/MASTER-PROMPT-LIBRARY.md` (60 more) sitting mostly untapped.
Explicit ask: be noticeably more varied, more "ilgi çekici" (engaging), and don't default to
synthetic-only 3D renders — real-world footage and screen-recording-style content are equally
valid beat material, not a fallback. Concretely, when planning beats for a new job:
- **Actively survey multiple categories before picking one.** Don't reach for the same K1
  (terminal) / `ModelViewer3D` combo out of habit — rotate across `PREMIUM-MOTION-LIBRARY.md`'s
  16 categories (K1-K16) and `MASTER-PROMPT-LIBRARY.md`'s 9, and actually use the CAM-xx/ATMO-xx
  variation modules to derive fresh takes on a master prompt rather than reusing one verbatim
  across jobs.
- **"A video, being watched" is itself a valid beat concept** — e.g. a generic (non-branded, no
  real scraped UI) phone/social-app mockup with a real video clip playing inside it, not just an
  abstract icon animation. `PhoneMockup.tsx` + `ui_screenshot`'s video-asset support (see above)
  already provide the pieces; lean on this pattern more, and consider a lightweight generic
  social-feed chrome (never a specific real app's actual pixel-exact UI — same provenance rule as
  everywhere else) as a new `ScreenshotOverlay` chrome option if a job calls for it.
- **Incorporate real-world captured footage, not only AI-generated synthetic renders**, where it
  fits the beat — real b-roll, real screen recordings (`remotion/public/shared-mockups/videos/`
  already has 5 legitimate Higgsfield loop clips wired via `ui_screenshot`'s video-loop path; keep
  building this library out rather than always generating a new synthetic still/clip per beat).
- **Efficiency**: check existing generated/vendored assets (shared-mockups, prior job renders)
  before generating something new — reuse what already fits instead of re-generating from scratch
  every time, per the user's explicit ask to work more efficiently, not just more variedly.

**Correction/deepening, same day (second message): content-specific, not just template-diverse.**
The user clarified the mandate above is secondary to a bigger point: an animation should be
**specific to what that particular video is about**, not a generic template reached for regardless
of topic. Their own example: a video about building professional websites (with Claude Code) needs
actual quality websites visibly opening and closing on screen — not a terminal panel, chat bubble,
or gear-spin that could be dropped into any video unchanged. "Rotate across more categories" (the
mandate above) is still correct but insufficient by itself — the real discipline is: **understand
the specific topic first, then build or select a bespoke visual that illustrates THAT content**,
the same way this project already insists on for `panel_beats`/`concept_beats` word-timing (never
guessed, always derived from the actual content). `BrowserShowcase.tsx` (`remotion/src/motion/`,
built same day) is the concrete answer for the website-building case: a real browser window that
launches (spring-based, grows from a bottom anchor like a real app opening), cycles through
multiple site screenshots with a page-scroll simulation per site (not a static image), then closes
the same way. Falls back to a labeled placeholder card per site if no screenshot asset exists yet
(same no-crash-without-asset convention as everywhere else in this system). **The reusable lesson
is the pattern, not this one component** — a video about a different topic needs its own bespoke,
purpose-built visual, not `BrowserShowcase` reused as a new generic template.

**`docs/ADVANCED-MOTION-TECHNIQUES.md` — research pass, 2026-07-18**, prompted by an explicit
"learn/research detailed animations" request. Catalogs the 12-classical-principles/Apple-keynote
motion vocabulary against what this system already had, and adds 4 real gaps as new primitives in
`animations.ts`: `arcSlideIn` (curved path, not straight-line translate), `velocityBlurPx` (motion
blur derived from an element's own frame-to-frame velocity), `anticipationOffset` (a small
counter-motion before a hero entrance — use once or twice a video, not on every card), `hashNoise`
(deterministic non-periodic idle sway, for long static holds where `pulse()`'s clean sine would
read as an obvious loop). Demonstrated together in a new `TechniqueShowcase.tsx` scene in the
existing `MotionGraphicsDemo` sandbox composition — real frame extraction caught a bug in the
first cut (anticipation's dip happened at opacity 0, i.e. invisible; fixed by driving opacity from
a separate continuous ramp across the whole prep+entrance window) before calling it done. The doc
also lists heavier techniques deliberately NOT wired in yet (clip-path reveal masks,
`@remotion/transitions`, audio-reactive intensity, variable-font-axis animation, WebGL shader
backgrounds) as future opt-ins for when a specific beat calls for them.

**Stage 3 (thumbnail)** — one Higgsfield-generated cover image per job, saved as
`outputs/<job>.thumbnail.jpg`.

**Stage 4 (Instagram carousel post, 4-5 slides)** — added 2026-07-16, standing step for every future
job, not a one-off: after a video is done, also produce a German 4-5-slide Instagram carousel post
about the same topic, informative/high-quality (not just a video teaser). Slide count is flexible —
`InstaSlideContent`'s `slideIndex`/`slideCount` are just props, no code change needed to go from 4
to 5 (or more), just write that many JSON prop files and render each. Built with
`remotion/src/InstaPost.tsx` — one generic `InstaSlide` composition (1080×1350, 4:5), job-agnostic,
driven by a per-slide JSON props file matching `InstaSlideContent`'s shape (`bgSrc, eyebrow,
headline, body?, list?, ctaText?, slideIndex, slideCount`). Rendered as static PNGs via
`npx remotion still InstaSlide ../projects/<job>/instagram-post/slide-N.png
--props=../projects/<job>/instagram-post/slide-N.json` — one render per slide (no timeline/
animation — these are stills). Content: hook slide → the core insight/mistake slide →
an information-dense numbered-list slide (the real substance — pull concrete facts from the video's
own script, never generic filler) → key-rule + CTA slide, using the video's actual `full_script`.

**Gotcha: `npx remotion still`'s `--props` does a shallow MERGE with `defaultProps`, not a full
replace.** A slide JSON that legitimately omits an optional field (e.g. a `list`-only slide that
has no `body`) can silently inherit that field's value from `InstaSlide`'s `defaultProps` in
`InstaPost.tsx` if the sample there happens to set it — hit for real 2026-07-16 (a stray leftover
`body` paragraph appeared on a slide that never should have had one, across two different jobs'
carousels before being caught and fixed). Two-layer fix now in place: `InstaPost.tsx`'s
`SAMPLE_SLIDE` no longer sets any optional field at all (nothing to leak), AND every per-job slide
JSON should explicitly set unused optional fields (`body`/`list`/`ctaText`) to `null` rather than
omitting them, as defense in depth. Check this whenever a slide renders with unexpected extra text.

**Same bug class, second independent instance, found 2026-07-17 in `DachReel`/`SplitScreenReel`
(both use `remotion/public/sample-package.json` as `defaultProps`):** `pipeline/package_generator.py`
was stripping every empty-list field (`proof_cutaways`, `keyword_emphasis`, etc.) out of the
written JSON entirely instead of keeping it as `[]` — so a job with no `--proof-cutaway` args
shipped a real, visible defect: sample-package.json's own sample proof-cutaway ("Das Ergebnis"
placeholder card, no talking-head video) rendered into the middle of the video at render time.
Caught by `qc_export.py`'s freeze-frame detector on `hook-cpc-ads-v2`'s first render, not by eye.
Fixed in the generator (`package_to_json`'s final filter now only drops `None`, never `[]`) — this
was a systemic bug in the script itself, not job-specific; re-generate any older DachReel job's
package.json if you suspect this (split-screen jobs were never visually affected since
`SplitScreenReel.tsx` doesn't render `proof_cutaways` at all, but regenerate them too as a
safety measure — `keyword_emphasis` is a second empty-list field with the same theoretical risk).
**Standing rule for any future field added to `ReelPackage`: if it's a list, never let it be
absent from the written JSON — write `[]`, not nothing.**

Background illustrations for each slide are freshly generated per job via the Higgsfield MCP
(`generate_image`, `recraft_v4_1`, `colors` constrained to the project's own `lightTokens` hex
values) — abstract/generic icon concepts illustrating that slide's idea, never a literal photo of a
real person/product/brand. **Prefer a 3D-rendered look over flat vector for these, going forward**
— the first pass (2026-07-16) used `model_type: vector` (flat 2D icons) and the user liked the post
overall but asked to lean more 3D next time ("daha 3 boyutlu görseller kullanmaya calisirsan
sevinirim"), consistent with the same standing 3D preference already established for the video
motion system (`ModelViewer3D`/`LaptopMockup3D`, see the "Premium motion layer" note above — "give
3D real weight," not a rare/speculative extra).

**"Premium cinematic 3D" prompt formula — the standing default for every Higgsfield background/panel
asset generation from here on, not a one-off.** Later the same day, `model_type: standard` alone
(plain "isometric 3D icon, soft shadow") still read as flat/plain to the user ("cok daha kaliteli
premium olsun"). A much richer prompt, tested and confirmed a dramatic quality jump on real renders
(`remotion/public/skill-datei-automation/proof1-skill.png`/`proof2-fertig.png`, the "Skill-Datei" and
"Fertig" panel assets), stacks these elements — use this shape for every future asset generation,
adapting only the subject description:
```
Premium cinematic 3D render of <subject description>, physically-based materials with subtle
specular highlights and warm rim lighting on beveled edges, soft studio three-point lighting,
diffused ground shadow with ambient occlusion, shallow depth of field, floating light particles,
dramatic clean product-render quality like an Apple keynote 3D asset, warm cream background,
terracotta orange and dark navy color palette, ultra high production value, no text, no logos
```
Keep `model_type: standard` (not `vector`/`utility` — those read flatter), `resolution: 2k`, and the
project's own `lightTokens` hex values in `colors`. The specific added ingredients that made the
difference: "physically-based materials," "warm rim lighting," "ambient occlusion," "shallow depth
of field," "floating light particles," and the explicit "like an Apple keynote 3D asset" anchor —
generic "3D render" alone was not enough to escape a flat/plain look.

**`outputs/MASTER-PROMPT-LIBRARY.md` — 60 hand-authored master prompts for VIDEO generation
(`generate_video`, `kling3_0_turbo`, 9:16, 5s), the user's own curated resource, added 2026-07-16.**
Use this as the first choice for any new panel/carousel/thumbnail background that wants real motion
(not the still-image "Premium cinematic 3D" formula above, which is for `generate_image`) — 9
categories (terminal/code, dashboard/UI, video/render UI, pixel-block/logo, node/automation,
data/graph/growth, file/document, AI/abstract, device/setup), each prompt fully self-contained and
sent verbatim. **Hard rules from the library itself, follow them exactly:**
- Prompts are sent AS-IS — no shortening, translating, or summarizing.
- Only the camera sentence ("The camera...") or the light/atmosphere sentence may be swapped between
  prompts when deriving a variant; the scene/action itself is never changed.
- Color hex codes are fixed: `#C4502C` primary, `#4A7C59` secondary — don't substitute the project's
  own `lightTokens` hex here, this library has its own locked palette.
- Every prompt's closing "no people, no readable words, no brands" clause must survive into every
  variant.
- Max 2 clips from the same category per video; never reuse the exact same prompt twice in one video.
- **If Higgsfield suggests a preset, decline it with `declined_preset_id` and generate literally** —
  this happened for real on the first `E1` generation (a preset called "IN THE DARK" was offered);
  declining and retrying with `declined_preset_id` set produced the correct literal result.
- Output filing convention: `assets/cinematic/<category>/<PromptID>_<letter>.mp4` (e.g. `F8_a.mp4`).
Despite the library's own "no readable words" instructions, the model doesn't always fully comply —
one `C7` generation rendered a small but clearly legible fictional wordmark + logo-like checkmark on
a card ("MODOLA"). Regenerating with an even more explicit negative prompt ("completely blank
frosted surface, no icons, no logos, no text... blank surfaces only") fixed it. **Always check a
generated clip's frames for legible text/logos before using it** — illegible garbled squiggles are
fine (the expected AI-video-generation artifact, confirms it's not real scraped content), a clean
coined-sounding wordmark is not.
Generated clips are useful both as literal video assets (via `ui_screenshot` panels' video-loop
support, see above) and as still-frame sources for Instagram carousel backgrounds (extract a good
frame with `ffmpeg -ss <t> -frames:v 1`) — reused this way for `skill-datei-automation`'s 5-slide
carousel (`projects/skill-datei-automation/instagram-post-v2/`).

**`PREMIUM-MOTION-LIBRARY.md` — the bigger sibling library, added
2026-07-16, always check this first (indexed as the standing reference for animations per explicit
instruction).** 150 master prompts (`P001`-`P150`) across 16 categories — `K1` terminal/code craft,
`K2` AI interfaces/chat, `K3` video production/edit, `K4` pixel/voxel brand art, `K5` automation/node
systems, `K6` data/graphs/growth, `K7` money/revenue (abstract), `K8` e-commerce/product/logistics,
`K9` fashion/textile (abstract), `K10` sneaker/custom production, `K11` social media/virality, `K12`
device/studio setup, `K13` kinetic typography (abstract), `K14` isometric mini-worlds, `K15`
nature-tech metaphors, `K16` transitions/reveals. Same generation contract as `MASTER-PROMPT-LIBRARY.md`
(`kling3_0_turbo`, 9:16, 5s, count 1-2, sent verbatim, decline presets, `#C4502C`/`#4A7C59` locked
palette, forbidden-content block preserved, filed to `assets/cinematic/<category>/`) — the two
libraries are interchangeable in practice, pick whichever category fits the beat.
**This library adds a real variation engine at its end (`## VARYASYON MOTORU`)**: 12 `CAM-01`-`CAM-12`
camera-move modules and 12 `ATMO-01`-`ATMO-12` atmosphere/lighting modules, each a complete drop-in
sentence. To derive a fresh variant of any `P001`-`P150` prompt, swap out ONLY its existing camera
sentence ("The camera...") for a `CAM-xx` module, or its atmosphere sentence for an `ATMO-xx` module
(one or both) — the scene/action sentence is never touched, same rule as the other library. This is
what turns 150 masters into 500+ usable combinations without ever hand-writing a new scene.

**Account handle on carousels.** `InstaSlideContent` has an optional `handle` field
(`InstaPost.tsx`), rendered small in the bottom-left corner; set it per slide JSON for new jobs
(default comes from `profiles/default.json`).

**Provenance rule:** the visual template (typography, card layout, color system, slide-counter dots)
is our own, defined in `InstaPost.tsx` with the project's `lightTokens` palette — never copy a
specific real account's actual post design, even from screenshots supplied "as templates". Only
the generic structure (hook → insight → info-list → CTA) is fair game.

**Explicitly not part of this format**: no background music (user doesn't want one), no
copying/imitating real footage from any reference account (style/tone reference only).

**Overlay timing must match speech, never guessed** — `pipeline/map_timestamp.py` converts a
raw-transcript second (where a word/phrase is actually spoken) into the correct second in the
Stage-1-cut timeline (since cutting shifts everything). Every `proof_cutaways`/`top_inset_panels`/
`status_badges`/`list_overlay` `start_sec` must come from this, not a guess or a generic fraction.

**`pipeline/verify_word_beats.py` — run this before every render that uses `panel_beats`/
`icon_beats`/`concept_beats`/`media_beats`, not just when something looks wrong.** Word-timing-
driven beats resolve via a case-insensitive SUBSTRING match against `word_timings.json` (Remotion's
`findWordWindow()`), which silently breaks whenever a trigger word is itself a substring of an
earlier, unrelated word (e.g. "Datei" matching inside an earlier "Skill-Datei", "beschreib" matching
inside an earlier "beschreiben", or the earlier-documented "Genau"/"Szene" cases) — the beat then
renders at the wrong point, well before the word it was meant to sync with. This has now happened
on 4+ separate trigger words across 2 jobs; it is not a rare edge case, it is the default risk of
this system and must be checked every time, not just when a bug is suspected:
```
python3.12 pipeline/verify_word_beats.py --word-timings projects/<job>/word_timings.json \
  --package projects/<job>/package.json --field panel_beats
```
Checks that every `(word, occurrence)` pair resolves to a word AND that the resolved timestamps are
strictly increasing in the order the beats were written — if beats are listed in their intended
narrative order but resolve out of order, that is a substring collision, not a legitimate reordering.
Fix by picking a more unique trigger word or bumping `occurrence`, then re-run before rendering.

Without a `talking_head_src`, scene components render labeled placeholder cards instead of
crashing — useful for mechanically verifying timing/captions/chips before Stage 1 is done. QC
checklist before calling a video done: `docs/dach-video-kurgu-rehberi.md` section 10, plus
video-use's own self-eval on the Stage 1 cut.

**Critical gotcha discovered the hard way**: `npx remotion render`'s asset server only serves files
under `remotion/public/`, and only when referenced with a **`/public/...`** prefix (e.g.
`/public/<job>/clean.mp4`) — a bare `/clean.mp4` or an absolute filesystem path (even `file://`)
404s mid-render. `package_generator.py` now **hard-errors** (not just warns) if a media path doesn't
start with `/public/` — catching this at generation time instead of minutes into a wasted render.

**Composition duration is auto-corrected from the real video file.** `DachReel.tsx`'s
`calculateMetadata` uses `mediabunny` to read `talking_head_src`'s actual duration and overrides
`duration_target_sec` with it — so a wrong/estimated duration in `package.json` can no longer cause
the render to cut off before the speech ends or freeze-frame padding at the end. Falls back to the
package's `duration_target_sec` only in placeholder mode (no `talking_head_src` yet).

`pipeline/package_generator.py`'s `--proof-cutaway`/`--top-inset-panel`/`--status-badge` args are
**pipe-`|`-delimited, not colon** — captions/labels may legitimately contain colons (e.g. "Ergebnis:
fertig"), which would otherwise silently misparse.

`CaptionTrack.tsx`'s sentence splitter merges back common German abbreviations (`z.B.`, `bzw.`,
`usw.`, `d.h.`, `Dr.`, etc.) so a caption doesn't break mid-abbreviation.

Note: `remotion/src/types.ts`'s `ReelPackage`/`ProofCutaway`/`VideoSegment`/`ListOverlay` fields are
**snake_case** to match the JSON `package_generator.py` emits — don't switch to camelCase on either
side without updating the other.

For proof-cutaway images with no real asset yet, generate one via the Higgsfield MCP
(`generate_image`) and save it under `remotion/public/<job>/`.

**Word-by-word karaoke captions (5 presets)** — `remotion/src/WordCaptions.tsx` +
`captionStyles.ts`. Used automatically when `package.json` has `word_timings` (real per-word
timestamps from Scribe, remapped through `map_timestamp.py`); falls back to sentence-level
`CaptionTrack` otherwise. Presets: `bold-pop`, `boxed-karaoke`, `outline-classic`, `neon-glow`,
`minimal-gray`, selected via `package_generator.py --caption-style`.

**Hook push-in** — `Hook.tsx` scales 1.0→1.03 over the hook's 3s, barely perceptible on purpose
(not a real "punch-in" edit) so it doesn't contradict the DACH guide's static-hook rule while still
adding a little life.

**Hook frameworks** — `docs/hook-frameworks.md`: generic, non-proprietary copywriting techniques
(curiosity gap, contrarian, specific-number, etc.) for writing `hook_text`. Never scrape or imitate
a specific real account's/product's actual hooks or content — this project's hard boundary, applies
equally to Instagram scraping and to reverse-engineering any third-party app (e.g. a competitor's
`.pkg`) to copy its implementation or embedded assets.

**`HOOK-SYSTEM.md` — the user's own detailed hook methodology, added
2026-07-16, supersedes/extends `docs/hook-frameworks.md` above (that file's generic technique names
are still fine to reference; this one adds a full scoring + production system on top).** Key
additions this project didn't have before:
- **Numeric hook-scoring rubric** (score candidate transcript sentences, +1 each): contains a
  concrete number, contains a negation/contrast ("don't", "stop", "wrong"), states a RESULT not a
  process, addresses the viewer directly ("you"/question form), opens a curiosity gap (states *what*
  without *how*), under 12 words. Score <3 → rebuild the sentence with a formula below rather than
  using it as-is.
- **6 reusable hook formulas** (F1-F6): Result-First ("[striking result]. Here's how."),
  Negative-Command ("Stop doing [common thing]."), Loss-Warning ("If you don't know [X] you're
  missing [Y]."), Time-Shock ("[long process] now takes [short time]."), Secret-Reveal
  ("[authority/competitors] are hiding/missed this."), Proof-Claim ("[bold claim]" + on-screen proof
  panel). Same formula used at most twice in one week's content plan.
- **`hook_lift`**: the hook is allowed to violate the script's chronological order — if the most
  striking sentence was said mid-video, it gets moved to the front as the hook (must be a sentence
  that was ACTUALLY said, never fabricated, since it has to sync to real audio).
- **First-frame-as-cover discipline**: opening frame must have the top panel already filled (never
  a blank/dead first frame), something already visibly in motion (Ken Burns/cursor blink — no truly
  static first frame), eyes on camera or pointing at the panel, caption already populated, and audio
  starting within the first 100ms (no silent open).
- **Re-hook for videos >20s**: insert a mid-video curiosity-refresh line around the 12-18s mark
  ("but here's the thing", "the real trick is next") — pull one from the transcript if the speaker
  naturally said something like it, otherwise this needs to be written into the script (see
  SCRIPT-SYSTEM.md below) rather than invented at edit time.
Apply the scoring rubric and formulas when choosing/writing `--hook-text` for a new job; not yet
built as automated tooling (the scoring criteria are straightforward enough to apply by eye against
the transcript, same as this project already does for retake/false-start judgment calls).

**`SCRIPT-SYSTEM.md` — a full script-writing framework, added 2026-07-16.**
Directly fills what CLAUDE.md/`package_generator.py` previously called "future scope" (automatic
script generation) — now there's a real structure to write or review a script against when a job
calls for drafting one, not just cutting an already-given script:
- **4-act structure** with timing bands: Hook (0-3.5s, HOOK-SYSTEM formulas) → Tension/Context
  (3.5-12s, cost of the problem, "you" language, one concrete number) → Solution/Demo (12-35s, the
  system itself, max 3 named steps, each sentence written with its panel reference inline) →
  Close+CTA (last 4-7s, closes the open loop + single CTA). Target 25-45s / 60-110 words total.
- **Sentence rules**: max 12 words/sentence (split longer ones), active voice only ("kurdum" not
  "kuruldu"), a concrete detail (number/tool name/duration/price) at least every 3rd sentence, no
  two consecutive sentences starting with the same word (deliberate anaphora exempted, once per
  video), a 2-4 word micro-definition on a jargon term's first use, and — direct synergy with
  CUT-SYSTEM.md — sentences should never OPEN with "yani/işte/hani" (those are exactly the filler
  words CUT-SYSTEM.md has to cut around, so avoiding them at script time reduces cut load later).
- **In-script panel tagging**: `[P1] [P2:tool_name] [P4:screen] [P5:prompt] [K5:insert]` annotations
  next to each sentence — a systematic version of what this project already does by hand when
  building `panel_beats`/`--proof-cutaway` args; use this convention when drafting a new script so
  the panel plan is seeded during writing, not reverse-engineered from a finished transcript later.
- **Shooting-note annotations**: `[NEFES]` (deliberate pre-emphasis pause), `[İŞARET]` (speaker
  gestures at the panel), `[TEKRAR-OK]` (this line is hard, expect/allow 2-3 takes — reduces pressure
  on the speaker, retake-selection rules in CUT-SYSTEM.md handle picking the best one), and numbers
  spelled out as words in the script text (Whisper/Scribe times spelled-out numbers more reliably
  than digits).
- **CTA system**: exactly one CTA per video; the "Kommentiere [WORD], ich schicke dir [concrete
  thing] per DM" mechanic, single uppercase clearly-pronounceable keyword; forbidden phrases: "don't
  forget to like", "link in bio" (dead patterns on Reels), begging tone.
Apply when asked to draft/review a script; the retention mechanics (open-loop/re-hook/numbered-promise/
loss-framing/specificity) are judgment calls to make while writing, same as HOOK-SYSTEM's formulas.

**MVP/Faz2/Faz3 gap status** against the user's checklist lives in
`.claude/skills/dach-reels/SKILL.md` — kept current there, not duplicated here.

## Engine

Video rendering is handled by vendored **HyperFrames** (`heygen-com/hyperframes`), an HTML/CSS/data-attribute-timed composition engine (Puppeteer + FFmpeg). Installed via `npx skills add heygen-com/hyperframes --full-depth`.

**Never hand-edit vendored HyperFrames skills/files.** Update only by re-running the `skills add`/registry mechanism upstream provides.

Raw FFmpeg cutting/trimming/audio-mixing/export-preset work (things HyperFrames doesn't cover, since it composites HTML rather than doing timeline cuts) is handled by the vendored **`video-processing-editing`** skill (`.claude/skills/video-processing-editing`, sourced from `erichowens/some_claude_skills`). Its `scripts/` include `video_editor.py`, `audio_mixer.py`, and `thumbnail_generator.py` — useful building blocks for the `rough-cut`, `background-music`, and `export` steps. Also hand-vendored, not upstream-managed like HyperFrames.

The conversational rough-cut/graphics engine is the vendored **`video-use`** skill (`.claude/skills/video-use`, sourced from `browser-use/video-use`) — it transcribes (ElevenLabs Scribe), detects cuts from silence/word boundaries, color-grades, and generates HyperFrames/Remotion/Manim animation overlays, all driven by conversation. (Captions specifically are handled by HyperFrames' own `embedded-captions` skill above, not video-use's subtitle path — avoid running both on the same job.) Its deps live in a dedicated venv at `.claude/skills/video-use/.venv` (Homebrew's Python is externally-managed, so this isn't a system-wide pip install) — invoke its helpers with `.claude/skills/video-use/.venv/bin/python helpers/<name>.py`, not bare `python`.

## Extended toolkit (installed 2026-07-16, standing infrastructure — use for every new job)

The user asked for these installed permanently and used across all future projects, not just this
session. They're real, on disk, not aspirational:

**Skills** (installed via `npx claude-code-templates@latest --skill <list>`, land in
`.claude/skills/`, browsable at aitmpl.com) — `remotion`, `remotion-best-practices`, `motion-canvas`
(an alternative code-driven animation engine to Remotion, worth trying for a new concept-beat style
if Remotion's React model ever feels limiting), `transcribe`, `speech`, `canvas-design` (ships
~30 real font files under its own `canvas-fonts/`), `frontend-design`, `theme-factory` (10
pre-built theme references under `themes/`), `imagegen`, `video-downloader`, `image-enhancer`.
Check each one's own `SKILL.md` before first use — don't assume the API shape, read it.

**Agents** (installed via `npx claude-code-templates@latest --agent <list>`, land in
`.claude/agents/*.md`) — `video-editor`, `timestamp-precision-specialist`, `social-media-clip-creator`,
`podcast-transcriber`, `audio-mixer`, `audio-quality-controller`, `podcast-content-analyzer`,
`social-media-copywriter`. These are agent *definitions* usable via the Agent tool's
`subagent_type` — reach for them instead of doing that work inline when a task matches one
(e.g. `timestamp-precision-specialist` for anything touching `map_timestamp.py`-style alignment,
`social-media-copywriter` for hook/caption copy work).

**`@remotion/lottie`** — added to `remotion/package.json`. Lets a beat use a real Lottie JSON
animation file (`<Lottie src={staticFile(...)} />`) as an alternative to a hand-coded
`motion/concepts/*` component — reach for this when a professionally-designed animation exists as a
Lottie file and hand-rolling the same motion in SVG/CSS would be wasted effort; keep hand-coding
for anything that needs to react to per-job content (word text, colors) that a fixed Lottie file can't.

**`faster-whisper`** — installed in `.claude/skills/video-use/.venv` (the shared Python-tools venv).
A local, no-API-key transcription alternative to ElevenLabs Scribe — useful as a fallback if the
API key/quota is ever unavailable, or for jobs where sending audio to a third-party API isn't
wanted. Not wired into the pipeline as the default (Scribe's word-level timestamps are what
`map_timestamp.py`/`build_word_timings.py` are built around) — if swapping it in for a job, verify
its output timestamp format matches what those scripts expect before trusting it.

**MediaPipe / OpenCV** — installed in the same shared venv (`.claude/skills/video-use/.venv`),
originally for `correct_gaze.py` above; general-purpose for any future face/hand/pose-landmark need.

**Reference-only, no action taken** (already effectively covered by existing project structure, so
nothing new to install): `anthropics/skills` is the marketplace/registry the project already pulls
individual skills from (e.g. HyperFrames) — it's the source, not a thing to add itself.
`remotion-dev/remotion` is already the core dependency in `remotion/`. `Moh4696/freecut` is a
reference video-editor project to study for ideas, not a package — no code from it has been
vendored or copied.

## Prerequisites

- ✅ Homebrew, ffmpeg/ffprobe, Python 3.12, and `video-use`'s deps (venv) are installed on this machine.
- ✅ `ELEVENLABS_API_KEY` is set in `.claude/skills/video-use/.env` and verified working (`/v1/user` → 200). Never commit that file — it's gitignored.
- Node/npm (for `remotion/` and vendored HyperFrames) already installed via the project's own `npm i` in `remotion/`.

## Presets

Locked style presets in `presets/`: `signature-style`, `captions-style`, `tiktok-raw-style`, `liquid-glass-style`, plus `caption-corrections.json` for upstream brand/spelling fixes. These are hand-authored (not vendored) and safe to edit directly.

## Automated pipeline + SSD work area (added 2026-12-13 — the standard path for every job)

**All heavy work runs in the `$VE_WORK` work area** (ideally an external SSD, default `~/reel-editor-work/`:
`jobs/ renders/ outputs/ remotion-public/ tests/ tmp/ cache/ logs/ backups/`), per the user's explicit
instruction: the Mac disk stays untouched, nothing is ever deleted (copy + verify, `*.bak-<time>` on
re-runs). `source pipeline/ssd_env.sh` first. That folder is separate from `PROJEKTE/video-edit-r/`
(the tagessync mirror — don't write there by hand).

- **Stage 1 in one command:** `$VE_PY pipeline/run_stage1.py --job <job> --raw <clip>` → stops for
  review of `projects/<job>/cut_report.md` → `--accept-plan` runs the rest. Engine:
  `pipeline/cut_planner.py` (CUT-SYSTEM.md as code + Silero-VAD hidden-pause repair), checked by
  `pipeline/verify_cut.py`. Replaces hand-building EDLs; Claude's job is now reviewing the REVIEW
  lines (retakes, fragments, untranscribed sounds — laugh vs filler), not writing the EDL.
- **2026-12-14:** `make_reel.py --auto` = fully automatic (auto cut-accept + `auto_plan.py` + render).
  Every render before 2026-12-14 has audio 42.6 ms late (Remotion AAC) — fixed via PCM render + one ffmpeg
  AAC encode. Low Mac disk → automatic chunked render instead of refusing. Details: dach-reels SKILL.md.
- **OpenCut (MIT, 2026-12-14):** `pipeline/export_handoff.py --job <job>` (files for manual fine-tuning in any
  editor) + `bash pipeline/opencut.sh` (local OpenCut editor, SSD) + `text_mask` panel. See
  `docs/research/2026-12-14-opencut-integration.md`.
- **Data panels + transitions (2026-12-14, 4th round):** `bar_chart`/`versus`/`percent_ring`/`before_after`/`text_mask`;
  every number shown must have been spoken (plan_beats validator, German number words parsed); auto transitions
  push/wipe/circle/zoom/fade in PanelSequencer; automatic M8 freeze gate `verify_motion_m8.py` after every render;
  cut_planner no longer protects near-silent Scribe tags like "[flüstert]" (emotion tags always kept).
  Details: `.claude/skills/dach-reels/SKILL.md`.
- **Owner decision 2026-12-14 — real logos + auto images ON (new jobs only; old shipped jobs untouched):**
  `brand_card` shows the REAL logo when its brand is SPOKEN in the video (`pipeline/brand_logos.py`: curated
  alias map, whole-token match so "Metadaten" never fires Meta; CC0 Simple Icons vendored at
  `$VE_WORK/vendor/simple-icons`, never fetched per job; missing icons -> generic tile; `strike_card` never gets a
  logo). This replaces the old "never a real logo" rule for brand_card only; the no-scraped-content rule is unchanged.
  `ui_screenshot` may carry `image_prompt` -> `pipeline/gen_images.py` generates it via the `higgsfield` CLI
  (premium-3D formula, "no text/logos/people"), capped per video in `profiles/<p>.json` `auto_images`
  (default 3 images / 10 credits, ~2 credits each), SSD cache = re-runs cost 0, on-device OCR rejects legible text
  (`pipeline/ocr_text.swift` -> `$VE_WORK/bin/ocr_text`), `_test-*` jobs never spend unless `VE_FORCE_GEN=1`,
  failure -> pixel_terminal fallback. Ledger: `projects/<job>/gen_images.json`.
- **2026-12-15 — stage 1 is ONE encode now (`pipeline/compose_cut.py`)**, replacing render/punchin/beautify/audio/
  grade/roomtone. Those steps rounded every segment separately: ~25 ms drift per cut, captions/panels up to 390 ms
  early at the end of a 20-cut video, last ~0.5 s of speech lost (earlier multi-cut jobs used the same chain:
  suspect, NOT measured; never touch them unasked). Ranges are snapped to whole 1/30 s frames -> **word timings must come from
  `edl_render.json`, never `edl.json`.** `pipeline/verify_sync.py` is the gate (stage 1 + final video, >40 ms = FAIL).
  HDR sources: `pipeline/hdr_lut.py` (no `zscale` in this ffmpeg). Tools: `docs/TOOLING.md`; plan awaiting the
  owner's approval: `docs/ROADMAP.md`. Don't `brew install/upgrade` anything depending on ffmpeg (pulls 9.x).
- **2026-12-16 — many videos / quality gates (details: dach-reels SKILL.md "Sixth round"):** `pipeline/batch_queue.py run` works
  through `$VE_WORK/inbox/` unattended (4.5 min per video measured); `visual_review.py` looks at finished frames, `hook_lab.py` picks
  the hook band, `formats/topics.json` sets look + leading panels per topic. Run `$VE_PY -m unittest discover -s tests` before
  committing pipeline changes. Phase plan and progress: `docs/ROADMAP.md`. Local commits per step are approved; never push.
- **2026-12-16 — Mixed edits are the default (owner: the animation must not run from start to end and cover half the screen;
  sometimes only the speaker, things beside/below/above them, full-screen pictures or clips while they talk on, plain where plain is enough).**
  Every plan panel carries `layout`: `solo` (only the speaker), `card` (small card in a place MEASURED as free around the face), `side`
  (speaker's window beside a graphic column), `full` (insert over the whole screen), `split` (the old layout for a few seconds).
  `pipeline/scenes.py` = the one timeline (seconds, pixels) for `remotion/src/MixedReel.tsx` and all checks; shares per style in
  `formats/styles.json` (`natural`, `mixed`, `showcase`); profile `"style"`: auto / a style name / `classic`. Plans without `layout` render
  exactly as before. The M8 "never static" gate only applies while a graphic fills the top region.
- **2026-12-17 — NO generated pictures in videos any more (owner: "very bad, I do not want things this artificial").** Replaces the "auto images ON"
  decision of 2026-12-14 and the "premium cinematic 3D" formula for panels: `auto_images.enabled` = false, new plans with `image_prompt` or a `/gen/`
  source are refused, finished plans still render. Instead: own recordings, real websites/logos, working screens, only the speaker.
- **2026-12-17 — skin `studio`** (`remotion/src/motion/Studio.tsx`): near-black stage, glass, thin next to heavy type, blur-in entrances, graphics
  leave towards the viewer; new panel types `trend` (only for a spoken rise/fall, no axis, no values) and `reveal` (points open at their word).
- **Stage 2 render:** `python3.12 pipeline/render_reel.py --job <job>` (preflight word-beat + motion
  lint, render with `--public-dir` on the SSD because Remotion 404s on symlinked public files,
  `--gl=angle --concurrency 6` + a <2 GB-free guard to keep macOS swap (internal disk) from causing ENOSPC, qc_export → `outputs/<job>.final.mp4` symlink).
- **New render defaults** (old shipped jobs untouched unless re-rendered on request): fonts really
  loaded (`remotion/src/typography.ts`, Inter/Anton/JetBrains Mono, OFL), safe-zone constants, seam
  captions v2 (Inter Black one line, stroke, German sentence case, yellow spoken word), split-screen
  `HookBand`, CTA timed to the spoken CTA sentence. Audio: compressor makeup bug (+12 dB) fixed, AAC
  320k instead of ~70 kbps.
- Full detail + honest test status: `.claude/skills/dach-reels/SKILL.md` "STANDARD PATH" section.
  Research behind it: `docs/research/2026-12-13-*.md` (tooling + edit-craft; open items there:
  panel text ≥32px, pacing checker, per-beat transitions, optional SFX — owner decision).
- **Known caveat:** the actual split-screen seam is `SEAM_FRACTION = 0.4` (y=768), not the 48% some
  older text in this file says.
- **Second pass, same day:** fonts load via FontFace+delayRender (bad font = failed render, not a silent
  fallback); all 54 canvas-design fonts were found byte-corrupted (verified copies: SSD
  `fonts-library/`); new pre-render lints `verify_pacing.py` + `verify_copy.py`; new `--hook-band-text`
  (band text ≠ spoken hook). Real-voice check of the shipped finals found a
  shipped 2.24s hidden-pause gap that the new cut_planner catches. Details: dach-reels SKILL.md.

## Disk discipline (added 2026-08-31 — standing rule for every job)

**`DISK-DISCIPLINE.md` is the full reference; read it before starting a
new job.** Short version of why it exists: the project had ballooned to **23 GB** while the actual
shipped work was **276 MB** (7 final videos). Root causes, all now fixed or documented:
- `.git/objects` was **8.1 GB** because `dji videos/` was not in `.gitignore`, so a `git add` wrote
  the raw MOVs into git objects (never even committed — unreachable garbage). `git reflog expire
  --expire=now --all && git gc --prune=now` took it to **11 MB** with zero history loss.
  `.gitignore` now blocks `*.MOV/*.mov/*.mp4/*.MP4`, `dji videos/`, `outputs/`, `remotion/public/*/`
  (keeping `fonts/` and `shared-mockups/`). **Any new media directory must be added to `.gitignore`
  before it is first written**; verify with `git status --porcelain | grep -iE '\.(mov|mp4)$'` → empty.
- **Raw footage was stored twice** — `dji videos/videoN.MOV` and `projects/<job>/raw/videoN.MOV` were
  byte-identical (verified on all 6). Intake should `mv` the raw file, or `ln` (hardlink, same
  volume, 0 extra bytes) — never `cp`. Same for `remotion/public/<job>/clean.mp4`, which was a third
  copy of the same file: `ln projects/<job>/raw/edit/clean.mp4 remotion/public/<job>/clean.mp4`.
- **Each job kept 7-9 copies of the same ~35 MB video** in `raw/edit/` (`base → cut → enhanced →
  beautified → graded → gazed → gazed_h264 → clean`, plus `clips_graded/` segments), so producing a
  32 MB deliverable cost ~900 MB of disk.

**`pipeline/cleanup_job.py` (new) is a standing post-job step**, same status as `qc_export.py`:
```
python3.12 pipeline/cleanup_job.py <job> --dry-run   # inspect first
python3.12 pipeline/cleanup_job.py <job>             # prune intermediates (~200 MB/job)
python3.12 pipeline/cleanup_job.py <job> --drop-raw  # also drop raw MOV — ONLY if backed up
python3.12 pipeline/cleanup_job.py --all             # every job
```
It never deletes `clean.mp4`, `edl.json`, `word_timings.json`, `package.json`, `job.json`,
transcripts, `outputs/` deliverables, or carousel slides. **Re-rendering a job only ever needs
`clean.mp4` + `package.json` + `word_timings.json`** — every other intermediate is disposable and
reproducible from the raw MOV via `edl.json`.

Target budget: `.git` < 100 MB, a finished job's `projects/<job>/` < 60 MB, whole project **< 3 GB**.

## Job state

Each job directory (`projects/<job>/`) carries a `job.json` with `{ job, format, status, createdAt }`. `status` progresses: `intake-complete` → ... → `awaiting-review` (step 4) → ... → `exported`.

## Reference material policy

Before using any dropped-in image/zip/doc as a design or copy source, check whether it is real
captured footage/screenshots of an identifiable real person's published content (never used as
source, whatever permission is claimed) or an originally generated/abstract asset that merely
matches a general style (fine). Technique (timing, easing, layout structure) may be learned; content
may not be copied.
