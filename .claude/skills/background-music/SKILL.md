---
name: background-music
description: "Step 6 of the video pipeline (STUB — not yet implemented, optional). Use when a job needs background music added with sidechain ducking under dialogue."
---

# Background music (stub)

Not yet implemented. Intended behavior:

- **Optional step** — skip entirely if the job doesn't call for music.
- Add a music bed, sidechain-duck it under dialogue/VO.
- Re-normalize overall loudness after mixing.
- Update `job.json` status to `music-complete` (or leave prior status if skipped).
- Use the vendored `video-processing-editing` skill's `scripts/audio_mixer.py` for the mix/duck/normalize work.
