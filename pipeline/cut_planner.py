#!/usr/bin/env python3
"""cut_planner.py — CUT-SYSTEM.md as code. Scribe word JSON (+ optional raw audio) -> EDL + report.

Replaces the hand-built EDL step of Stage 1a with a deterministic first draft that already obeys
every numeric rule in CUT-SYSTEM.md, and flags the judgment calls (retakes, suspicious words) for
Claude/the user to confirm instead of silently deciding them.

What it does, in order:
  1. Boundary repair ("hidden pause" bug, CLAUDE.md "Mandatory check"): Scribe sometimes stretches
     one word across a long hesitation (e.g. "Jetzt" = 11.6s). With --audio, Silero VAD (bundled in
     faster-whisper, no extra install) finds the real speech regions and every word start/end that
     sits inside silence is snapped back to the speech edge. Without audio, words longer than a
     text-length-based plausible duration are clamped and flagged UNVERIFIED.
  2. ASR corrections (presets/caption-corrections.json + built-in "Cloudcode" -> "Claude Code").
  3. Filler detection (CUT-SYSTEM 2.2): pure hesitations (ähm/äh/ehm/hm) always; context fillers
     (halt/quasi/sozusagen/also/ja also) only in filler position = followed by >=0.3s pause.
     Max 2 filler cuts per 10s window, the most obvious ones win.
  4. Retake / false-start detection (2.3): sentence fragments with a cut-off word ("Ein--"),
     restarts sharing the opening tokens, and near-duplicate sentences (token similarity >= 0.6).
     Best take = fewest fillers -> complete -> LATER -> shorter. Every decision is listed in the
     report as REVIEW so a human/Claude confirms it (two similar sentences with different info are
     NOT retakes).
  5. Graduated silence shrink (2.1): 0-0.35 untouched, 0.35-0.70 halved, 0.70-1.50 -> 0.25,
     >1.50 -> 0.30, dramatic-pause setup words keep up to 0.9s, sentence-end tail >= 0.20s,
     filler junctions use the 60ms/60ms neighbor guard. Never zero.
  6. Self-eval (section 6): cut ratio band 15-40%, max 6 cuts per 10s window, 3+ equal-length
     segments in a row, low-confidence words.

Output EDL is the video-use render.py format ({version, sources, ranges[{source,start,end,beat,
reason}]}) so it drops straight into the existing render step; extra keys (protected, plan) are
ignored by render.py.

Usage:
  python3.12 pipeline/cut_planner.py --transcript raw/edit/transcripts/video.json \
      --source /abs/path/raw/video.MOV [--audio /abs/path/raw/video.MOV] \
      -o raw/edit/edl.json --report raw/edit/cut_report.md
  (VAD needs the video-use venv python: $VE_PY pipeline/cut_planner.py ... --audio ...)
  --compare <hand_edl.json>  : also report word-level agreement with an existing EDL.
"""
from __future__ import annotations

import argparse
import difflib
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- constants (CUT-SYSTEM.md)
HESITATIONS = {"ähm", "äh", "ehm", "öhm", "hm", "hmm", "mhm", "äähm", "ähh", "em", "uh", "um", "ııı", "eee", "ıı", "ee", "mm"}
CONTEXT_FILLERS = {"halt", "quasi", "sozusagen", "also", "yani", "hani", "işte", "like"}
EMPHASIS = {"sehr", "ganz", "viel", "viele", "immer", "wirklich", "mega", "so", "nie", "nein", "ja", "never",
            "very", "çok", "really", "nochmal", "mehr"}   # deliberate rhetorical doubles, CUT-SYSTEM 2.5
FILLER_PAUSE = 0.30            # a context filler only counts when followed by >= this pause
FILLER_GUARD = 0.06            # 60ms neighbor guard around a cut filler
DRAMATIC_SETUP = ("schau", "pass auf", "hör zu", "ehrlich gesagt", "achtung", "stell dir vor",
                  "das heißt", "und jetzt", "aber", "bakın", "şunu söyleyeyim", "look", "here's the thing")
SENTENCE_END = re.compile(r"(?<!\.\.)[.!?]$")
# Calibrated 2026-12-14 on real Scribe output (2 clips, 169 words): the hand-found mishearings sat at
# logprob -0.21 ("Einleitung"->Anleitung), -0.26 ("Aussicht"->aussieht), -0.53 ("Cloud"->Claude); every
# correct word was >= -0.14. The old log(0.45) = -0.80 never fired. -0.15 ~ p 0.86.
LOW_CONF_LOGPROB = -0.15
EDGE_PRE = 0.15                # before the very first word
EDGE_POST = 0.35               # after the very last word
WORD_GUARD = 0.08              # never shave the first/last 80ms of a word (3.1)


def shrink_gap(gap: float) -> float:
    """Graduated silence shrink, CUT-SYSTEM 2.1."""
    if gap <= 0.35:
        return gap
    if gap <= 0.70:
        return gap * 0.5
    if gap <= 1.50:
        return 0.25
    return 0.30


def inner_gap(gap: float, comma: bool) -> float:
    """Pause INSIDE a sentence where the recording was stopped or cut: the two halves must read as one breath.
    Owner 2026-12-16: "half the sentence, a pause, the other half" while reading from a script."""
    return min(gap, 0.17 if comma else 0.11)


CONTINUES = {"wenn", "weil", "dass", "damit", "obwohl", "sodass", "sondern", "bevor", "nachdem", "während", "falls", "sobald"}


