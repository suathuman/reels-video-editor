#!/usr/bin/env python3
"""run_stage1.py — one command for the whole Stage 1 (raw clip -> clean.mp4 + word_timings.json).

All media lives on the $VE_WORK work area ($VE_JOBS/<job>/), never on the Mac disk. The repo
only keeps the small text artifacts (job.json, edl copy, cut report, word_timings.json) and a
`media` symlink to the SSD job folder. Nothing is ever deleted: every step writes a new file,
existing outputs are reused (resumable), the raw clip is COPIED + size/hash-verified.

Steps (each skipped if its output already exists, unless --redo STEP):
  intake      copy raw clip -> $VE_JOBS/<job>/raw/ (verified), write projects/<job>/job.json
  transcribe  ElevenLabs Scribe via video-use transcribe.py (cached)
  plan        pipeline/cut_planner.py with VAD (--audio raw) -> edl.json + cut_report.md
              + transcript_repaired.json.  STOPS here (status awaiting-cut-review) until you
              re-run with --accept-plan, because retake choices are judgment calls (REVIEW lines).
  compose     pipeline/compose_cut.py: cut + punch-in + face smoothing + grade + voice chain + room tone in
              ONE encode, frame/sample-exact (2026-12-15; replaced render/punchin/beautify/audio/grade/
              roomtone, which drifted ~25 ms per cut). Old step names in --redo still work (= compose).
  finalize    word_timings.json (repaired transcript + edl_render.json) + framing.json
              + $VE_WORK/remotion-public/<job>/clean.mp4 (hardlink; render via pipeline/render_reel.py)
  verify      verify_cut.py (silence gaps, loudness, A/V) + verify_sync.py (every segment vs the raw sound)

Usage:
  source pipeline/ssd_env.sh
  $VE_PY pipeline/run_stage1.py --job my-job --raw "/path/to/video.MOV"          # runs to plan, stops
  (read projects/my-job/cut_report.md, fix edl.json if needed)
  $VE_PY pipeline/run_stage1.py --job my-job --accept-plan                         # runs the rest
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VU = ROOT / ".claude/skills/video-use"
VU_PY = VU / ".venv/bin/python"
SYS_PY = shutil.which("python3.12") or sys.executable
STEPS = ["intake", "transcribe", "plan", "compose", "finalize", "verify"]
OLD_STEPS = ["render", "punchin", "beautify", "audio", "grade", "roomtone"]  # merged into compose 2026-12-15


def env_paths() -> dict:
    work = os.environ.get("VE_WORK")
    if not work or not Path(work).is_dir():
        sys.exit("SSD work area not set — run `source pipeline/ssd_env.sh` first (work drive must be mounted).")
    return {"work": Path(work), "jobs": Path(os.environ["VE_JOBS"]), "logs": Path(os.environ["VE_LOGS"])}


def sha1(p: Path, limit: int | None = None) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


class Job:
    def __init__(self, name: str):
        self.name = name
        self.env = env_paths()
        self.media = self.env["jobs"] / name
        self.raw_dir = self.media / "raw"
        self.edit = self.media / "edit"
        self.repo = ROOT / "projects" / name
        self.log = self.env["logs"] / f"{name}.stage1.log"
        for d in (self.raw_dir, self.edit, self.repo):
            d.mkdir(parents=True, exist_ok=True)
        link = self.repo / "media"
        if not link.exists() and not link.is_symlink():
            link.symlink_to(self.media)

    # ------------------------------------------------------------------ helpers
    def say(self, msg: str):
        line = f"[{dt.datetime.now():%H:%M:%S}] {msg}"
        print(line, flush=True)
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def run(self, cmd: list, **kw):
        self.say("$ " + " ".join(str(c) for c in cmd))
        r = subprocess.run([str(c) for c in cmd], cwd=ROOT, text=True, capture_output=True, **kw)
        with open(self.log, "a", encoding="utf-8") as f:
            f.write(r.stdout[-20000:] + "\n" + r.stderr[-20000:] + "\n")
        if r.returncode != 0:
            print(r.stdout[-3000:], r.stderr[-3000:], sep="\n")
            raise SystemExit(f"step failed (exit {r.returncode}) — full log: {self.log}")
        return r

    def meta(self) -> dict:
        p = self.repo / "job.json"
        return json.loads(p.read_text()) if p.exists() else {}

    def set_meta(self, **kw):
        m = self.meta()
        m.update(kw)
        m["updatedAt"] = dt.datetime.now().isoformat(timespec="seconds")
        tmp = self.repo / "job.json.tmp"     # rename = a crash can never leave half a job.json
        tmp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n")
        os.replace(tmp, self.repo / "job.json")

    def raw(self) -> Path:
        files = [p for p in self.raw_dir.iterdir() if p.is_file() and not p.name.startswith(".")]
        if not files:
            raise SystemExit("no raw clip yet — pass --raw /path/to/clip")
        return files[0]

    def transcript(self) -> Path:
        return self.edit / "transcripts" / f"{self.raw().stem}.json"


# ---------------------------------------------------------------------- steps
def s_intake(j: Job, a) -> None:
    if not a.raw:
        j.raw()  # raises if missing
        return
    src = Path(a.raw).expanduser().resolve()
    if not src.exists():
        raise SystemExit(f"raw clip not found: {src}")
    dst = j.raw_dir / src.name
    if dst.exists() and dst.stat().st_size == src.stat().st_size:
        j.say(f"intake: {dst.name} already on SSD (same size) — reused")
    else:
        j.say(f"intake: copying {src} -> {dst} (original is kept)")
        part = dst.with_name("." + dst.name + ".part")   # hidden: raw() skips it if the copy is interrupted
        # APFS clone: an independent copy that shares its blocks, so ~900 MB per video are not written twice.
        # cp falls back to a normal copy on another disk.
        if subprocess.run(["cp", "-c", "-p", str(src), str(part)], capture_output=True).returncode != 0:
            shutil.copy2(src, part)
        if sha1(src) != sha1(part):
            raise SystemExit("intake: hash mismatch after copy — copy NOT trusted, original untouched")
        os.replace(part, dst)
        j.say("intake: copy verified (sha1 match)")
    j.set_meta(job=j.name, format="dach-reels-talking-head", status="intake-complete",
               createdAt=j.meta().get("createdAt") or dt.datetime.now().isoformat(timespec="seconds"),
               raw_original=str(src), raw_ssd=str(dst), media_dir=str(j.media),
               source_fps=source_fps_warning(j, dst))


def source_fps_warning(j, path) -> str:
    """2026-12-14 (research item 9): the reel renders at 30 fps CFR. A 24/25 fps source is converted by
    duplicating frames -> a visible judder (1 repeated frame every 4-5). 29.97/30/50/60 are fine.
    WARN only — what to do about it (render those jobs at 25 fps, or shoot 30) is an owner decision."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    fr = r.stdout.strip().split(",")[0]
    try:
        n, d = (int(x) for x in fr.split("/"))
        fps = n / d if d else 0
    except ValueError:
        return fr
    if 23 < fps < 25.5:
        j.say(f"intake: WARN source is {fps:.3f} fps — the 30 fps render will repeat every 4th-5th frame "
              "(slight judder on motion). Prefer shooting at 30 fps.")
    else:
        j.say(f"intake: source {fps:.3f} fps — OK")
    return f"{fps:.3f}"


