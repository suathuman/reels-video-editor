#!/usr/bin/env python3
"""Quality gate that LOOKS at the finished video (2026-12-16, ROADMAP 1).

The other gates measure (sync, loudness, freeze, pacing); none notices that a CTA pill covers a line or that a cube
illustrates nothing. This one shows real frames of the render to the model (headless `claude -p`, no tools) next to
what is spoken at that moment, and asks for defects only.

  python3.12 pipeline/visual_review.py --job <job> [--video <mp4>] [--out <json>]
Writes projects/<job>/visual_review.json. Exit 0 = no blocking finding, 2 = blocking findings, 1 = review did not run
(a review that did not run is never reported as a pass).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_plan import extract_json  # noqa: E402
from verify_motion_m8 import panel_windows  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
KINDS = ["overlap", "cut_off", "illegible", "language", "wrong_content", "template", "meaningless", "empty", "repetitive", "other"]

SPLIT_LAYOUT = """Layout on purpose: content panel on
top (0-40 %), speaker below, one-line caption on the seam between them, optional hook band at the start, a call-to-
action pill near the end."""
MIXED_LAYOUT = """The layout changes on purpose and
is given with each frame: solo = only the speaker (never report it as empty or as missing a graphic), card = one small card near the speaker,
side = graphic in a column next to the speaker's window, full = the graphic covers everything while the speaker talks on (behind a
huge number the speaker stays visible, dark and blurred: intended), split = graphic on top,
speaker below. One-line caption, hook text at the start, a call-to-action pill near the end. Also block: a graphic that covers the
speaker's eyes, nose or mouth; a card or side graphic so small or so badly placed that it looks like a mistake."""

PROMPT = """You are the final quality reviewer of a vertical talking-head reel (9:16). @LAYOUT@ You see still frames in order, each with its time, the panel's data and the words spoken.
Report DEFECTS a paying client would reject. Do not praise, do not suggest taste variations.

severity "block" ONLY for what you can point at in a frame:
- overlap: one element covers text of another so it can't be read
- cut_off: text or a face cut by an edge or truncated with no reason
- illegible: text a phone viewer can't read (tiny, no contrast)
- language: wrong grammar/spelling in ON-SCREEN panel, hook or CTA text (captions are verbatim speech and were checked against
  the sound by two recognisers: a word that turns the meaning around is a slip of the tongue, reported to the creator elsewhere; for a caption
  "minor" is the highest severity). A typing animation may be caught half-typed: not a defect
- wrong_content: the panel claims something the speaker does not say, or contradicts it;
  also: the hook text over a picture that says the opposite (success text, picture of failure)
- meaningless: the panel shows a generic object/placeholder that tells the viewer nothing about the sentence
- empty: the panel has almost no content for its whole hold (a few small words in a big blank area)
- repetitive: two panels that show the same information in nearly the same design
- template: it looks like an automatic template and not like the work of an editor: a text card that says nothing beyond the speech, an invented
  picture or symbol where the real thing could be shown, a screen split for one small logo or word, big unused space
severity "minor": real but a client would let it pass. The area above the panel content (top 12 % of the frame) is
covered by the app's own interface and stays free of text on purpose: never report that strip as empty.
A frame inside a transition may show two panels: ignore.

The frames marked PRIVACY CHECK are large: look at everything BEHIND and around the speaker that the creator may have forgotten: readable private
text on a monitor, names of shops, customers or accounts, addresses, mail, phone numbers, revenue, number plates, other people's faces. List it in
"privacy" (empty list if there is nothing one could read or recognise). Only report, it is never blurred without the creator's word. The app's own
graphics and the websites shown on purpose are not meant.

Output ONLY JSON: {"privacy":[{"t":<seconds>,"what":"<what can be read or recognised, where>"}], "findings":[{"t":<seconds>,"panel":<panel number or null>,"kind":"@KINDS@",
"severity":"block|minor","what":"<one sentence, what is visible>","fix":"<one concrete change>",
"fix_by":"plan|design|footage"}], "summary":"<one sentence>"}
fix_by "plan" = solvable by changing texts, panel type or timing; "design" = needs a layout/component change;
"footage" = only the creator can fix it, because it needs a real recording or screenshot that the video points at ("so wie
hier", "schau dir das an") and that is not in the edit. Re-rendering can't help there: severity is "minor", and "fix" names
the recording to supply. A panel that shows something WRONG in that place is still wrong_content / "plan".
""".replace("@KINDS@", "|".join(KINDS))


def frame(video: str, t: float, width: int = 540) -> str:
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", f"scale={width}:-2",
                        "-c:v", "mjpeg", "-q:v", "3", "-f", "image2pipe", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise RuntimeError(f"no frame at {t:.2f}s: {r.stderr.decode(errors='replace')[-200:]}")
    return base64.b64encode(r.stdout).decode()