def goes_on(words: list["Word"], a: int, b: int) -> bool:
    """The recogniser sets a full stop where the READER stopped: "Das macht den Unterschied. Wenn du ... hast." A following part that cannot stand
    alone (a dependent clause without its main clause, "Ganz ohne Werbebudget.") belongs to the sentence before it."""
    rest = []
    for w in words[b:]:
        if w.kind != "word" or w.drop:
            continue
        rest.append(w)
        if SENTENCE_END.search(w.text.strip()):
            break
    if not rest or words[a].text.strip()[-1:] in "?!" or rest[-1].text.strip()[-1:] in "?!" or any("," in w.text for w in rest):
        return False   # "Wenn du willst, schreib mir." has its own main clause
    ns = [w.n for w in rest]
    if ns[0] in ("ohne", "statt", "anstatt"):   # "Ohne dass ich davor sitze." / "Ohne zu zahlen." — but "Ohne Plan scheitert jeder." is a whole sentence
        return "dass" in ns[1:2] or "zu" in ns[1:]
    return ns[0] in CONTINUES or (len(ns) <= 4 and ns[0] == "ganz" and ns[1:2] == ["ohne"])


def norm(tok: str) -> str:
    return re.sub(r"[^\wäöüßçğışÄÖÜÇĞİŞ]", "", tok.lower())


@dataclass
class Word:
    i: int
    text: str
    start: float
    end: float
    logprob: float = 0.0
    kind: str = "word"           # word | audio_event
    raw_start: float = 0.0
    raw_end: float = 0.0
    flags: list[str] = field(default_factory=list)
    drop: str | None = None      # reason if removed

    @property
    def n(self) -> str:
        return norm(self.text)


# ---------------------------------------------------------------- 1. boundary repair
def plausible_duration(text: str) -> float:
    """Generous upper bound for how long one spoken word can take (German, calm delivery)."""
    letters = len(norm(text)) or 1
    return 0.25 + 0.11 * letters


def vad_regions(audio_path: str) -> list[tuple[float, float]] | None:
    try:
        from faster_whisper.audio import decode_audio
        from faster_whisper.vad import VadOptions, get_speech_timestamps
    except Exception as e:  # noqa: BLE001
        print(f"[cut_planner] VAD unavailable ({e}); run with the video-use venv python for --audio.", file=sys.stderr)
        return None
    sr = 16000
    audio = decode_audio(audio_path, sampling_rate=sr)
    opts = VadOptions(threshold=0.4, min_silence_duration_ms=120, speech_pad_ms=40, min_speech_duration_ms=60)
    ts = get_speech_timestamps(audio, opts)
    return [(t["start"] / sr, t["end"] / sr) for t in ts]


def repair_boundaries(words: list[Word], regions: list[tuple[float, float]] | None) -> list[str]:
    notes = []
    for w in words:
        if w.kind != "word":
            continue
        dur = w.end - w.start
        if regions:
            overl = [(max(a, w.start), min(b, w.end)) for a, b in regions if b > w.start and a < w.end]
            if not overl:
                if dur > 0.25:
                    w.flags.append("no-vad-speech")
                    notes.append(f"REVIEW `{w.text.strip()}` {w.start:.2f}-{w.end:.2f}: VAD hears NO speech under this "
                                 f"word — ASR hallucination or very quiet; check with timeline_view")
                continue
            # Split the word's voiced span at internal silences >= 0.3s: a word swallowing
            # "pause + Ähm/breath" shows up as 2+ voiced chunks. Keep the chunk that is the word itself:
            # the FIRST one normally, the LAST one for a sentence-initial word (its pause sits before it).
            chunks = [list(overl[0])]
            for a0, b0 in overl[1:]:
                if a0 - chunks[-1][1] >= 0.3:
                    chunks.append([a0, b0])
                else:
                    chunks[-1][1] = b0
            if len(chunks) > 1:
                k = words.index(w)
                prev = next((x for x in reversed(words[:k]) if x.kind == "word"), None)
                initial = prev is None or bool(SENTENCE_END.search(prev.text.strip())) or is_cutoff(prev.text)
                keep = chunks[-1] if initial else chunks[0]
                other = chunks[:-1] if initial else chunks[1:]
                notes.append(f"REVIEW `{w.text.strip()}` {w.raw_start:.2f}-{w.raw_end:.2f}: span holds {len(chunks)} voiced "
                             f"chunks; kept {keep[0]:.2f}-{keep[1]:.2f}, extra sound(s) at "
                             + ", ".join(f"{c[0]:.2f}-{c[1]:.2f}" for c in other) + " treated as untranscribed (filler/breath?)")
                overl = [tuple(keep)]
            new_s, new_e = overl[0][0], overl[-1][1]
            # only move a boundary when it was clearly inside silence (>150ms) — VAD jitter is ignored
            moved = False
            if new_e < w.end - 0.15:
                w.end = max(new_e, w.start + WORD_GUARD); moved = True
            if new_s > w.start + 0.15:
                w.start = min(new_s, w.end - WORD_GUARD); moved = True
            if (w.end - w.start) > max(0.8, plausible_duration(w.text)):
                notes.append(f"REVIEW `{w.text.strip()}` still {w.end - w.start:.2f}s after VAD repair "
                             f"({w.start:.2f}-{w.end:.2f}) — confirm on the raw clip with timeline_view")
            if moved:
                w.flags.append("vad-repaired")
                notes.append(f"`{w.text.strip()}` {w.raw_start:.2f}-{w.raw_end:.2f} ({dur:.2f}s) -> "
                             f"{w.start:.2f}-{w.end:.2f} (VAD: hidden pause removed)")
        else:
            lim = plausible_duration(w.text)
            if dur > max(0.8, lim):
                # Observed on 10 real jobs: sentence-INITIAL words hide the pause BEFORE them ("Sie" 4.6s,
                # "Statt" 12.6s), every other word hides it AFTER ("gebaut." / "filtere." / "CPA").
                k = words.index(w)
                prev = next((x for x in reversed(words[:k]) if x.kind == "word"), None)
                initial = prev is None or bool(SENTENCE_END.search(prev.text.strip())) or is_cutoff(prev.text)
                if initial:
                    w.start = w.end - lim; side = "start moved later"
                else:
                    w.end = w.start + lim; side = "end clamped"
                w.flags.append("clamped-unverified")
                notes.append(f"`{w.text.strip()}` {w.raw_start:.2f}-{w.raw_end:.2f} ({dur:.2f}s) -> {side}: "
                             f"{w.start:.2f}-{w.end:.2f} — UNVERIFIED (no audio): confirm with timeline_view on the raw clip")
    return notes


