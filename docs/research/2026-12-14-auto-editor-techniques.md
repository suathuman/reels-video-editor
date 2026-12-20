# How automatic short-form editors build their key features, and what to build next here (2026-12-14)

**Evidence tags used on every claim:**
- **[P]** primary source (official docs, repo source, paper).
- **[C]** secondary or vendor source.
- **[D]** my own derivation.
- **[U]** uncertain or unverified.

**What this builds on.** This complements the six docs already in `docs/research/`; it does not repeat them. Already covered there:
- safe zones, caption typography, SFX licences and levels, pacing (`2026-12-13-edit-craft-research.md`)
- DeepFilterNet3, forced aligners, reframe candidates (`2026-12-13-tooling-research.md`)
- Remotion memory and transitions (`2026-12-13-remotion-perf-transitions.md`)
- the 60 fps DJI run (`2026-12-14-generalization-robustness.md`)

Where today's findings disagree with those docs, I say so.

**How it was checked.** Licences were checked with `gh api repos/<r>/license`. Remotion package availability was checked with `npm view @remotion/<pkg>@4.0.489`. The project is pinned to 4.0.489; the latest release is 4.0.549. Nothing was installed or rendered.

---

## 1. Auto-reframe and active-speaker tracking (16:9 → 9:16)

### How it's done

