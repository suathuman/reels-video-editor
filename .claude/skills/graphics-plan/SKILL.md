---
name: graphics-plan
description: "Step 3 of the video pipeline (STUB — not yet implemented, format-specific). Use when a rough-cut job needs its graphics planned and built: plan beats, then render via vendored HyperFrames."
---

# Graphics plan (stub)

Not yet implemented. Intended behavior:

- Read `formats/<job's format>.json` for the `gfx` field to pick the graphics style (top-half cards / hook-card-to-raw / glass+zoom).
- Plan graphic "beats" against the rough-cut script.
- Hand off composition to vendored HyperFrames (graphics/motion/b-roll skills) to render.
- Update `job.json` status to `graphics-complete`.

**Engine**: the vendored `video-use` skill (`.claude/skills/video-use`) drives this via its animation-overlay workflow, which can target HyperFrames, Remotion, Manim, or plain PIL+ffmpeg per slot — pick HyperFrames for this project since it's already vendored. See `video-use/SKILL.md`'s parallel sub-agent animation briefs.

**Format-specific**: this is one of only two steps (with `embedded-captions`) that changes per format variant.
