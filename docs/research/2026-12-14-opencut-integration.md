# OpenCut integration (2026-12-14)

Source: github.com/opencut-app/opencut (rewrite, scaffold only) and opencut-app/opencut-classic (the working
editor). Both MIT. Cloned to `$VE_WORK/vendor/{opencut,opencut-classic}` on the SSD; deps installed there
(bun cache `$VE_WORK/cache/bun`). A stray 1.4 MB clone also sits in the project root as `opencut/`
(gitignored, not deleted).

## What OpenCut classic actually has (file-by-file survey)
- Effects: only Gaussian blur (WGSL via wgpu/WASM). 17 W3C blend modes. Blurred-background fill.
- Masks: split, cinematic bars, rectangle, ellipse, heart, diamond, star, text, freeform bezier; feather =
  GPU signed-distance field (jump-flood), inverted, stroke.
- Transitions: none ("coming soon").
- Keyframes: linear/hold/bezier with AE-style handles; easing presets smooth/ease-in/ease-out/
  ease-in-out/pop/linear.
- Captions: SRT + ASS import only (no export); 3-word chunks with estimated timing, no word-level.
- Transcription: in-browser Whisper (segment timestamps). Speed: constant rate only.
- Sounds: Freesound API proxy (its "commercial" filter lets NonCommercial through — don't trust it).
- Projects: IndexedDB + OPFS in the browser, schema v31, no project-file import/export.
- Export: mediabunny/WebCodecs, quality presets only.
- Rewrite repo: no MCP/headless code yet — re-check later.

Our pipeline is already ahead on captions, transcription, cutting, audio and QC. What was worth taking:

## Integrated
1. **Hand-off package** — `pipeline/export_handoff.py --job <job>` → `$VE_WORK/outputs/<job>-handoff/`:
   clean.mp4 + final.mp4 (hardlinks), captions.srt, captions.ass (seam position y=768, per-word \kf karaoke),
   words.srt, markers.csv/json (panel switch times, resolved exactly like wordSync.ts, 0-based occurrence).
   Opens in OpenCut, Premiere, Resolve, CapCut. Verified on _test-auto-e2e (33 caption cues, 10 markers in
   order, ASS parsed by ffmpeg). Local ffmpeg has no libass, so burn-in was not tested.
2. **Local OpenCut editor** — `bash pipeline/opencut.sh` → http://localhost:3210 (placeholder .env.local;
   login/sound search/blog need real services, the editor itself doesn't). Verified: pages load, projects
   screen renders. Manual edits there do NOT flow back; pipeline changes go through revise.py.
3. **Easing presets** — `POP_EASING` (non-spring overshoot), `MATERIAL_IN_OUT_EASING`, `popIn()` in
   `remotion/src/motion/animations.ts`.
4. **`text_mask` panel** (idea from OpenCut's text masks, own implementation without WebGL):
   footage seen through one huge word via blend-mode knockout (lighten on cream / darken on dark),
   soft edge from a same-colour text-shadow, thin outline, pop-in, then tracking breathe + drift (M8).
   Registered in PanelSequencer, types.ts, plan_beats (planner sees it), package_generator.
   Verified on real stills (light + dark; footage moves between frames). Light theme reads stronger.

## Not taken (and why)
soundtouchjs (LGPL), Freesound sounds (licence filter wrong), TikTok UI guide overlay and third-party
logos (imitate real brands), flags without attribution, their Whisper/export/blur/retime (ours is better),
direct IndexedDB project generation (fragile schema v31, our overlays can't be represented).

## Possible next steps
JFA feathered-seam shader (WebGL), shape-mask reveals (star/heart/diamond) as a transition style,
JSON keyframe spec for auto_plan.
