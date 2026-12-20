#!/usr/bin/env python3
"""Hook lab (2026-12-16, ROADMAP 6): several hook-band texts per video, checked by code, ranked by a second, blind model call.

  python3.12 pipeline/hook_lab.py --job <job> [--dry-run]

1. A writer call proposes one text per HOOK-SYSTEM.md formula (F1-F6) plus two free ones.
2. Code removes what may never ship: numbers nobody said, too long, clichés, a copy of the opening words.
3. A judge call sees the survivors and the planner's own text in random order, without knowing who wrote which, and
   scores them. Truth and language are knock-outs; a text that promises what the video doesn't deliver costs trust.
4. The winner goes into plan.json (hook_band_text); every candidate with its scores is kept in projects/<job>/hooks.json,
   so real view numbers can be compared with the scores later. Scores are a model's opinion, not a reach forecast.

If anything fails the planner's text stays: a hook problem never costs the video. Exit 0 always except bad arguments.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plan_beats  # noqa: E402
from auto_plan import ask_model, extract_json  # noqa: E402
from verify_copy import CLICHES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_CHARS, MAX_WORDS = 32, 7
WEIGHTS = {"stop": 0.4, "curiosity": 0.3, "clear": 0.3}

WRITER = """Write hook-band texts for a vertical short video: the big line shown during the first 3 seconds, read without
sound while scrolling. It stands next to the speaker's own first sentence, so it must add punch, not repeat it.
One per formula:
F1 result first; F2 negative command ("Hör auf mit ..." style, but no cliché); F3 loss warning; F4 time or money shock;
F5 something most people miss; F6 bold claim the video proves; plus X1, X2 free.
Rules: the video's own language, correct grammar, 3-7 words, at most 32 characters, sentence case, digits with unit
("19.000 €"). Only facts and numbers from the transcript; promise nothing the video doesn't deliver. Say WHAT, not HOW.
Concrete nouns from this video instead of "das", "es", "dieser Trick". Skip a formula that doesn't fit the content.
Output ONLY JSON: {"candidates":[{"formula":"F1","text":"..."}]}
"""

JUDGE = """You scroll through short videos and stop for almost nothing. Below: what a video says, and texts for its first frame.
Judge each text on its own, from 0 to 10:
- stop: would someone in the target group stop scrolling, sound off, within one second?
- curiosity: does it open a question that only watching answers?
- clear: understood instantly, without knowing the topic?
- truth: does the video really say and deliver this? Exaggerated or unsupported = 0-5.
- language: correct, natural wording in its language? Any mistake = 0-5.
- fixed: only if language < 8 and a small repair is enough: the corrected text (max 32 characters, same message, natural
  to read, rephrase rather than pile up hyphens); otherwise null.
