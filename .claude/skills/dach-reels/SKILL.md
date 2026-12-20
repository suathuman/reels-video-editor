---
name: dach-reels
description: Edit a DACH-market talking-head Instagram Reel/YouTube Short from a script + topic the user provides, all the way from raw footage to a flawless, automatically cut final render. Use when the user gives a speech/script and topic for their video, mentions the calm talking-head style, hook/body/bridge/CTA structure, or references the dach-video-kurgu-rehberi guide. Trigger phrases: "yeni video", "script hazır", "bu videoyu kurgula".
---

# DACH Reels — talking-head hybrid format, cut to overlay

Format variant of the 7-step pipeline (`formats/dach-reels-talking-head.json`). Full editorial
rules: `docs/dach-video-kurgu-rehberi.md` (hook/body/bridge/CTA timing, proof-cutaway limits,
caption style, target tone).

The pipeline is **two stages**, deliberately separated:

1. **Cut** (removes filler words/dead air, flawless word-boundary-snapped edit) — done by the
   already-installed **`video-use`** skill (`.claude/skills/video-use`), using ElevenLabs Scribe.
2. **Overlay** (hook/body/bridge/CTA structure, proof cutaways, DACH captions, list chips, micro
   jump-cut framing) — done by **Remotion** (`remotion/`, composition `DachReel`).

Never let video-use burn in its own subtitles for this format — Remotion's `CaptionTrack` owns
captions here (DACH-specific styling, keyword emphasis). Skip video-use's `subtitles` field in its EDL.

## ⚡ ONE COMMAND since 2026-12-14 — `pipeline/make_reel.py` (resumable, writes projects/<job>/result.json)

```bash
source pipeline/ssd_env.sh
python3.12 pipeline/make_reel.py --job <job> --raw "/path/raw.MOV"   # -> state needs_cut_review (exit 10)
#   review projects/<job>/cut_report.md REVIEW lines (edit edl.json if needed), then:
python3.12 pipeline/make_reel.py --job <job> --accept-cut             # stage 1 done -> needs_plan (exit 10)
#   write projects/<job>/plan.json from projects/<job>/plan_brief.md (panels by WORD INDEX, hook band,
#   CTA, word_fixes for ASR mishearings), then:
python3.12 pipeline/make_reel.py --job <job>                          # package + lints + render -> done
```
New pieces (details: docs/research/2026-12-14-generalization-robustness.md):
- **`plan_beats.py brief|apply`** replaces hand-written `--panel-beat` pipe strings: panels reference a
  word index, trigger + occurrence are computed like Remotion's findWordWindow (no substring collisions
  possible), types/fields/coverage/dwell validated. `word_fixes` = caption/ASR corrections by index.
- **`analyze_framing.py`** (run automatically in stage 1 finalize -> projects/<job>/framing.json ->
  package `framing.crop`): face-measured talking-head crop for ANY camera distance/orientation; whole head
  always in frame; zoom ≤1.6× for wide shots. Without it SplitScreenReel uses the old fixed crop.
- **`render_cut.py`**: video-use's render.py hard-codes 24 fps → every job before 2026-12-14 shipped
  24 fps footage in 30 fps finals (1 in 5 frames doubled). Stage 1 now cuts at 30 fps CFR and verify
  FAILs otherwise. Punch-in segments are CFR + PCM (no AAC drift).
- **Generic panels** for non-tech topics: `stat_counter` (title = final number with unit, counts up),
  `checklist` (status_lines = 2-4 items ticked off). PanelGallery shows all 8.
- Clear errors instead of crashes for a silent audio track and a speechless transcript.

### Third round, 2026-12-14 (after the market/tech research — docs/research/2026-12-14-*.md)
- **Creator profile** `profiles/<name>.json` (`--profile`, default `default`). **Only `vocabulary.corrections`
  is consumed so far** (regex → text, merged with presets/caption-corrections.json, applied in cut_planner;
  verified with a unique test correction). `language`/`handle`/`captions`/`music` are placeholders not yet
  read by any script (`--language` is still its own flag). New creator = copy default.json.
- **Keyword emphasis in seam captions**: `plan.json` `"keywords": [...]` (3-6 power words; numbers, result,
  tool name) → `keyword_emphasis` → accent colour #FF9F5A at 1.08em, max one run per caption group, static
  (M1 hard swap intact). Verified on _test-raw-v8 stills (20, Claude Code, Nachmittag, Kit). A phrase split
  across two groups is highlighted in both halves.
