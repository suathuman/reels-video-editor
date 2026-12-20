# Video-Editör — tooling research (2026-12-13)

Read-only research. Nothing installed. Facts below were checked against GitHub API, PyPI JSON, npm registry,
HF model API, and tarball contents unless marked "(unverified)".

Local baseline checked: ffmpeg 8.1.2 **already has `arnndn`** (options `m`/`model`, `mix` -1..1); Remotion
pinned at **4.0.489** (latest on npm: 4.0.549); venv 797 MB with faster-whisper 1.2.1, mediapipe 0.10.35,
onnxruntime 1.27.0, and `faster_whisper/assets/silero_vad_v6.onnx` (1.2 MB) present; **no torch** in venv;
free disk 4.2 GB; `remotion/node_modules` 853 MB.

---

## TOP 5 (ranked by quality gain per MB / effort)

| # | What | Install cost | Why |
|---|---|---|---|
| 1 | **ffmpeg `arnndn` + `sh.rnnn` (somnolent-hogwash)** | 0.3 MB file, zero deps | Already compiled into your ffmpeg. Drop-in replacement/companion for `afftdn` in `enhance_audio.py`. |
| 2 | **Silero VAD (already bundled) + RMS snap** for word-end clamping; **ElevenLabs Forced Alignment API** as cross-check | 0 MB (both already available) | Fixes exactly the "Jetzt = 11.6 s" class of bug without torch/wav2vec2. |
| 3 | **DeepFilterNet3 `deep-filter` Rust binary** | 26 MB single binary, no Python | Biggest quality jump over afftdn/RNNoise for room noise; no torch. |
| 4 | **@remotion/transitions + @remotion/shapes/paths + @remotion/noise + @remotion/layout-utils @4.0.489** | ~0.8 MB unpacked total | Pinned to installed version; fade/slide/wipe + shader transitions, evolvePath line draws, fitText for captions. |
| 5 | **Update local Remotion skills** (`npx skills add remotion-dev/skills` from project root) | few KB | Local `remotion-best-practices` is a single `version: "1.0"` skill with 29 rule files; upstream README now lists 14 skills (markup, render, captions, upgrade, docs…). (Couldn't diff rule files directly — upstream layout changed; inferred from README.) |

Exact commands (do NOT run until disk/approval):

```bash
# 1. RNNoise model (≈290 KB)
mkdir -p pipeline/models && curl -L -o pipeline/models/sh.rnnn \
  https://raw.githubusercontent.com/GregorR/rnnoise-models/master/somnolent-hogwash-2018-09-01/sh.rnnn   # default branch = master (verified)
# use in chain:  highpass=f=80,arnndn=m=pipeline/models/sh.rnnn:mix=0.85,deesser,...
#   (mix<1 blends some dry signal back -> less "underwater" artifacting; A/B 0.7–1.0)

# 3. DeepFilterNet3 binary (26 MB, aarch64 macOS, includes DFN3 model)
mkdir -p pipeline/bin && echo 'pipeline/bin/' >> .gitignore   # binaries must not enter git (DISK-DISCIPLINE)
curl -L -o pipeline/bin/deep-filter \
  https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-aarch64-apple-darwin
chmod +x pipeline/bin/deep-filter && xattr -d com.apple.quarantine pipeline/bin/deep-filter   # unsigned binary
ffmpeg -i in.wav -ar 48000 -ac 1 in48.wav          # binary only accepts 48 kHz WAV
pipeline/bin/deep-filter -D --atten-lim-db 18 -o out/ in48.wav   # -D = compensate delay (keeps A/V sync!)

# 4. Remotion packages pinned to the installed version (no '^', must equal 4.0.489)
cd remotion && npm i --save-exact @remotion/transitions@4.0.489 @remotion/shapes@4.0.489 \
  @remotion/paths@4.0.489 @remotion/noise@4.0.489 @remotion/layout-utils@4.0.489

# 5. Official Remotion agent skills. Run from the PROJECT ROOT, not remotion/: `npx remotion skills add` (exists at 4.0.489)
#    just shells out to `npx skills@1.2.0 add remotion-dev/skills` in the current dir, so in remotion/ it would land in the wrong place.
#    Copy .claude/skills/remotion-best-practices aside first (never-lose-a-file rule).
npx skills add remotion-dev/skills
```

---

## 1. Local speech enhancement (better than afftdn)

| Candidate | URL | License | Size / deps | Apple Silicon | Maturity | Verdict |
|---|---|---|---|---|---|---|
| **ffmpeg `arnndn` + GregorR model** | github.com/GregorR/rnnoise-models | Models declared non-copyrightable (README); rnnoise itself BSD-3 | 0.29 MB `.rnnn`, zero deps | Yes (filter already in your ffmpeg 8.1.2) | Models from 2018, frozen but stable; ★389 | **Do first.** Cheapest real step up from afftdn on non-stationary noise. |
| **DeepFilterNet3 (`deep-filter` binary)** | github.com/Rikorose/DeepFilterNet | MIT OR Apache-2.0 (code + weights, per README updated 2026-11) | 26 MB static binary (`deep-filter-0.5.6-aarch64-apple-darwin`), DFN3 model embedded — verified in `libDF/Cargo.toml@v0.5.6` (`default = ["default-model",…]`, `default-model = [] # Include default DFN3 model`); the README help text "Defaults to DeepFilterNet2" is stale | Yes, native arm64 binary | ★5.2k; last release v0.5.6 (2023-08), last code commits 2024-10, license commit 2026-11 → stable, slow-moving | **Best quality/MB.** Full-band 48 kHz; `--atten-lim-db` lets you limit suppression (avoid over-processing). Only 48 kHz WAV input. |
| DeepFilterNet Python (`pip install deepfilternet`) | PyPI deepfilternet 0.5.6 | same | Needs torch (~132 MB wheel, ~400 MB+ installed) + `DeepFilterLib` which has **no cp312 wheel** (only cp38–cp311 on PyPI) → would need a Rust build on 3.12 | Painful | Same | **Avoid** — use the binary instead. |
| Resemble Enhance | github.com/resemble-ai/resemble-enhance | MIT | Pins `torch==2.1.1`, `deepspeed==0.12.4`, `gradio==4.8.0`, `numpy==1.26.2`…; multi-GB; latest PyPI 0.0.1 | Poor (deepspeed on macOS, old torch pins vs py3.12) | ★2.5k, last push 2024-12 | **Skip.** Heavy, stale pins, and its "enhancer" (generative bandwidth extension) can change voice timbre — risky for a talking head. |
| ClearerVoice-Studio (Alibaba) | github.com/modelscope/ClearerVoice-Studio | Apache-2.0 | torch + models, GB-scale | CPU possible, slow | ★4.7k, last push 2025-08 | Skip on this disk. |
| facebookresearch/denoiser | github.com/facebookresearch/denoiser | archived | torch | — | **Archived 2023** | Junk for new work. |

**RNNoise model choice (from the repo's own README table — rows = expected noise, cols = expected signal):**

| noise \ signal | General | Voice (speech + laughs etc.) | Speech |
|---|---|---|---|
| General | marathon-prescription (`mp`) | leavened-quisling (`lq`) | "orig" (original rnnoise model; not shipped as a file in this repo) |
| Recording | conjoined-burgers (`cb`) | **beguiling-drafter (`bd`)** | **somnolent-hogwash (`sh`)** |

For a voice-in-room recording: **`sh.rnnn`** (recording noise, pure speech). If the speaker laughs/makes
non-speech sounds you want preserved (CUT-SYSTEM.md §2.5 says never cut those), use **`bd.rnnn`** instead.
Note: arnndn uses the old rnnoise-nu `.rnnn` format; the newer xiph/rnnoise 0.2 weights are not drop-in
for this filter (unverified — don't assume compatibility).

**Placement:** denoise must run **before** `acompressor`/EQ (compression raises the noise floor first otherwise).
Run either arnndn *or* deep-filter, not both stacked, and keep afftdn off (or very light, `nr=6`) when using
them — stacking denoisers is the classic source of "watery" speech. A/B on one real job's raw cut.

**Bottom line:** biggest jump for least size = **deep-filter binary (26 MB)**; zero-cost first step = **arnndn+sh.rnnn**.

---

## 2. Remotion first-party packages (must equal installed 4.0.489)

All verified present on npm at exactly 4.0.489 (sizes = npm `dist.unpackedSize`; exports below read from the 4.0.489 tarballs' `index.d.ts`, except animation-utils which is from its npm description):

| Package | Size | What it gives you (verified from 4.0.489 tarball exports) | Verdict |
|---|---|---|---|
| `@remotion/transitions` | 339 KB (+paths, shapes) | `TransitionSeries`, `linearTiming`, `springTiming`, `useTransitionProgress`. Presentations: `fade, slide, wipe, flip, clockWipe, iris, none, swap, zoomInOut, bookFlip` (plain CSS) + shader ones `crossZoom, crosswarp, dissolve, dreamyZoom, filmBurn, linearBlur, ripple, zoomBlur` (WebGL2 via `makeHtmlInCanvasPresentation`). | **Add.** Replaces hand-rolled `PanelSequencer` crossfade with something more varied. Shader transitions need `--gl=angle` (docs) and HTML-in-canvas (supported for local render since 4.0.455). Note: `springTiming` conflicts with the project's "no spring for flat cards" rule — use `linearTiming` + your measured bezier. |
| `@remotion/paths` | 290 KB | `evolvePath`, `getLength`, `getPointAtLength`, `getTangentAtLength`, `interpolatePath`, `cutPath`, `getBoundingBox`… | **Add** (dep of transitions anyway). Clean way to do strike-line / connector draw-ons. |
| `@remotion/shapes` | 148 KB | `<Arrow>`, `<Callout>`, `<Circle>`, `<Ellipse>`, `<Heart>`, `<Pie>`, `<Polygon>`, `<Rect>`, `<Spark>`, `<Star>`, `<Triangle>` + `make*()` path generators | Add (dep of transitions). |
| `@remotion/noise` | 6 KB (+simplex-noise) | `noise2D/3D/4D(seed,…)` | **Add** — real simplex noise; can replace the custom `hashNoise` for organic idle drift. |
| `@remotion/layout-utils` | 24 KB | `measureText`, `fitText`, `fitTextOnNLines`, `fillTextBox` | **Add** — auto-fit caption/panel titles so long German compounds never overflow. |
| `@remotion/animation-utils` | 72 KB | `interpolateStyles`, `makeTransform` helpers | Optional nicety. |
| `@remotion/motion-blur` | 12 KB | **At 4.0.489 only `<CameraMotionBlur>` and `<Trail>`** (both marked "not recommended" in current docs). The recommended `<HtmlInCanvasMotionBlur>` first appears between **4.0.520 and 4.0.530** (verified: absent in 4.0.520 tarball, present in 4.0.530). | **Hold** unless you upgrade Remotion to ≥4.0.530 (latest 4.0.549). Existing `velocityBlurPx` covers the need. |
| `@remotion/light-leaks` | 22 KB | Exists at 4.0.489: `<LightLeak seed hueShift>` + `lightLeak()` effect. Current docs moved it to `@remotion/effects/light-leak` (v4.0.500+), WebGL2/WebGPU. | Optional — a tasteful accent for hook→body bridges; WebGL, test render first. |
| `@remotion/captions` | 13 KB | `createTikTokStyleCaptions`, `parseSrt`, `serializeSrt`, `Caption` type | Not needed — you already have WordCaptions/SeamCaption. |

Remotion license reminder (from memory, not re-verified today): free for individuals/small companies; company license otherwise — see remotion.dev/license.

---

## 3. Forced alignment / word-boundary precision (German)

The concrete bug (Scribe stretching a word's `end` across a following pause) is a **pause-detection** problem,
not a phoneme-alignment problem. That shapes the ranking:

| Candidate | URL | License | Size | CPU Mac | Maturity | Verdict |
|---|---|---|---|---|---|---|
| **Silero VAD v6 (already bundled in faster-whisper)** + ffmpeg RMS | github.com/snakers4/silero-vad | MIT | 0 MB extra (1.2 MB onnx already on disk; onnxruntime installed) | Yes, very fast | ★10.9k, PyPI 6.3 released 2026-11-23 | **Use this.** See below. |
| **ElevenLabs Forced Alignment API** | elevenlabs.io/docs/capabilities/forced-alignment | commercial API (key already in `.env`) | 0 MB | n/a (cloud) | Official | **Use as cross-check.** `POST /v1/forced-alignment`, multipart `file` + `text` → `words[{text,start,end,loss}]` + `characters[]`. German supported (29 languages); billed at the Speech-to-Text rate; limits 3 GB / 10 h / 675k chars; plain-text input, no diarization. Re-align the corrected transcript against raw audio; high `loss` flags suspect words. No published accuracy figure. |
| ctc-forced-aligner (MahmoudAshraf97, GitHub) | github.com/MahmoudAshraf97/ctc-forced-aligner | BSD-2 code; **default model `mms-300m-1130-forced-aligner` is CC-BY-NC-4.0** | installed from git; uses torch (macOS arm64 cp312 wheel 132 MB; installed size larger, unmeasured) + transformers + 1.2 GB model (Apache-2.0 German alternative `jonatasgrosman/wav2vec2-large-xlsr-53-german` also 1.2 GB) | Yes (CPU) | ★583, pushed today | Best precision, but **~1.5 GB+ — tight/unsafe on 4 GB free**, default model non-commercial. Revisit after freeing disk. |
| `pip install ctc-forced-aligner` (PyPI 1.0.2) — **a different package**: Deskpai's ONNX fork | github.com/deskpai/ctc_forced_aligner | code BSD + **DOSL-1.0** for Deskpai modifications; default ONNX weights CC-BY-NC | onnxruntime-only base install (no torch); offers `VOXPOPULI_ASR_BASE_10K_DE` (German; HF original 360 MB, CC-BY-NC) and smaller English wav2vec2 models | Yes (CPU) | ★11, last PyPI release 2025-02 | Name-squat-ish confusion with the real repo; low adoption, unusual license, German model non-commercial. **Avoid** unless licensing is acceptable. |
| WhisperX | github.com/m-bain/whisperX | BSD-2 | `torch~=2.8`, pyannote-audio ≥4, transformers, torchvision + 1.2 GB German wav2vec2 → multi-GB | CPU works, slow | ★26.8k, active (3.8.6, 2026-05) | **Too heavy here**; also duplicates Scribe. |
| stable-ts | github.com/jianfch/stable-ts | MIT | torch + openai-whisper | — | **Repo archived** (last release 2.19.1, 2025-08) | **Avoid** — archived. |

**Is Silero VAD alone sufficient?** For *this* bug, mostly yes; for true word boundaries, no.
- Silero scores 512-sample (32 ms @16 kHz) frames → ~32 ms resolution. It reliably finds non-speech gaps
  ≥~100–250 ms, which is exactly the hidden-pause case (0.8 s – 12 s outliers). Algorithm: for every Scribe
  word, if VAD shows a non-speech run ≥200 ms inside `[start,end]`, clamp `end` to the VAD speech offset
  (+ the CUT-SYSTEM 0.20 s tail protection), then refine ±40 ms with a 10 ms-hop RMS envelope
  (ffmpeg `astats`/numpy) to find the actual energy drop.
- It cannot separate two adjacent words with no pause, mis-handles breathy/trailing German fricatives
  ("-sch", "-st" endings get partly classed as non-speech → can clip tails; hence the tail pad), and gives
  no confidence per word. ElevenLabs forced-alignment (or ctc-forced-aligner later) covers those cases.
- Existing faster-whisper already exposes `vad_filter`/`get_speech_timestamps` via
  `faster_whisper.vad` — no new install needed.

---

## 4. MCP servers / Claude Code skills / plugins for video editing

| Candidate | URL | License | Stars / activity | Verdict |
|---|---|---|---|---|
| **remotion-dev/skills** (official) | github.com/remotion-dev/skills | (none declared) | ★9.3k, pushed 2026-12-07 | **Legit, use.** 14 skills now (`remotion-best-practices, -markup, -render, -captions, -create, -docs, -elements, -interactivity, -license, -maps, -multimedia, -saas, -studio, -upgrade`). Install: `npx remotion skills add`. Your local copy is the old single-skill v1.0. |
| Remotion MCP | remotion.dev/docs/agents/mcp | — | official | **Not useful for editing.** Two distinct things: (a) npm `@remotion/mcp` (last 4.0.539) — its README says "The Remotion MCP server shut down on October 26, 2026. Use Remotion Agent Skills and /remotion-docs instead"; (b) the current docs page describes a hosted `https://remotion.dev/mcp` that only manages licenses/teams/billing (buy_license, invite_team_member…). Neither edits video. |
| davinci-resolve-mcp | github.com/samuelgursky/davinci-resolve-mcp | MIT | ★4.75k, pushed today | Legit and very active, **but needs DaVinci Resolve Studio (paid)** for external scripting; free-edition bridge is flaky (README: free 21.1 moved Python scripting to Studio). Only relevant if Resolve Studio is ever adopted; large install. |
| Kinocut (formerly mcp-video, KyaniteLabs) | github.com/KyaniteLabs/kinocut | Apache-2.0 | ★307, pushed today | Most-starred maintained ffmpeg/Remotion MCP; duplicates what your `pipeline/*.py` + Bash already do. Low value. |
| video-creator/ffmpeg-mcp, egoist/ffmpeg-mcp, kevinwatt/ffmpeg-mcp-lite | GitHub | MIT / none / MIT | ★159 (2026-05), ★122 (2025-03, no license), ★29 (2026-05) | Thin ffmpeg wrappers; no advantage over Bash. Skip. |
| misbahsy/video-audio-mcp | github.com/misbahsy/video-audio-mcp | MIT | ★91, last push 2025-05 | Stale — skip. |
| Kush36Agrawal/Video_Editor_MCP | github.com/Kush36Agrawal/Video_Editor_MCP | none | ★54, last push 2025-01 | **Junk** (stale, unlicensed). |
| connerohnesorge/vfx-mcp, yubraaj11/ffmpeg-mcp (maintained, pushed 2026-11, but ★12), dubnium0/ffmpeg-mcp, video-dev/ffmpeg-mcp-comp | — | MIT/none | ★5–24 | **Toy-scale** ("exploration only" for ffmpeg-mcp-comp). |

Coverage note: MCP survey = one web search + `gh search repos "ffmpeg mcp"` top-10 by stars; not exhaustive.

General point: an ffmpeg MCP adds nothing over Claude Code's Bash + your own scripts; it mostly adds an
untrusted-code surface. The one worthwhile item here is refreshing the official Remotion skills.

---

## 5. Auto-reframe 16:9 → 9:16

Low priority for this project (assumption: the DJI talking-head footage is already shot 9:16, as the existing pipeline crops for 1080x1920), but options:

| Candidate | URL | License | Deps | Verdict |
|---|---|---|---|---|
| **DIY on installed MediaPipe** (`FaceDetector` blaze_face_short_range.tflite ~0.2 MB, or FaceLandmarker already in `pipeline/models/`) + One-Euro/Savitzky-Golay smoothing + ffmpeg `crop` driven by `sendcmd` | google-ai-edge/mediapipe (Apache-2.0, ★38k) | Apache-2.0 | 0 MB new | **Best fit.** ~150 lines; reuse `correct_gaze.py`'s landmark loop; add PySceneDetect-style hard cuts as reset points; keep eye-line at ~0.35 like `apply_punch_in.py`. |
| MediaPipe AutoFlip | mediapipe/examples/desktop/autoflip | Apache-2.0 | Bazel C++ build | Still in-repo (last touched 2026-12-04) but legacy desktop example; building on macOS is a project of its own. Skip. |
| fralapo/FrameShift | github.com/fralapo/FrameShift | MIT | ultralytics YOLO (torch) + MediaPipe fallback + PySceneDetect | ★15; **static crop per scene** (no panning). Heavy for little gain. |
| KazKozDev/auto-vertical-reframe | github.com/KazKozDev/auto-vertical-reframe | MIT | YOLOv11-seg + ByteTrack + MediaPipe (torch) | ★30; nice design (smoothed virtual camera) worth reading for the smoothing approach, not installing. |
| Anil-matcha/AI-Youtube-Shorts-Generator | github.com/Anil-matcha/AI-Youtube-Shorts-Generator | MIT | local mode = OpenCV face tracking; default mode calls paid MuAPI | ★6.8k but it's an Opus-Clip clone/funnel to a paid API; local crop is basic. Skip. |
| PySceneDetect | github.com/Breakthrough/PySceneDetect | BSD-3 | opencv (already present) | ★5.8k, active — useful helper for scene-reset points if multi-shot sources ever appear. |

---

## Junk / avoid list
- **stable-ts** — archived.
- **facebookresearch/denoiser** — archived.
- **resemble-enhance** — stale pins (torch 2.1.1, deepspeed), multi-GB, generative timbre risk.
- **deepfilternet via pip on py3.12** — no cp312 `DeepFilterLib` wheel; use the binary.
- **WhisperX / ctc-forced-aligner (GitHub) right now** — 1.5–3 GB+ with torch + 1.2 GB models; unsafe on 4 GB free. (ctc-forced-aligner default model is CC-BY-NC.)
- **`pip install ctc-forced-aligner`** — is Deskpai's separate ONNX fork (★11, DOSL-1.0 + CC-BY-NC weights), not the MahmoudAshraf97 repo.
- **Remotion MCP** — billing/licensing only, not an editing tool.
- **Low-star ffmpeg MCPs** (Video_Editor_MCP, vfx-mcp, ffmpeg-mcp-comp, video-audio-mcp) — stale/toy.
- **Remotion MCP** (`@remotion/mcp`) — npm README says it shut down 2026-10-26.
- **`@remotion/*` at any version ≠ 4.0.489** — version mismatch breaks Remotion; always `--save-exact` the same version, or upgrade all together via `/remotion-upgrade`.
- `@remotion/motion-blur` `<HtmlInCanvasMotionBlur>` — not in 4.0.489; needs ≥4.0.530.
