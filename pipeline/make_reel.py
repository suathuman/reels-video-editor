#!/usr/bin/env python3
"""One non-interactive entry point: raw clip -> finished reel, resumable, with a machine-readable result.

Added 2026-12-14 as the "app-shaped" layer (the user plans an app where any creator can edit their own
videos). It does not duplicate any logic: it inspects the job's state and runs the next stage
(run_stage1.py -> plan_beats.py -> render_reel.py). Every call writes projects/<job>/result.json:

  {"job":..., "state": "needs_cut_review" | "needs_plan" | "needs_review" | "done" | "failed",
   "next_action": "...human/LLM step that is needed, in words...",
   "stages": {"stage1": {...}, "plan": {...}, "render": {...}}, "warnings": [...], "outputs": {...}}

The two judgment steps are explicit stop points (these are what an app must provide UI/LLM for):
  1. needs_cut_review — the cut planner's REVIEW lines (retakes, fragments, laugh vs filler).
     Continue with --accept-cut once reviewed (or edit the EDL first).
  2. needs_plan — panels, hook-band text, CTA, caption fixes: projects/<job>/plan.json, written from
     projects/<job>/plan_brief.md (by Claude in a session; by an API call in an app).
Usage:
  python3.12 pipeline/make_reel.py --job J --raw /path/clip.MOV      # new job: runs to the first stop
  python3.12 pipeline/make_reel.py --job J --accept-cut              # cut reviewed -> finish stage 1
  python3.12 pipeline/make_reel.py --job J                           # plan.json present -> package+render
With --auto (or --review) visual_review.py looks at the finished frames; blocking defects get up to two automatic plan
revisions + re-render, and if they remain the state is needs_review: a person has to watch the video.
Exit code: 0 done, 10 waiting for a judgment step, 1 failed.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import fcntl
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import own_media  # noqa: E402
SYS_PY = sys.executable


def venv_py() -> str:
    return os.environ.get("VE_PY") or str(ROOT / ".claude/skills/video-use/.venv/bin/python")


REVISIONS = 2  # each costs one re-render (~2.5 min)
STEP_TIMEOUT = 3600  # s; a hung child (network, Chrome) fails the job instead of blocking forever


def run(cmd: list[str], log: Path) -> tuple[int, str]:
    # own process group: on timeout the whole tree (npx -> node -> Chrome, ffmpeg) is stopped, not just the parent
    p = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT,
                         start_new_session=True)
    try:
        out, _ = p.communicate(timeout=STEP_TIMEOUT)
        rc = p.returncode
    except BaseException as e:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            out, _ = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out, _ = p.communicate()
        if not isinstance(e, subprocess.TimeoutExpired):
            raise
        out, rc = (out or "") + f"\nerror: step timed out after {STEP_TIMEOUT}s", 124
    with log.open("a", encoding="utf-8") as f:
        f.write(f"\n$ {' '.join(map(str, cmd))}\n{out}")
    return rc, out


def meta(job: Path) -> dict:
    p = job / "job.json"
    return json.loads(p.read_text()) if p.exists() else {}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--raw")
    ap.add_argument("--transcriber", choices=["scribe", "local"], help="local = on this Mac, free; the cut then needs a human check")
    ap.add_argument("--language", help="default: the creator profile's language, else de")
    ap.add_argument("--profile", default="default", help="creator profile name (profiles/<name>.json)")
    ap.add_argument("--accept-cut", action="store_true", help="the cut plan's REVIEW lines were checked")
    ap.add_argument("--no-render", action="store_true", help="stop after writing package.json")
    ap.add_argument("--auto", action="store_true",
                    help="fully automatic: accept the planner's cut decisions (unless the cut ratio is out of band), "
                         "write plan.json with pipeline/auto_plan.py, render. Every REVIEW line is kept as a warning.")
    ap.add_argument("--max-cut-ratio", type=float, default=40.0,
                    help="--auto stops for a human if the cut ratio excl. dead air exceeds this (CUT-SYSTEM.md band)")
    ap.add_argument("--review", action="store_true", help="visual review + one automatic revision (always on with --auto)")
    a = ap.parse_args()
    if "VE_WORK" not in os.environ:
        print("error: source pipeline/ssd_env.sh first (all media lives on the SSD work area)", file=sys.stderr)
        return 1
    job = ROOT / "projects" / a.job
    job.mkdir(parents=True, exist_ok=True)
    # one make_reel per job; the OS drops the lock when this process ends, so a crash never leaves a stale one
    lock = open(job / ".make_reel.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print(f"error: make_reel is already running for {a.job}", file=sys.stderr)
        return 1
    # children run in their own session: turn a stop request into an exception so run() stops them too
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, lambda n, _f: sys.exit(128 + n))
    logs = Path(os.environ["VE_LOGS"])
    log = logs / f"make_reel-{a.job}-{dt.datetime.now():%Y%m%d-%H%M%S}.log"
    res: dict = {"job": a.job, "started": dt.datetime.now().isoformat(timespec="seconds"), "stages": {},
                 "warnings": [], "outputs": {}, "log": str(log)}

    def finish(state: str, next_action: str | None, code: int) -> int:
        res.update(state=state, next_action=next_action, finished=dt.datetime.now().isoformat(timespec="seconds"))
        tmp = job / "result.json.tmp"
        tmp.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, job / "result.json")
        print(json.dumps({k: res[k] for k in ("job", "state", "next_action")}, ensure_ascii=False))
        for w in res["warnings"]:
            print(f"  warning: {w}")
        return code

    # ---------------- stage 1
    status = meta(job).get("status", "")
    if status != "stage1-verified":   # "complete" = verification failed or never ran -> run it (finished steps are reused)
        cmd = [venv_py(), ROOT / "pipeline/run_stage1.py", "--job", a.job, "--profile", a.profile]
        if a.language:
            cmd += ["--language", a.language]
        if a.raw:
            cmd += ["--raw", a.raw]
        if a.transcriber:
            cmd += ["--transcriber", a.transcriber]
        if a.accept_cut:
            cmd += ["--accept-plan"]
        rc, out = run(cmd, log)
        status = meta(job).get("status", "")
        res["stages"]["stage1"] = {"rc": rc, "status": status}
        if rc != 0:
            res["warnings"].append(out.strip().splitlines()[-1] if out.strip() else "stage 1 failed")
            return finish("failed", "see log", 1)
        if status == "awaiting-cut-review" and a.auto:
            report = job / "cut_report.md"
            txt = report.read_text(encoding="utf-8") if report.exists() else ""
            m = re.search(r"cut ratio excl\. dead air[^:]*:\s*([\d.]+)%", txt) or re.search(r"cut ratio[^:]*:\s*([\d.]+)%", txt)
            ratio = float(m.group(1)) if m else None
            res["warnings"] += ["auto-accepted " + l.strip("- ").strip() for l in txt.splitlines()
                                if l.startswith("- REVIEW")]
            tr = next(iter((Path(os.environ["VE_JOBS"]) / a.job / "edit/transcripts").glob("*.json")), None)
            if tr and json.loads(tr.read_text(encoding="utf-8")).get("engine"):
                res["outputs"]["cut_report"] = str(report)
                return finish("needs_cut_review", "local transcript: repeated takes may be missing from it and would stay in the "
                              f"video. Listen to the cut against {report}, then re-run with --accept-cut", 10)
            broken = re.search(r"BROKEN-OFF WORDS KEPT.*", txt)
            if broken:
                res["outputs"]["cut_report"] = str(report)
                return finish("needs_cut_review", f"--auto: {broken.group(0)} — an aborted sentence may have stayed in; check {report}, "
                              "then re-run with --accept-cut", 10)
            if ratio is not None and ratio > a.max_cut_ratio:
                res["outputs"]["cut_report"] = str(report)
                return finish("needs_cut_review", f"--auto: cut ratio {ratio:.1f}% > {a.max_cut_ratio:.0f}% — too "
                              f"aggressive to accept unseen; review {report}, then re-run with --accept-cut", 10)
            # strongest spoken sentence to the front, if two blind comparisons agree; on any problem the order stays
            rc, out = run([sys.executable, ROOT / "pipeline/hook_lift.py", "--job", a.job], log)
            res["stages"]["hook_lift"] = {"rc": rc}
            if rc == 0 and "moves to the front" in out:
                res["warnings"].append(next(l for l in out.splitlines() if "moves to the front" in l).split("  {")[0])
            elif rc != 0:
                res["warnings"].append("hook_lift failed, sentence order unchanged")
            rc, out = run(cmd + ["--accept-plan"], log)
            status = meta(job).get("status", "")
            res["stages"]["stage1"] = {"rc": rc, "status": status, "auto_accepted_cut": True, "cut_ratio": ratio}
            if rc != 0:
                res["warnings"].append(out.strip().splitlines()[-1] if out.strip() else "stage 1 failed")
                return finish("failed", "see log", 1)
        if status == "awaiting-cut-review":
            report = job / "cut_report.md"
            n = report.read_text(encoding="utf-8").count("REVIEW") if report.exists() else 0
            res["outputs"]["cut_report"] = str(report)
            return finish("needs_cut_review",
                          f"review {n} REVIEW decisions in {report} (edit the EDL if needed), then re-run with --accept-cut", 10)
        for line in out.splitlines():
            if "FAIL" in line or "WARN" in line:
                res["warnings"].append(line.strip())
    res["stages"]["stage1"] = {**res["stages"].get("stage1", {}), "status": meta(job).get("status")}
    cv = job / "cut_verify.json"
    if cv.exists():
        c = json.loads(cv.read_text())
        res["stages"]["stage1"]["cut_verify"] = {"pass": c.get("pass"), "lufs": c.get("lufs"), "fail": c.get("fail")}
        res["warnings"] += [f"cut: {w}" for w in c.get("warn", [])]
        if c.get("pass") is False:
            return finish("failed", f"the cut failed verification ({'; '.join(c.get('fail') or [])}) — "
                          "fix the EDL (projects/<job>/edl.json) and re-run stage 1", 1)
    clean = Path(meta(job).get("clean") or "")
    if clean.is_file():
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=r_frame_rate,avg_frame_rate", "-of", "csv=p=0", str(clean)], capture_output=True, text=True)
        if r.stdout.strip().split(",")[:2] != ["30/1", "30/1"]:
            return finish("failed", f"clean.mp4 is not constant 30 fps ({r.stdout.strip()}) — re-run stage 1 from render "
                          "(--redo compose); old cuts were made at 24 fps", 1)
    # words the recogniser was unsure about get a second listen before anything points at them (local, ~20 s)
    if not (job / "plan.json").exists() or (job / "second_opinion.json").exists():
        rc, out = run([venv_py(), ROOT / "pipeline/second_opinion.py", "--job", a.job, "--language",
                       a.language or json.loads((ROOT / "profiles" / f"{a.profile}.json").read_text(encoding="utf-8")).get("language") or "de"], log)
        res["stages"]["second_opinion"] = {"rc": rc}
        res["warnings"] += ["caption " + l.split("second_opinion: ", 1)[1] for l in out.splitlines() if l.startswith("second_opinion: ") and "' -> '" in l]
        if rc != 0:
            res["warnings"].append("second listen failed: doubtful caption words were not checked")
    op = job / "opening.json"
    if not op.exists() or op.stat().st_mtime < (job / "word_timings.json").stat().st_mtime:
        run([venv_py(), ROOT / "pipeline/verify_opening.py", "--video", Path(os.environ["VE_JOBS"]) / a.job / "edit/clean.mp4",
             "--words", job / "word_timings.json", "-o", op], log)
    if op.exists():
        res["warnings"] += [f"opening: {w}" for w in json.loads(op.read_text(encoding="utf-8"))["findings"]]
    fr = job / "framing.json"
    if fr.exists():
        res["warnings"] += [f"framing: {w}" for w in json.loads(fr.read_text()).get("warnings", [])]

    # ---------------- plan
    plan = job / "plan.json"
    public = Path(os.environ["VE_WORK"]) / "remotion-public"
    clip = a.raw or meta(job).get("raw_original")
    own, problems = own_media.collect(Path(clip), a.job, public) if clip and a.auto else ([], [])
    res["warnings"] += [f"own recording: {x}" for x in problems]
    if own:
        res["stages"]["own_media"] = own
    if own and plan.exists():   # recordings added after the first version: only the fitting panels change
        rc, out = run([SYS_PY, ROOT / "pipeline/revise.py", "--job", a.job, "--profile", a.profile, "--no-remember",
                       "The creator added own recordings: " + ", ".join(own) + ". Show each one as a ui_screenshot panel at the moment its "
                       "subject is talked about, replacing the panel there (if the panels have a layout: layout full, then back to the speaker). Keep everything else."], log)
        if rc != 0:
            res["warnings"].append("the added recordings could not be worked into the plan")
    if not plan.exists() and a.auto:
        rc, out = run([SYS_PY, ROOT / "pipeline/auto_plan.py", "--job", a.job, "--profile", a.profile,
                       "--public-dir", Path(os.environ["VE_WORK"]) / "remotion-public"], log)
        res["stages"]["auto_plan"] = {"rc": rc}
        if rc != 0:
            return finish("needs_plan", f"auto_plan could not produce a valid plan — see {log}; fix {plan} by hand "
                          "and re-run", 10)
    if not plan.exists():
        rc, out = run([SYS_PY, ROOT / "pipeline/plan_beats.py", "brief", "--job", a.job], log)
        res["outputs"]["plan_brief"] = str(job / "plan_brief.md")
        return finish("needs_plan", f"write {plan} from {job / 'plan_brief.md'} (panels, hook band, CTA, caption fixes), "
                      "then re-run", 10)
    if a.auto and not (job / "hooks.json").exists() and not (Path(os.environ["VE_WORK"]) / "outputs" / f"{a.job}.final.mp4").exists() \
            and json.loads(plan.read_text(encoding="utf-8")).get("_generated"):
        rc, out = run([SYS_PY, ROOT / "pipeline/hook_lab.py", "--job", a.job], log)   # never fails the video
        res["stages"]["hook_lab"] = {"rc": rc, "result": (out.strip().splitlines() or [""])[-1]}
    rc, out = run([SYS_PY, ROOT / "pipeline/plan_beats.py", "apply", "--job", a.job, "--plan", plan, "--profile", a.profile,
                   "--public-dir", Path(os.environ["VE_WORK"]) / "remotion-public"], log)
    res["stages"]["plan"] = {"rc": rc}
    res["warnings"] += [l.strip() for l in out.splitlines() if l.startswith("WARN")]
    if rc != 0:
        res["stages"]["plan"]["errors"] = [l for l in out.splitlines() if l.startswith("ERROR") or "FAIL" in l]
        return finish("failed", f"fix {plan} (see errors) and re-run", 1)
    res["outputs"]["package"] = str(job / "package.json")
    if a.no_render:
        return finish("planned", "render with pipeline/render_reel.py", 0)

    # what only a new recording can repair (advice for the daily report, ~25 s of model time, never stops a video)
    rn = job / "recording_notes.json"
    if a.auto and (not rn.exists() or rn.stat().st_mtime < (job / "word_timings.json").stat().st_mtime):
        run([SYS_PY, ROOT / "pipeline/recording_notes.py", "--job", a.job, "--profile", a.profile], log)

    # ---------------- render + gates (returns an exit code on failure, None when every gate passed)
    frozen: list[dict] = []   # what the M8 gate found in the latest render

    def render_and_gate() -> int | None:
        frozen.clear()
        res["warnings"] = [w for w in res["warnings"] if not w.startswith("motion")]   # only what is true for the latest render
        rc, out = run([SYS_PY, ROOT / "pipeline/render_reel.py", "--job", a.job], log)
        res["stages"]["render"] = {"rc": rc}
        if rc != 0:
            res["warnings"].append((out.strip().splitlines() or ["render failed"])[-1])
            return finish("failed", "see log", 1)
        final = Path(os.environ["VE_WORK"]) / "outputs" / f"{a.job}.final.mp4"
        qc = final.with_suffix(".qc.json")
        res["outputs"]["final"] = str(final)
        if qc.exists():
            q = json.loads(qc.read_text())
            bad = [k for k, v in q.get("checks", {}).items() if isinstance(v, dict) and v.get("pass") is False]
            res["stages"]["render"]["qc_failed"] = bad
            res["warnings"] += [f"qc: {k} failed" for k in bad]
            if bad:
                return finish("failed", f"export QC failed: {', '.join(bad)} — see {qc}", 1)
        sp = job / "sync_final.json"  # sync gate on the finished video (render_reel runs verify_sync.py after QC)
        if sp.exists():
            sy = json.loads(sp.read_text())
            res["stages"]["render"]["sync_max_ms"] = sy.get("max_abs_lag_ms")
            if not sy.get("pass"):
                return finish("failed", f"captions/panels out of sync in the final video: {'; '.join(sy['fail'][:3])} — see {sp}", 1)
        m8p = job / "motion_m8.json"  # M8 gate (render_reel runs verify_motion_m8.py after QC)
        if m8p.exists():
            m8 = json.loads(m8p.read_text())
            if abs(float(m8.get("video_mtime") or 0) - final.stat().st_mtime) > 1:
                res["warnings"].append("motion M8 report is stale (checked a different/older final) — ignoring it")
                m8 = {"status": "STALE"}
            res["stages"]["render"]["motion_m8"] = m8.get("status")
            res["warnings"] += [f"motion: top region frozen {s:.1f}-{e:.1f}s" for s, e in m8.get("freezes_top_region", [])]
            res["warnings"] += [f"motion: {h['panel']} {h['start']}-{h['end']}s looks the same at start and end"
                                for h in m8.get("holds", []) if not h.get("ok")]
            if m8.get("status") == "FAIL" and (a.auto or a.review):   # a plan problem: the revision loop below can fix it
                for s, e in m8["freezes_top_region"]:
                    h = next((h for h in m8["holds"] if h["start"] <= (s + e) / 2 < h["end"]), {})
                    frozen.append({"t": round(s, 1), "panel": h.get("panel"), "severity": "block", "what": f"the {h.get('panel')} panel stands "
                                   f"still from {s:.1f} to {e:.1f}s", "fix": "use another panel type for this moment or give it status_lines"})
            elif m8.get("status") == "FAIL":
                return finish("failed", f"motion M8 gate failed (top panel region frozen) — see {m8p}", 1)
        else:
            res["warnings"].append("motion M8 gate did not run — no projects/<job>/motion_m8.json")
        return None

    failed = render_and_gate()
    if failed is not None:
        return failed
    if not a.auto and not a.review:
        return finish("done", None, 0)

    # ---------------- visual review: the model looks at the finished frames; up to REVISIONS automatic plan revisions, then a human
    vr = job / "visual_review.json"
    for attempt in range(1, REVISIONS + 2):
        rc, out = run([SYS_PY, ROOT / "pipeline/visual_review.py", "--job", a.job], log)
        if rc not in (0, 2):
            res["stages"]["visual_review"] = {"status": "did_not_run"}
            return finish("needs_review", f"the visual review did not run (see {log}) — watch the video before posting", 10)
        rep = json.loads(vr.read_text(encoding="utf-8"))
        block = frozen + [f for f in rep["findings"] if f["severity"] == "block"]
        res["stages"]["visual_review"] = {"status": rep["status"], "round": attempt, "blocking": block,
                                          "fixed_automatically": attempt > 1 and not block}
        if not block:
            break
        todo = "; ".join(f"{f['t']}s panel {f.get('panel')}: {f['what']} Fix: {f['fix']}" for f in block)
        if attempt > REVISIONS:
            return finish("needs_review", f"visual review still blocks after {REVISIONS} automatic revisions: {todo}", 10)
        rc, out = run([SYS_PY, ROOT / "pipeline/revise.py", "--job", a.job, "--profile", a.profile, "--no-remember",
                       "A quality reviewer looked at the rendered video and rejected it. Fix exactly these defects by changing "
                       "texts, panel types or word_index, keep everything else. If a fix asks for a layout change you can't make, "
                       "avoid the defect instead (shorter text, other panel type). Defects: " + todo], log)
        if rc != 0:
            return finish("needs_review", f"automatic revision failed; visual review found: {todo}", 10)
        failed = render_and_gate()
        if failed is not None:
            return failed
    res["warnings"] += [f"visual (minor): {f.get('t')}s {f['what']}" for f in rep["findings"]]
    res["warnings"] += [f"PRIVACY, please look (nothing was blurred): {x.get('t')}s {x['what']}" for x in rep.get("privacy") or []]
    res["footage_wanted"] = [f"{f.get('t')}s: {f['fix']}" for f in rep["findings"] if f.get("fix_by") == "footage"]
    return finish("done", None, 0)


if __name__ == "__main__":
    sys.exit(main())
