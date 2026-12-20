#!/usr/bin/env python3
"""Notes for the next recording (2026-12-16): slips of the tongue and a missing second hook. Advice only, changes nothing.

  python3.12 pipeline/recording_notes.py --job <job> [--profile default]

A slip can't be repaired in the edit: the captions rightly show what was said ("Wenn du dein Startkapital hast" where the
next sentence needs "kein"). The editor can only say so before the video is posted. Two readings by a model; only what both
report, quoted word for word from the transcript, is kept: one wrong accusation costs more trust than one missed slip.
Second hook: HOOK-SYSTEM.md asks videos over 20 s for a line that renews curiosity around 12-18 s. It has to be spoken.
Writes projects/<job>/recording_notes.json. Exit 0 always except bad arguments.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_plan import ask_model, extract_json  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WINDOW = (10.0, 20.0)

PROMPT = """Below is the exact transcript of a short talking-head video, already cut; the number before each sentence is its time in seconds.
It was checked against the sound, so every word really was said. The speaker wants to know what to record again.

1. slips: sentences where the speaker clearly said something other than they meant, so that a viewer is misled or stumbles:
   a word that turns the meaning around or makes no sense in context, a sentence that is broken off or grammatically wrecked.
   NOT: colloquial speech, dialect, filler, a missing article, English terms, style, a wrong-gender article, sentence fragments
   used on purpose for rhythm. When in doubt leave it out. Most videos have none.
   quote = the words exactly as in the transcript (3-12 words, within one sentence). meant = the corrected sentence in the video's
   language. why = one short sentence in {lang}.
2. rehook: is there, between {a:.0f} and {b:.0f} s, a sentence that opens a NEW question or promise so a viewer stays (not just the
   next fact)? present true/false. If false, suggestion = one sentence of max 12 words in the video's language that fits this video's
   content at that point and that the video then really answers.

Output ONLY JSON: {{"slips":[{{"quote":"...","meant":"...","why":"..."}}],"rehook":{{"present":true,"suggestion":null}}}}

=== TRANSCRIPT ===
"""


def norm(s: str) -> str:
    return re.sub(r"[^\w ]", "", s.lower()).strip()


def sentences(words: list[dict]) -> list[tuple[float, str]]:
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?][\"“”]?$", w["word"]):
            out.append((cur[0]["start_sec"], " ".join(x["word"] for x in cur))); cur = []
    if cur:
        out.append((cur[0]["start_sec"], " ".join(x["word"] for x in cur)))
    return out


def locate(quote: str, sents: list[tuple[float, str]]) -> int | None:
    """Index of the sentence that contains the quote word for word, else None (= the model made it up)."""
    q = norm(quote)
    return next((i for i, (_, s) in enumerate(sents) if q and f" {q} " in f" {norm(s)} "), None)


def agree(readings: list[dict], sents: list[tuple[float, str]]) -> list[dict]:
    """Slips every reading reports for the same sentence."""
    per = []
    for r in readings:
        found = {}
        for s in r.get("slips") or []:
            i = locate(str(s.get("quote") or ""), sents)
            if i is not None and norm(str(s.get("meant") or "")) != norm(sents[i][1]):
                found.setdefault(i, s)
        per.append(found)
    both = set(per[0]).intersection(*per[1:]) if per else set()
    return [{"t": round(sents[i][0], 1), "said": sents[i][1], "meant": per[0][i].get("meant"), "why": per[0][i].get("why")} for i in sorted(both)]


def halves(words: list[dict], ranges: list[dict], raw: list[dict] | None = None) -> list[dict]:
    """Sentences read with a stop in the middle. The gap is cut away, but the voice falls at the stop and starts anew: no edit can join the melody."""
    out, t = [], 0.0
    for a, b in zip(ranges, ranges[1:]):
        t += a["end"] - a["start"]
        gone = b["start"] - a["end"]
        if b.get("inner") and gone > 1.5:
            i = next((k for k, w in enumerate(words) if w["start_sec"] >= t - 0.06), None)
            if i:
                s0 = max([k + 1 for k in range(i - 1) if re.search(r"[.!?]$", words[k]["word"])], default=0)   # i - 1: the full stop AT the pause is the recogniser's
                s1 = next((k for k in range(i, len(words)) if re.search(r"[.!?]$", words[k]["word"])), len(words) - 1)
                if any(a["end"] + 0.05 < w["start"] and w["end"] < b["start"] - 0.05 for w in raw or [] if w.get("type", "word") == "word"):
                    gone = 0.0   # other words were cut out there: a repeated attempt, not a silent stop (video6: "stopped 30.6 s", 2026-12-17)
                out.append({"t": round(t, 1), "said": " ".join(w["word"] for w in words[s0:i]) + " | " + " ".join(w["word"] for w in words[i:s1 + 1]), "stop": round(gone, 1)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--profile", default="default")
    a = ap.parse_args()
    job = ROOT / "projects" / a.job
    words = json.loads((job / "word_timings.json").read_text(encoding="utf-8"))
    prof = json.loads((ROOT / "profiles" / f"{a.profile}.json").read_text(encoding="utf-8"))
    sents = sentences(words)
    prompt = PROMPT.format(lang=prof.get("report_language", "English"), a=WINDOW[0], b=WINDOW[1]) + "\n".join(f"{t:.1f}  {s}" for t, s in sents)
    try:
        readings = [extract_json(ask_model(prompt, None, 240)) for _ in range(2)]
        slips = agree(readings, sents)
    except Exception as e:  # noqa: BLE001 - advice must never cost a video
        print(f"recording_notes: not available ({type(e).__name__}: {str(e)[:200]})")
        return 0
    hooks = [r.get("rehook") or {} for r in readings]
    missing = words[-1]["end_sec"] > 20 and all(h.get("present") is False for h in hooks)
    edl = Path(os.environ.get("VE_JOBS", "/nonexistent")) / a.job / "edit/edl_render.json"
    tr = edl.parent / "transcript_repaired.json"
    raw = json.loads(tr.read_text(encoding="utf-8")).get("words") if tr.exists() else None
    cut = halves(words, json.loads(edl.read_text(encoding="utf-8"))["ranges"], raw) if edl.exists() else []
    for h in cut:
        print(f"HALVES {h['t']}s '{h['said']}' ({'stopped ' + str(h['stop']) + ' s in the middle' if h['stop'] else 'joined from two attempts'}; read it in one breath)")
    res = {"halves": cut, "slips": slips, "rehook_missing": missing, "rehook_suggestion": hooks[0].get("suggestion") if missing else None, "readings": readings}
    tmp = job / "recording_notes.json.tmp"
    tmp.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, job / "recording_notes.json")
    for s in slips:
        print(f"SLIP {s['t']}s said '{s['said']}' meant '{s['meant']}' ({s['why']})")
    if missing:
        print(f"REHOOK none between {WINDOW[0]:.0f} and {WINDOW[1]:.0f}s, e.g. '{res['rehook_suggestion']}'")
    if not slips and not missing:
        print("recording_notes: nothing to record again")
    return 0


if __name__ == "__main__":
    sys.exit(main())