def untranscribed_sounds(words: list[Word], regions) -> list[str]:
    """Scribe silently omits many hesitations ("Ähm") and some laughs. VAD still hears them. Any
    voiced region >=0.15s inside a word gap is reported — the graduated shrink will remove it."""
    out = []
    sp = [w for w in words if w.kind == "word"]
    for a, b in zip(sp, sp[1:]):
        if b.start - a.end < 0.3:
            continue
        for s0, e0 in regions:
            s1, e1 = max(s0, a.end + 0.05), min(e0, b.start - 0.05)
            if e1 - s1 >= 0.15:
                out.append(f"{s1:.2f}-{e1:.2f}s ({e1 - s1:.2f}s) between `{a.text.strip()}` and `{b.text.strip()}`")
    return out


# ---------------------------------------------------------------- 2. ASR corrections
BUILTIN_CORRECTIONS = {r"\bCloud ?[Cc]ode\b": "Claude Code", r"\bClaud ?[Cc]ode\b": "Claude Code", r"\bKlod ?[Cc]ode\b": "Claude Code"}


PROFILE: dict = {}   # set by main() from --profile (profiles/<name>.json)


def load_corrections() -> dict[str, str]:
    c = dict(BUILTIN_CORRECTIONS)
    c.update(PROFILE.get("vocabulary", {}).get("corrections", {}))   # creator vocabulary (regex -> text)
    p = ROOT / "presets" / "caption-corrections.json"
    if p.exists():
        for k, v in json.loads(p.read_text(encoding="utf-8")).get("corrections", {}).items():
            c[rf"\b{re.escape(k)}\b"] = v
    return c


def apply_corrections(words: list[Word]) -> list[str]:
    """Fix ASR mishearings IN PLACE (so retake matching, captions and beat triggers all see the fixed text).
    Matches phrases across up to 3 consecutive words — Scribe returns "Cloud" + "Code" as two words, and
    the old per-word check never fired (found 2026-12-14 on raw video8: "Cloud Code" x2 went uncorrected).
    A replacement with the same token count is spread over the words (timings kept per word); otherwise
    it goes into the first word and the others become empty (dropped from captions, timing kept)."""
    out = []
    corr = load_corrections()
    live = [w for w in words if w.kind == "word"]
    i = 0
    while i < len(live):
        hit = False
        for n in (3, 2, 1):
            span = live[i:i + n]
            if len(span) < n:
                continue
            core = [re.sub(r"[.,!?;:…]+$", "", w.text.strip()) for w in span]
            tail = re.search(r"[.,!?;:…]+$", span[-1].text.strip())
            phrase = " ".join(core)
            for pat, rep in corr.items():
                m = re.fullmatch(pat, phrase) or (n == 1 and re.search(pat, phrase))
                if not m:
                    continue
                fixed = re.sub(pat, rep, phrase)
                if fixed == phrase:
                    continue
                toks = fixed.split(" ")
                if len(toks) != n:
                    toks = [fixed] + [""] * (n - 1)
                for w, t in zip(span, toks):
                    w.text = (" " if w.text.startswith(" ") else "") + t
                    w.flags.append("corrected")
                if tail:
                    span[-1].text = span[-1].text.rstrip() + tail.group(0)
                out.append(f"`{phrase}` @ {span[0].start:.2f}s -> `{fixed}`")
                hit = True
                break
            if hit:
                i += n
                break
        if not hit:
            i += 1
    return out


# ---------------------------------------------------------------- 3. fillers
def mark_fillers(words: list[Word]) -> list[str]:
    cand = []
    for k, w in enumerate(words):
        if w.kind != "word":
            continue
        n = w.n
        nxt = words[k + 1] if k + 1 < len(words) else None
        pause_after = (nxt.start - w.end) if nxt else 9
        if n in HESITATIONS:
            cand.append((0, k, f"filler:{w.text.strip()}"))
        elif n in CONTEXT_FILLERS and pause_after >= FILLER_PAUSE:
            cand.append((1, k, f"filler-pos:{w.text.strip()} (+{pause_after:.2f}s pause)"))
        elif n == "ja" and nxt and nxt.n == "also" and (k == 0 or SENTENCE_END.search(words[k - 1].text.strip())):
            cand.append((1, k, "filler:ja also"))
            cand.append((1, k + 1, "filler:ja also"))
    # rhythm guard: max 2 filler cuts per 10s window, most obvious (priority 0) first
    chosen: list[tuple[int, int, str]] = []
    for pri, k, why in sorted(cand, key=lambda c: (c[0], words[c[1]].start)):
        t = words[k].start
        if sum(1 for _, kk, _ in chosen if abs(words[kk].start - t) < 10) >= 2 and pri > 0:
            continue
        chosen.append((pri, k, why))
    notes = []
    for _, k, why in sorted(chosen, key=lambda c: c[1]):
        words[k].drop = why
        notes.append(f"{words[k].start:.2f}s {why}")
    return notes


