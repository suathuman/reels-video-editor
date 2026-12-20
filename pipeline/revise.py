#!/usr/bin/env python3
"""Revise a finished/planned job by instruction (2026-12-14) — the chat-revision loop the market agents
have (Submagic Iris: every change is an undoable version, it says what it changed and what it left alone,
and remembers preferences across videos). Ours, deterministic around one model call:

  python3.12 pipeline/revise.py --job <job> "Panel 3 raus, Hook-Text kürzer, keine Soundeffekte"
  python3.12 pipeline/revise.py --job <job> --undo            # restore the previous plan version
  python3.12 pipeline/revise.py --job <job> --list            # show the version history

- The current plan.json is archived as projects/<job>/plan_versions/plan.vNNN.json BEFORE any change.
- The model (headless `claude -p`, no tools) returns the full revised plan + "_changes" (what changed /
  what was kept) + optional "_remember" (a GENERAL preference, e.g. "always fewer panels") which is appended
  to the creator profile's "preferences" (profile backed up first). auto_plan.py feeds those preferences to
  every future plan.
- The revised plan goes through the same validator (plan_beats apply); errors are fed back (<= 3 attempts).
  If no valid revision comes out, the previous plan is restored automatically.
- --render re-renders afterwards (render_reel.py; run nothing else heavy in parallel).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_images  # noqa: E402
import plan_beats  # noqa: E402
import scenes  # noqa: E402
from auto_plan import ask_model, available_assets, extract_json  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PY = shutil.which("python3.12") or sys.executable

PROMPT = """You revise the edit plan of an automatic short-form video editor (German talking-head reels,
graphics around or instead of the speaker, see the brief). Apply the USER INSTRUCTION to the CURRENT PLAN and output ONLY one JSON object: the complete
revised plan (same schema as the current plan), plus
  "_changes": list of short strings — what you changed AND what you deliberately left alone,
  "_remember": null, or ONE short general preference sentence if the instruction states a lasting taste
               ("always/never/in general/immer/nie/her zaman/asla" or clearly about style in general).
