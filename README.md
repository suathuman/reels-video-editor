# reel-editor

**Automatic editor for talking-head Reels / Shorts: raw phone clip in, finished 9:16 video out.**

You record yourself talking. `reel-editor` transcribes the clip word by word, cuts filler words,
dead air and false starts, cleans and levels the voice, grades the colour, then renders the final
video with burned-in word-synced captions and animated graphics that appear exactly when the matching
word is spoken. Every step is checked by an automatic quality gate before the video is called done.

Built for German-language (DACH) Instagram Reels and YouTube Shorts, but the cutting and rendering
engine is language-agnostic.

> **Türkçe özet:** Kameraya konuşarak çektiğin ham videoyu alır; kelime kelime yazıya döker, "ähm"
> gibi dolgu kelimeleri, boşlukları ve yanlış başlangıçları keser, sesi temizler, rengi düzeltir ve
> konuşmayla senkron altyazı + animasyonlu grafiklerle 1080×1920 hazır Reels videosu üretir. Her adımın
> sonunda otomatik kalite kontrolleri çalışır.

---

## What it does

| Stage | What happens | Main code |
|---|---|---|
| **1. Cut** | Word-level transcription (ElevenLabs Scribe, or local `faster-whisper`), filler/silence/retake detection, voice-activity check for hidden pauses, one single frame-exact encode | `pipeline/run_stage1.py`, `cut_planner.py`, `compose_cut.py`, `verify_cut.py` |
| **1b. Clean-up** | Voice chain (high-pass → denoise → de-esser → compressor → EQ → limiter → two-pass loudnorm to −14 LUFS), light face smoothing, colour grade, optional room-tone bed | `enhance_audio.py`, `beautify_face.py`, `add_room_tone.py` |
| **2. Plan** | Picks the hook, places graphics on the words they illustrate, chooses layouts (speaker only / small card / side / full-screen / split) | `auto_plan.py`, `plan_beats.py`, `hook_lab.py`, `scenes.py` |
| **3. Render** | React/Remotion compositions: karaoke captions, panels, transitions, CTA timed to the spoken CTA | `remotion/src/`, `pipeline/render_reel.py` |
| **4. QC + export** | 1080×1920 / 30 fps / H.264 High / BT.709 / `+faststart`; loudness, true-peak, freeze-frame, black-frame, A/V sync (>40 ms fails) and "never static" motion checks | `qc_export.py`, `verify_sync.py`, `verify_motion_m8.py`, `visual_review.py` |

One command runs everything and stops only where a human (or LLM) judgment is needed:

```bash
python3.12 pipeline/make_reel.py --job my-video --raw /path/to/clip.MOV   # runs to the first stop
python3.12 pipeline/make_reel.py --job my-video --accept-cut              # cut reviewed -> finish stage 1
python3.12 pipeline/make_reel.py --job my-video                           # plan present -> render
python3.12 pipeline/make_reel.py --job my-video --raw clip.MOV --auto     # fully automatic
```

Every call writes `projects/<job>/result.json` with the state (`needs_cut_review`, `needs_plan`,
`needs_review`, `done`, `failed`) and the next action. Exit code: `0` done, `10` waiting, `1` failed.
`pipeline/batch_queue.py run` works through a folder of clips unattended.

## Editing rules, written down

The pipeline is the code form of a set of plain-language editing methods. They're worth reading on
their own:

- [`CUT-SYSTEM.md`](CUT-SYSTEM.md): the "invisible hand" cut. Graduated silence shrinking (never to
  zero), filler-word list, retake tie-breaks, punch-in alternation, rhythm ceiling.