# ---------------------------------------------------------------- 4. retakes
def sentences(words: list[Word]) -> list[list[int]]:
    out, cur = [], []
    for k, w in enumerate(words):
        if w.kind != "word" or w.drop:
            if cur and w.kind == "word":
                pass
            continue
        cur.append(k)
        t = w.text.strip()
        nxt = next((x for x in words[k + 1:] if x.kind == "word" and not x.drop), None)
        big_pause = nxt is not None and nxt.start - w.end > 1.2
        if (SENTENCE_END.search(t) and not t.endswith("...")) or is_cutoff(t) or big_pause:
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


def sent_text(words, s):
    return " ".join(words[k].text.strip() for k in s)


def sent_tokens(words, s):
    return [words[k].n for k in s if words[k].n]


def is_cutoff(t: str) -> bool:
    t = t.strip().rstrip(",;:!?")          # Scribe also writes "R...," — missed until 2026-12-16 (broken takes stayed in)
    if t.endswith("...") or t.endswith("…"):
        return True
    return t.rstrip(",;:.!?").endswith("-")   # "meh--", "niedrig-,"


def tok_match(x: str, y: str, last: bool) -> bool:
    """equal, or x is a broken-off prefix of y ("meh" ~ "meisten") when x is the last compared token."""
    # ASR often misspells the broken half-syllable ("meh--" for "mei|sten"): 2-letter onset is enough
    return x == y or (last and len(x) >= 1 and (y.startswith(x) or (len(x) >= 2 and x[:2] == y[:2])))


def take_score(words, s):
    toks = sent_tokens(words, s)
    fillers = sum(1 for t in toks if t in HESITATIONS)
    cutoff = any(is_cutoff(words[k].text) for k in s)
    complete = not cutoff   # a comma-ended clause split off by a pause is still a full take
    return fillers, complete, cutoff


def mark_retakes(words: list[Word]) -> list[str]:
    """Repeat the rules until nothing new turns up: removing one broken word can put two copies side by side."""
    notes: list[str] = []
    for _ in range(4):
        new = _mark_retakes_once(words)
        if not new:
            break
        notes += new
    return notes