def shots(pkg: dict, dur: float) -> list[tuple[float, int]]:
    """(time, panel number): late in every hold, when its content has fully arrived; plus the cover and the very end."""
    out = [(0.0, 0), (1.2, 0)]
    wins = panel_windows(pkg, dur)
    for i, (_, s, e) in enumerate(wins):
        out.append((s + (e - s) * 0.8, i))
        if e - s > 4.5:
            out.append((s + (e - s) * 0.45, i))
    out.append((max(0.0, dur - 0.5), len(wins) - 1))
    return sorted(set((round(t, 2), i) for t, i in out))


def ask(content: list[dict], model: str | None, timeout: int) -> str:
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    cmd = [claude, "-p", "--tools", "", "--no-session-persistence", "--input-format", "stream-json",
           "--output-format", "stream-json", "--verbose"] + (["--model", model] if model else [])
    msg = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
    r = subprocess.run(cmd, input=msg, capture_output=True, text=True, timeout=timeout)
    for line in reversed(r.stdout.splitlines()):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "result":
            if d.get("is_error"):
                raise RuntimeError(str(d.get("result"))[:300])
            return d.get("result") or ""
    raise RuntimeError(f"claude -p gave no result (rc {r.returncode}): {r.stderr.strip()[:300]}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--video")
    ap.add_argument("--out")
    ap.add_argument("--model")
    ap.add_argument("--timeout", type=int, default=420)
    a = ap.parse_args()
    job = ROOT / "projects" / a.job
    out = Path(a.out) if a.out else job / "visual_review.json"
    video = a.video or str(Path(os.environ["VE_WORK"]) / "outputs" / f"{a.job}.final.mp4")
    pkg = json.loads((job / "package.json").read_text(encoding="utf-8"))
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                               capture_output=True, text=True, check=True).stdout)
    beats, words = pkg.get("scenes") or pkg.get("panel_beats") or [], pkg.get("word_timings") or []
    wins = panel_windows(pkg, dur)
    content: list[dict] = [{"type": "text", "text": PROMPT.replace("@LAYOUT@", MIXED_LAYOUT if pkg.get("scenes") else SPLIT_LAYOUT) + f"\nHook band: {pkg.get('hook_band_text')!r}. CTA text: "
                            f"{pkg.get('cta_text')!r}.\nFull speech: " + " ".join(w["word"] for w in words)}]
    for t, i in shots(pkg, dur):
        _, s, e = wins[i]
        said = " ".join(w["word"] for w in words if s - 0.05 <= w["start_sec"] < e)
        data = {k: v for k, v in beats[i].items() if v and k not in ("word", "occurrence", "rect", "start", "end")}
        content.append({"type": "text", "text": f"t={t:.1f}s, panel {i} on screen {s:.1f}-{e:.1f}s, data "
                        f"{json.dumps(data, ensure_ascii=False)}; spoken meanwhile: \"{said}\""})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": frame(video, t)}})
    alone = [((w[1] + w[2]) / 2, i) for i, w in enumerate(wins) if beats and beats[i].get("layout") == "solo"] or [(dur / 2, 0)]
    for t, _ in [alone[k] for k in sorted({0, len(alone) // 2, len(alone) - 1})]:
        content.append({"type": "text", "text": f"PRIVACY CHECK, t={t:.1f}s"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": frame(video, t, 1080)}})
    err = None
    for _ in range(2):
        try:
            res = extract_json(ask(content, a.model, a.timeout))
            fs = res["findings"]
            assert all(f.get("severity") in ("block", "minor") and f.get("what") for f in fs)
            break
        except Exception as e:  # noqa: BLE001 — any model/parse failure: one retry, then "did not run"
            err = e
    else:
        print(f"visual_review: did NOT run ({type(err).__name__}: {err})")
        return 1
    for f in fs:   # the captions say what was said; no change of the plan can alter that (two wasted renders on 2026-12-17)
        if f["severity"] == "block" and f.get("kind") in ("language", "wrong_content") and str(f["what"]).lower().startswith(("the caption", "caption")):
            f["severity"] = "minor"
    block = [f for f in fs if f["severity"] == "block"]
    rep = {"video": video, "video_mtime": os.path.getmtime(video), "status": "BLOCK" if block else "PASS",
           "summary": res.get("summary"), "findings": fs, "privacy": [x for x in res.get("privacy") or [] if isinstance(x, dict) and x.get("what")]}
    tmp = out.with_name(out.name + ".tmp")
    tmp.write_text(json.dumps(rep, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, out)
    print(f"visual_review [{a.job}] -> {rep['status']} ({len(block)} blocking, {len(fs) - len(block)} minor)")
    for f in fs:
        print(f"  {f['severity']:<5} {f.get('t')}s panel {f.get('panel')} {f.get('kind')} [{f.get('fix_by')}]: {f['what']} -> {f.get('fix')}")
    return 2 if block else 0


if __name__ == "__main__":
    sys.exit(main())