- [`HOOK-SYSTEM.md`](HOOK-SYSTEM.md): a hook-scoring rubric, six hook formulas, first-frame-as-cover.
- [`SCRIPT-SYSTEM.md`](SCRIPT-SYSTEM.md): four-act script structure, sentence rules, CTA system.
- [`AUDIO-SYSTEM.md`](AUDIO-SYSTEM.md): the full voice chain and loudness targets.
- [`QC-EXPORT.md`](QC-EXPORT.md): the export spec and automated QC.
- [`docs/ANIMATION-SYSTEM.md`](docs/ANIMATION-SYSTEM.md) and [`docs/ADVANCED-MOTION-TECHNIQUES.md`](docs/ADVANCED-MOTION-TECHNIQUES.md): motion timing, easing and continuous-motion rules.
- [`CLAUDE.md`](CLAUDE.md): the detailed engineering log (decisions, gotchas, bugs that really happened).

## Repository layout

```
pipeline/      Python: cutting, audio, planning, rendering orchestration, verification gates
remotion/      TypeScript/React (Remotion 4): reel compositions, captions, motion-graphics library
formats/       Format variants (dach-reels-talking-head, short-explainer, long-form-youtube, ...)
presets/       Locked caption/style presets
profiles/      Per-creator defaults (handle, style, limits)
tests/         Regression tests for bugs that actually happened (70 tests, no network)
docs/          Editorial guide, motion specs, research notes
.claude/skills Claude Code skills that drive the 7-step pipeline (dach-reels, intake, export, ...)
```

## Requirements

- macOS or Linux, **Python 3.12**, **Node.js 20+**, **ffmpeg/ffprobe** (ffmpeg 8.x tested)
- An external work drive is recommended. Renders are disk-heavy, and all temp files, caches and
  renders go to `$VE_WORK` (default `~/reel-editor-work`).
- Optional:
  - an **ElevenLabs** API key for Scribe transcription (local `faster-whisper` works without one)
  - **Claude Code** (`claude` CLI) for the automatic plan step

## Setup

```bash
git clone https://github.com/suathuman/reels-video-editor.git && cd reels-video-editor

# 1. Third-party skills are NOT vendored in this repo; install them from upstream:
git clone https://github.com/browser-use/video-use .claude/skills/video-use   # transcription / grading helpers
npx skills add heygen-com/hyperframes --full-depth   # optional, HyperFrames-based formats

# 2. Python environment (the pipeline expects it inside the video-use skill)
python3.12 -m venv .claude/skills/video-use/.venv
.claude/skills/video-use/.venv/bin/pip install -e .claude/skills/video-use -r requirements.txt
echo "ELEVENLABS_API_KEY=..." > .claude/skills/video-use/.env   # optional, never commit

# 3. Models (not redistributed here)
mkdir -p pipeline/models
curl -L -o pipeline/models/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
# RNNoise model for ffmpeg's arnndn (sh.rnnn) from https://github.com/GregorR/rnnoise-models

# 4. Remotion
cd remotion && npm ci && npm run lint && cd ..

# 5. Work area + tests
export VE_WORK=~/reel-editor-work && mkdir -p "$VE_WORK"
source pipeline/ssd_env.sh
$VE_PY -m unittest discover -s tests
```

Real brand logos for `brand_card` panels come from [Simple Icons](https://simpleicons.org) (CC0),
vendored once into `$VE_WORK/vendor/simple-icons`; without them a generic tile is shown.

Preview the compositions with `cd remotion && npm run dev` (Remotion Studio).

## Status

This is a working personal production tool, not a polished product:

- Built and tuned on one creator's German talking-head footage. Other languages and setups should
  work but are less tested.
- The two judgment steps (cut review, beat plan) are deliberate stop points. `--auto` hands them to
  Claude Code and a visual-review pass, and a person should still watch the result.
- Some helpers are macOS-specific (`ocr_text.swift` uses Apple Vision).

## Content policy

The motion and caption design here is original. The project never copies another creator's footage,
graphics or post designs. Reference material may teach a *technique* (timing, easing, layout
structure), never content. Please keep it that way in forks.

## License

[MIT](LICENSE) for the code in this repository. Fonts in `remotion/public/fonts/` are under the SIL
Open Font License (licence files alongside). Remotion itself has its own
[license terms](https://www.remotion.dev/license): free for individuals and small teams, while larger
companies need a company license.
