#!/usr/bin/env python3
"""Stage 2 planning, split into a mechanical part (this tool) and a judgment part (a small JSON plan).

Added 2026-12-14 as the first step toward an app anyone can use: until now every job's panel beats were
hand-written CLI pipe strings (`--panel-beat 'Wort|brand_card|1|...'`), and the most frequent shipped bug
class came from that — trigger-word substring collisions / wrong occurrence numbers (4+ cases). Here the
plan refers to words by their INDEX in word_timings.json; this tool computes the trigger word +
occurrence exactly the way Remotion's findWordWindow() resolves it, so a collision is impossible.

Two commands:
  brief  --job J            -> projects/J/plan_brief.md: numbered transcript (sentence + word index +
                               time), the panel catalog with required fields, the rules, a plan template.
                               This is what the planner (Claude in the session; an API call in an app)
                               reads.
  apply  --job J --plan P   -> validates the plan (types, required fields, coverage from t=0, dwell,
                               copy rules), writes package.json via package_generator.py, then runs the
                               word-beat / pacing / copy lints. Exit 1 on a hard error, nothing written.

plan.json:
{
  "hook_band_text": "19.000 € vs. 20 €",          // or null: no band
  "hook_text": null,                                 // optional; default = first sentence
  "cta_text": "Schreib „WEBSEITE“ in die Kommentare",// or null
  "keywords": ["Claude Code"],
  "word_fixes": {"65": "aussieht."},              // ASR/caption fixes by word index (timings kept)
  "caption_style": null,                             // optional caption preset
  "panels": [
    {"word_index": 0,  "type": "strike_card", "brand_name": "Agentur", "brand_initial": "A",
     "subtitle": "19.000 € für eine Webseite"},
    {"word_index": 14, "type": "brand_card", "brand_name": "Claude Code", "brand_initial": "C",
     "subtitle": "Entwickler auf Zuruf", "status_lines": ["Seite aufgebaut", "Bilder eingebunden"]}
  ]
}
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYS_PY = sys.executable
sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_sites  # noqa: E402
import brand_logos  # noqa: E402
import gen_images  # noqa: E402
import scenes  # noqa: E402
import speech_profile  # noqa: E402

TOPICS = {k: v for k, v in json.loads((ROOT / "formats/topics.json").read_text(encoding="utf-8")).items() if k != "_doc"}

# required content per panel type (what the component actually renders — see remotion/src/motion/panels)
PANELS = {
    "brand_card":      {"required": ["brand_name"], "optional": ["brand_initial", "subtitle", "dark", "status_lines"],
                        "use": "a named tool/product/platform/concept as an app-icon card. If brand_name is a brand from "
                               "'Brands spoken' below, its REAL logo is added automatically (do not set src); "
                               "anything else gets a generic initial tile"},
    "strike_card":     {"required": ["brand_name", "subtitle"], "optional": ["brand_initial", "dark", "status_lines"],
                        "use": "the OLD way being crossed out (word struck through) + subtitle shown as '→ correction' "
                               "(always a generic tile — never a real logo crossed out)"},
    "pixel_terminal":  {"required": ["title"], "optional": ["subtitle", "status_lines", "line_words"],
                        "use": "a short headline in a pixel-font terminal (tech/process statements). status_lines show ONE at a time; "
                               "if they are said one by one, give line_words as in checklist"},
    "prompt_bar":      {"required": ["prompt_text"], "optional": ["status_lines"],
                        "use": "a typed instruction/prompt to an AI or tool, responses = status_lines"},
    # object_showcase (a blank rotating cube) is no longer offered: it illustrated nothing (2026-12-16). The Remotion
    # component stays, so packages of finished videos still render.
    "stat_counter":    {"required": ["title"], "optional": ["subtitle", "dark", "status_lines"],
                        "use": "ONE number that matters, counting up — title is the final number WITH unit "
                               "('19.000 €', '87 %', '−12 kg'), subtitle says what it means. Any topic."},
    "checklist":       {"required": ["status_lines"], "optional": ["title", "dark", "line_words"],
                        "use": "2-4 steps/points/ingredients ticked off one by one (status_lines = the items, "
                               "<= 28 chars each, in the order they are said), title = optional heading. line_words = for each item the "
                               "#index of the word where it is SAID, so the tick lands on the voice (all inside this panel's time; "
                               "leave line_words out if the items are not said one by one). Any topic."},
    "flow":            {"required": ["status_lines"], "optional": ["title", "dark", "line_words"],
                        "use": "a SEQUENCE or hand-over A -> B -> C: 2-4 stations (status_lines, ONE word each; 2 stations <= 16 chars, 3 <= 12, 4 <= 8), "
                               "line_words as in checklist. Also the right panel when the speaker recaps an order or list that a "
                               "checklist already showed."},
    "text_mask":       {"required": ["title"], "optional": ["subtitle"],
                        "use": "ONE punch word (<= 10 chars: '19.000 €', 'GRATIS', '3×') with moving colour "
                               "inside its letters. Max once per video; "
                               "always light theme."},
    "bar_chart":       {"required": ["status_lines"], "optional": ["title", "dark"],
                        "use": "2-4 SPOKEN quantities compared as bars: status_lines 'Label: value' (value with unit, "
                               "e.g. 'Agentur: 19.000 €', 'Claude Code: 20 €'); last row = the punchline (accent). "
                               "Every number must have been said."},
    "versus":          {"required": ["subtitle", "status_lines"], "optional": ["title", "dark"],
                        "use": "2-column comparison table: subtitle = column heads 'Old / New' (the side the video argues "
                               "FOR goes right; only for things the speaker really sets against each other, two equally true examples "
                               "belong in a checklist), status_lines = 1-3 rows 'Criterion: left / right' ('Preis: 19.000 € / 20 €')."},
    "percent_ring":    {"required": ["title"], "optional": ["subtitle", "dark"],
                        "use": "ONE spoken percentage as a filling ring: title '87 %', subtitle what it is."},
    "before_after":    {"required": ["status_lines"], "optional": ["title", "dark"],
                        "use": "a change between two states: status_lines exactly 2 lines 'Label: value' "
                               "('Vorher: 3 Wochen', 'Jetzt: 1 Nachmittag'), each value <= 18 chars; the before value is CROSSED OUT, so never for two true facts."},
    "ui_screenshot":   {"required": [], "optional": ["src", "title"],
                        "use": "something REAL: the creator's own recording or picture, or the real website of a spoken tool; src from "
                               "AVAILABLE_ASSETS. There are no generated pictures (the creator: 'nothing so artificial')"},
    # ---- working screens (2026-12-17, owner: "too little material; the Claude screen that typed what I said was better")
    "claude_window":   {"required": ["prompt_text"], "optional": ["status_lines", "line_words"],
                        "use": "the Claude window: the instruction the speaker talks about is TYPED and sent, then up to 3 steps (status_lines, <= 26 chars) are "
                               "worked off; in layout full at least one is required, or the window stays empty. prompt_text <= 60 chars, written as one would type it ('Bau mir eine App'). Whenever someone gives an AI an instruction, lets it build, or it works alone"},
    "workflow":        {"required": ["status_lines"], "optional": ["title", "brand_name", "line_words"],
                        "use": "an automation on a canvas: 2-4 nodes (status_lines, <= 14 chars, what each step does: 'Thema suchen'), connected one after the other, then running. "
                               "brand_name = the tool if it is spoken (n8n). For APIs, automations, tools that hand something on"},
    "chat":            {"required": ["status_lines"], "optional": ["title", "line_words"],
                        "use": "a conversation: 1-4 messages (<= 52 chars); a message that is SENT starts with '> ', an answer has no sign. title = who or what (<= 22 chars). "
                               "For messages, customers, sales, answers; only what is said or directly meant, no invented promise or number"},
    "file":            {"required": ["title", "status_lines"], "optional": ["line_words"],
                        "use": "a file that is being written: title = its name as spoken (<= 24 chars), 2-4 lines (<= 26 chars) = what the speaker says is in it"},
    "code_scan":       {"required": ["status_lines"], "optional": ["title", "line_words"],
                        "use": "a light runs over code and finds 1-3 things (status_lines, <= 24 chars, e.g. 'Schwachstelle'). For checking, testing, errors, security"},
    "app_build":       {"required": ["title"], "optional": [],
                        "use": "an app (full) or website (split) that is put together part by part and then tapped; title = the words in it (<= 22 chars). For designing, frontend, building, a finished result"},
    "calendar":        {"required": [], "optional": ["title"],
                        "use": "a calendar in which every day gets its post; title <= 24 chars. For every day, regularly, planning, content that goes out by itself"},
    "ad_post":         {"required": ["status_lines"], "optional": ["title", "brand_name"],
                        "use": "a sponsored post whose text (status_lines, 1-2 lines, <= 34 chars) is typed; brand_name = the ad platform if it is spoken (Meta). Only for real advertising or an offer that is advertised (it carries the word Gesponsert)"},
    "people":          {"required": ["title"], "optional": ["subtitle"],
                        "use": "as many people as were SAID (title '20 Leute', 2-40), each gets a message; subtitle <= 26 chars. For a number of people, customers, contacts"},
    "trend":           {"required": ["title", "direction"], "optional": ["status_lines", "line_words"],
                        "use": "a line of light that draws itself upwards or downwards (direction 'up' or 'down'): ONLY where the speaker says that something rises or falls. "
                               "title = what moves and how, exactly as said (<= 20 chars: 'CPA fällt'); no axis, no numbers. status_lines: at most 3 short causes (<= 16 chars) that are spoken there"},
    "reveal":          {"required": ["status_lines", "line_words"], "optional": ["title"],
                        "use": "2-4 points that stand there hidden and out of focus; each opens at the word that says it (line_words), so the viewer waits for the last one. "
                               "status_lines <= 18 chars, title <= 20 chars ('Drei Schritte'). Full for a list told over 3-5 s, split if it is short. The strongest way to show an announced list"},
}
APP_PANELS = ("claude_window", "workflow", "chat", "file", "code_scan", "app_build", "calendar", "ad_post", "people", "trend", "reveal")
# type -> (how many lines, characters per line)
APP_LINES = {"claude_window": (0, 3, 26), "workflow": (2, 4, 14), "chat": (1, 4, 54), "file": (2, 4, 26), "code_scan": (1, 3, 24), "ad_post": (1, 2, 34), "trend": (0, 3, 16), "reveal": (2, 4, 18)}
APP_TITLE = {"chat": 22, "file": 24, "app_build": 22, "calendar": 24, "people": 12, "workflow": 24, "code_scan": 24, "ad_post": 22, "trend": 20, "reveal": 20}
LABEL = {"required": ["title"], "optional": ["subtitle", "dark"], "use": "small card of a mixed edit only (scenes.py)"}
TOPIC_LINE = "topic: one of " + "; ".join(f"{k} = {v['when']} (lead with {v['lead']})" for k, v in TOPICS.items())
FIELD_ORDER = ["title", "subtitle", "brand_name", "brand_initial", "src", "prompt_text", "object_label", "dark",
               "status_lines"]
GENERATED = re.compile(r"/gen/")     # pictures made by gen_images.py until 2026-12-17
DWELL_MIN, DWELL_MAX = 2.0, 7.0     # seconds a panel stays (verify_pacing: lint 2-7, target 3-6)
SENT_END = re.compile(r"[.!?…]$")


def cleaned(s: str) -> str:
    """exactly remotion/src/wordSync.ts findWordWindow's normalisation"""
    return re.sub(r"[.,!?\"„“]", "", s.lower())


