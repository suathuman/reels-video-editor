#!/usr/bin/env python3
"""Hook lift (2026-12-16, HOOK-SYSTEM.md 1-2): move the strongest sentence of the finished cut to the very front.

  python3.12 pipeline/hook_lift.py --job <job> [--dry-run]      # after the cut plan, before compose

The sentence is MOVED, never invented or repeated: only the order of the EDL ranges changes. One model call proposes a
sentence; two more read the full text in both orders without knowing which is the original (A/B, then swapped). It is
moved only if the new order wins both times, so a doubtful case keeps the speaker's own order. edl.json is backed up
(edl.json.bak-lift-*), the decision is written to projects/<job>/hook_lift.json and not made twice for the same cut.
  --sentence N moves sentence N without asking the model (0-based, as listed by --list).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_plan import ask_model, extract_json  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MIN_GAP = 0.06               # s; words closer than this cannot be separated cleanly
MIN_S, MAX_S = 1.2, 4.5      # HOOK-SYSTEM: 1.8-3.5 s, with some tolerance
END = re.compile(r"[.!?]$")

PROPOSE = """Below: the sentences of a short vertical video in spoken order. The first 3 seconds decide whether people stay.
Is there a LATER sentence that would be a clearly stronger opening than sentence 0? It will be moved to the front and
removed from its old place. Conditions, all of them:
- understood on its own by someone who knows nothing yet (no "das", "so", "diese drei" pointing back, no "und/dann" start)
- a striking result, number, contrast or promise; it opens a question instead of answering everything
- the video still makes sense without it at its old place, and sentence 0 still follows naturally after it
- not the call to action
Most videos need no change. Output ONLY JSON: {"sentence": <number or null>, "why": "<max 15 words>"}
"""

JUDGE = """Two versions of the same short video text, only the order of the sentences differs. You scroll fast.
Which version makes more people stay past the first 3 seconds AND still reads like natural, logical speech to the end?
A version with a broken reference or a jump in logic loses. Output ONLY JSON: {"better":"A" or "B","why":"<max 15 words>"}
"""


def kept_words(transcript: dict, ranges: list[dict]) -> list[dict]:
    """Words in output order, each with the index of the range it is in."""
    out = []
    for ri, r in enumerate(ranges):
        for w in transcript["words"]:
            if w["type"] == "word" and r["start"] <= (w["start"] + w["end"]) / 2 < r["end"]:
                out.append({"text": w["text"].strip(), "start": w["start"], "end": w["end"], "range": ri})
    return out


def sentences(words: list[dict]) -> list[list[int]]:
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if END.search(w["text"]) and not w["text"].endswith("..."):
            out.append(cur); cur = []
    return out + ([cur] if cur else [])


def fingerprint(ranges: list[dict]) -> str:
    return hashlib.sha1(json.dumps([[r["start"], r["end"]] for r in ranges]).encode()).hexdigest()[:12]


def separable(words: list[dict], sent: list[int]) -> bool:
    """False when the sentence runs into its neighbour without a pause (inside one range): a cut there would clip a sound."""
    for i, j in ((sent[0] - 1, sent[0]), (sent[-1], sent[-1] + 1)):
        if i >= 0 and j < len(words) and words[i]["range"] == words[j]["range"] and words[j]["start"] - words[i]["end"] < MIN_GAP:
            return False
    return True


def lift(ranges: list[dict], words: list[dict], sent: list[int]) -> list[dict]:
    """EDL ranges with this sentence first. Splits a range between two words in the middle of their gap."""
    a, b = words[sent[0]], words[sent[-1]]
    prev = words[sent[0] - 1] if sent[0] else None
    nxt = words[sent[-1] + 1] if sent[-1] + 1 < len(words) else None
    cut_in = (prev["end"] + a["start"]) / 2 if prev and prev["range"] == a["range"] else ranges[a["range"]]["start"]
    cut_out = (b["end"] + nxt["start"]) / 2 if nxt and nxt["range"] == b["range"] else ranges[b["range"]]["end"]
    front, before, after = [], [], []
    for i, r in enumerate(ranges):
        if i < a["range"]:
            before.append(r)
        elif i > b["range"]:
            after.append(r)
        else:
            s, e = (cut_in if i == a["range"] else r["start"]), (cut_out if i == b["range"] else r["end"])
            front.append({**r, "start": round(s, 3), "end": round(e, 3), "reason": "hook_lift: moved to the front"})
            if s - r["start"] > 0.05:
                before.append({**r, "end": round(s, 3)})
            if r["end"] - e > 0.05:
                after.append({**r, "start": round(e, 3)})
    return front + before + after


def text_of(words: list[dict], order: list[list[int]]) -> str:
    return " ".join(words[i]["text"] for s in order for i in s)


def decide(words: list[dict], model: str | None) -> dict:
    sents = sentences(words)
    if len(sents) < 4:
        return {"lift": None, "why": "too few sentences"}
    dur = [words[s[-1]]["end"] - words[s[0]]["start"] for s in sents]
    listing = "\n".join(f"{i} ({dur[i]:.1f}s): {text_of(words, [s])}" for i, s in enumerate(sents))
    got = extract_json(ask_model(PROPOSE + "\n" + listing, model, 300))
    k = got.get("sentence")
    if not isinstance(k, int) or not 0 < k < len(sents):
        return {"lift": None, "why": got.get("why")}
    res = {"candidate": k, "text": text_of(words, [sents[k]]), "proposed_because": got.get("why")}
    if not MIN_S <= dur[k] <= MAX_S:
        return {**res, "lift": None, "why": f"{dur[k]:.1f}s is outside {MIN_S}-{MAX_S}s"}
    if not separable(words, sents[k]):
        return {**res, "lift": None, "why": "no pause around the sentence, it cannot be cut out cleanly"}
    old, new = text_of(words, sents), text_of(words, [sents[k]] + sents[:k] + sents[k + 1:])
    votes = []
    for a, b, new_is in ((old, new, "B"), (new, old, "A")):
        v = extract_json(ask_model(f"{JUDGE}\nA:\n{a}\n\nB:\n{b}", model, 300))
        votes.append({"new_order_wins": v.get("better") == new_is, "why": v.get("why")})
        if not votes[-1]["new_order_wins"]:
            break
    won = len(votes) == 2 and all(v["new_order_wins"] for v in votes)
    return {**res, "lift": k if won else None, "votes": votes}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--model")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--sentence", type=int)
    ap.add_argument("--list", action="store_true", help="print the sentences and stop")
    a = ap.parse_args()
    job, edit = ROOT / "projects" / a.job, Path(os.environ["VE_JOBS"]) / a.job / "edit"
    done = job / "hook_lift.json"
    edl = json.loads((edit / "edl.json").read_text(encoding="utf-8"))
    if done.exists() and not a.dry_run and a.sentence is None and not a.list:
        if fingerprint(edl["ranges"]) in json.loads(done.read_text(encoding="utf-8")).get("cuts", []):
            print("hook_lift: already decided for this cut")
            return 0
    words = kept_words(json.loads((edit / "transcript_repaired.json").read_text(encoding="utf-8")), edl["ranges"])
    sents = sentences(words)
    if a.list:
        print("\n".join(f"{i}: {text_of(words, [s])}" for i, s in enumerate(sents)))
        return 0
    if a.sentence is not None and not (0 < a.sentence < len(sents) and separable(words, sents[a.sentence])):
        raise SystemExit("error: this sentence does not exist, is already first, or has no pause around it")
    try:
        res = decide(words, a.model) if a.sentence is None else {"lift": a.sentence, "text": text_of(words, [sents[a.sentence]]), "why": "chosen by hand"}
    except Exception as e:  # noqa: BLE001 — the speaker's own order is always a valid video
        print(f"hook_lift: skipped, order unchanged ({type(e).__name__}: {e})")
        return 0
    print("hook_lift: " + (f"'{res['text']}' moves to the front" if res["lift"] is not None else "order unchanged") + f"  {json.dumps(res, ensure_ascii=False)}")
    if a.dry_run:
        return 0
    res["cuts"] = [fingerprint(edl["ranges"])]
    if res["lift"] is not None:
        edl["ranges"] = lift(edl["ranges"], words, sents[res["lift"]])
        res["cuts"] = [fingerprint(edl["ranges"])]
        shutil.copy2(edit / "edl.json", edit / f"edl.json.bak-lift-{dt.datetime.now():%Y%m%d-%H%M%S}")
        for p in (edit / "edl.json", job / "edl.json"):
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(json.dumps(edl, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, p)
    tmp = done.with_name("hook_lift.json.tmp")
    tmp.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, done)
    return 0


if __name__ == "__main__":
    sys.exit(main())