def _mark_retakes_once(words: list[Word]) -> list[str]:
    notes = []
    sents = sentences(words)
    dropped = set()
    for a in range(len(sents)):
        if a in dropped:
            continue
        ta = sent_tokens(words, sents[a])
        if not ta:
            continue
        for b in range(a + 1, min(a + 4, len(sents))):
            if b in dropped:
                continue
            tb = sent_tokens(words, sents[b])
            if not tb:
                continue
            sim = difflib.SequenceMatcher(None, ta, tb).ratio()
            fa, ca, cut_a = take_score(words, sents[a])
            fb, cb, cut_b = take_score(words, sents[b])
            head = min(3, len(ta), len(tb))
            prefix_restart = head >= 2 and ta[:head] == tb[:head] and (cut_a or not ca) and sim >= 0.45
            # fragment: a short broken-off sentence whose tokens all reappear at the start of b
            fragment = (cut_a or not ca) and len(ta) <= 8 and len(tb) >= len(ta) and all(
                x == y or (j == len(ta) - 1 and len(x) >= 1 and y.startswith(x)) for j, (x, y) in enumerate(zip(ta, tb)))
            # contained restart: a's tokens are a near-prefix of b (Scribe often doesn't punctuate breaks)
            a_open = not SENTENCE_END.search(words[sents[a][-1]].text.strip())
            contained = (len(ta) < len(tb) and len(ta) >= 2 and (cut_a or not ca or a_open)
                         and difflib.SequenceMatcher(None, ta, tb[:len(ta)]).ratio() >= 0.75)
            if ca and cb and sim < 0.6:
                continue
            if not (sim >= 0.6 or prefix_restart or fragment or contained):
                continue
            # pick best: fewest fillers -> complete -> later -> shorter (later wins ties by default)
            key_a = (fa, not ca, 1, len(ta))
            key_b = (fb, not cb, 0, len(tb))
            loser = a if key_b <= key_a else b
            if contained and not (sim >= 0.6 and cb is False):
                loser = a      # "X," then "X + more": the shorter one is the abandoned attempt
            winner = b if loser == a else a
            why = ("fragment/false start" if (fragment or cut_a) else
                   "restart" if (prefix_restart or contained) else f"retake (sim {sim:.2f})")
            for k in sents[loser]:
                words[k].drop = f"retake:{why}"
            dropped.add(loser)
            lw, ww = sents[loser], sents[winner]
            notes.append(f"REVIEW {why}: DROP [{words[lw[0]].start:.2f}-{words[lw[-1]].end:.2f}] "
                         f"\"{sent_text(words, lw)}\"  KEEP [{words[ww[0]].start:.2f}-{words[ww[-1]].end:.2f}] "
                         f"\"{sent_text(words, ww)}\"")
            if loser == a:
                break
    # tail restart inside a sentence: "..., weil die Message, | weil die Message schon vorher ..."
    sents = sentences(words)
    for sa, sb in zip(sents, sents[1:]):
        ta, tb = sent_tokens(words, sa), sent_tokens(words, sb)
        if any(words[k].drop for k in sa + sb) or not ta or not tb:
            continue
        for kk in range(min(5, len(ta) - 1, len(tb)), 1, -1):
            if all(tok_match(x, y, j == kk - 1 and is_cutoff(words[sa[-1]].text))
                   for j, (x, y) in enumerate(zip(ta[-kk:], tb[:kk]))):
                rep = sa[-kk:]
                for k in rep:
                    words[k].drop = "retake:tail restart"
                notes.append(f"REVIEW tail restart: DROP [{words[rep[0]].start:.2f}-{words[rep[-1]].end:.2f}] "
                             f"\"{sent_text(words, rep)}\"  (said again right after)")
                break
    # tail re-say after a pause (found on raw video8 2026-12-14): "... sich bewegt und Aussicht. | [2.6s] |
    # Und sauber Aussicht." — two COMPLETE sentences, so the sim/fragment checks above skip it. If a short
    # sentence b (<=5 tokens) repeats a's ending (same first + last token as a's tail, sim >= 0.6) after a
    # real pause (> 0.8s = the speaker stopped and re-said it), drop a's tail; the later take wins (3.3).
    sents = sentences(words)
    for sa, sb in zip(sents, sents[1:]):
        ta, tb = sent_tokens(words, sa), sent_tokens(words, sb)
        if any(words[k].drop for k in sa + sb) or not ta or not tb or len(tb) > 5 or len(ta) <= len(tb) - 1:
            continue
        if words[sb[0]].start - words[sa[-1]].end <= 0.8:
            continue
        for kk in range(min(len(tb), len(ta) - 1), 1, -1):
            tail = ta[-kk:]
            if tail[0] == tb[0] and tail[-1] == tb[-1] and difflib.SequenceMatcher(None, tail, tb).ratio() >= 0.6:
                live_sa = [k for k in sa if words[k].n]
                rep = live_sa[-kk:]
                for k in rep:
                    words[k].drop = "retake:tail re-say"
                notes.append(f"REVIEW tail re-say: DROP [{words[rep[0]].start:.2f}-{words[rep[-1]].end:.2f}] "
                             f"\"{sent_text(words, rep)}\"  KEEP \"{sent_text(words, sb)}\" (said again after a pause)")
                break
    # broken-off trailing clause: "die Werbebudget verbrennt, | und die meh--" -> drop the clause after the last comma
    for sa in sentences(words):
        if not is_cutoff(words[sa[-1]].text):
            continue
        commas = [j for j, k in enumerate(sa[:-1]) if words[k].text.strip().endswith(",")]
        if not commas:
            continue
        tail = sa[commas[-1] + 1:]
        if 1 <= len(tail) <= 5:
            for k in tail:
                words[k].drop = "retake:broken-off clause"
            notes.append(f"REVIEW broken-off clause: DROP [{words[tail[0]].start:.2f}-{words[tail[-1]].end:.2f}] "
                         f"\"{sent_text(words, tail)}\"")
    # immediate n-gram repeat anywhere in the live word stream (2..5 words):
    # "Schau dir deine Anzeige, schau dir deine Anzeige an" -> drop the first copy
    live = [k for k, w in enumerate(words) if w.kind == "word" and not w.drop]
    i = 0
    while i < len(live):
        hit = False
        for kk in range(5, 1, -1):
            if i + 2 * kk > len(live):
                continue
            first, second = live[i:i + kk], live[i + kk:i + 2 * kk]
            cut_last = is_cutoff(words[first[-1]].text)
            if all(tok_match(words[x].n, words[y].n, j == kk - 1 and cut_last)
                   for j, (x, y) in enumerate(zip(first, second))) and all(words[x].n for x in first):
                if all(words[x].n in EMPHASIS for x in first):
                    continue
                for x in first:
                    words[x].drop = "retake:repeat"
                notes.append(f"REVIEW immediate repeat: DROP [{words[first[0]].start:.2f}-{words[first[-1]].end:.2f}] "
                             f"\"{sent_text(words, first)}\"")
                i += kk; hit = True
                break
        if not hit:
            i += 1
    # stutter / word restart (2.4): "Fang, fang mit ..." -> drop the first; emphasis doubles (2.5) stay
    live = [k for k, w in enumerate(words) if w.kind == "word" and not w.drop]
    for a, b in zip(live, live[1:]):
        wa, wb = words[a], words[b]
        if wa.n and wa.n == wb.n and wa.n not in EMPHASIS and (wa.text.strip().endswith(",") or wb.start - wa.end > 0.25):
            wa.drop = "retake:stutter"
            notes.append(f"REVIEW stutter: DROP `{wa.text.strip()}` @ {wa.start:.2f}s (repeated as `{wb.text.strip()}`)")
    sents = sentences(words)
    # orphan broken-off fragments ("Mit e...", "und da,") with no matching full take
    for sa, sb in zip(sents, sents[1:] + [[]]):
        if any(words[k].drop for k in sa):
            continue
        ta = sent_tokens(words, sa)
        cut = any(is_cutoff(words[k].text) for k in sa)
        nxt = sent_tokens(words, sb) if sb else []
        restarts = bool(nxt) and ta and nxt[0] == ta[0] and not SENTENCE_END.search(words[sa[-1]].text.strip())
        if len(ta) <= 4 and (cut or (restarts and len(ta) <= 2)):
            for k in sa:
                words[k].drop = "retake:orphan fragment"
            notes.append(f"REVIEW orphan fragment: DROP [{words[sa[0]].start:.2f}-{words[sa[-1]].end:.2f}] "
                         f"\"{sent_text(words, sa)}\"")
    return notes


# ---------------------------------------------------------------- 5. segments
def dramatic_setup(words: list[Word], k: int) -> bool:
    ctx = " ".join(words[j].n for j in range(max(0, k - 3), k + 1))
    return any(s in ctx for s in DRAMATIC_SETUP)


