#!/usr/bin/env python3
"""Second opinion on doubtful words (2026-12-16): ElevenLabs heard "weil eine App mit dir wirklich Geld bringt" (63-68 % sure),
the speaker said "welche App-Idee wirklich Geld bringt", and the wrong words were burned into the first three seconds.

  $VE_PY pipeline/second_opinion.py --job <job> [--dry-run]     # after stage 1, before the panel plan

Local Whisper listens to the finished cut (nothing leaves the machine). Only where Scribe was unsure (< 75 %) AND Whisper
heard something else: every splice of the two versions is scored against the sound itself, and a model picks from the best
of them the one that makes sense. It can't invent words, and a wording the sound speaks against is refused. No doubt = no change.
word_timings.json is backed up (*.bak-opinion-*); projects/<job>/second_opinion.json records every decision. Once
plan.json exists no new decision is made (panels point at word numbers), but the recorded one is put back when stage 1 was re-run.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import math
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from auto_plan import ask_model, extract_json  # noqa: E402
from hook_lift import kept_words  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UNSURE = 0.75
AUDIO_MARGIN = 2.0  # a new wording may score at most this much worse (log-probability) than the old one
MAX_SPAN = 10      # longer differences are skipped passages, not misheard words

PROMPT = """Two speech recognisers disagree at some places of a short video. For each place you get the sentence around it and the
possible wordings with an audio score (closer to 0 = fits the recording better; a difference under 1 means nothing).
Pick what the person most likely SAID: it must make sense in the sentence; if several make sense, the better audio score wins.
Option 0 is the current caption. Keep it when it makes sense, people do make small mistakes when speaking.
Output ONLY JSON: {"answers": [{"id": <place>, "option": <number>}]}
"""


def norm(t: str) -> str:
    return re.sub(r"[^\w]", "", t.lower())


def conflicts(words: list[dict], other: list[dict]) -> list[dict]:
    """words/other: [{word, start_sec, end_sec, p}]. Differing spans in which the first recogniser was unsure."""
    out = []
    sm = difflib.SequenceMatcher(None, [norm(w["word"]) for w in words], [norm(w["word"]) for w in other], autojunk=False)
    for op, a, b, c, d in sm.get_opcodes():
        if op != "replace" or b - a > MAX_SPAN or d - c > MAX_SPAN or min(w["p"] for w in words[a:b]) >= UNSURE:
            continue
        if "".join(norm(w["word"]) for w in words[a:b]) == "".join(norm(w["word"]) for w in other[c:d]):
            continue     # "Trust MRR" / "TrustMRR"
        out.append({"a": a, "b": b, "c": c, "d": d})
    return out


def merged(words: list[dict], other: list[dict], c: dict, text: str) -> list[dict] | None:
    """The chosen words with the times of whoever heard them; None when a word was heard by neither."""
    pool = sorted(words[c["a"]:c["b"]] + other[c["c"]:c["d"]], key=lambda w: w["start_sec"])
    lo = words[c["a"]]["start_sec"]
    hi = words[c["b"] - 1]["end_sec"]
    out = []
    for t in text.split():
        hit = next((w for w in pool if norm(w["word"]) == norm(t)), None)
        if not norm(t) or hit is None:
            return None
        out.append({"word": t, "start_sec": min(max(hit["start_sec"], lo), hi)})
    if not out:
        return None
    # strictly forward in time; if the sources disagree too much, spread the words evenly by length
    if any(y["start_sec"] - x["start_sec"] < 0.05 for x, y in zip(out, out[1:])) or hi - out[-1]["start_sec"] < 0.05:
        total, t0 = sum(len(w["word"]) for w in out), lo
        for w in out:
            w["start_sec"] = t0
            t0 += (hi - lo) * len(w["word"]) / total
    out[0]["start_sec"] = lo
    for x, y in zip(out, out[1:] + [{"start_sec": hi}]):
        x["start_sec"], x["end_sec"] = round(x["start_sec"], 3), round(y["start_sec"], 3)
    return out


def join_hyphens(ws: list[dict]) -> list[dict]:
    """Whisper returns "App" + "-Idee" as two words."""
    out: list[dict] = []
    for w in ws:
        if out and w["word"].startswith("-") and norm(w["word"]):
            out[-1] = {**out[-1], "word": out[-1]["word"] + w["word"], "end_sec": w["end_sec"]}
        else:
            out.append(w)
    return out


def splices(a: list[str], b: list[str]) -> list[str]:
    """Both versions and every "start of one + end of the other" (one of the two is often right in only half of the gap)."""
    out = [" ".join(a), " ".join(b)]
    for x, y in ((a, b), (b, a)):
        out += [" ".join(x[:i] + y[j:]) for i in range(1, len(x) + 1) for j in range(1, len(y) + 1)]
    seen, uniq = set(), []
    for t in out:
        k = tuple(norm(w) for w in t.split())
        if t and k not in seen and not any(u == v for u, v in zip(k, k[1:])):
            seen.add(k); uniq.append(t)
    return uniq


class Ear:
    """Local Whisper: a second transcript, and how well a given wording fits a stretch of sound."""

    def __init__(self, video: Path, language: str):
        from faster_whisper import WhisperModel, decode_audio
        self.language = language
        self.audio = decode_audio(str(video), sampling_rate=16000)
        self.main, self.small = (WhisperModel(n, device="cpu", compute_type="int8", cpu_threads=6) for n in ("large-v3-turbo", "small"))

    def listen(self) -> list[dict]:
        segs, _ = self.main.transcribe(self.audio, language=self.language, word_timestamps=True, condition_on_previous_text=False)
        return join_hyphens([{"word": w.word.strip(), "start_sec": float(w.start), "end_sec": float(w.end), "p": w.probability}
                             for s in segs for w in s.words or [] if norm(w.word)])

    def score(self, t0: float, t1: float, texts: list[str]) -> list[float]:
        import numpy as np
        from faster_whisper.tokenizer import Tokenizer
        clip, total = self.audio[int(max(0, t0) * 16000):int(t1 * 16000)], [0.0] * len(texts)
        for m in (self.main, self.small):
            tk = Tokenizer(m.hf_tokenizer, m.model.is_multilingual, task="transcribe", language=self.language)
            f = m.feature_extractor(clip)
            n = min(f.shape[-1], 3000)
            enc = m.encode(np.pad(f[:, :3000], ((0, 0), (0, 3000 - n))))
            for i, t in enumerate(texts):
                r = m.model.align(enc, tk.sot_sequence, [tk.encode(" " + t)], [n], median_filter_width=7)[0]
                total[i] += sum(math.log(max(x, 1e-9)) for x in r.text_token_probs) / 2
        return [round(x, 1) for x in total]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    ap.add_argument("--language", default="de")
    ap.add_argument("--model")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    job, edit = ROOT / "projects" / a.job, Path(os.environ["VE_JOBS"]) / a.job / "edit"
    wt, done = job / "word_timings.json", job / "second_opinion.json"
    raw = wt.read_bytes()
    key = hashlib.sha1(raw).hexdigest()[:12]
    if not a.dry_run:
        old = json.loads(done.read_text(encoding="utf-8")) if done.exists() else {}
        if old.get("changes") and old.get("result") and key == old["words"][0]:
            # stage 1 was re-run with the same cut: it rebuilt the captions with the misheard words
            tmp = wt.with_name("word_timings.json.tmp")
            tmp.write_text(json.dumps(old["result"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, wt)
            print(f"second_opinion: {len(old['changes'])} earlier corrections put back")
            return 0
        if key in old.get("words", []):
            print("second_opinion: already done")
            return 0
        if (job / "plan.json").exists():
            print("second_opinion: plan.json exists, words stay as they are")
            return 0
    words = json.loads(raw)
    src = json.loads((edit / "transcript_repaired.json").read_text(encoding="utf-8"))
    conf = {(round(w["start"], 3), w["text"].strip()): w.get("logprob", 0.0) for w in src["words"] if w["type"] == "word"}
    heard = kept_words(src, json.loads((edit / "edl_render.json").read_text(encoding="utf-8"))["ranges"])
    if [h["text"] for h in heard] != [w["word"] for w in words]:
        print("second_opinion: skipped, the captions were edited or do not match the transcript")
        return 0
    for w, h in zip(words, heard):
        w["p"] = math.exp(conf.get((round(h["start"], 3), h["text"]), 0.0))
    res: dict = {"checked": sum(w["p"] < UNSURE for w in words), "changes": [], "open": []}
    if res["checked"]:
        ear = Ear(edit / "clean.mp4", a.language)
        other = ear.listen()
        cs = conflicts(words, other)

        def txt(ws):
            return " ".join(w["word"] for w in ws)
        ask = ""
        for i, c in enumerate(cs):
            before, after = words[max(0, c["a"] - 5):c["a"]], words[c["b"]:c["b"] + 5]
            opts = splices([w["word"] for w in words[c["a"]:c["b"]]], [w["word"] for w in other[c["c"]:c["d"]]])
            t0 = (before or words[c["a"]:])[0]["start_sec"] - 0.15
            t1 = (after or words[:c["b"]])[-1]["end_sec"] + 0.25
            score = ear.score(t0, t1, [f"{txt(before)} {o} {txt(after)}".strip() for o in opts])
            best = sorted(range(1, len(opts)), key=lambda k: -score[k])[:6]
            c["opts"] = [(opts[k], score[k]) for k in [0] + [k for k in best if score[k] >= score[0] - AUDIO_MARGIN]]
            ask += (f'\nPlace {i}: ...{txt(words[max(0, c["a"] - 12):c["a"]])} [GAP] {txt(words[c["b"]:c["b"] + 12])}...\n'
                    + "".join(f"   option {k}: {o}   (audio {sc})\n" for k, (o, sc) in enumerate(c["opts"])))
        todo = [c for c in cs if len(c["opts"]) > 1]
        got = {int(x["id"]): x.get("option") for x in extract_json(ask_model(PROMPT + ask, a.model, 300))["answers"]} if todo else {}
        for i, c in reversed(list(enumerate(cs))):     # from the back, so positions stay valid
            k = got.get(i)
            new = merged(words, other, c, c["opts"][k][0]) if isinstance(k, int) and 0 < k < len(c["opts"]) else None
            row = {"at": round(words[c["a"]]["start_sec"], 2), "was": txt(words[c["a"]:c["b"]]), "whisper": txt(other[c["c"]:c["d"]]),
                   "options": c["opts"]}
            if new:
                res["changes"].insert(0, {**row, "now": txt(new)})
                words[c["a"]:c["b"]] = new
            else:
                res["open"].insert(0, row)
    for x in res["changes"]:
        print(f"second_opinion: {x['at']}s '{x['was']}' -> '{x['now']}'")
    for x in res["open"]:
        print(f"second_opinion: {x['at']}s kept '{x['was']}' (second recogniser: '{x['whisper']}')")
    print(f"second_opinion: {res['checked']} unsure words, {len(res['changes'])} corrected")
    if a.dry_run:
        return 0
    for w in words:
        w.pop("p", None)
    out = (json.dumps(words, ensure_ascii=False, indent=2) + "\n").encode()
    if res["changes"]:
        shutil.copy2(wt, wt.with_name(f"word_timings.json.bak-opinion-{dt.datetime.now():%Y%m%d-%H%M%S}"))
        tmp = wt.with_name("word_timings.json.tmp")
        tmp.write_bytes(out)
        os.replace(tmp, wt)
    res["result"] = words
    res["words"] = [key, hashlib.sha1(out).hexdigest()[:12]]
    tmp = done.with_name("second_opinion.json.tmp")
    tmp.write_text(json.dumps(res, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, done)
    return 0


if __name__ == "__main__":
    sys.exit(main())