Use the whole scale; most texts are average (4-6). Output ONLY JSON:
{"scores":[{"id":1,"stop":0,"curiosity":0,"clear":0,"truth":0,"language":0,"fixed":null,"why":"<max 12 words>"}]}
"""


def norm(s: str) -> list[str]:
    return re.sub(r"[^a-zäöüß0-9 ]", "", s.lower()).split()


def reject(text: str, words: list[dict], spoken: set[float]) -> str | None:
    """Why this text may not ship, or None."""
    if not 2 <= len(text.split()) <= MAX_WORDS or len(text) > MAX_CHARS:
        return f"length ({len(text.split())} words, {len(text)} chars)"
    if "|" in text:
        return "contains |"
    bad = [v for v in plan_beats.shown_numbers(text) if not any(abs(v - s) <= 0.001 * max(1, abs(s)) for s in spoken)]
    if bad:
        return f"number never spoken: {bad[0]:g}"
    if any(c in text.lower() for c in CLICHES):
        return "cliché"
    t, first = norm(text), norm(" ".join(w["word"] for w in words[:14]))
    if len(t) >= 3 and any(first[i:i + len(t)] == t for i in range(len(first))):
        return "copies the opening words"
    return None


def total(s: dict) -> float:
    return round(sum(float(s[k]) * w for k, w in WEIGHTS.items()), 2)


def pick(cands: list[dict]) -> dict | None:
    """Best judged candidate that passes the truth and language knock-outs."""
    ok = [c for c in cands if c.get("scores") and c["scores"]["truth"] >= 7 and c["scores"]["language"] >= 8]
    return max(ok, key=lambda c: (c["total"], c["by"] == "planner"), default=None)


def nbsp(text: str) -> str:
    return re.sub(r"(\d) (€|%|Sek|Min|Std|x\b)", "\\1\u00a0\\2", text)


def lab(job: str, model: str | None, rng: random.Random) -> dict:
    words = plan_beats.load_words(job)
    plan = json.loads((ROOT / "projects" / job / "plan.json").read_text(encoding="utf-8"))
    speech = " ".join(w["word"] for w in words)
    spoken = plan_beats.spoken_numbers(words)
    got = extract_json(ask_model(WRITER + "\nTRANSCRIPT:\n" + speech, model, 300))["candidates"]
    cands = [{"by": c.get("formula", "?"), "text": str(c["text"]).strip()} for c in got if c.get("text")]
    own = (plan.get("hook_band_text") or "").replace("\u00a0", " ").strip()
    if own:
        cands.append({"by": "planner", "text": own})
    seen: set[str] = set()
    for c in cands:
        key = " ".join(norm(c["text"]))
        c["rejected"] = "duplicate" if key in seen else reject(c["text"].replace("\u00a0", " "), words, spoken)
        seen.add(key)
    live = [c for c in cands if not c["rejected"]]
    if not live:
        return {"winner": None, "candidates": cands}
    rng.shuffle(live)
    listing = "\n".join(f"{i}. {c['text']}" for i, c in enumerate(live, 1))
    for s in extract_json(ask_model(JUDGE + f"\nTHE VIDEO SAYS:\n{speech}\n\nTEXTS:\n{listing}", model, 300))["scores"]:
        c = live[int(s["id"]) - 1]
        c["scores"] = {k: float(s[k]) for k in ("stop", "curiosity", "clear", "truth", "language")}
        c["why"], c["total"] = s.get("why"), total(s)
        fixed = str(s.get("fixed") or "").strip()
        if c["scores"]["language"] < 8 and fixed and not reject(fixed.replace("\u00a0", " "), words, spoken):
            c["original"], c["text"], c["scores"]["language"] = c["text"], fixed, 8.0
    return {"winner": pick(live), "candidates": sorted(cands, key=lambda c: -(c.get("total") or -1)), "planner": own or None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--model")
    ap.add_argument("--dry-run", action="store_true", help="rank only, leave plan.json alone")
    a = ap.parse_args()
    job = ROOT / "projects" / a.job
    if not (job / "plan.json").exists():
        sys.exit(f"no {job / 'plan.json'}")
    try:
        res = lab(a.job, a.model, random.Random())
    except Exception as e:  # noqa: BLE001 — see docstring: the planner's text stays
        print(f"hook_lab: skipped, the planner's text stays ({type(e).__name__}: {e})")
        return 0
    res["at"] = dt.datetime.now().isoformat(timespec="seconds")
    tmp = job / "hooks.json.tmp"
    tmp.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, job / "hooks.json")
    for c in res["candidates"]:
        print(f"  {c.get('total', '-'):>5} {c['by']:<8} {c['text']}" + (f"   [out: {c['rejected']}]" if c["rejected"] else f"   ({c.get('why')})"))
    w = res["winner"]
    if not w:
        print("hook_lab: no candidate passed truth + language, the planner's text stays")
    elif a.dry_run:
        print(f"hook_lab: would use '{w['text']}' ({w['total']})")
    elif w["by"] == "planner" and "original" not in w:
        print(f"hook_lab: the planner's text won ({w['total']})")
    else:
        p = job / "plan.json"
        shutil.copy2(p, p.with_name(f"plan.json.bak-{dt.datetime.now():%Y%m%d-%H%M%S}"))
        plan = json.loads(p.read_text(encoding="utf-8"))
        plan["hook_band_text"] = nbsp(w["text"])
        tmp = p.with_name("plan.json.tmp")
        tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, p)
        print(f"hook_lab: '{res['planner']}' -> '{w['text']}' ({w['total']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