def load_words(job: str) -> list[dict]:
    p = ROOT / "projects" / job / "word_timings.json"
    if not p.exists():
        raise SystemExit(f"no {p} — run Stage 1 first")
    return json.loads(p.read_text(encoding="utf-8"))


def trigger_for(words: list[dict], idx: int) -> tuple[str, int] | None:
    """(needle, occurrence) that resolves to words[idx] in BOTH Remotion (cleaned substring) and
    verify_word_beats.py (raw lower substring). None if the word can't be addressed unambiguously."""
    needle = cleaned(words[idx]["word"])
    if not needle:
        return None
    rem = [k for k, w in enumerate(words) if needle in cleaned(w["word"])]
    py = [k for k, w in enumerate(words) if needle in w["word"].lower()]
    if idx not in rem or rem != py:
        return None
    return needle, rem.index(idx)


def sentences(words: list[dict]) -> list[list[int]]:
    out, cur = [], []
    for k, w in enumerate(words):
        cur.append(k)
        if SENT_END.search(w["word"].strip()):
            out.append(cur); cur = []
    if cur:
        out.append(cur)
    return out


# ------------------------------------------------------------------ brief
# HOOK-SYSTEM.md §2 rubric as code (2026-12-14). Only the 4 MECHANICAL signals are scored here; "states a
# result" and "opens a curiosity gap" are judgment calls left to the planner (shown as +? in the brief).
NUM_WORDS = {"eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf",
             "zwanzig", "dreißig", "fünfzig", "hundert", "tausend", "million", "millionen", "prozent", "halbe"}