- **Beautify was a no-op on every earlier job — fixed.** The graph reused `[orig]` twice and built the mask
  as `format=gray`; the mask had no spatial effect (identical output for any centre/radius), and
  `smartblur ls=-0.3 lt=-1` is a faint EDGE SHARPEN per ffmpeg semantics (measured 0.03/255). Now: 3-way
  split, yuv420p mask on all planes, `smartblur lr=1.6 ls=0.85 lt=12` (blur flat skin, keep edges).
  Verified on a lossless frame: effect confined to the mask oval, zero outside; at strength 1.0 skin
  smooths while eyes/glasses/hair stay sharp. Default stays 0.3 (very subtle — don't raise unasked).
  Plus explicit libx264 CRF 16 (was default CRF 23), and the oval is centred on the MEASURED face
  (analyze_framing on punched.mp4; off-centre fixture: x=0.178 measured vs fixed 0.5).
- plan_beats apply now ERRORS on a keyword that is never spoken (same never-guessed rule as triggers);
  SeamCaption fits the line including the 1.08em bump.
- add_room_tone AAC 192k → 320k. analyze_framing face stats gained median_cy / median_fw.
- **Emphasis zoom** (`remotion/src/EmphasisZoom.tsx`): the same planned `keywords` drive a 1.00→1.07 zoom of
  the talking head about the measured eye line (`framing.face`, written by package_generator from
  framing.json). 9-frame measured-curve in (3 frames before the word), hold to word end + 0.6s, 12-frame
  out; ≥4 s apart, none before 2 s. `"emphasis_zoom": false` in the package turns it off. Verified on
  _test-raw-v8 stills (zoom on "20", head top not pushed further under the caption).
- **Profile language** now feeds transcription (run_stage1/make_reel `--language` defaults to the profile's).
- **24/25 fps sources** are flagged at intake (`job.json source_fps`, WARN line) — judder at 30 fps;
  what to do about them is still an owner decision.
- **Low-confidence ASR words** → `REVIEW possible mishearings` in cut_report (threshold calibrated to
  logprob −0.15; the old −0.80 never fired). Auto-corrected words are excluded. Partial signal: a
  mishearing re-said with higher confidence is not flagged.
- **Hook candidates in plan_brief.md**: HOOK-SYSTEM.md §2 rubric as code — the 4 mechanical signals
  (number, contrast/negation, direct address, <12 words) scored /4 per sentence, top 5 listed; "result"
  and "curiosity gap" stay the planner's judgment (+?).
- **A/V sync fix — every earlier render had the audio 42.6 ms LATE** (Remotion's own AAC encode; +5 ms more
  after qc_export), measured by full-decode cross-correlation against clean.mp4, constant over the whole clip.
  render_reel now renders `--audio-codec=pcm-16` into .mkv and encodes AAC 320k once with ffmpeg: 0.0 ms in
  every window. (Don't measure A/V lag with `ffmpeg -ss` per window — seeking produced a fake drift.)
- **Low-memory chunked render** (automatic when the Mac disk has < 2 GB free, or `--chunked`): separate
  `--frames` processes of 300 frames (Chrome exits between them), PCM chunks concatenated sample-exact
  (1600 samples/frame), free-space check before every chunk (waits up to 10 min, then stops cleanly;
  re-running resumes from the kept chunks). A marker-file scan showed a render writes NOTHING to the Mac
  disk — the only risk is macOS swap. Verified: 1405/1405 frames, ≥45 dB PSNR at every chunk join, 0 ms lag.
  Never run claude -p / other heavy jobs in parallel with a render (swap grew 3 GB when that happened).
- **Fully automatic** `make_reel.py --auto`: accepts the cut planner's decisions (every REVIEW line kept in
  result.json warnings; stops for a human only if the cut ratio excl. dead air > 40%), writes plan.json with
  `pipeline/auto_plan.py` (headless `claude -p --tools ""`, fed plan_brief.md; the validator's errors are fed
  back, ≤3 attempts; first test: attempt 1 rejected for a wrong word copy, attempt 2 valid, 12 topic-specific
  panels), then renders + QC. verify_cut failure still stops the job.
- **First fully automatic end-to-end run** (`make_reel.py --auto --job _test-auto-e2e --raw <SSD raw>`): raw → done
  in 14 min with zero human input (cut auto-accepted at 21.7 %, cut_verify pass, the planner fixed the
  "Einleitung"→"Anleitung" mishearing itself, 10 panels, −14.1 LUFS, 30 fps, QC pass, A/V +5 ms).
- **Revision loop** `pipeline/revise.py --job <job> "<instruction>" [--render]`, `--undo`, `--list`:
  plan versions in projects/<job>/plan_versions/, the model reports what it changed AND left alone, lasting
  tastes ("_remember") go to the profile's `preferences`, which auto_plan feeds to every future plan.
  Invalid revision → previous plan restored. Tested: "enable sfx + replace the generic cube panel" →
  checklist of the three spoken website abilities; it declined a stock loop as too generic (correct).
- **SFX (opt-in, default off)**: `pipeline/make_sfx.py` synthesises whoosh/pop/tick/thump with ffmpeg into
  remotion/public/sfx (synced to the SSD public dir). `SfxTrack.tsx`: whoosh swelling into each panel switch
  (not the first), pop on emphasis-zoom starts, ≥2.5 s apart, peaks ≈ −21 dBFS (≈21 dB under the voice).
  Enable via profile `"sfx": true` or plan.json `"sfx": true`. Verified by pairwise audio diff: bursts exactly
  at the panel switches. (Residual-vs-source after qc_export is NOT a valid way to find them — loudnorm/AAC
  noise swamps it; diff two renders that differ only in sfx.)
- **OpenCut (MIT) integration, 2026-12-14** — details: docs/research/2026-12-14-opencut-integration.md.
  `pipeline/export_handoff.py --job <job>` = hand-off folder for manual tweaks (clean/final mp4, srt, ass with
  word karaoke on the seam, markers.csv of panel switches); `bash pipeline/opencut.sh` = local OpenCut editor
  on the SSD (localhost:3210). New panel `text_mask` (title = ONE punch word, footage through the letters,
  max once per video, prefer light theme). `POP_EASING`/`popIn()` for one supersize-word pop.
- **Data panels + transitions + M8 gate, 2026-12-14 (fourth round).**
  New panel types, all reusing existing fields (no schema change): `bar_chart` (status_lines "Label: value",
  last row = accent), `versus` (subtitle "Old / New", rows "Criterion: l / r", right column = the side argued
  for), `percent_ring` (title "87 %"), `before_after` (exactly 2 lines "Label: value"). Plus `text_mask`.
  **Number provenance (plan_beats validate):** every number shown in a data panel must have been SAID —
  German number words are parsed ("drei" 3, "neunzehntausend" 19000, "zwanzig" 20); an invented value is an
  ERROR. text_mask: ≤10 chars, max once, light only (dark ignored with WARN). ui_screenshot without src = ERROR.
  **Content signals** in plan_brief.md: per sentence numbers/percent/comparison/enumeration hints + number
  pairs said ≤10 s apart -> the planner picks data panels by content.
  **Transitions** (PanelSequencer, own code, no @remotion/transitions): push / wipe / circle / zoom / fade,
  chosen deterministically from the incoming panel type (text_mask→circle, stat/percent→zoom, bar/before_after/
  strike→wipe, versus→push, else rotation), never the same twice in a row, frame always fully covered.
  `transition_style: "fade"` in package.json restores the single crossfade.
  **M8 gate** `pipeline/verify_motion_m8.py --job <job>` (also run by render_reel after QC): freezedetect on the
  top panel region + start-vs-end diff per panel hold -> projects/<job>/motion_m8.json.
  Verified on _test-panels (all 10 holds moving, transitions frame-checked mid-way).
  **First out-of-sample `--auto` run** (_test-auto-oos, a different topic/clip, 24 fps source): found + fixed
  two real defects: (1) cut_planner protected EVERY Scribe audio_event — a near-silent "[flüstert]" kept 1.44 s
  dead air (verify_cut FAIL). Now emotion tags (lacht/laughs/seufzt…) are always kept, any other tag only if
  VAD hears speech in ≥35 % of it, else it shrinks like a pause (report section "audio events").
  (2) ui_screenshot cover-cropped portrait loop clips into the landscape panel and showed an empty surface —
  now contain + blurred cover backdrop (any aspect ratio). Also: render_reel ran the M8 gate with system
  python (no numpy) — now the venv python; make_reel --auto folds motion_m8.json into result.json.
  Planner chose by itself: text_mask "BEWIESEN", before_after "teurer CPA → CPA fällt", stat "20 Leute".
- Loudness −14 LUFS / −1 dBTP is a widely used convention, not a published IG/TikTok spec (research finding).

### Fifth round, 2026-12-15/16 — single-pass, sync-exact stage 1
- Steps are now intake, transcribe, plan, **compose**, finalize, verify. Old step names in `--redo` map to compose; the
  step-by-step descriptions of render/punchin/beautify/audio/grade further down are history (scripts still exist).
- `compose_cut.py`: whole-frame ranges (1600 samples/frame), punch-in cropped from source resolution, static face mask,
  one x264 + one AAC encode, voice-chain latency (+33 ms) measured and removed, segments cached by content key (an EDL
  edit re-encodes only changed segments; `kill -9` mid-encode resumed cleanly). Bump VERSION when the picture changes.
- No B-frames in segments on purpose: with them the concatenated file averaged 30.003 fps and failed the CFR check.
- A range may run ≤0.3 s past the file end (last picture held) — else a clip that stops mid-word loses that caption.
- `verify_sync.py` in stage 1 and after the final render (`sync_final.json`, blocking in make_reel). `make_reel` re-runs
  stage 1 unless status is `stage1-verified`; children have a 1 h timeout and are killed as a process group.
- Tested: _test-r5-v8 (20 cuts) and _test-r5-oos (full run to final, QC + M8 + sync 5 ms), synthetic HLG, rotated,
  landscape (tests/r5cases). Timings: stage 1 50-90 s, plan+render ~4.4 min.

### Seventh round, 2026-12-16 — found by replaying video7 from raw, untouched

- `pipeline/verify_panel_motion.py` (~12 s): every panel type for 7 s, measured on the readable band. **Run it after touching a panel.**
  `shineText()` in panelKit puts a light on the ONE line that carries the message; use it instead of decoration motion.
- M8 FAIL with `--auto` goes into the revision loop as a blocking finding; still frozen after 2 revisions -> `needs_review`, not `failed`.
- `recording_notes.py`: slips of the tongue + missing re-hook (10-20 s), two model readings must agree on a verbatim quote. Goes into
  the daily report ("Çekim notları"); never edits. `report_language` in the profile.
- Images: 1k (1.25 credits, was 2), made in parallel; the queue passes each video its share of the day (`VE_IMAGE_CREDITS`); with
  little or no credit the planner is offered already paid pictures not shown in the last 8 videos (`gen_images.library`).
- Face measuring decodes keyframes only (85 s -> 4 s, values within 1.5 % of the frame).
- Report counts a video as hands-free only if `jobs.touched` = 0: set it when you edit a job's files by hand.

- Hook band: `hookLines()` (typography.ts) picks the line breaks; generated pictures (`/gen/`) run edge to edge; panel 0 is a picture scene
  whenever the video may have pictures.

### Eighth round, 2026-12-16 — what 30 videos in a row showed

- **30 of 30 done, 8.1 min each, first version accepted 16 of 30.** Causes of 19 of the 21 blocking findings, now handled in code:
  stock loops as panels (no longer offered, the validator refuses `shared-mockups`), `versus` crossing out a value that is true (no strike
  any more), pictures that say the opposite of the sentence (planner rule).
- **Own recordings** (`pipeline/own_media.py`): folder `<clip name>-ekran/` beside the clip, file names say what they show. Offered to the
  planner as the only `ui_screenshot` sources; added later -> `batch_queue.py retry JOB` works them into the plan. Never scraped material.
- `pixel_terminal` keeps its name but sets its headline in JetBrains Mono: the pixel font was misread in 7 of 30 videos.
- `before_after` values wrap on two lines, strike drawn behind the letters. `text_mask` is filled with moving colour, no stock clip.
- Intake clones the raw clip on the SSD (`cp -c`, still hash-checked): an independent copy without writing ~900 MB again.

### Ninth round, 2026-12-16 — mixed edits (the default for new videos)

Owner: the animation ran from start to end over half the screen and felt artificial. Now each plan panel has a `layout`:
solo / card / side / full / split (`pipeline/scenes.py`, `formats/styles.json`, `remotion/src/MixedReel.tsx`, `motion/CompactCards.tsx`).
- The free places are MEASURED per clip (`analyze_framing.py` -> `framing.json` "full": box the head can be in over the whole clip).
  Close-ups (video5/6/7) have only the chest ("low"); video9/10 have air above the head ("top"), there the hook text and CTA go up too.
  Left/right cards exist only when the speaker sits further away; `side` makes room by moving the speaker into a window (0.78-0.92x).
- Own recordings and pictures go full screen (`full`); generated ones are made upright (9:16) for it. No picture -> that scene is simply solo.
- Planner prompt `MIXED` in auto_plan.py; it is told the shapes of the last videos so they don't all look alike.
- **Shape of own recordings (2026-12-16):** portrait (`-hoch`, added automatically) = full screen; landscape = `split` above the speaker
  (validator refuses `full`, and allows `split` at the peak); `vollbild` in the file name of a landscape clip = crop to the full screen
  (filmed footage; not yet tried with a real clip).
- **Mixed edit, small rules checked by code (2026-12-16):** captions ride with the speaker while a split opens or closes (they lay on the face);
  text cards leave with their sentence (`scenes.times`); a label that only repeats the spoken words is refused; one-row `versus` = two big tiles;
  skin `glass` also darkens split panels.
- **Nothing is said twice (2026-12-16):** `scenes.repeats` refuses plans where a graphic repeats the hook text, an earlier graphic, its own
  subtitle or the CTA bar (21 of 88 review findings were repetition); at most one `strike_card` per mixed edit. Keywords over full-screen pictures are yellow.
- **The edit follows the video:** the planner first writes `analysis` (kind, viewer, arc, peak, idea), then picks `style`
  (natural / mixed / bold / showcase), `skin` (paper / glass / bare) and `pace` (calm / normal / fast). Checked: the scene with the peak is
  solo or full; shares; number of graphics; at least 2 s of speaker between two graphics; reading time; skin or opening worn out by the last two videos.
- Scene changes fall on the picture cut next to the word (`scenes.start_of`), otherwise 0.1 s early into the pause.
- `speech_profile.py` measures delivery on the RAW clip (the finished cut has levelled loudness and shortened pauses: nothing to measure).
- Full-screen numbers lie over the dark, blurred speaker; pictures on the whole screen must be upright (landscape library pictures are refused).
- Research and its limits: `docs/research/2026-12-16-edit-styles.md`.
- `revise.py` keeps a plan's kind (old plans stay split screen). Profile `"style": "classic"` = old look for everything.

### Sixth round, 2026-12-16 — queue, visual gate, hook lab, topics

- **Many videos:** put clips in `$VE_WORK/inbox/` (sub-folder = profile name), run `python3.12 pipeline/batch_queue.py run`
  (`--watch` keeps running). `status`, `report`, `retry JOB`. One at a time, resumes after a crash, never touches the sources.
  Measured 4.5 min per video. Daily caps: 100 image credits (`auto_images.max_credits_per_day`), 180 transcription minutes.
- **Visual gate** (`visual_review.py`, automatic with `--auto`): a model looks at the finished frames; blocking defects get up to
  two automatic revisions, then `needs_review`. `fix_by: footage` = only the creator's own recording helps -> `footage_wanted`.
- **Hook lab** (`hook_lab.py`, automatic with `--auto` before the first render): formulas F1-F6 + the planner's text, code
  knock-outs (number never spoken, length, cliche, copy of the opening), blind scoring -> `projects/<job>/hooks.json`.
- **Topics** (`formats/topics.json`): `plan.json "topic"` -> colour look (`remotion/src/motion/looks.ts`) and leading panel types.
  `profiles/<p>.json "look"`: `auto` or one fixed look. Packages without `look` keep the original terracotta.
- **Checklist `line_words`**: word index per item, the tick lands when the item is said.
- `object_showcase` is no longer offered to the planner (component kept for old packages).
- **Render:** `--gl=angle`, concurrency 6 (110 s -> 65 s). **Local transcription** (`--transcriber local`) misses repeated takes:
  its cut always stops for a person. **Room tone** was measured as unnecessary.
- **Hook lift** (`hook_lift.py`, automatic with `--auto` before compose): moves the strongest spoken sentence to the front by reordering
  EDL ranges. Only if the new order wins two blind A/B readings; otherwise the order stays. By hand: `--list`, then `--sentence N`,
  then re-run stage 1 with `--redo compose`. Word timings must still come from `edl_render.json`.
- **Second opinion** (`second_opinion.py`, automatic before planning, ~30-60 s, local): where Scribe was < 75 % sure and Whisper heard
  something else, all splices of both versions are scored against the sound and a model picks the sensible one. Found on raw video7: the
  hook sentence was captioned "weil eine App mit dir" instead of "welche App-Idee". Needs a missing `plan.json` (word numbers shift).
- **Opening check** (`verify_opening.py`): warns when the first frame has (half) closed eyes (blink score > 0.2; shut eyes behind
  glasses score only 0.47, so do not raise it) or speech starts late. Advice only.
- **Cut:** Scribe also writes cut-off words as "R...,"; `is_cutoff` handles that and the retake rules repeat until nothing changes. A
  broken word that still stays stops `--auto` with `needs_cut_review`.
- **`flow` panel:** 2-4 stations A -> B -> C (max 16/12/8 characters for 2/3/4). Use it for an order or to recap a list.
- **Tests:** `source pipeline/ssd_env.sh && $VE_PY -m unittest discover -s tests` before committing pipeline changes.

## ⚡ STANDARD PATH since 2026-12-13 — use this, the manual steps below are the reference detail

Everything heavy runs in the `$VE_WORK` work area (ideally an external SSD; see `pipeline/ssd_env.sh`), never
the internal disk; nothing is ever deleted (re-runs back up the previous file as `*.bak-<time>`).

```bash
source pipeline/ssd_env.sh                          # TMPDIR/caches/VE_* paths -> SSD
# Stage 1 — raw clip -> clean.mp4 + word_timings.json (copies + sha1-verifies the raw onto the SSD)
$VE_PY pipeline/run_stage1.py --job <job> --raw "/path/to/raw.MOV"
#   stops at status awaiting-cut-review: READ projects/<job>/cut_report.md — every REVIEW line
#   (retakes, fragments, stutters, VAD-repaired words, untranscribed sounds = filler or LAUGH?)
#   fix projects/<job>/edl.json by hand if a call is wrong, then:
$VE_PY pipeline/run_stage1.py --job <job> --accept-plan
#   render -> punch-in -> beautify -> audio -> grade -> (room tone if >=12 cuts) -> finalize -> verify
#   --redo <step> re-runs that step AND everything after it; an EDL edited after the last render
#   automatically triggers render + downstream.
# Stage 2 — build package.json as below (split-screen + panel beats), then:
python3.12 pipeline/render_reel.py --job <job>      # preflight beats + motion lint, render on SSD,
                                                    # qc_export -> outputs/<job>.final.mp4 (symlink)
```

What the automation does that was manual before (all tested — see "Test status" below):
- **`pipeline/cut_planner.py`** — CUT-SYSTEM.md as code: Silero-VAD boundary repair (the "Jetzt
  11.6s" hidden-pause bug, both directions: sentence-initial words hide the pause BEFORE them, others
  AFTER; a word swallowing pause+"Ähm" is split into voiced chunks), filler detection (+ VAD-detected
  sounds Scribe never transcribed), retake/false-start/fragment/tail-restart/immediate-repeat/stutter
  detection with CUT-SYSTEM tie-breaks, graduated silence shrink, 6-cuts-per-10s rhythm guard,
  cut-ratio band (excluding dead air between takes), "Cloudcode"→"Claude Code" ASR correction.
  Writes `transcript_repaired.json` — word_timings are built from THAT, so hidden-pause words no
  longer vanish from captions/beats.
- **`build_word_timings.py`** keeps words that are ≥50% inside a kept range (clipped) and prints a
  loud `WARNING orphan word` for anything still dropped (was: silent drop).
- **`pipeline/verify_cut.py`** — measures the finished cut: dead air >0.45s (FAIL >0.9s) found with
  Silero VAD (an absolute −38 dB silencedetect missed a 2.5s pause in a noisy room — negative-tested),
  caption holes, LUFS/true-peak, A/V drift. Run it with `$VE_PY`.
- **`pipeline/render_reel.py`** — Remotion's asset server 404s on symlinks, so renders use
  `--public-dir $VE_WORK/remotion-public` (job media hardlinked in, shared assets copied in) and
  `--concurrency 2` + refuses to start under 2 GB free Mac disk (each render still grew macOS swap — on the internal disk — by 1-2 GB on this RAM-starved Mac; swap was 11.6/12 GB used on 2026-12-13).
  Raw render = `<job>.render.mp4`, QC'd delivery = `<job>.final.mp4` (+ `.qc.json`).
- **Look changes for NEW renders** (old shipped jobs untouched unless re-rendered on request):
  Inter/Anton/JetBrains Mono are now actually loaded (`remotion/src/typography.ts` — before, Inter was
  requested but never loaded); seam captions Inter Black 62-68px one line, black outer stroke, German
  sentence case (was forced lowercase: `caption_case: "lower"` restores it), spoken word turns yellow
  instantly (colour only = still M1 hard swap); split-screen **HookBand** (Anton, fully visible at
  frame 0, M2 exit; captions hidden meanwhile when the band repeats the spoken words; `hook_band:
  false` disables); CTA bar 46px, docked above the seam, starts when the CTA sentence is spoken
  (keyword in `cta_text` quotes or Kommentar/schreib/folg in the last 35%), ≥3s on screen.
- **Audio chain fixes** (`enhance_audio.py`): compressor `makeup` is a LINEAR factor in ffmpeg — old
  `makeup=4` was +12 dB, now 1; output AAC 320k (was ffmpeg default ~70 kbps, which also overshot
  −1 dBTP); final −1.6 dBFS limiter. Opt-in: `--expander` (cleaner silences on the fixture, pumping
  risk on real room tone — A/B by ear first), `--denoise rnnoise` (worse than afftdn on the pink-noise
  fixture). DeepFilterNet binary was NOT installed (download blocked; needs the user's OK).

**Test status (honest):** cut_planner agrees 91.7-100% (avg 96.5%) word-for-word with the 10 hand-built
EDLs in `projects/*/_recipe/` — but those are the same EDLs the rules were tuned on, and without raw
audio (the MOVs are gone). VAD repair + the whole run_stage1/render_reel chain were tested end to end
only on a synthetic German TTS clip with colour bars (`_test-e2e`). **First real job: read the
cut_report carefully and spot-check every cut with timeline_view before trusting it.**
**Fonts (fixed 2026-12-13, second pass):** every face is loaded up front via the FontFace API in
`remotion/src/typography.ts` (`FACES`), and every composition is registered as `withFonts(X)` — a
`FontGate` that holds the render with the scoped `useDelayRender()` hook. **Do not use a module-level
`delayRender()` for this:** Remotion never cleared it (even though all faces loaded), so any render longer
than ~28s died with "delayRender … not cleared after 28000ms" — i.e. every real 30-60s job would have
crashed; proven fixed with a 56s render at `--timeout=10000`. A new composition must be wrapped in
`withFonts` too. A missing/corrupt file cancels the render instead of silently falling back. That exposed the real cause of the serif pixel title: `PixelifySans-Medium.ttf` (from the
canvas-design skill) was byte-corrupted — and so are **all 54 fonts in `.claude/skills/canvas-design/canvas-fonts/`**
(installer wrote binaries as UTF-8 text). Verified replacements for all 29 families: SSD
`video-edit-r-arbeit/fonts-library/` (README there says how to add one). The pixel title had never
rendered in its real font in any shipped job.

**Pre-render lints (run automatically by render_reel.py):**
- `pipeline/verify_pacing.py --job X` (split-screen only) — "visual event" cadence: panel dwell 2-7s
  (target 3-6), ≤3s without a visual change in the first 10s / ≤4s after, re-hook window 12-18s,
  ≤6 face cuts per 10s. Old jobs show the recurring weakness: panels held 7-19s, 4-5s static openings.
- `pipeline/verify_copy.py --job X` (advisory only, never blocks) — hook band text 3-7 words/≤32 chars, digits + no-break space before
  units, ß-in-caps, clichés; CTA keyword quoted, 4-8 ASCII letters, NOT a substring of script words or
  praise words (VIDEO/KALT/WEBSEITE all failed this), du-singular. Rules + evidence:
  `docs/research/2026-12-13-hook-cta-german.md`.
- **`--hook-band-text`** (new package field `hook_band_text`): the HookBand shows THIS (distilled, 3-7
  words), not the spoken sentence. Without it the band only appears if `hook_text` ≤48 chars — every old
  package copied a 70-127-char sentence into hook_text, which must never become band text.

**First real-voice evidence (2026-12-13):** checked on the shipped finals (read-only use). `verify_cut` (VAD)
on them found a 2.24s total-silence (−50…−60 dB) gap in `skill-datei-automation` caused by Scribe stretching
`du` to 2.72s — the hidden-pause bug, shipped. `cut_planner` flags and clamps exactly that word in the
raw transcript, so the new path would have prevented it. VAD gaps on `hook-cpc-ads` confirmed by
volumedetect (−55…−62 dB). **But Silero also called soft real speech "non-speech"** (hook-cpc-ads 26.7s,
stitch 24.6s: −22…−25 dB, only 3-8 dB under the file's mean) — so verify_cut now cross-checks every VAD gap's
energy against the file's own mean level: within 12 dB = "listen-check" note, not a FAIL (loud room-noise
pause sat 18 dB under, true dead air 30+ dB under; threshold fitted on these 5 cases only).

Panel critique + premium motion spec (safe band, type floor, contrast palette, transitions by beat
relationship, 10 new panel types): `docs/research/2026-12-13-panel-motion-premium.md`.

**Panels rebuilt 2026-12-13 (all 6 types, for NEW renders):** shared `remotion/src/motion/panels/panelKit.tsx`
— `SafePanelFrame` keeps every readable element in y 288-720 / x 65-960 (before: `pixel_terminal`'s title
sat under the platform header in every shipped video, content was centred 105px too high, labels ran into
the caption); type floor ≥32px body / ≥56 titles; contrast-checked palette (`PANEL_COLOR`, caption yellow
never used in panels); `isolation: isolate` roots (glow was invisible behind opaque panel backgrounds);
Ken Burns on background layers only. Hard-coded filler lines ("analysiere Muster…", "im Fokus",
"Kommentare werden geprüft…" — identical in every video) are gone: **pass content lines from the script as
the 12th `--panel-beat` field `STATUS_LINES` (`;`-separated)**; without them panels show non-verbal
activity. `prompt_bar`: fixed slots (no re-centring jump), 32 cps, finished on frame 0 as first panel.
`strike_card`: strike sized to the word, struck word dims, `subtitle` = the correction. `object_showcase`:
lit faces + turntable instead of a 360° screensaver spin (research still says: prefer a content-specific
panel). Panel 0's text appears at HookBand exit (ambient under the band); panel text slides above the CTA
bar when it appears. `ui_screenshot` without `src` = preflight FAIL. Last panel uses its real remaining
duration. QA: `PanelGallery` composition = all 6 panels with guides in one still
(`npx remotion still PanelGallery out.png --frame=60 --public-dir=$VE_WORK/remotion-public --scale=0.5`).
Not done yet (needs more render headroom): per-relationship transitions (`@remotion/transitions` not
installed), the 10 new panel types from the research.

**Render memory (2026-12-13):** render_reel.py now passes `--offthreadvideo-cache-size-in-bytes=268435456
--offthreadvideo-video-threads=1 --disallow-parallel-encoding --x264-preset=veryfast --crf=16`
(docs/research/2026-12-13-remotion-perf-transitions.md). Measured on `_test-e2e`: swap +0 MB / disk ±0
(previous render without them: swap +2 GB, Mac free −1.9 GB). Only a 10s clip — re-measure on a full job.

## Stage 1 — Cut and polish the raw footage

Given a raw clip in `projects/<job>/raw/`, run these in order. Each is a real, working step (not
aspirational) — all use tools already installed in this repo.

### 1a. Transcribe + cut (video-use)

1. Treat `projects/<job>/raw/` as video-use's `<videos_dir>`. Follow `.claude/skills/video-use/SKILL.md`'s
   process: `transcribe.py` the clip (word-level Scribe, cached — never re-transcribe unchanged
   sources), `pack_transcripts.py` to get `takes_packed.md`.
2. Read the transcript yourself. Identify four kinds of cut candidates, following
   `CUT-SYSTEM.md`'s full ruleset (graduated silence-shrink table,
   filler-word list, retake tie-break criteria — see CLAUDE.md's "1a. Cut" section for the summary):
   - **Filler words** ("ähm", "also", "quasi", etc.) and dead air — per CUT-SYSTEM.md, silence is
     graduated-shrunk (0-0.35s untouched, 0.35-0.70s halved, 0.70-1.50s → 0.25s, `>1.50s` → 0.30s),
     **never cut all the way to zero** — a zero-gap glues sentences together and reads as a hard cut.
   - **False starts / self-corrections** — if the user re-said a sentence because they misspoke,
     keep only the corrected (later) attempt, drop the failed first one. This is exactly video-use's
     documented "verbal slips" pre-scan — look for a sentence that starts, breaks off, and restarts.
   - **Repeated ideas** — the same point made twice in different phrasing (not a misspeak, just two
     takes of the same thought). Keep only the clearer/tighter phrasing (fewest fillers, most
     complete, later take on a tie) — don't just look for literal restarts, also compare *meaning*
     across nearby sentences.
   - Never cut inside a word; snap to word boundaries; pad 30-200ms per video-use's Hard Rules.
   - **Scan every word's `end-start` duration for outliers (`>0.8s`)** before finalizing — Scribe
     sometimes bakes a long hidden hesitation into a single word's reported boundary; see CLAUDE.md's
     "Mandatory check before finalizing any EDL" note. Confirm each outlier visually before deciding
     the real cut point.
3. Build the `edl.json` keeping the clean, corrected speech only. **No subtitles, no grade in this
   EDL** — `render.py` here only produces the clean cut; grading happens as its own step below.
4. `render.py <edl.json> -o projects/<job>/raw/edit/clean.mp4` (per-segment extract → lossless
   concat → 30ms audio fades). Preview with `--preview` first if the clip is long.
4b. **Punch-in pass (standing step, added 2026-07-16)**: `pipeline/apply_punch_in.py
   projects/<job>/raw/edit/clean.mp4 --edl projects/<job>/raw/edit/edl.json -o
   projects/<job>/raw/edit/clean.mp4` — alternates a 5-10% crop/scale punch-in between consecutive
   cut segments so same-framing jump cuts read as "two cameras" instead of a jarring jump (CUT-
   SYSTEM.md section 3.2). Run this before face smoothing.
5. **Self-eval before moving on**: `timeline_view.py` on the rendered clean cut at **every** cut
   boundary, not a sample — check for visual jump/flash, audio pop, wrong content, and that no
   false-start remnant survived. Also sanity-check `total_cut_duration / raw_duration` lands in the
   15-40% range (CUT-SYSTEM.md section 6) — well outside that band usually means the cut got too
   aggressive. Fix and re-render if needed (cap 3 passes, then flag to the user).

### 1b. Face smoothing (subtle, not exaggerated)

```
python3.12 pipeline/beautify_face.py projects/<job>/raw/edit/clean.mp4 -o projects/<job>/raw/edit/beautified.mp4 --strength 0.3
```
Edge-aware skin smoothing (`smartblur`, keeps eyes/hair/outlines sharp) blended at low opacity.
Default `--strength 0.3` is deliberately conservative per the user's explicit "not too much" ask —
raise it only if asked, never default higher.

### 1c. Audio cleanup (denoise + wind + voice enhance)

```
python3.12 pipeline/enhance_audio.py projects/<job>/raw/edit/beautified.mp4 -o projects/<job>/raw/edit/enhanced.mp4
```
Chain: highpass (wind/handling rumble) → `afftdn` (FFT noise reduction, no external model needed)
→ `loudnorm` (EBU R128, consistent perceived loudness = "voice enhance"). Tune `--noise-reduction`
up if the room is noisy, down if it starts sounding underwater/artifacted.

### 1d. Color grade

Use the vendored `video-use` grade tool:
```
python3.12 .claude/skills/video-use/helpers/grade.py projects/<job>/raw/edit/enhanced.mp4 -o projects/<job>/raw/edit/graded.mp4 --preset neutral_punch
```
Default to `neutral_punch` (contrast bump + gentle S-curve, no hue shift) — professional but not
stylized, unless the user asks for a specific look (see video-use SKILL.md's color grade section
for other presets / raw filter chains).

### 1e. Upscale (optional — only if source resolution/quality is low)

If the raw footage is below ~1080p or looks soft/compressed, upscale via the Higgsfield MCP:
`upscale_video` (provider `topaz`, resolution `1080p`, since our target is 1080x1920). Skip this
if the source is already good 1080p+ — upscaling a already-sharp clip wastes credits for no gain.

### 1f. Hand off to Stage 2

**Superseded 2026-12-13** — `run_stage1.py`'s finalize step hardlinks clean.mp4 into
`$VE_WORK/remotion-public/<job>/` and `render_reel.py` renders with `--public-dir` pointing there.
Do NOT `cp` into `remotion/public/` (Mac disk) and do not symlink there (Remotion 404s on symlinks).

## Stage 2 — Build the package and render the overlay

**Default to `--layout split-screen` + `--panel-beat` + `SplitScreenReel`, not `DachReel` +
`--proof-cutaway`.** As of 2026-07-16 this is the standing default for every new job — only use
`DachReel`'s plain overlay-card style if the user explicitly asks for it. Build 8-11 `panel_beats`
with sequential coverage across the ENTIRE video (first beat at t=0, each covering to the next
beat's trigger word, beats roughly 3-8s apart), picking varied panel types
(`pixel_terminal`/`brand_card`/`strike_card`/`ui_screenshot`/`prompt_bar`/`object_showcase`) tied to
concrete words in the actual script. See CLAUDE.md's "Split-screen layout" section for the full
panel-type rundown and the M8 continuous-motion rule.

**Hard rule: every beat's timing must match what's actually being said at that moment —
never guess a `start_sec`/trigger word.** Concretely:

1. Read the word-level transcript (`takes_packed.md` / the raw Scribe JSON) to find the exact
   raw-timeline second where the relevant word/phrase is spoken.
2. Because Stage 1 cut the raw clip (removed filler/dead air), that raw second is **not** the same
   second in `clean.mp4`. Build `word_timings.json` (remapped to the cut timeline) with:
   ```
   python3.12 pipeline/build_word_timings.py --edl projects/<job>/raw/edit/edl.json \
     --transcript projects/<job>/raw/edit/transcripts/<source>.json \
     -o projects/<job>/word_timings.json
   ```
   (For the older `DachReel` overlay fields specifically — `--proof-cutaway`/`--top-inset-panel`/
   `--status-badge`/`--list-overlay-start-sec` — use `pipeline/map_timestamp.py --edl ... --raw-sec
   <raw_second>` instead, since those take a literal `start_sec`, not a trigger word.)
3. **Before choosing `--panel-beat`/`--icon-beat`/`--concept-beat`/`--media-beat` trigger words,
   check they're not a substring of an EARLIER word** — `findWordWindow()` resolves triggers via
   case-insensitive substring match, so a word like "Datei" silently collides with an earlier
   "Skill-Datei", or "beschreib" with an earlier "beschreiben". This is a recurring, easy-to-miss bug
   class (documented in project memory), not a rare edge case.
4. **Run `pipeline/verify_word_beats.py` before every render**, not just when something looks wrong:
   ```
   python3.12 pipeline/verify_word_beats.py --word-timings projects/<job>/word_timings.json \
     --package projects/<job>/package.json --field panel_beats
   ```
   It resolves every `(word, occurrence)` pair the same way Remotion does and flags anything that
   fails to resolve or resolves out of chronological order (a substring collision). Fix by picking a
   more unique word or bumping `occurrence`, then re-run — don't render until this passes clean.

Save the script to a temp `.txt`, then (example with `--panel-beat`; see CLAUDE.md/`--help` for the
full pipe-delimited field order):
```
python3.12 pipeline/package_generator.py --job <job-name> --script <script.txt> \
  --talking-head-src /public/<job>/clean.mp4 --layout split-screen \
  --word-timings projects/<job>/word_timings.json --caption-style bold-pop \
  [--hook-text "..."] [--shooting-notes "..."] \
  --panel-beat "WORD|PANEL|OCCURRENCE|TITLE|SUBTITLE|BRAND_NAME|BRAND_INITIAL|SRC|PROMPT_TEXT|OBJECT_LABEL|DARK" \
  [... repeatable, 8-11 beats spanning the full video ...]
```
Writes `projects/<job>/package.json`. Duration is auto-estimated (140 wpm German, clamped
25-40s) unless `--duration-sec` is given — but prefer passing the real Stage-1-cut duration
explicitly; `calculateMetadata` also auto-corrects from the real video file at render time.

   **Important**: any media path (`--talking-head-src`, proof-cutaway `src`, `brand_mark_src`)
   MUST start with `/public/` and the actual file must live under `remotion/public/`.
   `remotion render`'s asset server only serves files from there — a bare absolute filesystem path
   or a path missing the `/public/` prefix will 404 mid-render. `package_generator.py` prints a
   warning if you pass something else.

2. **Render** (split-screen is the default layout; this runs preflight + render on SSD + QC):
   ```
   source pipeline/ssd_env.sh && python3.12 pipeline/render_reel.py --job <job-name>
   ```
   (`--composition DachReel` only if the user explicitly asks for the overlay-card style.)

3. Proof-cutaway images: if the user has none yet, generate one with the Higgsfield MCP
   (`generate_image`) matching the shooting notes, save it under `remotion/public/<job>/`, and
   reference it the same way.

4. Without `--talking-head-src`, scene components render labeled placeholder cards instead of
   crashing — useful for mechanically checking timing/captions/chips before Stage 1 is done.

5. QC checklist before calling a video done: `docs/dach-video-kurgu-rehberi.md` section 10, plus
   video-use's own self-eval pass on the Stage 1 cut.

## Stage 3 — Thumbnail

Generate one cover image per video with the Higgsfield MCP (`generate_image`, prompt derived from
`hook_text`/topic, matching the video's tone — calm, minimal, not clickbait-loud). Save it as
`outputs/<job>.thumbnail.jpg`. This is a separate deliverable file, not part of the rendered MP4.

## Explicitly NOT part of this format

- **No background music.** The user does not want a music bed on these videos — don't add one,
  don't wire in `background-music`/`audio_mixer.py` for this format even though they exist elsewhere
  in the repo.
- **No copying real content from any reference account** (e.g. another creator's actual Instagram
  posts). A reference account is a *style/tone* reference only — calm delivery, minimal-but-present visual
  support, curiosity-gap CTAs. Never scrape, download, or closely imitate someone else's actual
  footage, cuts, or graphics; build originals that hit the same tone.

## Automatic "flawless editor" features already built

- **Filler/false-start removal** — Stage 1a, video-use: drops filler words AND keeps only the
  corrected take when the user re-said a misspoken sentence. Word-boundary-snapped, 30ms fades,
  self-eval loop.
- **Face smoothing** — Stage 1b, `beautify_face.py`, subtle by default (`--strength 0.3`).
- **Audio cleanup** — Stage 1c, `enhance_audio.py`: wind/rumble highpass + noise reduction + loudness
  normalization.
- **Color grading** — Stage 1d, video-use's `grade.py`, `neutral_punch` by default.
- **Upscaling** — Stage 1e, Higgsfield `upscale_video`, only when source quality warrants it.
- **Micro jump-cuts** — Remotion's `Body.tsx` automatically changes framing (crop/scale) every 5s
  during the body, purely digital (no extra takes needed), simulating the guide's "hafif jump-cut"
  rule on a single continuous take.
- **Captions** — sentence-synced, ≤1 keyword emphasis per line, quick slide+fade (150-200ms), German.
- **List overlay chips** — `list_overlay` field cycles short labels (e.g. "Frontend" → "Backend" →
  "Analyse") in sync with when they're mentioned (section 6 of the guide).
- **Proof cutaways** — max 2, 1.5-2.5s, placed automatically at sensible body fractions unless
  overridden.
- **Top inset panels** — `top_inset_panels` field: an extended split-screen layout (top ~38% shows
  a screenshot/diagram/logo, or a bold title-card headline if no media is given; face keeps playing
  underneath). Original styling (own font/colors), not a copy of any reference account's specific
  look — see `TopInsetPanel.tsx`.
- **Status badges** — `status_badges` field: a small rounded pill with a short label (+ optional
  icon), e.g. "oluşturuyor" — see `StatusBadge.tsx`.
- **Thumbnail** — Stage 3, one per video, Higgsfield-generated.
- **Overlay/speech alignment** — `map_timestamp.py` converts a raw-transcript second into the
  correct cut-timeline second, so every overlay lines up with what's actually being said.
- **Hook push-in** — `Hook.tsx` applies a barely-perceptible scale 1.0→1.03 over 3s (not an obvious
  zoom) so the hook doesn't feel dead, without breaking the guide's "static shot" intent.
- **Word-by-word karaoke captions, 5 presets** — `WordCaptions.tsx` + `captionStyles.ts`. Used
  automatically when `package.json` has real `word_timings` (from Scribe + `map_timestamp.py`);
  falls back to the sentence-level `CaptionTrack` otherwise. Presets: `bold-pop`, `boxed-karaoke`,
  `outline-classic`, `neon-glow`, `minimal-gray` (pick via `--caption-style`).
- **Hook framework checklist** — `docs/hook-frameworks.md`, generic public copywriting techniques
  (curiosity gap, contrarian, specific-number, mistake-callout, etc.) to write strong hooks without
  scraping or imitating any real account's actual content.
- **Concept beats (real animation)** — `concept_beats` field, `remotion/src/ConceptBeats.tsx` +
  `remotion/src/motion/concepts/`: word-synced, code-driven animated graphics (spinning gear,
  panels lighting up in sequence, a file writing itself, etc.) for abstract ideas a script mentions.
  Always real motion, never a static generated image — see CLAUDE.md's "Concept beats" section for
  the full rule and why. Position auto-alternates per beat so it never sits on the same spot (never
  parked on the speaker's eyes) — this is automatic, not something to configure per job.
- **Timed, localized CTA band** — `cta_text` field, `TopCTABar.tsx`: shown only during the CTA
  scene (a few seconds, at the end), literal text must be in the video's own language — see
  CLAUDE.md, this replaced an earlier version that was both permanently on-screen and hard-coded to
  the wrong language.

The intended user experience: drop the raw clip + the topic/script, everything above runs without
further manual editing decisions beyond what's asked in Stage 2's optional flags.

## MVP / Faz 2 / Faz 3 status (honest, against the user's checklist)

**MVP — done**: video upload → `projects/<job>/raw/`; auto captions (Scribe, word-level); **word-by-word
highlight captions, 5 presets**; silence/filler removal; auto-cut (filler-based, not beat-based — see
below); basic clip-level trim/cut (EDL ranges); hook punch-in (subtle, by design); 9:16 1080p export,
no watermark; render speed already well under the 2-3x target in every test so far.

**MVP — explicitly NOT built (by your decision)**: background music + auto-ducking (you said no music
for this format — flag me if that's changed for a different format).

**MVP — not yet real-world tested**: everything above has only run against synthetic clips, never a
real recording. Auto-reframe from 16:9 source is Faz 2 scope, not built.

**Faz 2 — partial/not built**: auto reframe (❌ — flagged as top Faz 2 priority: a public competitor
(AutoEdit AI) lists face/motion-detection reframe as a headline feature, confirming it's worth
building next), auto B-roll placement (⚠️ manual `proof_cutaways`/
`top_inset_panels` exist, no automatic B-roll *selection* yet), emoji auto-insert (❌), noise removal +
voice enhance (✅ done — `enhance_audio.py`), one-click color correction (✅ done — video-use `grade.py`
`neutral_punch`), speed ramping presets (❌), transition presets (❌ — cuts are hard cuts by design per
the guide, no crossfade/glitch library yet), template/style system (⚠️ `caption_style` + `formats/*.json`
are a start, not a full saved-style system).

**Faz 3 — not built**: text-to-edit prompting, hook/virality scoring, face beautify (✅ actually already
done, moved up from Faz 3), direct IG publish (❌ — no Instagram API integration exists or is planned),
brand kit, batch long-video→multiple-reels splitting.

## Key files

- `docs/dach-video-kurgu-rehberi.md` — the editorial bible
- `docs/hook-frameworks.md` — hook copywriting checklist
- `formats/dach-reels-talking-head.json` — machine-readable summary of the same rules
- `pipeline/package_generator.py` — script+topic (+ optional media paths) → `package.json`
- `pipeline/beautify_face.py` — Stage 1b, subtle skin smoothing, masked to a centered oval (not global)
- `pipeline/enhance_audio.py` — Stage 1c, wind/noise/loudness cleanup, two-pass loudnorm
- `pipeline/map_timestamp.py` — raw-transcript second → cut-timeline second, for overlay alignment
- `remotion/src/WordCaptions.tsx` + `captionStyles.ts` — word-by-word karaoke captions, 5 presets
- `remotion/src/DachReel.tsx` — root composition, timing math in `remotion/src/timing.ts`
- `remotion/src/{Hook,Body,Bridge,CTA,ContinuousFootage,ProofCutaway,CaptionTrack,ListChip,BrandMark,TopInsetPanel,StatusBadge}.tsx`
- `.claude/skills/video-use/` — Stage 1a/1d cutting + grading engine (transcribe/pack/render/grade/timeline_view)


## Logos + auto images (2026-12-14, owner decision — new jobs only)

> **Superseded 2026-12-17 for pictures:** generated images are OFF (see "Third owner round" at the end). Logos stay.

- **Logos:** `plan_beats.py apply` -> `attach_logos()`: brand_card + brand in `brand_logos.BRANDS` + spoken as whole
  tokens + vendored CC0 icon -> `src=/public/logos/<slug>.svg` (coloured copy written into the SSD public dir).
  Brief lists "Brands spoken" so the planner uses them. Validator: strike_card never has src; brand_card src only
  /public/logos/. Not in Simple Icons (fallback to initial tile): LinkedIn, OpenAI/ChatGPT, Canva, Slack, Microsoft,
  Amazon, Midjourney. Android left out (CC-BY, not CC0). Profile switch: `logos.enabled`.
- **Auto images:** ui_screenshot `image_prompt` (+ `title` fallback), max 3 per video; generated only after the plan
  validates, then re-validated. Cost checked with `higgsfield generate cost` before every create; cap in profile
  `auto_images`. OCR (macOS Vision) must report no legible text, one retry with a harder negative, else fallback.
- **Tested** on `_test-logos-img` (copy of the oos job): Meta logo rendered on panel 0, unspoken "Instagram" ->
  generic tile, one generated billboard image (2 credits) rendered with contain + blurred backdrop, QC pass,
  M8 PASS. Re-apply = cache hit, 0 credits.
- **Planner-chosen run** (`auto_plan.py` on the same job): valid on attempt 1; the model picked a Meta brand_card
  and 2 topical image_prompts (coins draining into a funnel = "teurer CPA"; reply bubbles -> checkmark seal =
  "Ad Angle bewiesen"). Without VE_FORCE_GEN both fell back to pixel_terminal at 0 credits; with it: 2 images,
  OCR clean, 4 credits, video total 6/10. Render QC pass + M8 PASS.
- Fixes from review: cap is per VIDEO (seeded from the ledger, re-plans can't reset it); brand_card src is always
  cleared before logo attach (planner can't smuggle a logo); hyphen compounds keep the brand only with a partner
  word (Meta-Ads yes, Meta-Tags/Meta-Beschreibung/Google-Suche no); missing OCR binary blocks spending.
- UIScreenshotPanel stills: no upward pan any more (cut the subject's top); contained in a box from y=150 with a
  centred 1.00->1.06 push-in. Videos unchanged.
- Cost: ~2 credits per test image. OCR catches legible text, not wordless
  logo-like glyphs — that still needs an eye on the first real jobs.

## Owner feedback night (2026-12-16/17): what changed, and where

Checklist with evidence: `docs/OWNER-FEEDBACK-2026-12-16.md`. Everything below is automatic in `make_reel.py --auto`.

- **Cut** (`cut_planner.py`): joins inside a sentence 0.17 s at a comma, 0.11 s otherwise (`inner_gap`); a half sentence after a full stop that
  the recogniser set at a reading pause counts as the same sentence (`goes_on`; "denn/ohne/statt" only with "dass"/"zu"). `recording_notes.py` lists
  sentences read in two halves (HALVES): cutting can't repair the intonation.
- **Picture** (`compose_cut.py`): clean.mp4 keeps 2560 px height, so close shots are sharp; `--light` 0.9 (colour cast from neutral surfaces, soft light on
  the face, background a little darker; never the shape of the face). HDR: the face is searched in the converted picture.
- **AAC:** always `-aac_tns 0`. ffmpeg's TNS put peaks into the voice that are not in the source (video6: -0.7 dBTP, the run stopped).
- **Camera** (`scenes.py` `frames_of/shots/camera`, `MixedReel.tsx`): three shot sizes measured per clip, changes only at sentence starts, slow push,
  the hair never leaves the picture.
- **Hook behind the head** (`person_layer.py`, MODNet Apache-2.0 in `$VE_WORK/vendor/modnet/`): only with room above the head, a solo opening of >= 2 s and
  a hook text; otherwise the text stands in front. Every letter must stay readable (`DEPTH` -32 in `HookBand.tsx`; at 26 and at 4 "ohne" read as "obne").
- **Mood** (plan key `mood`): clean, cinema, drive; changes light, edges, camera and shot snaps. The planner picks it from what is said.
- **Websites** (`brand_sites.py`): the real public page of a tool, at the word that names it, never in the first scene. New page: table SITES (has an icon in
  the logo library) or OWN (address, name, how it is said). Look at the picture in `$VE_WORK/cache/sites/` once before it is used.
- **Against the template look** (validator): no box type twice, no label that was already on screen or only repeats the caption, at most one label per
  50 s, big word exactly as spoken, the last list line readable for >= 1.1 s. `visual_review.py` has the finding kind `template`.
- **Rhythm:** no two graphics in a row, speaker alone at most 10 s (natural 12, showcase 7).
- **Captions never turn a meaning around** (`flips_meaning`): dein/kein stays as spoken and is reported as a possible slip.
- **Privacy:** the reviewer looks at three large frames and WARNS; nothing is blurred without the owner's word.
- **Film/series clips:** not downloaded (copyright, and the project's rule about other people's footage).
- Lesson: measuring a camera move with feature points locks onto static text; mask the text or look at the frames.
- **Split only for what fills it** (`scenes.fills_split`): own recording, chart, 3+ steps, list. "Not this but that" (`strike_card`) and one short prompt
  (`prompt_bar`) are small cards (`CompactCards.tsx`); the card shows the new side only when its word is spoken (`answer_at`).
- **Captions:** a negation never ends a line ("nicht | gekauft" said the opposite), a comma ends it; drive = karaoke, cinema = quiet.
- **Named brand:** if its site exists in `$VE_WORK/remotion-public/sites` and it is named after 3.5 s, one page or logo is required.

## Second owner round (2026-12-17): rich material, calm camera

Owner: too little added, all the same kind; bring back the Claude screen that types what is said; far too much zooming.
- **Working screens** (`remotion/src/motion/AppScenes.tsx`, types in `plan_beats.APP_PANELS`): `claude_window`, `workflow`, `chat` (`"> "` = sent by the creator),
  `file`, `code_scan`, `app_build`, `calendar`, `ad_post`, `people`. Full or split, `claude_window` also as a card. Never in panel 0, never under the CTA bar.
  QA still: composition in `AppSceneGallery.tsx`. A quoted CTA keyword is typed into a comment field under the CTA bar.
- **Amount** (`formats/styles.json` `least`, `scenes.py`): minimum number of graphics per style, at least 60 % must SHOW something (not a text card), no two panels with the same lines.
- **Camera** (`scenes.shots`): size changes only behind an insert or on a real cut at a sentence start, at least `SHOT_HOLD` s apart; `close` once, at the peak.
  Measured on five videos: 13-16 changes before, 2-4 now. Don't bring back drift, push-ins or keyword zooms.
- Numbers and what was still corrected by hand: `docs/OWNER-FEEDBACK-2026-12-16.md`, second part.

## Market round (2026-12-17): `docs/research/2026-12-17-market-edit-practice.md`

- **Opening:** the thing named in the first sentence is SHOWN at its word, best at 2-3.2 s (`scenes.HOOK_MIN` 2.0). Refused: a `label` as first graphic, a big
  `claude_window` without `status_lines`. If nothing is named, the speaker stays alone; no filler. Not proven to bring views.
- **Head jumps at cuts** are measured (`pipeline/match_cuts.py`, `jump` in `edl_render.json`, px of 1080) and told to the planner; `scenes.shots` spends its size changes there.
  Sliding cuts to a better fitting frame was tried and does nothing (no room in the pauses). Even a free search within 3 frames leaves 16-31 px; don't invent in-between frames.
- **Sound in mixed edits** (`MixedSfx` in `SfxTrack.tsx`, wavs from `pipeline/make_ui_sounds.py`): typing, sending, the one huge word; at most four moments, no whoosh on changes.
  Off (`"sfx": false`) until the owner has heard the sample and says yes.
- No push-in under the hook text any more: it snapped back when the text left. A sound needs energy above 250 Hz or a phone does not play it (the first hit had none).
- After any change of the opening look whether the hook text still stands BEHIND the head: the old 3.3 s limit switched it off silently.

## Third owner round (2026-12-17): no generated pictures, skin `studio`

Owner: the generated 3D pictures are "very bad, artificial"; the real Meta logo was liked; the transitions, entrances and animation quality of
the creators they sent are far above ours.

- **Generated pictures are off.** `profiles/default.json` `auto_images.enabled` = false, `gen_images.planner_note` then says nothing, and
  `plan_beats`/`scenes` refuse `image_prompt` and `/gen/` sources for new plans. Plans of finished videos still render. Overrides the
  "Logos + auto images" section above (logos stay).
- **Skin `studio`** (`remotion/src/motion/Studio.tsx`; `skin` in the plan): dark stage with two soft lights, glass, thin next to heavy type,
  every element arrives out of focus, a full scene leaves towards the viewer out of focus. Hook text, captions and the split edge follow the skin
  (`HookBand`, `SeamCaption`, `MixedReel`). Preview: composition `StudioGallery`.
- **`trend`**: line of light up or down. A curve is a claim: new plans are refused unless a rise or fall is spoken there (`scenes.MOVES`). No axis, no values.
- **`reveal`**: 2-4 points stand hidden and open at their word (`line_words` required).
- **Waiting for the owner's yes:** skin `studio`, `trend` and `reveal` are not offered to the planner (`scenes.WAITING_SKINS/WAITING_PANELS`); by hand they work. Empty both after the yes.
- **Camera** (`scenes.shots`): no size change if a card forces another one right after it; none directly before the CTA.
- **Not built:** flying into a real screenshot with a marker on the number. It needs the owner's own recordings (Ads Manager, n8n).
- **Not seen:** the near-black Instagram Reels in motion. Their movement was inferred from 12 stills plus three public YouTube Shorts in an older style.