Change only what the instruction asks; keep every other field identical. All rules from the brief still
apply (available panel types: @TYPES@; word indexes and words must match the transcript, first panel at #0, no '|').
If the panels have a `layout`, the plan is a mixed edit: keep a layout on every panel and the shares of its style; to remove a graphic, turn its
panel into {"layout": "solo", "type": "speaker"} (or drop it if its neighbour is already solo).
""".replace("@TYPES@", "; ".join(f"{k} = {v['use']}" for k, v in plan_beats.PANELS.items() if k != "object_showcase" and k not in plan_beats.scenes.WAITING_PANELS))


def say(m: str) -> None:
    print(f"[revise {dt.datetime.now():%H:%M:%S}] {m}", flush=True)


def versions_dir(job: Path) -> Path:
    d = job / "plan_versions"
    d.mkdir(exist_ok=True)
    return d


def archive(job: Path) -> Path:
    d = versions_dir(job)
    n = len(list(d.glob("plan.v*.json"))) + 1
    dst = d / f"plan.v{n:03d}.json"
    shutil.copy2(job / "plan.json", dst)
    return dst


def apply_plan(job_name: str, plan_path: Path, profile: str, public: Path) -> tuple[int, str]:
    r = subprocess.run([PY, ROOT / "pipeline/plan_beats.py", "apply", "--job", job_name, "--plan", plan_path,
                        "--profile", profile, "--public-dir", public], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("instruction", nargs="?")
    ap.add_argument("--profile", default="default")
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--no-remember", action="store_true",
                    help="never store a preference (used for automatic quality fixes: they are not the creator's taste)")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--model")
    a = ap.parse_args()
    job = ROOT / "projects" / a.job
    plan_path = job / "plan.json"
    public = Path(os.environ["VE_WORK"]) / "remotion-public" if "VE_WORK" in os.environ else ROOT / "remotion/public"
    if not plan_path.exists():
        sys.exit(f"no {plan_path} — run make_reel.py first")

    if a.list:
        for v in sorted(versions_dir(job).glob("plan.v*.json")):
            d = json.loads(v.read_text(encoding="utf-8"))
            print(v.name, "|", "; ".join(d.get("_changes") or [d.get("_generated", "")])[:160])
        print("current plan.json |", "; ".join(json.loads(plan_path.read_text()).get("_changes") or ["(original)"])[:160])
        return 0

    if a.undo:
        vs = sorted(versions_dir(job).glob("plan.v*.json"))
        if not vs:
            sys.exit("no earlier version to restore")
        archive(job)                       # the current one is kept too — undo is itself undoable
        shutil.copy2(vs[-1], plan_path)
        rc, out = apply_plan(a.job, plan_path, a.profile, public)
        say(f"restored {vs[-1].name} -> plan.json (apply rc {rc})")
        return rc

    if not a.instruction:
        sys.exit("give an instruction, or --undo / --list")
    current = json.loads(plan_path.read_text(encoding="utf-8"))
    subprocess.run([PY, ROOT / "pipeline/plan_beats.py", "brief", "--job", a.job, "--profile", a.profile]
                   + ([] if scenes.is_mixed(current) else ["--classic"]), capture_output=True)
    brief = (job / "plan_brief.md").read_text(encoding="utf-8")
    saved = archive(job)
    say(f"current plan archived as {saved.name}")
    base = (PROMPT + gen_images.planner_note(a.job, a.profile) + "\nAVAILABLE_ASSETS:\n" + "\n".join(f"- {x}" for x in available_assets(public, a.job, json.loads((ROOT / "projects" / a.job / "word_timings.json").read_text(encoding="utf-8"))))
            + "\n\n=== USER INSTRUCTION ===\n" + a.instruction
            + "\n\n=== CURRENT PLAN ===\n" + json.dumps(current, ensure_ascii=False, indent=1)
            + "\n\n=== BRIEF ===\n" + brief)
    feedback = ""
    for attempt in range(1, a.attempts + 1):
        try:
            plan = extract_json(ask_model(base + feedback, a.model, 600))
        except Exception as e:  # noqa: BLE001 — any model/parse failure is retried with feedback
            say(f"attempt {attempt}: no usable answer ({e})")
            feedback = "\n\n=== Output ONLY the JSON object. ==="
            continue
        remember = plan.pop("_remember", None)
        plan["_revised"] = f"{dt.datetime.now().isoformat(timespec='seconds')}: {a.instruction}"
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        rc, out = apply_plan(a.job, plan_path, a.profile, public)
        if rc == 0:
            for c in plan.get("_changes") or []:
                say("  · " + c)
            if remember and not a.no_remember:
                prof_p = ROOT / "profiles" / f"{a.profile}.json"
                shutil.copy2(prof_p, prof_p.with_name(f"{prof_p.name}.bak-{dt.datetime.now():%Y%m%d-%H%M%S}"))
                prof = json.loads(prof_p.read_text(encoding="utf-8"))
                prefs = prof.setdefault("preferences", [])
                if remember not in prefs:
                    prefs.append(remember)
                prof_p.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
                say(f"remembered for future videos: {remember}")
            say("revision applied (package.json updated)")
            if a.render:
                return subprocess.run([PY, ROOT / "pipeline/render_reel.py", "--job", a.job]).returncode
            say(f"render with: python3.12 pipeline/render_reel.py --job {a.job}")
            return 0
        errs = [l.strip() for l in out.splitlines() if "ERROR" in l or "FAIL" in l]
        say(f"attempt {attempt}: validator rejected the revision ({len(errs)} problem(s))")
        feedback = ("\n\n=== YOUR PREVIOUS ANSWER ===\n" + json.dumps(plan, ensure_ascii=False)
                    + "\n=== REJECTED BY THE VALIDATOR — fix these, keep the rest ===\n" + "\n".join(errs[:30]))
    shutil.copy2(saved, plan_path)
    apply_plan(a.job, plan_path, a.profile, public)
    say(f"no valid revision — previous plan restored from {saved.name}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