NEG_WORDS = {"nicht", "kein", "keine", "keinen", "nie", "niemand", "nichts", "falsch", "ohne", "statt", "stopp",
             "vergiss", "hör", "schluss", "aber", "trotzdem", "don't", "never", "stop", "wrong", "no"}
YOU_WORDS = {"du", "dir", "dich", "dein", "deine", "deinen", "deinem", "ihr", "euch", "euer", "you", "your"}


# ---- spoken-number provenance (2026-12-14): every number shown in a panel must have been SAID.
_UNITS = {"null": 0, "ein": 1, "eins": 1, "eine": 1, "einen": 1, "einem": 1, "einer": 1, "zwei": 2, "drei": 3,
          "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9}
_TEENS = {"zehn": 10, "elf": 11, "zwölf": 12, "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "sechzehn": 16,
          "siebzehn": 17, "achtzehn": 18, "neunzehn": 19}
_TENS = {"zwanzig": 20, "dreißig": 30, "vierzig": 40, "fünfzig": 50, "sechzig": 60, "siebzig": 70, "achtzig": 80,
         "neunzig": 90}
_WORD_EXTRA = {"halbe": 0.5, "halb": 0.5, "hälfte": 50, "doppelt": 2, "verdoppelt": 2, "dutzend": 12}


def _de_below_1000(w: str) -> float | None:
    if not w:
        return 0
    if "hundert" in w:
        a, _, b = w.partition("hundert")
        h = 1 if a in ("", "ein", "eins") else _UNITS.get(a)
        rest = _de_below_1000(b)
        return None if h is None or rest is None else h * 100 + rest
    if w in _UNITS:
        return _UNITS[w]
    if w in _TEENS:
        return _TEENS[w]
    if w in _TENS:
        return _TENS[w]
    if "und" in w:
        a, _, b = w.partition("und")
        if a in _UNITS and b in _TENS:
            return _UNITS[a] + _TENS[b]
    return None


def german_number(word: str) -> float | None:
    """'drei' 3, 'einundzwanzig' 21, 'zweitausend' 2000, 'hundert' 100; None if not a number word."""
    w = re.sub(r"[^a-zäöüß]", "", word.lower())
    if not w:
        return None
    if w in _WORD_EXTRA:
        return _WORD_EXTRA[w]
    for big, mult in (("millionen", 1_000_000), ("million", 1_000_000), ("tausend", 1000)):
        if w.endswith(big) or big in w:
            a, _, b = w.partition(big)
            ha = 1 if a in ("", "ein", "eine") else _de_below_1000(a)
            hb = _de_below_1000(b) if b else 0
            if ha is not None and hb is not None:
                return ha * mult + hb
            return None
    return _de_below_1000(w)


def parse_digits(tok: str) -> float | None:
    """'19.000' 19000, '1,5' 1.5, '87' 87, '20€' 20 (German separators)."""
    m = re.search(r"\d[\d.,]*", tok)
    if not m:
        return None
    raw = m.group(0).rstrip(".,")
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", raw):
        raw = raw.replace(".", "")
    elif re.fullmatch(r"\d{1,3}(,\d{3})+", raw) and "." not in raw:
        raw = raw.replace(",", "")
    else:
        raw = raw.replace(".", "").replace(",", ".") if "," in raw else raw
    try:
        return float(raw)
    except ValueError:
        return None


def spoken_numbers(words: list[dict]) -> set[float]:
    """All numbers said in the video, incl. adjacent combos ('19' + 'tausend', 'zwei' 'Millionen')."""
    vals: list[float | None] = []
    for w in words:
        v = parse_digits(w["word"])
        vals.append(v if v is not None else german_number(w["word"]))
    out: set[float] = set()
    for i, v in enumerate(vals):
        if v is None:
            continue
        out.add(v)
        nxt = re.sub(r"[^a-zäöüß]", "", words[i + 1]["word"].lower()) if i + 1 < len(words) else ""
        if nxt in ("tausend",):
            out.add(v * 1000)
        if nxt in ("million", "millionen", "mio"):
            out.add(v * 1_000_000)
        if nxt in ("prozent",):
            out.add(v)
    return out


def shown_numbers(text: str) -> list[float]:
    """Numbers a panel text would SHOW (digits only; '3×' -> 3, '19.000 €' -> 19000, '1,5 Mio.' -> 1.5e6)."""
    out = []
    for m in re.finditer(r"\d[\d.,]*(\s*(Mio\.?|Millionen|Mrd\.?|k|K|Tsd\.?)(?!\w))?", text):
        v = parse_digits(m.group(0))
        if v is None:
            continue
        suf = (m.group(1) or "").strip().lower()
        if suf.startswith(("mio", "million")):
            v *= 1_000_000
        elif suf.startswith("mrd"):
            v *= 1_000_000_000
        elif suf in ("k", "tsd", "tsd."):
            v *= 1000
        out.append(v)
    return out


DATA_PANELS = {"stat_counter", "bar_chart", "versus", "percent_ring", "before_after", "text_mask"}


def number_provenance(p: dict, spoken: set[float]) -> list[str]:
    texts = [p.get("title") or "", p.get("subtitle") or ""] + list(p.get("status_lines") or [])
    bad = []
    for t in texts:
        for v in shown_numbers(t):
            if not any(abs(v - s) < 1e-6 or (s and abs(v - s) / s < 0.001) for s in spoken):
                bad.append(f"{v:g} (in '{t}')")
    return bad


def content_signals(words: list[dict]) -> list[str]:
    """Mechanical content hints for the planner: what in THIS transcript could become a data panel."""
    out, num_sents = [], []
    for s in sentences(words):
        text = " ".join(words[k]["word"] for k in s)
        toks = [re.sub(r"[^\wäöüß%€$]", "", words[k]["word"].lower()) for k in s]
        articles = {"ein", "eine", "einen", "einem", "einer", "eines"}  # 'eine Webseite' is not a statistic
        nums = [words[k]["word"] for k in s if parse_digits(words[k]["word"]) is not None
                or (german_number(words[k]["word"]) is not None
                    and re.sub(r"[^a-zäöüß]", "", words[k]["word"].lower()) not in articles)]
        hints = []
        if any("prozent" in t or "%" in t for t in toks):
            hints.append("percent -> percent_ring")
        if len(nums) >= 2:
            hints.append("2+ numbers -> bar_chart / before_after / versus")
        elif nums:
            hints.append("number -> stat_counter / text_mask")
        if any(t in ("statt", "anstatt", "vorher", "früher", "nachher", "jetzt", "gegen", "vs", "versus",
                     "während", "dagegen", "als") for t in toks) and nums:
            hints.append("comparison -> versus / before_after")
        if any(t in ("erstens", "zweitens", "drittens", "schritt", "schritte", "tipp", "tipps", "regel", "regeln") for t in toks):
            hints.append("enumeration -> checklist")
        if hints:
            out.append(f"- `{words[s[0]]['start_sec']:.1f}s` #{s[0]}–#{s[-1]}: {text}  -> _{'; '.join(hints)}_ "
                       f"(numbers: {', '.join(nums) if nums else '-'})")
            num_sents.append((words[s[0]]["start_sec"], s[0], nums))
    # numbers said in neighbouring sentences (<= 10 s apart) are comparison candidates too
    for (t1, i1, n1), (t2, i2, n2) in zip(num_sents, num_sents[1:]):
        if t2 - t1 <= 10:
            out.append(f"- pair #{i1} & #{i2}: {', '.join(n1)} vs {', '.join(n2)} said {t2 - t1:.1f}s apart -> "
                       "_bar_chart / before_after / versus candidate_")
    return out


def hook_candidates(words: list[dict], top: int = 5) -> list[tuple[int, list[int], list[str]]]:
    out = []
    for s in sentences(words):
        toks = [re.sub(r"[^\w%€$'-]", "", words[k]["word"].lower()) for k in s]
        sig = []
        if any(re.search(r"\d", t) or t in NUM_WORDS or "%" in t for t in toks):
            sig.append("number")
        if any(t in NEG_WORDS for t in toks):
            sig.append("contrast")
        if any(t in YOU_WORDS for t in toks) or words[s[-1]]["word"].rstrip().endswith("?"):
            sig.append("you")
        if len(s) < 12:
            sig.append("<12 words")
        out.append((len(sig), s, sig))
    # tie-break per the doc: contains a number > shorter
    out.sort(key=lambda x: (-x[0], "number" not in x[2], len(x[1])))
    return out[:top]


def cmd_brief(a) -> int:
    words = load_words(a.job)
    dur = words[-1]["end_sec"] if words else 0
    lines = [f"# Plan brief — {a.job}", "",
             f"Duration {dur:.1f}s, {len(words)} words. Refer to words by **#index** (the number before each word).", "",
             "## Transcript (sentence start time, then #index word)"]
    for s in sentences(words):
        t = words[s[0]]["start_sec"]
        lines.append(f"- `{t:5.1f}s` " + " ".join(f"#{k} {words[k]['word']}" for k in s))
    lines += ["", "## Hook candidates (HOOK-SYSTEM.md §2 — mechanical signals scored /4; add +1 each yourself for "
              "'states a RESULT' and 'opens a curiosity gap'; total < 3 -> propose a rewrite with a §3 formula; "
              "hook_lift: the chosen sentence may move to the front only if it was really said)"]
    for sc, s_, sig in hook_candidates(words):
        lines.append(f"- **{sc}/4** +? `{words[s_[0]]['start_sec']:.1f}s` #{s_[0]}–#{s_[-1]}: "
                     + " ".join(words[k]["word"] for k in s_) + f"  _({', '.join(sig) or 'none'})_")
    sig = content_signals(words)
    if sig:
        lines += ["", "## Content signals (mechanical — numbers/comparisons/enumerations said in THIS video; prefer a "
                  "data panel where one fits; every number shown must be one that was SAID)"] + sig
    brands = brand_logos.spoken_brands(words) if brand_logos.ICON_DIR.is_dir() else []
    if brands:
        lines += ["", "## Brands spoken (real logo available -> a brand_card with this brand_name shows the real logo; "
                  "use it where the brand is SAID, at most once per brand)",
                  "- " + ", ".join(brand_logos.title(b) for b in brands)]
    style = "classic" if getattr(a, "classic", False) else style_of(getattr(a, "profile", "default"))
    if style != "classic":
        lines += speech_profile.brief(speech_profile.load(a.job, ROOT), words)
        lines += scenes.jump_brief(words, speech_profile.jumps_of(a.job))
        lines += scenes.brief(scenes.stage_of(framing_of(a.job)), words, style)
    lines += ["", "## Panel catalog (" + ("layout split" if style != "classic" else "top region of the split screen; one panel visible at a time") + ")"]
    for name, d in PANELS.items():
        if name in scenes.WAITING_PANELS:
            continue
        lines.append(f"- **{name}** — {d['use']}. required: {', '.join(d['required'])}; optional: {', '.join(d['optional']) or '-'}")
    lines += ["", "## Rules (checked by `plan_beats.py apply`)",
              "- First panel at word #0 (first frame = cover).",
              *([] if style != "classic" else [f"- Each panel stays {DWELL_MIN:.0f}-{DWELL_MAX:.0f}s (aim 3-6s) -> about one panel per {dur/5:.0f}-{dur/8:.0f}s here, "
              f"i.e. {max(3, round(dur/6))}-{max(4, round(dur/3.5))} panels."]),
              "- Trigger a panel on the word where its idea is SAID (the noun/number, not a filler).",
              "- Content specific to THIS video's topic — no generic filler; status_lines = this video's own facts, 2-4 short lines.",
              "- hook_band_text: 3-7 words, <=32 chars, a punchy compression of the hook (not the full sentence); null for none.",
              "- cta_text: the spoken CTA as one short, grammatically correct sentence (<= 44 chars), keyword in quotes and unchanged, "
              "video's own language; null if the video has no CTA.",
              "- No `|` characters in any text; no `;` inside a status line.",
              "- Give every panel `word` = the word at its #index (as shown above): apply refuses a plan whose words "
              "no longer match (re-cut since the plan was written).",
              "- keywords: 3-6 POWER words/phrases shown in the accent colour in captions (numbers, results, the "
              "tool name, the punchline) — exact spoken words; not frequent topic words (one per caption group max).",
              "- " + TOPIC_LINE + ". The lead is a preference, the content decides.",
              "- word_fixes: correct ASR mishearings that would show in captions (by #index, keep punctuation).",
              "", "## Template", "```json",
              json.dumps({"topic": "…", **({"analysis": {"kind": "…", "viewer": "…", "arc": [{"from": 0, "to": 9, "role": "hook", "energy": 3, "show": "…"}], "peak": 0, "idea": "…"},
                                                "style": "…", "skin": "…", "pace": "…"} if style != "classic" else {}), "hook_band_text": "…", "cta_text": None, "keywords": [],
                          "panels": [{"word_index": 0, "word": "…", "layout": "solo", "type": "speaker"},
                                     {"word_index": 9, "word": "…", "layout": "card", "slot": "…", "type": "stat_counter", "title": "…", "subtitle": "…"}] if style != "classic" else [{"word_index": 0, "word": "…", "type": "brand_card", "brand_name": "…", "subtitle": "…"}]},
                         ensure_ascii=False, indent=2), "```"]
    out = ROOT / "projects" / a.job / "plan_brief.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 0


# ------------------------------------------------------------------ apply
def validate(plan: dict, words: list[dict], public_dir: Path | None, new: bool = False, stage: dict | None = None, cuts: list[float] | None = None) -> tuple[list[str], list[str], list[str]]:
    """new: a plan being written now. Later taste rules are errors only there, so finished videos can always be rendered again."""
    errs, warns, beat_args = [], [], []
    taste = errs if new else warns
    panels = plan.get("panels") or []
    dur = words[-1]["end_sec"] if words else 0
    if not panels:
        errs.append("plan has no panels")
    prev_idx, prev_t = -1, None
    spoken = spoken_numbers(words)
    if sum(1 for p in panels if p.get("image_prompt")) > 3:
        errs.append("more than 3 image_prompt panels (images support the talk, they are not the video)")
    if sum(1 for p in panels if p.get("type") == "text_mask") > 1:
        errs.append("text_mask is used more than once (max once per video — it is a punch, not a style)")
    types = [p.get("type") for p in panels]
    if types.count("pixel_terminal") > 2:
        errs.append("pixel_terminal is used more than twice — pick panels that show something")
    if types.count("strike_card") > 2:
        taste.append("strike_card is used more than twice — the third crossed-out word no longer says anything")
    mixed = scenes.is_mixed(plan)
    if mixed:
        if new and public_dir:   # owner 2026-12-16: a real page or logo when a brand is named (video5 lost its page in a new plan)
            named = {}
            for f in sorted((public_dir / "sites").glob("*.png")):
                at = next((k for k in range(len(words)) if words[k]["start_sec"] > 3.5 and brand_sites.spoken(f.stem, words[k:k + 2])), None)
                if at is not None:
                    named[f.stem] = at
            seen = {Path(p["src"]).stem for p in panels if "/sites/" in (p.get("src") or "")} | {"" for p in panels if p.get("type") == "brand_card"}
            if named and not seen:
                taste.append("a tool with a real website is named, but the video never shows it — one ui_screenshot (layout full) at the word that names it: "
                             + ", ".join(f"/public/sites/{k}.png at #{v}" for k, v in named.items()))
        e2, w2 = scenes.validate(plan, words, stage or scenes.stage_of(None), new, cuts)
        errs += e2; warns += w2
    for n, (t1, t2) in enumerate(zip(types, types[1:])):
        if t1 == t2 and t1 != "ui_screenshot" and not (mixed and panels[n].get("layout") == "solo"):
            errs.append(f"panels {n} and {n + 1} are both {t1} — never the same design twice in a row")
    for n, p in enumerate(panels):
        tag = f"panel {n} ({p.get('type')}, #{p.get('word_index')})"
        t = p.get("type")
        solo = mixed and p.get("layout") == "solo"
        spec = LABEL if mixed and t == "label" else {"required": []} if solo else PANELS.get(t)
        if spec is None:
            errs.append(f"{tag}: unknown type — one of {sorted(PANELS)}"); continue
        idx = p.get("word_index")
        if not isinstance(idx, int) or not 0 <= idx < len(words):
            errs.append(f"{tag}: word_index out of range 0..{len(words)-1}"); continue
        exp = p.get("word")
        if exp and cleaned(exp) != cleaned(words[idx]["word"]):
            errs.append(f"{tag}: plan expects word '{exp}' at #{idx} but word_timings has '{words[idx]['word']}' — "
                        "the cut changed since the plan was written; re-run `brief` and update the indices")
            continue
        if n == 0 and idx != 0:
            errs.append(f"{tag}: the first panel must start at word #0")
        if idx <= prev_idx:
            errs.append(f"{tag}: word_index must increase (previous #{prev_idx})")
        for f in spec["required"]:
            if not p.get(f):
                errs.append(f"{tag}: missing required field '{f}'")
        for f in FIELD_ORDER:
            v = p.get(f)
            vals = v if isinstance(v, list) else [v]
            for x in vals:
                if isinstance(x, str) and "|" in x:
                    errs.append(f"{tag}: '|' in {f} (pipe is the field separator)")
                if f == "status_lines" and isinstance(x, str) and ";" in x:
                    errs.append(f"{tag}: ';' inside a status line")
        if t == "text_mask":
            if len((p.get("title") or "").strip()) > 10:
                errs.append(f"{tag}: text_mask title '{p.get('title')}' is longer than 10 characters")
            if p.get("dark"):
                warns.append(f"{tag}: text_mask is light-theme only — 'dark' ignored")
                p["dark"] = False
        if t in APP_PANELS:
            if not mixed or p.get("layout") not in ("full", "split", "card"):
                errs.append(f"{tag}: {t} is shown in layout full or split")
            lo, hi, room = APP_LINES.get(t, (0, 0, 0))
            ls = p.get("status_lines") or []
            if not lo <= len(ls) <= hi or any(len(x) > room for x in ls):
                errs.append(f"{tag}: {t} takes {lo}-{hi} status_lines of at most {room} characters")
            if len(p.get("title") or "") > APP_TITLE.get(t, 24) or len(p.get("prompt_text") or "") > 60:
                errs.append(f"{tag}: title or prompt_text is too long for {t} (title {APP_TITLE.get(t, 24)}, prompt 60)")
            if t == "people" and not any(2 <= v <= 40 for v in shown_numbers(p.get("title") or "")):
                errs.append(f"{tag}: people needs a spoken number from 2 to 40 in the title")
        if t in DATA_PANELS or t in APP_PANELS or t in ("checklist", "label"):
            bad = number_provenance({**p, "title": " ".join([p.get("title") or "", p.get("prompt_text") or ""]) if t in APP_PANELS else p.get("title")}, spoken)
            if bad:
                (errs if t in DATA_PANELS or t in APP_PANELS else warns).append(
                    f"{tag}: number(s) never spoken in the video: {', '.join(bad)} — data panels may only show "
                    "numbers that were said (no invented values)")
        if t == "before_after" and len(p.get("status_lines") or []) != 2:
            errs.append(f"{tag}: before_after needs exactly 2 status_lines ('Label: before', 'Label: after')")
        if t == "flow":
            st = p.get("status_lines") or []
            room = {2: 16, 3: 12, 4: 8}.get(len(st))   # characters that still fit at >= 32 px
            if not room or any(len(x) > room for x in st):
                errs.append(f"{tag}: flow needs 2 stations (<= 16 characters), 3 (<= 12) or 4 (<= 8)")
        if t in ("bar_chart",):
            rows = p.get("status_lines") or []
            if not 2 <= len(rows) <= 4:
                errs.append(f"{tag}: bar_chart needs 2-4 rows")
            for r in rows:
                if ":" not in r or not shown_numbers(r.split(":", 1)[1]):
                    errs.append(f"{tag}: bar_chart row '{r}' must be 'Label: number unit'")
        if t == "versus":
            if " / " not in (p.get("subtitle") or "") and "/" not in (p.get("subtitle") or ""):
                errs.append(f"{tag}: versus subtitle must be the column heads 'Left / Right'")
            for r in p.get("status_lines") or []:
                if ":" not in r or "/" not in r:
                    errs.append(f"{tag}: versus row '{r}' must be 'Criterion: left / right'")
        if t == "percent_ring" and "%" not in (p.get("title") or ""):
            errs.append(f"{tag}: percent_ring title must contain '%'")
        if p.get("image_prompt") or GENERATED.search(p.get("src") or ""):   # finished videos stay renderable
            taste.append(f"{tag}: generated pictures are not used any more (owner 2026-12-17: 'I don't want things that look this artificial') — "
                         "show something real (own recording, website, logo), a working screen or a chart, or leave the speaker alone")
        if t == "ui_screenshot" and not p.get("src") and not p.get("image_prompt"):
            errs.append(f"{tag}: ui_screenshot needs src (one of AVAILABLE_ASSETS)")
        if p.get("image_prompt"):
            ip = p["image_prompt"]
            if t != "ui_screenshot":
                errs.append(f"{tag}: image_prompt only works on ui_screenshot")
            elif not p.get("title"):
                errs.append(f"{tag}: image_prompt panels need a short title (fallback if the image can't be made)")
            if len(ip) > 220:
                errs.append(f"{tag}: image_prompt longer than 220 chars — describe ONE scene")
            if brand_logos.resolve(ip):
                errs.append(f"{tag}: image_prompt names a brand ({brand_logos.resolve(ip)}) — generated images carry "
                            "no brands; use a brand_card for the logo")
        if t == "strike_card" and p.get("src"):
            errs.append(f"{tag}: strike_card never shows a logo (no src)")
        if t == "brand_card" and p.get("src") and not p["src"].startswith("/public/logos/"):
            errs.append(f"{tag}: brand_card src may only be a logo from the vendored library (set automatically)")
        unknown = set(p) - set(FIELD_ORDER) - {"type", "word_index", "word", "note", "image_prompt", "line_words", "layout", "slot", "direction"}
        if unknown:
            warns.append(f"{tag}: ignored fields {sorted(unknown)}")
        if "shared-mockups" in (p.get("src") or ""):
            taste.append(f"{tag}: stock clip {p['src']} shows nothing of this video — use a panel that says what is being said")
        if t == "ui_screenshot" and (p.get("src") or "").startswith("/public/sites/"):
            if not brand_sites.spoken(Path(p["src"]).stem, words):
                errs.append(f"{tag}: the website of a brand that is never spoken in this video")
            else:   # the page comes when the tool is NAMED, not a sentence later
                n_ = (plan.get("panels") or []).index(p)
                nx = (plan["panels"][n_ + 1].get("word_index") if n_ + 1 < len(plan["panels"]) else None) or len(words)
                i_ = p.get("word_index") if isinstance(p.get("word_index"), int) else 0
                if not brand_sites.spoken(Path(p["src"]).stem, words[max(0, i_ - 2):nx]):
                    errs.append(f"{tag}: {Path(p['src']).stem} is not named while its website is on screen — keep the website and start its scene at the word that names it: "
                                + ", ".join(f"#{k}" for k in range(len(words)) if brand_sites.spoken(Path(p["src"]).stem, words[k:k + 2]) and not (k and brand_sites.spoken(Path(p["src"]).stem, words[k - 1:k]))))
                p["title"] = brand_sites.title(Path(p["src"]).stem)
                if public_dir:
                    brand_sites.install_icon(Path(p["src"]).stem, public_dir)
            if p.get("layout") and p["layout"] != "full":
                errs.append(f"{tag}: a website is shown in layout full")
        if t == "ui_screenshot" and p.get("src"):
            if not p["src"].startswith("/public/"):
                errs.append(f"{tag}: src must start with /public/")
            elif public_dir and not (public_dir / p["src"][len("/public/"):]).exists():
                errs.append(f"{tag}: asset {p['src']} not found under {public_dir}")
        if mixed:   # seconds come straight from word_index (scenes.build), no trigger word needed
            prev_idx = idx
            continue
        # trigger: the planned word, or the nearest later word in a 3-word window that resolves cleanly
        trig = None
        for k in range(idx, min(idx + 3, len(words))):
            trig = trigger_for(words, k)
            if trig:
                if k != idx:
                    warns.append(f"{tag}: '{words[idx]['word']}' can't be addressed uniquely -> using '{words[k]['word']}' (#{k})")
                idx_used = k
                break
        if not trig:
            errs.append(f"{tag}: no addressable trigger word near #{idx}"); continue
        t0 = 0.0 if n == 0 else words[idx_used]["start_sec"]
        if prev_t is not None:
            dwell = t0 - prev_t
            if dwell < DWELL_MIN or dwell > DWELL_MAX:
                warns.append(f"panel {n-1} stays {dwell:.1f}s (aim {DWELL_MIN:.0f}-{DWELL_MAX:.0f}s)")
        prev_idx, prev_t = idx, t0
        needle, occ = trig
        vals = []
        for f in FIELD_ORDER:
            v = p.get(f)
            if f == "dark":
                vals.append("true" if v else "")
            elif f == "status_lines":
                vals.append(";".join(v or []))
            else:
                vals.append(v or "")
        lw = p.get("line_words")
        if lw and t in ("checklist", "flow", "pixel_terminal"):
            end = panels[n + 1].get("word_index") if n + 1 < len(panels) else len(words)
            if len(lw) != len(p.get("status_lines") or []) or any(not isinstance(i, int) for i in lw) or sorted(set(lw)) != lw \
                    or lw[0] < idx or lw[-1] >= (end if isinstance(end, int) else len(words)):
                warns.append(f"{tag}: line_words {lw} ignored — needs one rising #index per item, all between this panel and the next")
            else:
                vals.append(";".join(f"{words[i]['start_sec']:.2f}" for i in lw))
        beat_args.append("|".join([needle, t, str(occ)] + vals).rstrip("|"))
    if plan.get("topic") and plan["topic"] not in TOPICS:
        errs.append(f"topic '{plan['topic']}' unknown — one of {sorted(TOPICS)}")
    if prev_t is not None and dur - prev_t > DWELL_MAX + 3:
        warns.append(f"last panel stays {dur - prev_t:.1f}s to the end")
    # keywords: same never-guessed rule as triggers — must be spoken, matched exactly like SeamCaption's
    # keywordWordIndexes (lower-case, letters/digits only, consecutive words for a phrase)
    norm = lambda w: re.sub(r"[^\w]|_", "", w.lower())
    toks = [norm(w["word"]) for w in words]
    for k in plan.get("keywords") or []:
        ph = [norm(t) for t in k.split() if norm(t)]
        if not ph or not any(toks[i:i + len(ph)] == ph for i in range(len(toks))):
            errs.append(f"keyword '{k}' is never spoken as such in word_timings — it would silently not highlight")
        elif sum(len(x) for x in ph) + len(ph) - 1 > 20:
            warns.append(f"keyword '{k}' is long — at 1.08x it may push its caption group to the min size")
    return errs, warns, beat_args


def attach_logos(plan: dict, words: list[dict], public_dir: Path | None) -> list[str]:
    """brand_card + a brand SPOKEN in the video + a vendored icon -> real logo (src /public/logos/<slug>.svg).
    Owner decision 2026-12-14; see brand_logos.py for the matching rules."""
    notes = []
    if not public_dir or not brand_logos.ICON_DIR.is_dir():
        return notes
    for p in plan.get("panels") or []:
        if p.get("type") in APP_PANELS:   # the sign in the window bar, only of a tool that is spoken
            p.pop("src", None)
            if p["type"] == "workflow" and not p.get("brand_name"):   # the tool it runs in, if one was named
                p["brand_name"] = next((b for b in ("n8n", "Zapier", "Make") if (g := brand_logos.resolve(b)) and brand_logos.spoken(g, words)), None)
                if not p["brand_name"]:
                    del p["brand_name"]
            slug = "claude" if p["type"] == "claude_window" else brand_logos.resolve(p.get("brand_name") or "")
            if slug and brand_logos.spoken(slug, words) and brand_logos.available(slug):
                p["src"] = brand_logos.install(slug, public_dir)
                p["title"] = ("Claude Code" if any("claude code" in f"{a['word']} {b['word']}".lower() for a, b in zip(words, words[1:])) else "Claude") if slug == "claude" else p.get("title") or brand_logos.title(slug)
            elif p["type"] == "claude_window":
                p["title"] = "KI-Assistent"
            continue
        if p.get("type") != "brand_card":
            continue
        if p.get("src") and not p["src"].startswith("/public/logos/"):
            continue  # validator rejects it with a clear message
        p.pop("src", None)  # a logo is only ever set here, never taken from the planner
        slug = brand_logos.resolve(p.get("brand_name") or "")
        if not slug:
            continue
        if not brand_logos.available(slug):
            notes.append(f"logo: '{p.get('brand_name')}' has no vendored icon -> generic tile")
        elif not brand_logos.spoken(slug, words):
            p.pop("src", None)
            notes.append(f"logo: '{p.get('brand_name')}' is never spoken -> generic tile (logos only for spoken brands)")
        else:
            p["src"] = brand_logos.install(slug, public_dir)
            notes.append(f"logo: '{p.get('brand_name')}' -> {p['src']}")
    return notes


def style_of(profile: str) -> str:
    """"classic" = split screen all the way (the old look); "auto" = the planner picks one of formats/styles.json per video."""
    p = ROOT / "profiles" / f"{profile}.json"
    return (json.loads(p.read_text(encoding="utf-8")).get("style") if p.exists() else None) or "classic"


def framing_of(job: str) -> dict | None:
    """framing.json, measured again if it is from before the full-frame box (2026-12-16)."""
    p = ROOT / "projects" / job / "framing.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    if d and d.get("samples") and "full" not in d:
        clip = Path(os.environ.get("VE_JOBS", "/nonexistent")) / job / "edit/clean.mp4"
        tmp = p.with_name("framing.json.new")
        if clip.exists() and subprocess.run([str(ROOT / ".claude/skills/video-use/.venv/bin/python"), str(ROOT / "pipeline/analyze_framing.py"),
                                             str(clip), "-o", str(tmp)], capture_output=True).returncode == 0:
            full = json.loads(tmp.read_text(encoding="utf-8")).get("full")
            d["full"] = full   # the old crop stays as it was rendered
            tmp.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")
            os.replace(tmp, p)
    return d


def look_of(plan: dict, profile: str) -> str | None:
    """Colour look: profile "auto" = by topic, a name = this creator's fixed colour, nothing = the original."""
    p = ROOT / "profiles" / f"{profile}.json"
    look = json.loads(p.read_text(encoding="utf-8")).get("look") if p.exists() else None
    return TOPICS.get(plan.get("topic") or "", {}).get("look") if look == "auto" else look


def flips_meaning(old: str, new: str) -> bool:
    """"dein" -> "kein": the speaker really said the opposite. The caption would hide the slip, the ear still hears it."""
    a, b = re.sub(r"[^\w]", "", old.lower()), re.sub(r"[^\w]", "", new.lower())
    neg = lambda w: bool(re.match(r"^(kein(e|en|em|er|es)?|nicht|nichts|nie|niemals|ohne)$", w))
    return a != b and neg(a) != neg(b)


def apply_word_fixes(job: str, words: list[dict], fixes: dict) -> list[str]:
    """Caption/ASR fixes by word index ("65": "aussieht.") — the transcript review step. Timings are
    kept; word_timings.json is backed up first. Returns notes."""
    notes = []
    for k, new in (fixes or {}).items():
        i = int(k)
        if not 0 <= i < len(words):
            raise SystemExit(f"word_fixes: index {i} out of range")
        if flips_meaning(words[i]["word"], new):
            notes.append(f"#{i} '{words[i]['word']}' -> '{new}' NOT applied: it would turn the meaning around; if it is a slip of the tongue, record it again")
            continue
        if words[i]["word"] != new:
            notes.append(f"#{i} '{words[i]['word']}' -> '{new}'")
            words[i]["word"] = new
    if any("NOT applied" not in n for n in notes):
        p = ROOT / "projects" / job / "word_timings.json"
        bak = p.with_name(f"word_timings.json.bak-{int(p.stat().st_mtime)}")
        if not bak.exists():
            bak.write_bytes(p.read_bytes())
        p.write_text(json.dumps(words, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return notes


def cmd_apply(a) -> int:
    words = load_words(a.job)
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    # A panel on a word that this same plan corrects ("Ein" -> "Eine") may name it either way, and the plan is applied more
    # than once (word_timings already corrected the second time): take the corrected form. All other panels stay checked.
    for p in plan.get("panels") or []:
        p["word"] = (plan.get("word_fixes") or {}).get(str(p.get("word_index")), p.get("word"))
    for n in apply_word_fixes(a.job, words, plan.get("word_fixes")):
        print(f"word fix {n}")
    public_dir = Path(a.public_dir) if a.public_dir else None
    if public_dir is None and (gen_images.VE_WORK / "remotion-public").is_dir():
        public_dir = gen_images.VE_WORK / "remotion-public"
    prof_p = ROOT / "profiles" / f"{getattr(a, 'profile', 'default')}.json"
    logos_on = (json.loads(prof_p.read_text(encoding="utf-8")).get("logos") or {}).get("enabled", False) \
        if prof_p.exists() else False
    for note in attach_logos(plan, words, public_dir if logos_on else None):
        print(note)
    stage = scenes.stage_of(framing_of(a.job)) if scenes.is_mixed(plan) else None
    errs, warns, beat_args = validate(plan, words, public_dir, getattr(a, "new", False), stage, speech_profile.load(a.job, ROOT)["cuts"])
    if not errs and public_dir and any(p.get("image_prompt") and not p.get("src") for p in plan.get("panels") or []):
        for note in gen_images.run(plan, a.job, public_dir, getattr(a, "profile", "default"), look_of(plan, getattr(a, "profile", "default"))):
            print(note)
        errs, warns, beat_args = validate(plan, words, public_dir, getattr(a, "new", False), stage, speech_profile.load(a.job, ROOT)["cuts"])
    for w in warns:
        print(f"WARN  {w}")
    if errs:
        for e in errs:
            print(f"ERROR {e}")
        print("plan_beats: nothing written")
        return 1
    job = ROOT / "projects" / a.job
    script = job / "script.txt"
    script_text = " ".join(w["word"] for w in words)
    if not script.exists() or script.read_text(encoding="utf-8").strip() != script_text:
        if script.exists():
            script.rename(script.with_name(f"script.txt.bak-{int(script.stat().st_mtime)}"))
        script.write_text(script_text + "\n", encoding="utf-8")
    cmd = [SYS_PY, str(ROOT / "pipeline/package_generator.py"), "--job", a.job, "--script", str(script),
           "--layout", "split-screen", "--word-timings", str(job / "word_timings.json"),
           "--talking-head-src", a.talking_head_src or f"/public/{a.job}/clean.mp4"]
    if plan.get("hook_text"):
        cmd += ["--hook-text", plan["hook_text"]]
    if plan.get("hook_band_text"):
        cmd += ["--hook-band-text", plan["hook_band_text"]]
    if plan.get("cta_text"):
        plan["cta_text"] = re.sub(r'"([^"]+)"', "„\\1“", plan["cta_text"])   # German quotation marks
        cmd += ["--cta-text", plan["cta_text"]]
    if plan.get("caption_style"):
        cmd += ["--caption-style", plan["caption_style"]]
    lang = plan.get("language") or json.loads((ROOT / "profiles" / f"{getattr(a, 'profile', 'default')}.json")
                                               .read_text(encoding="utf-8")).get("language")
    if lang:
        plan = {**plan, "language": lang}
    if plan.get("language"):
        cmd += ["--language", plan["language"]]
    for k in plan.get("keywords") or []:
        cmd += ["--keyword", k]
    prof = json.loads((ROOT / "profiles" / f"{getattr(a, 'profile', 'default')}.json").read_text(encoding="utf-8"))
    look = look_of(plan, getattr(a, "profile", "default"))
    if look:
        cmd += ["--look", look]
    if plan.get("sfx", prof.get("sfx", False)):
        cmd += ["--sfx"]
    for b in beat_args:
        cmd += ["--panel-beat", b]
    if stage:
        sc = job / "scenes.json"
        sc.write_text(json.dumps({"scenes": scenes.build(plan, words, stage, public_dir, speech_profile.load(a.job, ROOT)["cuts"]), 
                                  "stage": {**stage, "skin": plan.get("skin") or "paper", "pace": plan.get("pace") or "normal", "mood": plan.get("mood") if plan.get("mood") in scenes.MOODS else "clean", "peak_sec": words[pk]["start_sec"] if isinstance(pk := (plan.get("analysis") or {}).get("peak"), int) and 0 <= pk < len(words) else None, "captions": plan.get("captions") or scenes.CAPTION_OF.get(plan.get("style") or "", "key"), "cta_start": scenes.cta_start(words, plan.get("cta_text")), **scenes.camera(plan, words, stage, framing_of(a.job), speech_profile.load(a.job, ROOT)["cuts"], a.job)}}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        cmd += ["--scenes", str(sc)]
    pkg = job / "package.json"
    if pkg.exists():
        bak = pkg.with_name(f"package.json.bak-{int(pkg.stat().st_mtime)}")
        if not bak.exists():
            bak.write_bytes(pkg.read_bytes())
    r = subprocess.run(cmd, capture_output=True, text=True)
    sys.stdout.write(r.stdout[-2000:]); sys.stderr.write(r.stderr[-2000:])
    if r.returncode:
        print("plan_beats: package_generator failed"); return r.returncode
    (job / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8") \
        if Path(a.plan).resolve() != (job / "plan.json").resolve() else None
    rc = 0
    for lint in (["pipeline/verify_word_beats.py", "--word-timings", str(job / "word_timings.json"), "--package", str(pkg),
                  "--field", "panel_beats"],
                 ["pipeline/verify_pacing.py", "--job", a.job], ["pipeline/verify_copy.py", "--job", a.job]):
        if stage and lint[0].endswith("verify_word_beats.py"):
            continue   # scenes carry seconds, there is no trigger word that could match elsewhere
        r = subprocess.run([SYS_PY, str(ROOT / lint[0])] + lint[1:], capture_output=True, text=True, cwd=ROOT)
        print((r.stdout + r.stderr).strip()[-1500:])
        if lint[0].endswith("verify_word_beats.py") and r.returncode:
            rc = 1
    print(f"plan_beats: package written -> {pkg}" + ("" if rc == 0 else "  (word-beat check FAILED)"))
    return rc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("brief"); b.add_argument("--job", required=True); b.add_argument("--profile", default="default")
    b.add_argument("--classic", action="store_true", help="split screen all the way, whatever the profile says (plans made that way)")
    p = sub.add_parser("apply"); p.add_argument("--job", required=True); p.add_argument("--plan", required=True)
    p.add_argument("--new", action="store_true", help="plan being written now: taste rules are errors, not warnings")
    p.add_argument("--talking-head-src"); p.add_argument("--profile", default="default", help="creator profile (language fallback)"); p.add_argument("--public-dir", help="Remotion public dir (to check ui_screenshot assets)")
    a = ap.parse_args()
    return cmd_brief(a) if a.cmd == "brief" else cmd_apply(a)


if __name__ == "__main__":
    sys.exit(main())