def profile_path(a) -> Path:
    """creator profile (profiles/<name>.json) — vocabulary/language/handle per creator (2026-12-14)"""
    p = ROOT / "profiles" / f"{a.profile}.json"
    if not p.exists():
        raise SystemExit(f"no creator profile {p} — copy profiles/default.json")
    return p


def s_transcribe(j: Job, a) -> None:
    if j.transcript().exists():
        j.say("transcribe: cached")
        return
    if a.transcriber == "local":
        j.run([VU_PY, ROOT / "pipeline/transcribe_local.py", j.raw(), "--edit-dir", j.edit, "--language", a.language])
        j.say("transcribe: LOCAL model — it leaves out repeated takes, so the cut must be checked by a person")
        return
    for wait in (10, 60, None):   # a dropped connection must not cost the video; failed calls are not billed
        try:
            j.run([VU_PY, VU / "helpers/transcribe.py", j.raw(), "--edit-dir", j.edit, "--language", a.language])
            return
        except SystemExit:
            if wait is None:
                raise
            j.say(f"transcribe: failed, trying again in {wait}s")
            time.sleep(wait)


def s_plan(j: Job, a) -> None:
    edl = j.edit / "edl.json"
    if edl.exists() and "plan" not in a.redo:
        j.say("plan: edl.json exists — reused (use --redo plan to regenerate; a hand-edited edl is preserved as edl.json.bak-*)")
    else:
        if edl.exists():
            shutil.copy2(edl, edl.with_suffix(f".json.bak-{dt.datetime.now():%Y%m%d-%H%M%S}"))
        j.run([VU_PY, ROOT / "pipeline/cut_planner.py", "--transcript", j.transcript(), "--audio", j.raw(),
               "--source", j.raw(), "-o", edl, "--report", j.edit / "cut_report.md",
               "--repaired-transcript", j.edit / "transcript_repaired.json", "--profile", profile_path(a)])
        shutil.copy2(j.edit / "cut_report.md", j.repo / "cut_report.md")
        shutil.copy2(edl, j.repo / "edl.json")
    if not a.accept_plan:
        j.set_meta(status="awaiting-cut-review")
        rep = (j.edit / "cut_report.md").read_text()
        n_review = rep.count("REVIEW")
        j.say(f"plan ready: {n_review} REVIEW decisions in projects/{j.name}/cut_report.md — "
              f"check them (edit {edl} if needed), then re-run with --accept-plan")
        raise SystemExit(0)