def build_ranges(words: list[Word], source_name: str, skip: set[int] | None = None) -> tuple[list[dict], list[dict]]:
    """skip = kept-word indices whose FOLLOWING natural gap must be left untouched (rhythm guard)."""
    skip = skip or set()
    kept = [k for k, w in enumerate(words) if not w.drop]
    if not kept:
        return [], []
    ranges: list[dict] = []
    junctions: list[dict] = []
    seg_start = max(0.0, words[kept[0]].start - EDGE_PRE)
    reasons: list[str] = []
    for a, b in zip(kept, kept[1:]):
        wa, wb = words[a], words[b]
        gap = wb.start - wa.end
        removed = [words[j] for j in range(a + 1, b) if words[j].drop]
        sentence_end = bool(SENTENCE_END.search(wa.text.strip())) and not goes_on(words, a, b)
        if removed:
            only_fillers = all(r.drop.startswith("filler") for r in removed)
            if only_fillers:
                # 2.2: filler + its gaps cut as one: end prev+60ms, start next-60ms
                tail, lead = FILLER_GUARD, FILLER_GUARD
                if sentence_end:
                    tail = 0.20
                why = "cut " + ", ".join(r.drop for r in removed)
            else:
                g_before = removed[0].start - wa.end
                g_after = wb.start - removed[-1].end
                target = max(0.18, shrink_gap(max(g_before, g_after)))
                if not sentence_end:
                    target = inner_gap(target, wa.text.strip()[-1:] in ",;:.")
                tail = max(min(target * 0.6, target - 0.06), 0.20 if sentence_end else 0.08)
                lead = max(target - tail, 0.06)
                why = f"cut {removed[0].drop} [{removed[0].start:.2f}-{removed[-1].end:.2f}]"
            ranges.append({"source": source_name, "start": round(seg_start, 3), "end": round(wa.end + tail, 3),
                           "reason": "; ".join(reasons) or "speech"})
            junctions.append({"at_raw": wa.end, "type": "removal", "why": why, "word": a, "saving": 99.0})
            seg_start = wb.start - lead
            reasons = []
            continue
        if a in skip:
            continue
        target = shrink_gap(gap)
        if not sentence_end and gap > 0.35:
            target = inner_gap(gap, wa.text.strip()[-1:] in ",;:.")
        if dramatic_setup(words, a) and 0.35 < gap <= 1.5:   # longer = the reader looked at the script, not drama
            target = min(gap, 0.9)
        if target >= gap - 0.02:          # untouched (within 20ms)
            continue
        tail = max(min(target * 0.6, target - 0.06), min(0.20, target - 0.05) if sentence_end else WORD_GUARD * 0)
        tail = max(tail, 0.05)
        lead = max(target - tail, 0.05)
        ranges.append({"source": source_name, "start": round(seg_start, 3), "end": round(wa.end + tail, 3),
                       "reason": "; ".join(reasons) or "speech"})
        junctions.append({"at_raw": wa.end, "type": "silence", "why": f"gap {gap:.2f}s -> {target:.2f}s",
                          "word": a, "saving": gap - target})
        seg_start = wb.start - lead
        reasons = []
    ranges.append({"source": source_name, "start": round(seg_start, 3), "end": round(words[kept[-1]].end + EDGE_POST, 3),
                   "reason": "; ".join(reasons) or "speech"})
    # attach junction reason to the range that FOLLOWS it
    for r, j in zip(ranges[1:], junctions):
        k = j["word"]
        r["inner"] = not SENTENCE_END.search(words[k].text.strip()) or goes_on(words, k, next(x for x in kept if x > k))   # no framing change inside a sentence
        r["reason"] = f"after {j['type']}: {j['why']}"
    for r in ranges:
        r["beat"] = ""
    return ranges, junctions


def cut_times_out(ranges: list[dict]) -> list[float]:
    t, out = 0.0, []
    for r in ranges[:-1]:
        t += r["end"] - r["start"]
        out.append(t)
    return out


def build_with_rhythm_guard(words: list[Word], source_name: str, max_cuts=6, window=10.0):
    """CUT-SYSTEM 3.3: max 6 cuts per 10s. In an overloaded window, give back the silence shrink
    that saves the least time (doubt -> don't cut). Removals (fillers/retakes) are never undone."""
    skip: set[int] = set()
    notes = []
    for _ in range(200):
        ranges, junctions = build_ranges(words, source_name, skip)
        ct = cut_times_out(ranges)
        worst_s, worst_n = None, 0
        for s0 in ct:
            n = sum(1 for c in ct if s0 <= c < s0 + window)
            if n > worst_n:
                worst_s, worst_n = s0, n
        if worst_n <= max_cuts:
            return ranges, junctions, notes
        cand = [j for j, c in zip(junctions, ct) if worst_s <= c < worst_s + window and j["type"] == "silence"]
        if not cand:
            notes.append(f"window at {worst_s:.1f}s has {worst_n} removal cuts — needs a panel/insert bridge")
            return ranges, junctions, notes
        j = min(cand, key=lambda x: x["saving"])
        skip.add(j["word"])
        notes.append(f"rhythm guard: kept natural {j['why'].split(' ->')[0]} at raw {j['at_raw']:.2f}s untouched "
                     f"(window @out {worst_s:.1f}s had {worst_n} cuts)")
    return ranges, junctions, notes


