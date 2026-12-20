---
name: rough-cut
description: "Step 2 of the video pipeline (STUB — not yet implemented). Use when a job has completed intake and needs its raw footage cut down: WhisperX transcription, filler-word removal, audio cleanup, and script generation."
---

# Rough cut (stub)

Not yet implemented. Intended behavior:

- Transcribe `projects/<job>/raw/` footage.
- Cut out filler words/dead air, polish audio levels.
- Produce a script/transcript artifact alongside the cut.
- Update `job.json` status to `rough-cut-complete`.

**Engine**: use the vendored `video-use` skill (`.claude/skills/video-use`) for this — its `helpers/transcribe.py` (ElevenLabs Scribe, word-level + filler tagging), `helpers/pack_transcripts.py`, and `helpers/render.py` (segment extraction/concat) implement exactly this step. Requires `ELEVENLABS_API_KEY` in `.claude/skills/video-use/.env` and Python ≥3.10 with deps from its `pyproject.toml` installed. Falls back to the vendored `video-processing-editing` skill's `scripts/video_editor.py` for plain keyframe-aligned cut/concat if video-use isn't set up.

## Off-ramp

Diagram marks a dashed alternate path here: **Premiere Pro off-ramp** — a job can be handed to manual editing in Premiere instead of continuing through the automated pipeline. Not automated; this is a documented escape hatch, not a skill action.