def s_compose(j: Job, a) -> None:
    clean, edl, repo_edl = j.edit / "clean.mp4", j.edit / "edl.json", j.repo / "edl.json"
    if clean.exists() and (j.edit / "edl_render.json").exists() and "compose" not in a.redo:
        return j.say("compose: clean.mp4 exists — reused")
    # a hand-fixed edl in the repo copy wins over the SSD one
    if repo_edl.exists() and repo_edl.stat().st_mtime > edl.stat().st_mtime + 1:
        shutil.copy2(edl, j.edit / f"edl.json.bak-{dt.datetime.now():%Y%m%d-%H%M%S}")
        shutil.copy2(repo_edl, edl)
        j.say("compose: using the newer hand-edited projects/<job>/edl.json")
    if clean.exists():
        shutil.copy2(clean, j.edit / f"clean.mp4.bak-{dt.datetime.now():%Y%m%d-%H%M%S}")
    r = j.run([VU_PY, ROOT / "pipeline/compose_cut.py", "--edl", edl, "--raw", j.raw(), "--work", j.edit, "--out", clean,
               "--beautify", str(a.beautify), "--grade", a.grade, "--room-tone-min-cuts", str(a.room_tone_min_cuts),
               "--light", str(a.light), "--punch", "1.075" if json.loads(profile_path(a).read_text(encoding="utf-8")).get("style") == "classic" else "1"])
    for line in r.stdout.splitlines():
        if line.startswith("compose:"):
            j.say(line)


def s_finalize(j, a):
    clean = j.edit / "clean.mp4"
    j.run([SYS_PY, ROOT / "pipeline/build_word_timings.py", "--edl", j.edit / "edl_render.json",
           "--transcript", j.edit / "transcript_repaired.json", "-o", j.repo / "word_timings.json"])
    # Remotion's asset server 404s on symlinks -> hardlink into the SSD public dir (same volume, 0 bytes)
    pub = j.env["work"] / "remotion-public" / j.name
    pub.mkdir(parents=True, exist_ok=True)
    link = pub / "clean.mp4"
    if link.exists() and not os.path.samefile(link, clean):
        shutil.move(str(link), str(link.with_name(f"clean.mp4.bak-{dt.datetime.now():%Y%m%d-%H%M%S}")))
    if not link.exists():
        os.link(clean, link)
    # face-aware crop for the split-screen window (any camera distance / orientation / person)
    fr = j.repo / "framing.json"
    if fr.exists():
        shutil.copy2(fr, j.repo / f"framing.json.bak-{dt.datetime.now():%Y%m%d-%H%M%S}")
    r = subprocess.run([str(VU_PY), str(ROOT / "pipeline/analyze_framing.py"), str(clean), "-o", str(fr)],
                       capture_output=True, text=True)
    if r.returncode not in (0, 2):
        j.say(f"finalize: WARNING framing analysis failed ({r.stderr.strip()[-300:]}) — fixed fallback crop will be used")
    else:
        fj = json.loads(fr.read_text())
        j.say(f"finalize: framing crop {fj['crop']} zoom {fj['zoom']}" + "".join(f"\n  WARN {w}" for w in fj["warnings"]))
    j.say(f"finalize: {clean} (Remotion: /public/{j.name}/clean.mp4 via SSD public dir, render with pipeline/render_reel.py)")
    j.set_meta(status="stage1-complete", clean=str(clean))