# ---------------------------------------------------------------- 6. self-eval
def self_eval(ranges: list[dict], raw_dur: float, words: list[Word]) -> list[str]:
    out = []
    kept = sum(r["end"] - r["start"] for r in ranges)
    ratio = 1 - kept / raw_dur if raw_dur else 0
    flag = "OK" if 0.15 <= ratio <= 0.40 else ("TOO AGGRESSIVE — re-check protected moments" if ratio > 0.40 else "light cut (fine if raw was already tight)")
    out.append(f"cut ratio (raw): {ratio*100:.1f}% of {raw_dur:.1f}s raw -> {kept:.1f}s")
    # dead air between takes (>1.5s gaps, recording pauses) is expected to go; judge the band on the rest
    sp = [w for w in words if w.kind == "word"]
    dead = sum(max(0.0, (b.start - a.end) - 0.30) for a, b in zip(sp, sp[1:]) if b.start - a.end > 1.5)
    dead += max(0.0, sp[0].start - EDGE_PRE) + max(0.0, raw_dur - sp[-1].end - EDGE_POST) if sp else 0
    adj = 1 - kept / (raw_dur - dead) if raw_dur - dead > 0 else 0
    flag = "OK" if adj <= 0.40 else "TOO AGGRESSIVE — re-check retake decisions / protected moments"
    out.append(f"cut ratio excl. dead air between takes ({dead:.1f}s): {adj*100:.1f}% ({flag}; band 15-40%, lower is fine for tight takes)")
    # cuts per 10s window on the OUTPUT timeline
    cut_times = cut_times_out(ranges)
    worst = max((sum(1 for c in cut_times if s <= c < s + 10) for s in cut_times), default=0)
    out.append(f"max cuts in any 10s window: {worst} ({'OK' if worst <= 6 else 'OVER LIMIT — bridge with a panel/insert'})")
    lens = [r["end"] - r["start"] for r in ranges]
    for i in range(len(lens) - 2):
        a, b, c = lens[i:i + 3]
        if max(a, b, c) <= min(a, b, c) * 1.15:
            out.append(f"rhythm: segments {i}-{i+2} nearly equal length ({a:.2f}/{b:.2f}/{c:.2f}s) — mechanical feel")
    broken = [w for w in words if w.kind == "word" and not w.drop and w.n and is_cutoff(w.text)]
    if broken:   # make_reel --auto looks for this marker and asks a person
        out.append("BROKEN-OFF WORDS KEPT — listen here: " + ", ".join(f"`{w.text.strip()}`@{w.start:.2f}" for w in broken))
    low = [w for w in words if w.kind == "word" and not w.drop and w.logprob < LOW_CONF_LOGPROB
           and "corrected" not in w.flags]
    if low:
        out.append("REVIEW possible mishearings (low ASR confidence) — fix via plan.json word_fixes or the "
                   "profile vocabulary: " + ", ".join(f"`{w.text.strip()}`@{w.start:.2f} (p={math.exp(w.logprob):.2f})"
                                                       for w in low[:15]))
    return out


# ---------------------------------------------------------------- compare with a hand EDL
def kept_word_set(words: list[Word], ranges: list[dict], use_raw=True) -> set[int]:
    s = set()
    for w in words:
        if w.kind != "word":
            continue
        mid = ((w.raw_start + w.raw_end) / 2) if use_raw else (w.start + w.end) / 2
        # a word counts as kept when its (repaired) core sits inside a range
        st, en = w.start, w.end
        inside = sum(max(0.0, min(en, r["end"]) - max(st, r["start"])) for r in ranges)
        if inside >= 0.6 * max(en - st, 1e-3):
            s.add(w.i)
    return s


def compare(words, auto_ranges, hand_ranges) -> list[str]:
    A = kept_word_set(words, auto_ranges, False)
    H = kept_word_set(words, hand_ranges, False)
    allw = {w.i for w in words if w.kind == "word"}
    agree = len(allw) - len(A ^ H)
    out = [f"word-level agreement with hand EDL: {agree}/{len(allw)} ({100*agree/len(allw):.1f}%)",
           f"hand keeps {len(H)} words, auto keeps {len(A)}"]
    byi = {w.i: w for w in words}
    only_h = sorted(H - A); only_a = sorted(A - H)
    if only_h:
        out.append("kept by HAND only: " + " ".join(f"{byi[i].text.strip()}@{byi[i].raw_start:.1f}" for i in only_h[:60]))
    if only_a:
        out.append("kept by AUTO only: " + " ".join(f"{byi[i].text.strip()}@{byi[i].raw_start:.1f}" for i in only_a[:60]))
    return out


# ---------------------------------------------------------------- main
def load_words(transcript: dict) -> list[Word]:
    out = []
    for w in transcript["words"]:
        if w.get("type") not in ("word", "audio_event"):
            continue
        out.append(Word(i=len(out), text=w["text"], start=w["start"], end=w["end"], logprob=w.get("logprob", 0.0),
                        kind=w["type"], raw_start=w["start"], raw_end=w["end"]))
    return out


# Laughter etc. is personality (CUT-SYSTEM 2.5) — never cut. But Scribe also tags breaths, whispers, clicks
# ("[flüstert]", "[atmet]", "[räuspert sich]") that are often near-silent: protecting those kept a 1.44 s dead
# air in the first out-of-sample auto run (2026-12-14). Rule: emotion tags always protected; any other tag is
# protected only if VAD hears speech in >= 35 % of it, else it is dropped (its gap shrinks like any pause).
EMOTION_EVENT = re.compile(r"lach|läch|gelächter|kicher|grins|schmunzel|prust|laugh|giggl|chuckl|smil|seufz|sigh|"
                           r"stöhn|applaus|applause|jubel|cheer|schrei|scream|wow|weint|cry|sob", re.I)
# only these are ever shrunk (and only when VAD hears little speech in them); an UNKNOWN tag is kept + REVIEW
NOISE_EVENT = re.compile(r"flüst|whisper|atm|breath|räusper|throat|hust|cough|schnief|sniff|hintergrund|background|"
                         r"gerede|chatter|musik|music|klimper|klapper|klick|click|rascheln|rustl|geräusch|noise|"
                         r"stille|silence|piep|beep|tipp|typing|schmatz", re.I)
EVENT_MIN_VOICED = 0.35


