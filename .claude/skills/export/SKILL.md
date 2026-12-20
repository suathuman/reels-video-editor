---
name: export
description: "Step 7 of the video pipeline (STUB — not yet implemented). Use when a job has finished background-music/captions and is ready to be finalized and shipped to outputs/."
---

# Export (stub)

Not yet implemented. Intended behavior:

- `finalize.sh` — render/mux the final composite, promote it to `outputs/<job>.final.mp4`.
- `prune.sh` — clean up intermediate artifacts in `projects/<job>/` once the final output is confirmed good.
- Update `job.json` status to `exported`.
- Use the vendored `video-processing-editing` skill's `scripts/thumbnail_generator.py` for the thumbnail (per format's `thumb` policy) and its export-optimization presets (`references/export-optimization.md`) for platform-correct encoding.
