---
name: second-pass
description: "Step 4 of the video pipeline — manual human review checkpoint, not automated. Reference when explaining pipeline status 'awaiting-review' or coordinating a re-composite after graphics."
---

# Second pass (manual — no automation)

This step is intentionally **not** a script-backed skill. It is a human review checkpoint:

- After `graphics-plan` completes, `job.json` status is set to `awaiting-review`.
- A reviewer inspects the composite and requests incremental re-composites as needed.
- Once approved, status moves forward to the `embedded-captions` step.

Do not attempt to automate this step — it exists specifically to keep a human in the loop before captions/music/export run.