def classify_audio_events(words: list[Word], regions) -> list[str]:
    notes = []
    for w in words:
        if w.kind != "audio_event":
            continue
        w.drop = None
        dur = max(1e-6, w.end - w.start)
        if EMOTION_EVENT.search(w.text):
            notes.append(f"keep {w.text.strip()} {w.start:.2f}-{w.end:.2f} (emotion)")
            continue
        if not NOISE_EVENT.search(w.text):
            notes.append(f"REVIEW keep {w.text.strip()} {w.start:.2f}-{w.end:.2f}: unknown tag -> protected (check it)")
            continue
        if not regions:
            notes.append(f"REVIEW {w.text.strip()} {w.start:.2f}-{w.end:.2f}: no VAD -> kept")
            continue
        voiced = sum(max(0.0, min(b, w.end) - max(a, w.start)) for a, b in regions)
        frac = voiced / dur
        if frac < EVENT_MIN_VOICED:
            w.drop = f"silent audio event {w.text.strip()}"
            notes.append(f"shrink {w.text.strip()} {w.start:.2f}-{w.end:.2f}: VAD speech {frac:.0%} -> treated as pause")
        else:
            notes.append(f"REVIEW keep {w.text.strip()} {w.start:.2f}-{w.end:.2f}: VAD speech {frac:.0%} (whispered words?)")
    return notes


def plan(transcript: dict, source_path: str, audio: str | None, source_name="source"):
    words = load_words(transcript)
    if not any(w.kind == "word" for w in words):
        raise SystemExit("error: the transcript has no spoken words — nothing to cut. Is this a talking-head "
                         "clip with audible speech (mic on, right language passed via --language)?")
    regions = vad_regions(audio) if audio else None
    report: dict[str, list[str]] = {}
    report["boundary repair (hidden pauses)"] = repair_boundaries(words, regions)
    report["ASR corrections (applied to captions/word_timings)"] = apply_corrections(words)
    report["untranscribed sounds inside gaps (REVIEW: filler -> fine to cut; laugh/emotion -> protect)"] = \
        untranscribed_sounds(words, regions) if regions else []
    report["fillers cut"] = mark_fillers(words)
    report["retakes / false starts (REVIEW each)"] = mark_retakes(words)
    report["audio events (emotion kept; silent tags shrunk like a pause)"] = classify_audio_events(words, regions)
    ranges, junctions, rnotes = build_with_rhythm_guard(words, source_name)
    report["rhythm guard"] = rnotes
    raw_dur = transcript.get("audio_duration_secs") or (words[-1].end if words else 0)
    if ranges and raw_dur:
        ranges[-1]["end"] = round(min(ranges[-1]["end"], raw_dur), 3)
    report["self-eval"] = self_eval(ranges, raw_dur, words)
    edl = {"version": 1, "sources": {source_name: source_path}, "ranges": ranges,
           "protected": [[w.start, w.end, f"audio_event {w.text}"] for w in words if w.kind == "audio_event" and not w.drop],
           "planner": {"tool": "pipeline/cut_planner.py", "vad": bool(regions), "junctions": junctions}}
    return edl, report, words


def repaired_transcript(transcript: dict, words: list[Word]) -> dict:
    """Scribe-format copy with repaired boundaries + ASR corrections — feed THIS to build_word_timings.py
    so a word whose raw span crossed a hidden pause is no longer silently dropped from captions."""
    out_words = []
    for w in words:   # corrections were already applied in place by apply_corrections()
        text = w.text
        if w.kind == "word" and not text.strip():
            continue   # emptied by a multi-word -> fewer-word correction
        out_words.append({"text": text, "start": round(w.start, 3), "end": round(w.end, 3), "type": w.kind,
                          "logprob": w.logprob, "raw_start": w.raw_start, "raw_end": w.raw_end})
    t = {k: v for k, v in transcript.items() if k != "words"}
    t["words"] = out_words
    t["repaired_by"] = "pipeline/cut_planner.py"
    return t


def render_report(report: dict, edl: dict) -> str:
    lines = ["# Cut plan report (pipeline/cut_planner.py)", ""]
    for k, v in report.items():
        lines.append(f"## {k}")
        lines += [f"- {x}" for x in v] if v else ["- (none)"]
        lines.append("")
    lines.append(f"## ranges ({len(edl['ranges'])})")
    t = 0.0
    for r in edl["ranges"]:
        d = r["end"] - r["start"]
        lines.append(f"- out {t:6.2f}s | raw {r['start']:.2f}-{r['end']:.2f} ({d:.2f}s) | {r['reason']}")
        t += d
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--profile", help="creator profile JSON (profiles/<name>.json): vocabulary corrections etc.")
    ap.add_argument("--source", help="absolute path of the raw clip written into the EDL (default: from --audio or placeholder)")
    ap.add_argument("--audio", help="raw clip/audio for VAD boundary repair (strongly recommended)")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--report")
    ap.add_argument("--repaired-transcript", help="write boundary-repaired + ASR-corrected transcript here")
    ap.add_argument("--compare", help="existing hand-built EDL to measure agreement against")
    a = ap.parse_args()
    if a.profile:
        PROFILE.update(json.loads(Path(a.profile).read_text(encoding="utf-8")))
    tr = json.loads(Path(a.transcript).read_text(encoding="utf-8"))
    src = a.source or a.audio or "<raw-clip>"
    edl, report, words = plan(tr, src, a.audio)
    if a.compare:
        hand = json.loads(Path(a.compare).read_text(encoding="utf-8"))
        report["comparison with hand EDL"] = compare(words, edl["ranges"], hand["ranges"])
    Path(a.output).write_text(json.dumps(edl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if a.repaired_transcript:
        Path(a.repaired_transcript).write_text(json.dumps(repaired_transcript(tr, words), ensure_ascii=False, indent=1), encoding="utf-8")
    txt = render_report(report, edl)
    if a.report:
        Path(a.report).write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