**Google AutoFlip** is the reference design [P, https://research.google/blog/autoflip-an-open-source-framework-for-intelligent-video-reframing/]. It runs in three stages:
1. **Shot detection** compares colour histograms against a sliding window of earlier frames.
2. **Per-frame saliency** comes from face, object and other detectors. Each signal type carries a weight.
3. **Per-shot camera path.** For each scene, AutoFlip decides between a still camera and a tracking camera.
   - If every focus object stays inside `motion_stabilization_threshold_percent` of the frame for the whole scene, the camera is held still. The example graph uses 0.5, which is 960 px on 1080p.
   - A still camera snaps to the frame centre when it is within `snap_center_max_distance_percent` of it.
   - Otherwise AutoFlip fits a low-degree polynomial path through the jittery box centres, minimising the Euclidean-norm residual, so the camera moves smoothly.
   - If the required regions can't fit, it falls back to letterboxing with a blurred background.
   - Sources for the parameters: https://chuoling.github.io/mediapipe/solutions/autoflip.html (unofficial mirror of the old MediaPipe docs) [C].
   - The shot-boundary settings in the example graph are `min_shot_span 0.2`, `window_size 15`, `min_motion 0.3`.

**AutoFlip also has a dead-zone camera solver:** `KinematicOptions` in `autoflip/quality/kinematic_path_solver.proto` [P, read from the google-ai-edge/mediapipe source today]. Its fields describe a dead-zone camera [D]:
- `min_motion_to_reframe`: the dead zone, in degrees.
- `reframe_window` (default 0): travel only to within this distance of the target.
- `max_velocity`: speed cap.
- `update_rate_seconds` (default 0.20) and `max_update_rate` (default 0.8): velocity smoothing.
- `filtering_time_window_us`: median filter over past observations.

Units are degrees, not pixels. A GitHub code search shows the solver is used by both `content_zooming_calculator.cc` and `quality/scene_cropper.cc` [P]. I did not trace which crop mode uses it versus the polynomial fit.

**Smoothing filters.**
- **One-Euro filter** [P, https://cristal.univ-lille.fr/~casiez/1euro]. The authors' tuning recipe: set β=0, tune `mincutoff` (about 1 Hz) until slow motion stops jittering, then raise β until fast motion stops lagging. β depends on the data's units, so try 0.001 or 0.0001 first when working in pixels.
- **Kalman filter.** Equally common. It needs a motion model, which buys nothing for a seated speaker.
- For **offline** editing, which is our case, you don't need a causal filter. A zero-phase smoother over the whole clip is strictly better: Savitzky–Golay, or forward-backward Butterworth (`scipy.signal.filtfilt`). Combine it with a dead zone, and hard-reset the smoother at every EDL cut [D].

**Active-speaker detection (ASD)** is only needed when there are two or more faces. The MIT licences were confirmed through the GitHub licence API:
- **LR-ASD** (IJCV 2025): https://github.com/Junhua-Liao/LR-ASD
- **Light-ASD** (CVPR 2023, lightweight): https://github.com/Junhua-Liao/Light-ASD
- **TalkNet-ASD**: https://github.com/TaoRuijie/TalkNet_ASD

All three are PyTorch and run on CPU. They are normally paired with a face detector such as S3FD; check that detector's own licence [U].

### Failure modes
- Two similar-size faces flip back and forth. Fix with hysteresis of 0.5–1.0 s [D].
- Small faces are missed (already fixed by the tile search in `analyze_framing.py`).
- Gestures fall outside a tight crop.
- A pan during a jump cut compounds the motion.
- Raw boxes "breathe" frame to frame.

### Recommendation
Our sources are mostly 9:16 already. `analyze_framing.py` computes one static crop per clip from 2nd/98th-percentile face extents, which is the right default; in AutoFlip terms, a talking head almost always qualifies for the still camera.

The upgrade is a per-EDL-segment static crop:
- Recompute the face percentiles inside each kept segment.
- Fall back to the clip-wide crop when a segment moves less than about 8% of the frame width [D].
- Only for landscape sources with real movement: a dead-zone tracker, with the dead zone at about 6% of the crop width, a speed cap of about 15% of the crop width per second, and filtfilt smoothing, reset at every cut [D: starting values, tune on real footage].

Don't add ASD until a two-person format exists. Effort: **M**.

---

## 2. Emphasis-driven auto-zoom (punch-in timing)

### What vendors disclose
Almost nothing.
- **Submagic:** "Magic Zoom adds emphasis at key moments based on your transcript", with four curve styles: smooth, crash, expo and linear [C, https://submagic.co/features/auto-zooms].
- **Captions.ai:** "the most engaging parts", zoom level 0–2 plus a curve choice [C, https://captions.ai/help/docs/visual/zoom.md].

Neither says how moments are chosen.

### The one citable mechanism: prosodic prominence
- **Wavelet Prosody Toolkit**, MIT (confirmed): https://github.com/asuni/wavelet_prosody_toolkit
- **Method:** it combines F0, energy and word duration (weights 1.0 / 0.5 / 1.0), runs a continuous wavelet transform, and reads prominence from the ridge lines.
- **Accuracy:** 85.3% word-accent accuracy on the Boston University Radio News Corpus. Duration adds the largest gain over pitch alone [P, paper DOI 10.1016/j.csl.2016.11.001].
- **Caveat:** it needs per-speaker pitch-range settings.
- **Lighter alternative [D]:** compute per-word z-scores of RMS energy, F0 and duration with `librosa` (ISC licence [U]) over the Scribe word spans. Avoid `praat-parselmouth`, which is **GPL-3.0** [U: verify before use].

### Recommended selection heuristic [D]
Give each word a score: `0.4·prosody + 0.3·lexical + 0.2·position + 0.1·semantic`.

- **lexical:** numbers, negations like "nicht" or "kein", superlatives, `keyword_emphasis` terms.
- **position:** first content word after a pause of 0.35 s or more, which is a sentence onset.
- **semantic:** the LLM marks the punchline word of each sentence.

Then apply these constraints:
- At most one emphasis zoom every 4–6 s. Count it as a "visual event" under the existing `verify_pacing.py` rule.
- Never within 0.5 s of an EDL cut. The cut already applies the `apply_punch_in.py` scale change.
- Never in the first 0.5 s.

### Motion
- Scale 1.00 → 1.06–1.10 for a "smooth" push, held until the sentence ends or the next cut.
- Use the existing `measuredEnter` curve over 6–9 frames, centred on the eye-line (0.35).
- A "crash" zoom is 1.00 → 1.15 in 2–3 frames. Cap it at two per video; the prior doc already sets that cap for smash zooms.
- Apply it in Remotion as a transform on the talking-head layer. Don't re-encode the video for it.

Effort: **M**.

---

## 3. Word-level animated captions

Already covered in `edit-craft-research.md` §1–2: Netflix DE limits (42 chars/line, 2 lines, 17 cps), a character budget for German compounds, sentence case, Inter Black with a stroke, and the critical-text box **x 65–960, y 288–1248**.

### Safe zones: what's new today
- **YouTube Shorts:** Google's own vertical template reportedly leaves **x 48–888, y 288–1248** (15% top, 35% bottom) [C, via https://adkit.so/tools/safe-zones/youtube; Google's PNG not opened]. The y range matches the prior box exactly.
- **TikTok In-Feed:** **conflicts with the prior doc.** Its 240/660 px (top/bottom) is one of four vendor pairs; the others are 160/480, 192/538 and 198/528 (e.g. https://www.manypixels.co/blog/social-media-design/tiktok-ad-specs, https://merginit.com/tools/safe-zone-checker/tiktok [C]; which vendor gives which pair not checked [U]). TikTok itself says the zone depends on caption length and add-ons [P, https://ads.tiktok.com/help/article/tiktok-reservation-topview]. 240/660 is the most conservative pair, so keep it.
- **Meta:** still only the ads figures (top 14%, bottom 35%, sides 6%) [C].

### Paging
Remotion's `createTikTokStyleCaptions` [P, https://www.remotion.dev/docs/captions/create-tiktok-style-captions] closes a page once it is longer than `combineTokensWithinMilliseconds`, at the next token that starts with a space. Tokens need leading spaces, and the container needs `white-space: pre`.
- The function exists since 4.0.216, so it works at 4.0.489 after installing at that exact version.
- `breakOnSilenceAfterMilliseconds` (4.0.514) and `pageBreakAfter` (4.0.517) **need an upgrade**.

Keep `SeamCaption`'s own grouping, which already does a character budget plus pause breaks.

### Keyword highlighting
No published evidence compares TF-IDF with LLM selection [NO-EVIDENCE]. TF-IDF needs a corpus: with fewer than 20 videos it mostly picks rare words, not important ones [D].

Recommended selection [D]:
- Candidates are nouns, numbers and negations from spaCy `de_core_news_sm` (MIT [U: verify model licence]).
- An LLM picks at most one highlight per caption page, and at most about 15% of words overall.
- Numbers and the hook's key noun are always highlighted.

### Emoji
No retention evidence exists. The prior doc's rule stands: at most one per group, semantic glyphs only, and a bundled Noto Color Emoji (OFL) so rendering is deterministic.

### Timing
From memory, not fetched [U]: ITU-R BT.1359 puts sync detectability at about 45 ms with the sound leading and about 125 ms with it lagging. `SeamCaption.tsx` already switches the active word at `start_sec − 0.03` (one frame early), which fits. **No change needed.** The keyword selector is new, since `SeamCaption` doesn't read `keyword_emphasis` today. Effort: **S**.

---

## 4. B-roll and stock matched to the transcript

### How tools do it
- The pipeline commercial tools describe: speech-to-text, then per-segment concept extraction ("which phrases benefit from visual reinforcement"), then a stock search, then insertion with the source audio continuing underneath [C, https://async.com/blog/match-b-roll-to-your-video/].
- Academic baseline: **B-Script** (2019) recommends both *which* clip and *where* to place it, from the transcript [P, https://arxiv.org/abs/1902.11216].
- A public example (RollAI `broll_generator.py`) asks an LLM for search queries and then runs a keyword search. No embeddings [C].

### Embedding re-ranking [D]
- Fetch 10–20 candidates per query.
- Embed the query and 3 frames per candidate with a CLIP or SigLIP model, and keep the highest cosine similarity.
- Penalise clips with visible text, logos or faces using an OCR or face check.
- Not searched today: no specific CLIP retrieval pipeline was evaluated.
- **Licence check before choosing a model:** OpenCLIP's code licence comes back as "NOASSERTION" from GitHub (its custom licence is MIT-style), and each weight set has its own terms [U: verify per checkpoint].

### Stock APIs
- **Pexels** [P/C, https://help.pexels.com/hc/en-us/articles/900005852323]: 200 requests/h and 20,000/month by default; free, with limits raised for proper attribution. API users must show a "provided by Pexels" link, should cache about 24 h, and may not bulk-copy.
- **Pixabay** [P, https://pixabay.com/api/docs/, https://pixabay.com/service/terms/]: per-minute rate limit (about 100/min [C]); responses **must be cached 24 h**. Content is under the Pixabay Content License (terms updated 2024-11-18): commercial use OK, no attribution needed. **No "standalone" redistribution** (even filtered or cropped); embedding in a new edit is fine. Identifiable people and trademarks may need clearance.

### Fit with this project
The content-specific-visuals mandate makes generic stock ("a person typing on a laptop") a weak default. Use it only for concrete nouns that real footage shows better than a panel (a city, a product category, a physical action). AI B-roll is already covered by the Higgsfield libraries.

**Recommendation:** an optional `--stock-beat WORD|QUERY` that does a Pexels search, CLIP re-rank and frame check, then lands in `ui_screenshot`'s video-loop path. Effort: **M**.

---

## 5. Filler, silence and retake detection beyond the current approach

### Current state
Scribe word timestamps, `cut_planner.py` (CUT-SYSTEM rules, a Silero-VAD hidden-pause repair, a tail re-say rule) and a faster-whisper cross-check.

### Options checked today
- **CrisperWhisper** [P, https://huggingface.co/nyrahealth/CrisperWhisper]: a verbatim Whisper-large-v3 fine-tune (about 2B parameters) trained on English + German.
  - It emits `[UH]`/`[UM]` filler tokens and splits pauses into separate tokens, which targets our hidden-pause bug class directly.
  - Segmentation F1 is reported at 0.80 vs 0.48 for Whisper v3 (Common Voice, 50 ms collar), on English benchmarks only.
  - **Licence: CC-BY-NC-4.0**, so not for monetised content. The 2.0 version's licence was not checked. At most an offline QA aid, if the owner accepts the NC reading [U].
- **WhisperX** (BSD-2-Clause) runs language-specific wav2vec2 forced alignment, with a German model picked automatically.
  - Words containing characters outside the alignment model's vocabulary (digits, "£", "2014.") get **no timestamp**. Spell out numbers, which SCRIPT-SYSTEM already requires [P, https://github.com/m-bain/whisperX].
  - "ähm" should align, because ä is in the German character vocabulary [D].
  - The prior doc found it too heavy for the current disk budget, which still stands.
- **Silero VAD** (MIT) beat WebRTC VAD in a 2026 window-size study (best MCC 0.72 vs 0.41) [P, https://arxiv.org/html/2601.17270v1]. No German-specific benchmark exists. The existing choice is right.
- **Disfluency-tagging models:** not searched today. As far as I know they are English Switchboard-trained [U].

### Additions worth building [D]
1. **Confidence-driven review.** Flag words with low faster-whisper `probability` (< 0.5), and words where Scribe and Whisper disagree, as REVIEW lines in `cut_report.md`. These cluster at mumbles and fillers that Scribe silently "cleaned".
2. **Retake detection by similarity.** Compare each sentence with the previous 1–3 sentences using a multilingual sentence-embedding model (e.g. `paraphrase-multilingual-MiniLM-L12-v2`, Apache-2.0 [U: verify]). Flag cosine ≥ 0.80 together with ≥ 40% shared leading tokens as a retake candidate, then apply the CUT-SYSTEM tie-breaks. This generalises the current string-based tail re-say rule.
3. **Untranscribed sounds.** Use Scribe's audio-event tagging (laughter and similar) so laughs are *protected*, per CUT-SYSTEM §2.5 [U: confirm the flag name in the current Scribe API].

Effort: **S** for 1, **M** for 2.

---

## 6. Sound design, ducking and loudness

**SFX:** see `edit-craft-research.md` §6 (whooshes 150–350 ms, 2–3 frames before the visual, 8–12 dB under the voice, at most 1 per 2.5 s, CC0 Kenney packs).

**Ducking**, should a future format use music [D]: keep the bed 12–18 LU below the voice. As an `sidechaincompress` starting point: `threshold=0.03–0.05:ratio=6–10:attack=10–20:release=250–400`. Make the duck a gentle 6–10 dB, not a gate. `AUDIO-SYSTEM.md` §2 already specifies the curve. This doesn't apply to `dach-reels-talking-head`, which has no music by the owner's choice.

**Loudness: verification result.**
- **YouTube:** reported to normalise to about −14 LUFS and turn down only, never up [C, https://en.wikipedia.org/wiki/Audio_normalization; no YouTube page found].
- **TikTok and Instagram:** **no official published target found.** −14 LUFS / −1 dBTP is industry convention. Some vendors claim −10 to −12 without any source [C].

So `CLAUDE.md`'s phrase "actual IG/TikTok delivery spec" should read "convention". The target itself is still the right call: it's safe on every platform, and anything louder only gets turned down where normalisation exists. **No change to the numbers.**

---

## 7. Hook and virality scoring, pacing

**Commercial "virality scores"** (OpusClip and others) are proprietary and undocumented.

Academic popularity prediction does exist, but none of it predicts *retention*. It predicts view/like counts from content plus uploader metadata:
- the SMP Challenge 2025 Video Track; its dataset is gated, and the winning MVP code is behind an anonymous link [P, https://arxiv.org/html/2507.00950v1, https://huggingface.co/datasets/smpchallenge/SMP-Video]
- MicroLens-based models [P, https://arxiv.org/pdf/2411.15455]

These models lean heavily on follower and uploader features, so they say little about one creator's editing choices [D].

**Peer-reviewed evidence on shot length is essentially absent.** The best academic result is a 68-student quasi-experiment comparing segment length, not cut rate: the short-form condition gave higher engagement, with no significant retention difference [P, https://arxiv.org/pdf/2402.18208]. Claims such as "a pattern interrupt every 4 s gives 58% vs 41% retention" are vendor numbers with no method [C, unverified].

The prior doc's "visual event every 4 s or less (3 s or less in the first 10 s)" rule remains a reasonable craft default, not a law.

**What's available in this environment.** Higgsfield's `virality_predictor` exists here (not run). Treat any such score as an opaque second opinion, never as a gate.

**What would give real evidence [D].** Log per job: hook rubric score, time to first word, panel filled on frame 0, visual events per 10 s. Join these with IG Insights (3 s hold rate, average watch time). After 15–20 posts, correlations on this creator's own audience beat any generic model. Effort: **S**.

---

## 8. Eye contact and speech enhancement on Apple Silicon

### Eye contact
There is no solid open option:
- NVIDIA Maxine is commercial and NVIDIA-only.
- Intel's WACV-2020 CPU model (https://arxiv.org/abs/1906.05378) has no official code that I found [U].
- `wangwilly/gaze-correction-cam` is BSD-3 TensorFlow, untested on Mac [C].
- GazeLock (Swift) was created in 2026 and has no track record [C].

Generative face reenactment such as LivePortrait (MIT code) can retarget the eyes, but it commonly relies on InsightFace detectors whose models are non-commercial [U], and it risks identity drift.

**Recommendation:** keep the current `correct_gaze.py` at 0.15 and the gaze-away *cutting* (2c), which is the better tool for real look-aways.

### Speech enhancement
Licences were confirmed through the GitHub API.

| Tool | Licence | Verdict |
|---|---|---|
| DeepFilterNet3 (`deep-filter` arm64 binary, 26 MB) | MIT or Apache-2.0 per the repo; the API reports NOASSERTION because of the dual licence | **Still the top pick.** Prior doc. Use `--atten-lim-db` of about 12–18 so speech isn't over-processed. MLX and Core ML ports exist, one claiming about 35× real time [C, https://huggingface.co/iky1e/DeepFilterNet3-Streaming-CoreML]. |
| ClearerVoice-Studio (MossFormer2_SE_48K) | Apache-2.0 | Strong 48 kHz alternative. Needs PyTorch, CPU or MPS (MPS untested [U]). Worth one A/B against DFN3 on a noisy clip. |
| resemble-enhance | MIT | Generative: can change timbre or produce artifacts. Has stale dependency pins. A community MLX port reports a 6.5 s clip in about 1.7 s on an M4 Max [C, https://huggingface.co/smcleod/resemble-enhance-mlx]. Use only for rescue jobs (badly recorded audio). |
| VoiceFixer | MIT | Generative vocoder restoration at 44.1 kHz; the same timbre risk. Rescue only. |

Rule for all of these: run once on the raw cut audio, before the EQ/compressor chain, and never per segment (AUDIO-SYSTEM §1).

---

## 9. Frame rate, VFR and HDR

### Current state (verified in code)
- `pipeline/render_cut.py` forces `-r 30 -fps_mode cfr`. This fixed the bug in the vendored `render.py`, which hard-coded `-r 24` and doubled 1 in 5 frames in every earlier job.
- `run_stage1.py` FAILs any `clean.mp4` that isn't 30/1 CFR.
- `video-use/helpers/render.py` already tonemaps HLG/PQ sources at stage 1, with `zscale=t=linear:npl=100 → hable desat=0 → bt709 tv`.
- `qc_export.py` repeats the same chain, but on an already-SDR Remotion output, where it is a no-op safety net.

### Frame-rate rules [D, plus forum evidence C]

| Source | Handling | Quality |
|---|---|---|
| 60 / 59.94 | Every other frame dropped | Clean, no judder (the DJI case) |
| 30 | Pass-through | Clean |
| 24 / 23.976 → 30 | 1 frame doubled every 4 | Visible judder on pans; mild on a seated talking head |
| 25 / 50 → 30 | 1 frame doubled every 5 (50 → 30 drops unevenly) | Same judder class |

For 24/25 sources:
- **(a)** accept the doubling (mild on a seated speaker)
- **(b)** set the composition fps to the source fps, which needs fps-aware animations (today's motion uses fixed frame counts)
- **(c)** `minterpolate`, which warps hands and glasses — avoid

Forum consensus is to conform to one rate before editing [C, anecdotal].

**Recommendation:** (a), plus a warning in the intake report when the source isn't an integer multiple of 30. The robustness doc already flags this as an open owner decision.

**Don't render at 60 fps.** It doubles Chrome render time on a RAM-limited Mac, and the gain is invisible on a talking head with 9-frame card entrances [D].

### VFR phone footage
Not searched; this is reasoning only [D]. Phones record VFR, especially in low light. The existing pipeline is mostly safe:
- `analyze_gaze.py` computes time as frame index divided by the container fps, but it runs on the 30 fps CFR `clean.mp4`.
- `analyze_framing.py` takes clip-wide percentiles, which don't depend on time.

Only a future per-segment crop (top-10 #7) would need PTS-based timing on the raw source.

### How `<OffthreadVideo>` picks frames at a different fps
Not found in one search. Test it empirically: render 2 s of a 25 fps test pattern in a 30 fps composition and count the unique frames.

### HDR
- iPhone footage is HLG BT.2020 10-bit, often Dolby Vision profile 8.4. Profile 8.4 is built on an HLG-compatible base layer, so the HLG path applies and the dynamic metadata (the RPU) is simply ignored [C/U: not confirmed against Dolby docs].
- A Cinelerra/ffmpeg-user thread reports that Apple's HLG confuses generic tonemappers: the low end looks like SDR, and the curve departs from it higher up [C, https://lists.cinelerra-gg.org/pipermail/cin/2025-April/009646.html].
- `npl=100` with hable is a common chain but often comes out dark or desaturated on HLG [C].
- **Action:** on one real iPhone HLG clip, A/B these against the phone's own SDR export or Photos playback [D/U]:
  - `npl=100` vs `npl=203` (the BT.2408 HDR reference-white level)
  - `hable` vs `mobius`
- Remotion's `<OffthreadVideo toneMapped>` (default `true` since 4.0.117) does its own zscale conversion on HDR input [P, https://www.remotion.dev/docs/hdr]. Our `clean.mp4` is already SDR BT.709, so `toneMapped={false}` should give identical colour and a faster render [D: verify with a frame diff]. Effort: **S**.

---

## 10. Remotion-specific (version-gated to 4.0.489)

| Item | At 4.0.489 | Status |
|---|---|---|
| `@remotion/transitions` | exists | **Install at exactly 4.0.489**; prior doc B-1/B-3 apply. Transitions shorten the total length and overlays don't; two transitions or two overlays can't be adjacent [P, https://remotion.dev/docs/transitions/transitionseries]. |
| `@remotion/light-leaks` (`<LightLeak>`) | exists | Published at 4.0.489; untested here. Deprecated upstream: no longer published from 5.0; the replacement is `lightLeak()` from `@remotion/effects/light-leak` [P, https://www.remotion.dev/docs/light-leaks]. |
| `@remotion/effects` | exists | **Has no `./light-leak` subpath at 4.0.489** (checked through `npm view`); light-leak needs an upgrade. It does already ship `zoom-blur`, `chromatic-aberration`, `light-trail`, `linear-progressive-blur` and others (WebGL2/WebGPU, so GPU-in-headless rendering needs testing [U]). |
| `@remotion/captions` | exists | Install at exactly 4.0.489 if wanted. The newer paging flags need 4.0.514/4.0.517 (see §3). |
| `@remotion/media` `<Video>` | exists | Docs now recommend it over `<OffthreadVideo>` for new work, but it isn't installed and it brings a separate cache flag. Don't switch mid-project without a frame-accuracy test. |

**Taste note (prior doc §5).** Light leaks on a talking head read as dated. Use them at most on the hook-to-body transition or the CTA, at low opacity, over the *panel* region only.

**Low-RAM performance** [P, https://www.remotion.dev/docs/troubleshooting/sigkill]: `render_reel.py` **already** passes the 256 MB cache cap, `--offthreadvideo-video-threads=1` and concurrency 2. The roughly 2 GB saving in the prior doc is an unmeasured estimate. Still open: disable parallel encoding on a SIGKILL, `npx remotion benchmark`, `toneMapped={false}` (§9), and bundling once per job.

---

## Implement next: top 10 (impact × effort)

Reconciled against the code and the prior docs' own top-10 lists. Each row is marked **new**, **extends** an existing feature, or **open** (already proposed in a prior doc, not yet built).

**Already done, so not listed:**
- the OffthreadVideo cache cap and threads=1 (`render_reel.py`)
- the 30 fps CFR enforcement
- the active word switching about one frame early (`SeamCaption`)
- fonts, the safe-zone box, the pacing lint and the hook band (prior edit-craft list, now built)

| # | What | Status | Why | Effort |
|---|---|---|---|---|
| 1 | **Emphasis-zoom planner**: per-word prosody z-scores (librosa) + lexical/position/LLM score + spacing constraints, rendered as a Remotion transform on the face layer with `measuredEnter`; counted by `verify_pacing.py` | new; extends `apply_punch_in.py` | The headline "pro editor" feature that vendors sell. Word timings, the eye-line constant and the easing curve already exist | **M** |
| 2 | **Confidence and disagreement REVIEW lines** in `cut_report.md` (faster-whisper word probability < 0.5, or Scribe ≠ Whisper) | extends `cut_planner` | Targets the bug class that keeps shipping: hidden pauses and swallowed fillers | **S** |
| 3 | **Retake detection by sentence-embedding similarity** (multilingual MiniLM, cosine ≥ 0.8 + prefix overlap), then the CUT-SYSTEM tie-breaks | extends the tail re-say rule | String rules missed a real stumble on video8 | **M** |
| 4 | **Keyword-highlight selector** (spaCy nouns/numbers/negations + LLM pick, ≤ 1 per page, ≤ 15% of words) wired into `SeamCaption` | new: `SeamCaption` ignores `keyword_emphasis` today | Consistent, meaningful emphasis instead of none | **S** |
| 5 | **HLG tonemap A/B** on a real iPhone clip (`npl` 100 vs 203, hable vs mobius); lock the winner in a wrapper, since `render.py` is vendored | new | iPhone HLG is the most likely upload in the future app; the current chain is generic | **S** |
| 6 | **`toneMapped={false}`** on the SDR `clean.mp4` `<OffthreadVideo>`, verified with a frame diff | new | Skips a redundant zscale pass on every frame; speed gain unmeasured | **S** |
| 7 | **Per-EDL-segment static crop**, plus a dead-zone, filtfilt-smoothed tracker for real landscape sources only (AutoFlip still-vs-track logic) | extends `analyze_framing.py` | A real 16:9 recording is still untested (robustness doc) | **M** |
| 8 | **Install `@remotion/transitions` at exactly 4.0.489**; add a per-panel-beat `transition` via `TransitionSeries.Overlay` so the length is preserved | open (prior Remotion doc B-2/B-3, edit-craft #9) | Variety without breaking word timing | **M** |
| 9 | **24/25 fps source decision**: an intake warning now; later, optionally make animations fps-aware so the composition can run at the source fps | open (robustness doc owner decision) | Every 24/25 fps upload currently judders 1 in 4–5 frames | **S** (warning) / **L** (fps-aware motion) |
| 10 | **Per-job analytics log** (hook score, time to first word, events per 10 s) for later correlation with IG retention; optional `--stock-beat` (Pexels + CLIP re-rank) for concrete-noun beats | new | The only route to evidence-based pacing for this creator; stock fills real-world-footage gaps legally | **S** (log) / **M** (stock) |

**Deliberately not recommended:**
- CrisperWhisper in production (CC-BY-NC)
- generative speech restoration as a default (timbre risk)
- learned gaze redirection (no viable open option on Apple Silicon)
- 60 fps renders
- `minterpolate`
- a burned-in progress bar
- light leaks on the face
- treating any virality or popularity score as a gate
