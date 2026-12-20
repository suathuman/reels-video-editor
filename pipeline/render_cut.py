#!/usr/bin/env python3
"""Run video-use's helpers/render.py with a constant 30 fps output instead of its hard-coded 24 fps.

Found 2026-12-14 on the first real raw-clip run (video8, 60 fps DJI): the vendored render.py encodes every
segment with `-r 24`. The Remotion compositions run at 30 fps, so every shipped final showed 24 fps
footage in a 30 fps file — measured on skill-datei-v2.final.mp4: only 96 of 120 talking-head frames are
unique (every 5th frame doubled = a slight, constant judder). 60 -> 30 (or 30 -> 30) is clean frame
dropping/keeping; 24 -> 30 can only duplicate.

The vendored file is not edited (CLAUDE.md: update vendored skills only via their upstream mechanism).
Instead this wrapper loads it as a module and rewrites the `-r 24` argument in the ffmpeg commands it
launches to `-r <fps> -fps_mode cfr`. Same CLI as render.py:
  $VE_PY pipeline/render_cut.py <edl.json> -o cut.mp4 --no-subtitles [--fps 30]
If upstream ever changes the argument, the wrapper says so loudly instead of silently doing nothing.
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

RENDER = Path(__file__).resolve().parent.parent / ".claude/skills/video-use/helpers/render.py"


def main() -> int:
    argv = sys.argv[1:]
    fps = "30"
    if "--fps" in argv:
        k = argv.index("--fps")
        fps = argv[k + 1]
        del argv[k:k + 2]
    hits = {"n": 0}
    real_run = subprocess.run

    def patched_run(cmd, *args, **kw):
        if isinstance(cmd, (list, tuple)) and cmd and str(cmd[0]).endswith("ffmpeg"):
            cmd = list(cmd)
            for i in range(len(cmd) - 1):
                if cmd[i] == "-r" and str(cmd[i + 1]) == "24":
                    cmd[i + 1] = fps
                    cmd[i + 2:i + 2] = ["-fps_mode", "cfr"]
                    hits["n"] += 1
                    break
        return real_run(cmd, *args, **kw)

    spec = importlib.util.spec_from_file_location("vu_render", RENDER)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["vu_render"] = mod
    spec.loader.exec_module(mod)
    mod.subprocess.run = patched_run  # the module's own `subprocess` reference
    sys.argv = [str(RENDER)] + argv
    mod.main()
    if hits["n"] == 0:
        print("render_cut: WARNING — no '-r 24' found in render.py's ffmpeg calls (upstream changed?). "
              "Output fps NOT enforced; check `ffprobe` on the result.", file=sys.stderr)
        return 3
    print(f"render_cut: {hits['n']} segment encodes forced to {fps} fps CFR")
    return 0


if __name__ == "__main__":
    sys.exit(main())
