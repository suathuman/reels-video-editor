#!/usr/bin/env python3
"""Write projects/<job>/plan.json automatically (2026-12-14) — the last hand-written step of the pipeline.

The plan (panels, hook band, CTA, keywords, caption fixes) is a CONTENT judgment: panels must be specific
to what THIS video says (project rule: no generic templates). So it is not a heuristic — it is a language-
model call, fed the same plan_brief.md a human planner reads (transcript with #word indexes, panel
catalog, rules, scored hook candidates), via headless Claude Code (`claude -p`, no tools, no session
written to disk, no new API key). The result goes through the existing validator (`plan_beats.py apply`:
word-index match, dwell, required fields, keyword spoken, assets exist, verify_word_beats/pacing/copy);
its ERROR lines are fed back for repair, at most --attempts times. Never overwrites a plan without a .bak.

  python3.12 pipeline/auto_plan.py --job <job> [--profile default] [--attempts 3] [--model ...]
exit 0 = valid plan applied (package.json written); 1 = no valid plan after all attempts (plan kept for review)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_images  # noqa: E402
import own_media  # noqa: E402
import brand_sites  # noqa: E402
import plan_beats  # noqa: E402
import scenes  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PY = shutil.which("python3.12") or sys.executable

INSTRUCTIONS = """You are the planner of an automatic short-form video editor (German talking-head explainer
reels, split screen: a content panel on top, the speaker below, captions on the seam).
Read the brief below and output ONLY one JSON object (no prose, no code fences) with the keys:
  topic (one of the topics in the brief: what this video is about),
  hook_band_text (3-7 words, <=32 chars, punchy compression of the hook, in the video's language, or null),
  cta_text (the spoken CTA as ONE short correct sentence, <= 44 chars, keyword in quotes and unchanged; repair slips and
              word order of the speech, e.g. "dann ich schick's dir" -> "dann schick ich's dir"; null if no CTA is spoken),
  keywords (3-6 POWER words/phrases copied EXACTLY as spoken: numbers, results, tool names, the punchline),
  word_fixes (object {"<index>": "<corrected word incl. punctuation>"} ONLY for clear ASR mishearings,
              e.g. the brief's "possible mishearings"; {} if none),
  panels (list; each: word_index, word (= the word shown at that #index, copied exactly), type, and the
          fields that type requires).
Hard rules: follow every rule in the brief. First panel at word #0. word_index strictly increasing.
Each panel 2-7 s on screen (aim 3-6). Every panel must illustrate what is SAID at that moment in THIS
video — concrete facts, numbers, tool names from the transcript; never generic filler. Vary panel types
(do not use the same type more than 3 times in a row). No '|' anywhere, no ';' inside status lines.
Every on-screen text must be correct and complete in the video's language, even where the speaker slipped; no panel may repeat what the
previous one already shows, never the same panel type twice in a row, strike_card at most twice per video, pixel_terminal at most twice per video and only with a subtitle or status_lines.
The CTA bar already shows the comment keyword, so the last panel shows what the viewer GETS
(a prompt_bar with only the keyword in it is a wasted panel).
Short on-screen texts (titles <= 28 chars, status lines <= 34 chars). Use the video's own language.
Real logos: never set a logo yourself — a brand_card whose brand_name is in the brief's "Brands spoken"
list gets its real logo automatically; when a listed brand is the subject of a sentence, a brand_card there is
usually the best panel. Never show real people.
ui_screenshot: src from AVAILABLE_ASSETS = the creator's OWN recordings and screenshots, named after what they show: use each one
once, at the moment its subject is talked about (real footage beats every other panel). There are no generated pictures.
The FIRST frame is the video's cover in the feed: an own recording if there is one, else the panel that shows what the hook is about.
"""


MIXED = """You are the editor of short vertical talking-head videos (German, one creator speaking to the camera). You decide, sentence by
sentence, whether the viewer should see ONLY the speaker, the speaker with something small next to them, or for a few seconds only
the thing that is being talked about. The creator's wish, in their words: not an animation that covers half the screen from start to
end; sometimes only me; things beside, above or below me; sometimes a full-screen picture or clip while I keep talking, then me
again; plain where plain is enough, but rich and varied as a whole; every element in the right place, in the right size, fitting to me.
Read the brief below and output ONLY one JSON object (no prose, no code fences) with the keys:
  analysis (FIRST understand the video, then edit it; everything after this key must follow from it):
    kind (what it is: tutorial, opinion, story, warning, demo, list, comparison, sale ...), viewer (who it is for and what they feel at the start),
    arc (the parts in order: from/to word index, role = hook | problem | turn | explanation | proof | punchline | cta, energy 1-5 taken from the
    words and the notes on delivery, show = what a viewer needs to SEE there, or "face" if the face says it best),
    peak (word index of the one moment the video is about; it gets the strongest treatment of the whole edit),
    idea (one sentence: the edit concept of THIS video, e.g. "calm confession, only at the proof the recording fills the screen"),
  topic, style, skin, pace, mood, captions (explained in the brief; they follow from kind, energy and viewer, not from habit),
  hook_band_text (3-7 words, <=32 chars, punchy compression of the hook, in the video's language, or null),
  cta_text (the spoken CTA as ONE short correct sentence, <= 44 chars, keyword in quotes and unchanged; null if no CTA is spoken),
  keywords (3-6 POWER words/phrases copied EXACTLY as spoken), word_fixes (object {"<index>": "<corrected word incl. punctuation>"}
  ONLY for clear ASR mishearings; {} if none),
  panels (the whole video as a list of scenes; each: word_index, word (= the word at that #index, copied exactly), layout, type, slot
  where it applies, and the fields the type requires).
How to decide: go through the sentences. What would a good editor cut to here? A feeling, an opinion, a joke, the punchline: solo. A term,
a number, a tool name: a logo or a small card, for as long as it is talked about, then gone. Something DONE on a screen: the matching working screen, full or split. Something one can SEE (the creator's own recording, a real website): full, 1.5-4 s. Three or more steps, a list of three, a chart, two sides compared with facts: split. "Not this but that" (strike_card) and one short prompt: card.
THE CREATOR ABOUT THE LAST EDITS: "too little was added, we wanted variety, but I saw little material in all of them: animation, photo, screen,
logo and so on. The Claude screen that typed what I said was better." So: go through the transcript and list every THING in it (tool, file, app, message,
person, step, place, result). Each gets its own picture at its word, every one of a different kind: the working screens claude_window, workflow, chat,
file, code_scan, app_build, calendar, ad_post, people first, then the real website, the logo, a chart; text cards last. If the video is about
giving an AI an instruction, claude_window with that very instruction is a must.
Contrast makes an edit: after a quiet stretch one big insert; around the peak take everything away or fill the whole screen, nothing half.
Spread them over the WHOLE video. The creator's complaint about earlier edits: "nothing comes for a long time, then many graphics one after
another, then nothing again". The distances between graphics should feel alike, with the speaker alone in between; what varies is the KIND, the
place and the length. Write down the seconds before you answer: no long empty stretch, no cluster.
The first 3 seconds decide: hook text and picture must open a question whose answer comes later. About the middle, something new has to
happen. The one thing the video is ABOUT (a file, a workflow, a product, a message) must be SEEN once while it is explained: a file as
`file` with its real spoken contents, an instruction as claude_window, a tool as its website (the strongest insert or the turn), and the last graphic shows what the viewer takes away.
Nothing may look like an automatic template: a card with three words that say nothing new is worse than no card. Prefer real things (a real
recording, the real website of a tool while it is named, a real logo, a real number from the sentence) and nothing invented: there are no generated pictures, 3D scenes or symbols (the creator: "I don't want things that look this artificial").
No real thing and no working screen fits? Then the speaker alone is the better picture. A spoken RESULT (money earned or
saved, time saved, customers) is what people stay for: give it the biggest moment, but only exactly as it was said, nothing promised, nothing added.
Liked by the creator in an earlier edit: ONE huge word over the darkened speaker at the sharpest contrast of the video ("ORGANISCH" while saying
"organisch, nicht gekauft"). Use text_mask full at most once, for the word that carries the contrast or the result, never for a mere noun or topic.
Hard rules: follow every rule in the brief. First panel at word #0, word_index strictly increasing. Every graphic shows what is SAID at that
moment in THIS video (facts, numbers, names from the transcript), never filler, never the same thing twice. No '|' anywhere, no ';'
inside status lines. On-screen text is correct and complete in the video's language. Never set a logo yourself: a brand_card whose
brand_name is in the brief's "Brands spoken" list gets its real logo. Never show real people.
ui_screenshot: src from AVAILABLE_ASSETS = the creator's OWN recordings and pictures, named after what they show: use each one once, at the
moment its subject is talked about, landscape in split, upright or "vollbild" in full (they beat everything else).
/public/sites/<brand>.png = the REAL website of a tool that is spoken: ui_screenshot in layout full (it appears
as a scrolling browser window over the darkened speaker), 2-4 s, at the sentence that is about this tool; stronger than a logo card, never both.
Wording of graphics, read each one alone and with the caption: the steps of a flow or checklist are ONE kind of word (all verbs: "Ansehen, Bauen,
Verbessern", or all nouns: "Logik, Datenbank, Server"), never a mix with a state or an adjective; a subtitle must be true word for word
("pro App" is not "je nach App"); no clipped phrase ("von null" without "auf"). "Genauso" = likewise, "genau so" = in exactly this way:
correct the caption with word_fixes where the recogniser chose the wrong one.
The first frame is the video's cover. The picture and the hook text must say the same: never a success text over a picture of failure.
"""


def say(msg: str) -> None:
    print(f"[auto_plan {dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def available_assets(public_dir: Path, job: str, words: list[dict] | None = None) -> list[str]:
    """Only the creator's own recordings. The stock loops in shared-mockups are no longer offered (2026-12-16): they caused
    10 of the 21 blocking findings of the 30-video run ("generic clip, tells the viewer nothing")."""
    return own_media.listed(public_dir, job) + (brand_sites.listed(words, public_dir) if words else [])


def extract_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if m:
        text = m.group(1)
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j <= i:
        raise ValueError("no JSON object in the model output")
    return json.loads(text[i:j + 1])


def ask_model(prompt: str, model: str | None, timeout: int) -> str:
    claude = shutil.which("claude") or str(Path.home() / ".local/bin/claude")
    cmd = [claude, "-p", "--tools", "", "--no-session-persistence", "--output-format", "text"]
    if model:
        cmd += ["--model", model]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"claude -p failed (rc {r.returncode}): {r.stderr.strip()[:400]}")
    return r.stdout


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--profile", default="default")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--model", help="model for claude -p (default: the CLI's default)")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--public-dir", help="Remotion public dir (default: $VE_WORK/remotion-public)")
    a = ap.parse_args()

    job = ROOT / "projects" / a.job
    public = Path(a.public_dir) if a.public_dir else Path(os.environ.get("VE_WORK", ROOT / "remotion")) / (
        "remotion-public" if os.environ.get("VE_WORK") else "public")
    r = subprocess.run([PY, ROOT / "pipeline/plan_beats.py", "brief", "--job", a.job, "--profile", a.profile], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout + r.stderr); return 1
    brief = (job / "plan_brief.md").read_text(encoding="utf-8")
    assets = available_assets(public, a.job, json.loads((job / "word_timings.json").read_text(encoding="utf-8")))
    prof_p = ROOT / "profiles" / f"{a.profile}.json"
    prefs = json.loads(prof_p.read_text(encoding="utf-8")).get("preferences", []) if prof_p.exists() else []
    pref_txt = ("\nCREATOR PREFERENCES (learned from earlier revisions — follow them):\n"
                + "\n".join(f"- {x}" for x in prefs) + "\n") if prefs else ""
    mixed = plan_beats.style_of(a.profile) != "classic"
    base = ((MIXED + scenes.recent_note(a.job) if mixed else INSTRUCTIONS) + pref_txt + gen_images.planner_note(a.job, a.profile) + "\nAVAILABLE_ASSETS (src values for ui_screenshot):\n"
            + ("\n".join(f"- {x}" for x in assets) or "- (none)") + "\n\n=== BRIEF ===\n" + brief)

    plan_path = job / "plan.json"
    feedback = ""
    for attempt in range(1, a.attempts + 1):
        say(f"attempt {attempt}/{a.attempts}: asking the planner model")
        try:
            plan = extract_json(ask_model(base + feedback, a.model, a.timeout))
        except (ValueError, json.JSONDecodeError, RuntimeError, subprocess.TimeoutExpired) as e:
            say(f"no usable plan: {e}")
            feedback = f"\n\n=== YOUR PREVIOUS ANSWER WAS NOT VALID JSON ({e}). Output ONLY the JSON object. ==="
            continue
        if mixed and not scenes.is_mixed(plan):
            say("the plan has no layouts")
            feedback = "\n\n=== YOUR PREVIOUS ANSWER HAD NO `layout` IN THE PANELS. Every panel needs one. ==="
            continue
        plan["_generated"] = f"auto_plan.py {dt.datetime.now().isoformat(timespec='seconds')} attempt {attempt}"
        if plan_path.exists():
            bak = plan_path.with_name(f"plan.json.bak-{dt.datetime.now():%Y%m%d-%H%M%S}")
            shutil.copy2(plan_path, bak)
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        r = subprocess.run([PY, ROOT / "pipeline/plan_beats.py", "apply", "--job", a.job, "--plan", plan_path,
                            "--profile", a.profile, "--public-dir", public, "--new"], capture_output=True, text=True)
        out = r.stdout + r.stderr
        if r.returncode == 0:
            for line in out.splitlines():
                if line.strip().startswith(("WARN", "warn")):
                    say(line.strip())
            say(f"valid plan applied: {len(plan.get('panels', []))} panels -> {plan_path}")
            return 0
        errors = [l.strip() for l in out.splitlines() if "ERROR" in l or "FAIL" in l or "error" in l.lower()]
        say(f"validator rejected the plan ({len(errors)} problem(s))")
        for e in errors[:12]:
            say("  " + e)
        feedback = ("\n\n=== YOUR PREVIOUS PLAN ===\n" + json.dumps(plan, ensure_ascii=False)
                    + "\n=== THE VALIDATOR REJECTED IT — fix exactly these problems, keep everything else ===\n"
                    + "\n".join(errors[:30] or out.splitlines()[-30:]))
    say(f"no valid plan after {a.attempts} attempts — the last one is in {plan_path} for review")
    return 1


if __name__ == "__main__":
    sys.exit(main())