def fps_report(path) -> str:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=r_frame_rate,avg_frame_rate", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return r.stdout.strip()


def s_verify(j, a):
    fr = fps_report(j.edit / "clean.mp4")
    if fr.split(",")[:2] != ["30/1", "30/1"]:
        j.say(f"verify: FAIL clean.mp4 frame rate is {fr} (need constant 30/1 — judder in the 30 fps render)")
    else:
        j.say("verify: frame rate 30 fps constant — OK")
    # both checks always run; a failure stops the job (raised below), it is never just a log line
    bad = []
    for name, cmd in (("cut", [VU_PY, ROOT / "pipeline/verify_cut.py", j.edit / "clean.mp4", "--word-timings", j.repo / "word_timings.json",
                               "-o", j.repo / "cut_verify.json"]),
                      ("sync", [VU_PY, ROOT / "pipeline/verify_sync.py", "--edl", j.edit / "edl_render.json", "--raw", j.raw(),
                                "--video", j.edit / "clean.mp4", "-o", j.repo / "sync_verify.json"])):
        r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode:
            bad.append(name)
            j.say(f"verify: {name} FAILED {r.stderr.strip()[-300:]}")
    if bad:
        raise SystemExit(f"stage 1 verification failed: {', '.join(bad)} — see projects/{j.name}/*_verify.json")
    j.set_meta(status="stage1-verified")


FUNCS = {"intake": s_intake, "transcribe": s_transcribe, "plan": s_plan, "compose": s_compose,
         "finalize": s_finalize, "verify": s_verify}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--raw", help="raw clip path (copied to the SSD, original untouched)")
    ap.add_argument("--language", help="transcription language (default: the profile's, else de)")
    ap.add_argument("--transcriber", choices=["scribe", "local"], default="scribe",
                    help="local = no upload, no cost, but misses repeated takes (transcribe_local.py): check the cut yourself")
    ap.add_argument("--profile", default="default", help="creator profile name (profiles/<name>.json)")
    ap.add_argument("--accept-plan", action="store_true", help="continue past the cut-plan review stop")
    ap.add_argument("--redo", nargs="*", default=[], choices=STEPS + OLD_STEPS, help="re-run these steps (old outputs are backed up, not deleted)")
    ap.add_argument("--until", choices=STEPS, help="stop after this step")
    ap.add_argument("--beautify", type=float, default=0.3)
    ap.add_argument("--grade", default="neutral_punch")
    ap.add_argument("--light", type=float, default=0.9, help="colour cast + light on the face + calmer background (0 = off)")
    ap.add_argument("--room-tone-min-cuts", type=int, default=12)
    a = ap.parse_args()
    a.language = a.language or json.loads(profile_path(a).read_text(encoding="utf-8")).get("language") or "de"
    j = Job(a.job)
    # A redo of step N invalidates everything after it (stale cut.mp4 + fresh word_timings = silent
    # caption/beat desync). Same when the EDL was edited after the last render.
    redo = {"compose" if r in OLD_STEPS else r for r in a.redo}
    cut, edl = j.edit / "edl_render.json", j.edit / "edl.json"
    repo_edl = j.repo / "edl.json"
    newest_edl = max((p.stat().st_mtime for p in (edl, repo_edl) if p.exists()), default=0)
    if cut.exists() and newest_edl > cut.stat().st_mtime + 1:
        j.say("EDL changed after the last render -> re-running compose and everything after it")
        redo.add("compose")
    if redo:
        first = min(STEPS.index(r) for r in redo)
        redo |= {s for s in STEPS[first:] if s not in ("intake", "transcribe")}
        if "plan" in redo and "plan" not in a.redo:
            redo.discard("plan")      # never regenerate a (possibly hand-edited) EDL implicitly
    a.redo = sorted(redo, key=STEPS.index)
    if a.redo:
        j.say("redo: " + ", ".join(a.redo))
    for name in STEPS:
        j.say(f"== {name}")
        FUNCS[name](j, a)
        if a.until == name:
            break
    j.say("stage 1 done")


if __name__ == "__main__":
    main()
