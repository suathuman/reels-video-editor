---
name: intake
description: Step 1 of the video pipeline. Use when the user gives a raw video clip and wants to start a new editing job — copies the clip into projects/<job>/raw/ and creates job.json. Trigger phrases: "yeni job başlat", "bu klibi işle", "intake", "start a new job".
---

# Intake

Copies a raw source clip into this job's working directory and records job metadata. This is the only fully automated entry point into the pipeline — every job starts here.

## Usage

```
bash .claude/skills/intake/intake.sh <job-name> <source-clip-path> <format-variant>
```

- `job-name` — short slug, becomes `projects/<job-name>/`
- `source-clip-path` — path to the raw video file to ingest
- `format-variant` — must match one of the files in `formats/` (currently: `short-explainer`, `short-tiktok-raw`, `long-form-youtube`)

## What it does

1. Validates `formats/<format-variant>.json` exists.
2. Creates `projects/<job-name>/raw/`.
3. Copies the source clip into it unmodified.
4. Writes `projects/<job-name>/job.json` with `{ job, format, status: "intake-complete", createdAt }`.

## Next step

Hand off to the `rough-cut` skill once implemented.
