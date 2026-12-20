# Generalization & robustness pass — 2026-12-14

Goal (user): the system must edit *any* video on *any* topic, and later become an app that any creator can
use. This pass tested the pipeline on a real raw clip end-to-end for the first time and on derived edge-case
inputs, and removed things that were hard-wired to one creator's camera.

## First real raw clip end-to-end (video8, 161 s, 4K HEVC 60 fps DJI, job `_test-raw-v8`)
Stage 1 ran unattended to PASS (161 s → 46.8 s, −14.1 LUFS, no dead-air gaps). Found and fixed on the way:

| Finding | Effect | Fix |
|---|---|---|
| ASR fix "Cloud Code" → "Claude Code" never fired: Scribe returns two words, the check was per word | wrong brand name in captions (recurring since July) | `cut_planner.apply_corrections`: phrase match over up to 3 words, applied in place |
| "… und Aussicht. [2.6 s] Und sauber Aussicht." not detected as a retake (both sentences complete) | the stumble shipped in the cut | new "tail re-say" rule (short sentence repeating the previous ending after > 0.8 s) |
| `video-use/helpers/render.py` hard-codes `-r 24` | **every previous job**: 24 fps footage in a 30 fps final — measured on skill-datei-v2.final.mp4: 96 of 120 talking-head frames unique (1 in 5 doubled = constant micro-judder) | `pipeline/render_cut.py` wrapper forces 30 fps CFR (vendored file untouched); stage 1 verify now FAILs on non-30-CFR |
| punch-in concat produced VFR (avg 23.83 fps) and per-segment AAC priming | A/V drift 0.1 s over 20 segments | segments as CFR 30 + PCM, one AAC encode at the end |

Regression check of the planner changes on all 10 real transcripts: only intended differences (3 jobs get
the Claude Code fix; trustmrr gets one more correct retake "ob es jemand zahlt." → "Ob es überhaupt jemand zahlt.").

## Framing was tuned to one camera → `pipeline/analyze_framing.py`
SplitScreenReel used one hand-measured `objectPosition "center 62%"` (its own comment: does not generalize).
Now every clip is measured (MediaPipe face landmarks, whole clip sampled, 2nd/98th percentiles), and the
package gets `framing.crop`: whole head always in frame, zoom up to 1.6× for wide shots, landscape sources
cropped around the face, rotation metadata honoured. Small faces are found via a tile search (MediaPipe's
detector misses faces < ~1/4 of the frame height on the full frame). Old packages without `framing` render
exactly as before.

| Input (derived from video8) | Result |
|---|---|
| portrait 1080×1920 | crop y 0.293 (hand measurement was ~0.25 with more headroom; user asked for less headroom) |
| landscape 16:9, normal distance | 20/20 faces (was 13/20 before the resolution fix), crop centred on face |
| landscape, tiny person | 0/20 → 20/20 after tile search, zoom 1.6× + warning "filmed closer = sharper" |
| landscape, extreme close-up (chin outside the source) | warnings: chin outside source / very tight close-up |
| rotation metadata (display matrix 270) | same crop as the portrait original |
| upside-down fixture (my own wrong test file) | "no face found" warning, centred crop, exit 2 — no crash |

## Audio / content edge cases
| Input | Before | After |
|---|---|---|
| very quiet (−28 dB) | mastered to −14.2 LUFS | unchanged (OK) |
| silent track | ffmpeg "Result too large" crash in enhance_audio | clear error: silent track, check the mic |
| transcript with no words | planner "OK" with 0 ranges → later cryptic failure | clear error: no spoken words |
| 3 s clip | framing OK (3/3 faces) | — |

## App-shaped layer
- `pipeline/plan_beats.py brief|apply` — the planner refers to words by index; trigger word + occurrence
  are computed exactly like Remotion's `findWordWindow`, so substring collisions (4+ shipped bugs) are
  impossible. Validates types/required fields/coverage/dwell; `word_fixes` fixes caption mishearings.
- `pipeline/make_reel.py` — one resumable command, writes `projects/<job>/result.json` with state
  `needs_cut_review` / `needs_plan` / `done` / `failed`.
- The judgment steps that an app must provide (UI or LLM): cut REVIEW lines, plan.json (panels, hook band,
  CTA, caption fixes). Everything else is mechanical.

## Still hard-wired / not yet general (honest list)
- Language: filler/emphasis lists and copy rules are German-first (some TR/EN fillers present); captions
  rules assume German sentence case. Not tested on another language.
- Brand: one palette + font set; no per-creator profile file yet.
- Paths: SSD work area via `pipeline/ssd_env.sh` (fine for this machine, an app needs its own storage).
- Panel catalog: 6 types, tech-leaning (terminal/prompt bar). Non-tech topics need generic types
  (stat counter, checklist, steps, quote, before/after).
- Transcription needs the ElevenLabs key (faster-whisper fallback exists but is not wired as default).

## Second round (review findings, same day)
- **Headroom regression found and fixed**: full-res crops of the v8 final showed the hair-top touching/under
  the seam caption (landmark hair estimate ~40 px low; the caption covers the first ~37 px of the window).
  `HAIR_ABOVE_FOREHEAD` 0.30→0.40, `HEAD_MARGIN` 0.05→0.067 (caption overlap + air). Re-checked on 5
  full-res frames: hair visible below the caption in all.
- **24 fps finding re-measured on 4 shipped finals** (skill-datei-v2, hook-cpc-ads, stitch-design-bridge,
  content-system-im-schlaf): 96/120 unique talking-head frames each. New v8 final: 119/120.
  NOTE: the forced 30 fps would itself judder on 24/25 fps sources (owner decision: keep source fps
  for those, or render 25/24 — not implemented).
- **Landscape through stage 1**: `apply_punch_in.py` scaled every source to 1080x1920 (a 16:9 clip would be
  stretched) → now keeps the input size; a single-segment EDL is passed through instead of erroring.
  `_test-raw-land` (16:9) and `_test-raw-short` (3 s) ran stage 1 to PASS with sliced cached transcripts
  (no API call). Caveat: the 16:9 fixture is a pillarboxed portrait clip, so its window looks narrow —
  a real landscape recording is still untested. `beautify_face.py`'s centred oval mask would miss an
  off-centre face in landscape (harmless: that face just isn't smoothed).
- **Panel 0 animations under the hook band**: stat_counter/checklist now start their entrance at the
  band's exit (`useEntranceStart`), verified: 18.156 → 18.998 → 19.000 € right after the band.
- **make_reel strictness**: `failed` (not `done`) on cut_verify FAIL, non-30-CFR clean.mp4, or any export
  QC failure. **Stale plans**: each panel carries `word`; `apply` refuses when the cut changed under it.
- Full renders of the land/short jobs were refused by render_reel's own guard (Mac disk 2.0 GB free,
  swap growth risk) — not bypassed.
