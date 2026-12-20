#!/usr/bin/env python3
"""Where things are on screen, second by second (2026-12-16). One timeline for the composition and for every check.

A plan whose panels carry "layout" is a MIXED edit; without it, it is the old split screen from start to end (unchanged).
  solo   only the speaker, full frame
  card   speaker full frame + one compact card in a free zone beside/below/above the MEASURED face
  side   the speaker moves to one side, the graphic stands next to them
  full   the insert fills the screen while the speaker goes on talking
  split  graphic on top, speaker below (the old layout, now for a few seconds at a time)
plan_beats.py calls validate()/build(); the result is package.json "scenes" + "stage", read by remotion/src/MixedReel.tsx.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import speech_profile

import own_media

ROOT = Path(__file__).resolve().parent.parent
STYLES = {k: v for k, v in json.loads((ROOT / "formats/styles.json").read_text(encoding="utf-8")).items() if not k.startswith("_")}
SKINS = {"paper": "light solid card: clear, friendly, sorted", "glass": "dark translucent card: quiet, premium, cool",
         "bare": "no card at all, big outlined type directly on the picture: raw, loud, the plainest",
         "studio": "near-black stage with soft light, glass, thin next to heavy type, everything arrives out of focus and settles: for business, money, marketing, results; uses `trend` and `reveal` especially well"}
PACES = ("calm", "normal", "fast")
MOODS = {"clean": "natural light, calm camera: tutorials, explanations, offers", "cinema": "darker edges, softer colours, slow camera, few graphics: a story, a confession, a setback, a turning point",
         "drive": "strong contrast, every new shot snaps in: motivation, a hard claim, a challenge, results"}
CAPTIONS = {"quiet": "white only, a little smaller: personal, calm, cinematic", "key": "white, only the planned keywords in the colour of the video: explaining, serious",
            "karaoke": "the word being spoken lights up in the colour of the video: fast, loud, a list, a challenge"}
CAPTION_OF = {"natural": "quiet", "mixed": "key", "bold": "karaoke", "showcase": "key"}
FPS, W, H = 30, 1080, 1920
SAFE_L, SAFE_R, SAFE_T, LOW_END = 65, 985, 288, 1500   # LOW_END: below it the app's own caption and buttons
SIDE_W = 450                                           # width of the graphic's column in "side"; the speaker's window gets the rest
MIN_SCALE = 0.78                                       # the speaker is never shown smaller than this
COMPACT = {
    "label": "ONE phrase of 1-4 words (title <= 26 chars), optional subtitle: it ADDS something (the result, the rule, a name hard to catch by ear), never the words the caption shows at that moment",
    "stat_counter": "ONE spoken number with unit (title <= 12 chars), subtitle = what it is (<= 30 chars)",
    "checklist": "2-3 points (status_lines, <= 20 chars each; in a side/left/right place <= 13), line_words = #index where each is said; every point gets a tick, so only things that belong together or get done, never opposites or amounts",
    "brand_card": "logo + name of a tool that is spoken (brand_name)",
    "strike_card": "not this, but that: brand_name = the old way (struck out, <= 22 chars), subtitle = the new way (<= 18 chars)",
    "prompt_bar": "ONE short prompt that is typed (prompt_text <= 40 chars, no status_lines)",
    "claude_window": "the Claude window, small: prompt_text typed and sent (<= 40 chars), at most 1 status_line; full or split shows more",
    "ui_screenshot": "the creator's own picture or clip (src) of a thing or a person; a screen with text is unreadable that small (use full)",
}
# working screens (remotion/src/motion/AppScenes.tsx, texts in plan_beats.PANELS): they SHOW the thing instead of naming it
# Looks the owner has not said yes to: the planner is not told about them and may not use them; a plan applied by hand still can.
# After the yes: empty both tuples.
WAITING_SKINS, WAITING_PANELS = ("studio",), ("trend", "reveal")
APPS = ("claude_window", "workflow", "chat", "file", "code_scan", "app_build", "calendar", "ad_post", "people", "trend", "reveal")
FULL = {
    "ui_screenshot": "own recording, own picture or the real website of a spoken tool (src) over the whole screen",
    "stat_counter": "ONE number, huge",
    "text_mask": "ONE punch word (<= 10 chars), huge",
    **{k: "working screen, see the catalog" for k in APPS},
}


def answer_at(p: dict, words: list[dict], s: float, e: float) -> float | None:
    """When the new side of "not this, but that" is spoken between s and e."""
    new = _content(p.get("subtitle"))
    return next((w["start_sec"] for w in words if s + 0.4 <= w["start_sec"] < e and any(_same(_bare(w["word"]), x) for x in new)), None)


def fills_split(p: dict) -> str | None:
    """None = there is enough to see for 40 % of the screen, else the better place. Owner 2026-12-16: "no need to split the screen for this"."""
    t, n = p.get("type"), len(p.get("status_lines") or [])
    if t in ("strike_card", "stat_counter", "brand_card", "label"):
        return "two short texts or one logo: use card"
    if t == "prompt_bar" and n < 2 and len(p.get("prompt_text") or "") < 45:
        return "one short prompt line: use card (without status_lines)"
    if t == "flow" and n < 3:
        return "two steps are no process: let the speaker talk alone, or a card"
    if t == "pixel_terminal" and n < 2:
        return "a terminal with one line is an empty box: use card (label), or give 2-3 lines that are said"
    return None


SIDE = {k: COMPACT[k] for k in ("checklist", "ui_screenshot")}   # moving the speaker over is only worth it for something that FILLS the tall
                                                                 # column; a logo, number or phrase is a card (owner 2026-12-16: "no need to split the screen for this")
MOVES = {"down": r"\b(f[aä]ll|sink|sank|gesunk|runter|weniger|günstiger|billiger|verlier|einbr|halbier|schrumpf)", "up": r"\b(steig|stieg|gestieg|wächs|wachs|hoch\b|explodier|skalier|verdopp|verdreif|höher|durch die decke)"}
# seconds a scene may last
DWELL = {"solo": (0.8, 10.0), "card": (1.6, 6.5), "side": (2.2, 7.0), "full": (1.2, 5.5), "split": (2.0, 7.5)}
# what the viewer SEES (a thing, a place, a process, a real logo), as against text on a card
SHOWS = {*APPS, "ui_screenshot", "flow", "bar_chart", "versus", "before_after", "percent_ring", "brand_card", "prompt_bar", "pixel_terminal"}


def _bare(w: str) -> str:
    return re.sub(r"[^\w]", "", w.lower())


def _content(text: str | None) -> list[str]:
    """Words that carry meaning: 4+ letters, or numbers."""
    return [w for w in map(_bare, re.split(r"[\s/:-]+", text or "")) if len(w) >= 4 or any(c.isdigit() for c in w)]


def _same(a: str, b: str) -> bool:
    """Same word, German endings ignored (echte / echten, baust / bauen)."""
    n = min(len(a), len(b))
    return a == b or (n >= 4 and abs(len(a) - len(b)) <= 2 and not a.isdigit() and a[:max(4, n - 1)] == b[:max(4, n - 1)])


def _covered(words: list[str], by: list[str]) -> bool:
    return bool(words) and all(any(_same(w, x) for x in by) for w in words)


def _texts(p: dict) -> str:
    return " ".join([p.get(k) or "" for k in ("title", "subtitle", "prompt_text", "brand_name")] + list(p.get("status_lines") or []))


def repeats(plan: dict, win: list[tuple[float, float]], cta: float | None) -> list[str]:
    """Saying one thing twice was the most frequent finding of the visual review (21 of 88, 2026-12-16)."""
    out, ps = [], plan["panels"]
    cta_words = _content(plan.get("cta_text"))
    for n, (p, (s, e)) in enumerate(zip(ps, win)):
        if p.get("layout") == "solo" or p.get("type") == "ui_screenshot":   # the title of a picture is never shown
            continue
        tag = f"panel {n} ({p.get('layout')}/{p.get('type')}, #{p['word_index']})"
        head = [] if p.get("type") in ("claude_window", "workflow", "ad_post") else _content(p.get("title") or p.get("brand_name"))   # there it is the name of the window
        if p.get("type") != "brand_card":
            if n and p.get("type") not in ("stat_counter", "text_mask") and _covered(head, _content(plan.get("hook_band_text"))):   # the number of the hook may become big later
                out.append(f"{tag}: '{p.get('title') or p.get('brand_name')}' says the hook text again")
            for m in range(n):
                if ps[m].get("layout") != "solo" and ps[m].get("type") != "ui_screenshot" and _covered(head, _content(ps[m].get("title") or ps[m].get("brand_name"))):
                    out.append(f"{tag}: '{p.get('title') or p.get('brand_name')}' repeats panel {m} — show something new or leave the speaker alone"); break
        mine = _content(" ".join(p.get("status_lines") or []))
        for m in range(n):   # the same three steps in the file and in the Claude window (2026-12-17); a flow may sum up at the end, an ad may carry the tested sentence
            if p.get("type") not in ("flow", "ad_post") and len(mine) > 1 and _covered(mine, _content(" ".join(ps[m].get("status_lines") or []))):
                out.append(f"{tag}: its lines are the ones of panel {m} — say what happens HERE, or leave the lines out"); break
        inner = [_content(p.get("title")), _content(p.get("subtitle"))]
        if p.get("type") != "versus" and all(inner) and (_covered(inner[0], inner[1]) or _covered(inner[1], inner[0])):
            out.append(f"{tag}: title and subtitle say the same")
        if cta is not None and e > cta + 0.3 and _covered(_content(_texts(p)), cta_words):
            out.append(f"{tag}: repeats the CTA bar that stands next to it — show what the viewer GETS, or end on solo")
    return out


def wide_own(p: dict) -> bool:
    """The creator's own landscape recording, unless its name says it may be cropped to the whole screen."""
    src = p.get("src") or ""
    return "/own/" in src and not own_media.fills_screen(src)


def is_mixed(plan: dict) -> bool:
    return any(p.get("layout") for p in plan.get("panels") or [])


def stage_of(framing: dict | None) -> dict:
    """Speaker full frame: which part of the source fills 1080x1920, where the face can be (px), where text goes."""
    f = (framing or {}).get("full")
    if not f:   # no measurement: assume a centred close-up, so nothing is ever put beside the head
        f = {"crop": {"x": 0, "y": 0, "w": 1, "h": 1}, "face": {"x0": 0.15, "y0": 0.1, "x1": 0.85, "y1": 0.56}}
    c, b = f["crop"], f["face"]
    face = {"x0": round((b["x0"] - c["x"]) / c["w"] * W), "x1": round((b["x1"] - c["x"]) / c["w"] * W),
            "y0": round((b["y0"] - c["y"]) / c["h"] * H), "y1": round((b["y1"] - c["y"]) / c["h"] * H)}
    st = {"crop": c, "face": face, "caption_y": min(1390, max(1080, face["y1"] + 85))}
    free = slots(st)
    st["text"] = free[default_slot(free)]   # place of the hook text and the CTA bar
    k = min(0.92, (W - SIDE_W - 30) / max(1, face["x1"] - face["x0"]))
    st["side_scale"] = round(k, 3) if k >= MIN_SCALE else None
    return st


def slots(stage: dict) -> dict[str, dict]:
    """Free rectangles around the face. A place that is not here does not exist in this clip."""
    f, cap = stage["face"], stage["caption_y"]
    out = {}
    if LOW_END - cap - 70 >= 225:
        out["low"] = {"x": SAFE_L, "y": cap + 70, "w": 895, "h": LOW_END - cap - 70}
    side_h = {"y": SAFE_T + 60, "h": cap - 100 - SAFE_T - 60}
    if f["x0"] - 24 - SAFE_L >= 300:
        out["left"] = {"x": SAFE_L, "w": f["x0"] - 24 - SAFE_L, **side_h}
    if SAFE_R - f["x1"] - 24 >= 300:
        out["right"] = {"x": f["x1"] + 24, "w": SAFE_R - f["x1"] - 24, **side_h}
    if f["y0"] - 24 - SAFE_T >= 200:
        out["top"] = {"x": SAFE_L, "y": SAFE_T, "w": 895, "h": f["y0"] - 24 - SAFE_T}
    if not out:   # head from top to bottom: the chest edge is the only place left
        out["low"] = {"x": SAFE_L, "y": 1250, "w": 895, "h": 250}
    return out


def default_slot(free: dict) -> str:
    return next(k for k in ("low", "top", "left", "right") if k in free)


def side_places(stage: dict) -> dict[str, dict]:
    if not stage.get("side_scale"):
        return {}   # the face would have to shrink too much
    y = {"y": 300, "h": 1080}   # beside the window, below the app header
    return {"left": {"x": SAFE_L, "w": SIDE_W - SAFE_L - 25, **y}, "right": {"x": W - SIDE_W + 35, "w": SAFE_R - (W - SIDE_W + 35), **y}}


def overlaps(r: dict, f: dict) -> bool:
    return r["x"] < f["x1"] and r["x"] + r["w"] > f["x0"] and r["y"] < f["y1"] and r["y"] + r["h"] > f["y0"]


def cta_start(words: list[dict], cta: str | None) -> float | None:
    """Same rule as ctaStartFrame in SplitScreenReel.tsx: the last sentence that contains the keyword or a CTA verb."""
    if not cta or len(words) < 2:
        return None
    clean = lambda x: re.sub(r"[^a-zäöüß0-9]", "", x.lower())
    kw = re.search(r"[\"„“”']([^\"„“”']+)[\"„“”']", cta)
    end = words[-1]["end_sec"]
    start = end - 4
    for i in range(len(words) - 1, -1, -1):
        if words[i]["start_sec"] <= end * 0.65:
            break
        w = clean(words[i]["word"])
        if (kw and w == clean(kw.group(1))) or re.fullmatch(r"kommentare?n?|kommentier(e|t)?|schreib(t)?|folg(e|t)?", w):
            while i > 0 and not re.search(r"[.!?]$", words[i - 1]["word"]):
                i -= 1
            start = words[i]["start_sec"]
            break
    return max(0.0, min(start, end - 3))


def start_of(words: list[dict], i: int, cuts: list[float]) -> float:
    """A scene changes with its word, with two refinements an editor makes by hand: if the picture is cut in the pause just before
    the word, both changes fall on that one frame (otherwise: two jumps 0.2 s apart); if there is a pause, the scene comes 0.1 s early, so
    the eye is there when the word is said."""
    t = words[i]["start_sec"]
    near = [c for c in cuts if t - 0.3 <= c <= t + 0.03]
    if near:
        return round(near[-1] * FPS) / FPS
    prev = words[i - 1]["end_sec"] if i else 0.0
    return round(min(t, max(prev, t - 0.1)) * FPS) / FPS


def times(plan: dict, words: list[dict], dur: float, cuts: list[float] | None = None) -> list[tuple[float, float]]:
    st = [0.0 if n == 0 else start_of(words, p["word_index"], cuts or []) for n, p in enumerate(plan["panels"])]
    for n, p in enumerate(plan["panels"][:-1]):   # a text card goes when its sentence is over, not at the next graphic's word
        if p.get("layout") != "card" or p.get("type") not in ("label", "stat_counter") or plan["panels"][n + 1].get("layout") != "solo":
            continue
        i = p["word_index"]
        last = next((j for j in range(i, len(words)) if re.search(r"[.!?]$", words[j]["word"])), None)
        need = st[n] + max(DWELL["card"][0], len(f"{p.get('title') or ''} {p.get('subtitle') or ''}".strip()) / 17 + 0.4)
        j = next((j for j in range(last + 1, len(words)) if words[j]["start_sec"] >= need), None) if last is not None else None
        if j is not None and start_of(words, j, cuts or []) < st[n + 1] - 0.4:
            st[n + 1] = start_of(words, j, cuts or [])
    return list(zip(st, st[1:] + [dur]))


def shares(panels: list[dict], win: list[tuple[float, float]]) -> dict[str, float]:
    total = max(0.01, win[-1][1])
    return {k: sum(e - s for p, (s, e) in zip(panels, win) if p.get("layout") == k) / total for k in DWELL}


def validate(plan: dict, words: list[dict], stage: dict, new: bool, cuts: list[float] | None = None) -> tuple[list[str], list[str]]:
    """Rules of the mixed edit. Texts, numbers and fields are checked by plan_beats.validate()."""
    errs, warns = [], []
    taste = errs if new else warns
    ps = plan["panels"]
    dur = words[-1]["end_sec"]
    if any(not isinstance(p.get("word_index"), int) or not 0 <= p["word_index"] < len(words) for p in ps):
        return errs, warns   # reported by the caller
    win = times(plan, words, dur, cuts)
    free, sides = slots(stage), side_places(stage)
    cta = cta_start(words, plan.get("cta_text"))
    style = plan.get("style")
    if style not in STYLES:
        taste.append(f"style '{style}' unknown — one of {sorted(STYLES)}")
    for n, (p, (s, e)) in enumerate(zip(ps, win)):
        lay, t = p.get("layout"), p.get("type")
        tag = f"panel {n} ({lay}/{t}, #{p['word_index']})"
        if lay not in DWELL:
            errs.append(f"{tag}: layout must be one of {sorted(DWELL)} (every panel needs one)"); continue
        lo, hi = DWELL[lay]
        if e - s < lo - 0.05 or e - s > hi + 0.05:
            taste.append(f"{tag}: lasts {e - s:.1f}s, a {lay} scene needs {lo}-{hi}s")
        if lay == "solo":
            continue
        allowed = COMPACT if lay == "card" else SIDE if lay == "side" else FULL if lay == "full" else None
        if allowed is not None and t not in allowed:
            # a finished plan with a label beside the speaker stays renderable (revise, re-apply)
            (errs if new or not (lay == "side" and t in COMPACT) else warns).append(f"{tag}: a {lay} scene can only show {sorted(allowed)}")
            if new or t not in COMPACT:
                continue
        if lay == "split" and fills_split(p):
            taste.append(f"{tag}: not enough for 40 % of the screen — {fills_split(p)}")
        if lay == "card" and t == "strike_card" and (len(p.get("brand_name") or "") > 22 or len(p.get("subtitle") or "") > 18):
            taste.append(f"{tag}: as a card brand_name has at most 22 and subtitle at most 18 characters")
        if lay == "card" and t == "strike_card":
            at, later = answer_at(p, words, s, e), answer_at(p, words, e, e + 4)
            if later and not at:
                taste.append(f"{tag}: '{p.get('subtitle')}' is only said at {later:.1f}s, the card ends at {e:.1f}s and gives the answer away — let the scene run until 1.1 s after that word")
            elif at and e - at < 1.1:
                taste.append(f"{tag}: '{p.get('subtitle')}' is said {e - at:.1f}s before the card ends — let the scene run at least 1.1 s longer")
        if lay == "card" and t == "prompt_bar" and (len(p.get("prompt_text") or "") > 40 or p.get("status_lines")):
            taste.append(f"{tag}: as a card a prompt has at most 40 characters and no status_lines")
        if lay == "card" and t == "ui_screenshot" and place(p, free, sides)["h"] < 380:
            taste.append(f"{tag}: this clip only has room for a small flat card, a picture is unreadable there — use side, full or split")
        lw = p.get("line_words")
        if lw and isinstance(lw, list) and all(isinstance(x, int) and 0 <= x < len(words) for x in lw) and e - words[lw[-1]]["start_sec"] < 1.1:
            taste.append(f"{tag}: the last line appears {max(0.0, e - words[lw[-1]]['start_sec']):.1f}s before the scene ends, nobody can read it — let the scene run at least 1.1 s longer")
        if t == "text_mask" and p.get("title") and not re.search(r"\d", p["title"]):
            # the caption runs on below it: "ECHT" over "Zahlen" read as broken German (2026-12-17)
            a, b = p.get("word_index", 0), (ps[n + 1].get("word_index") if n + 1 < len(ps) else None) or len(words)
            said = [re.sub(r"\W", "", w["word"]).lower() for w in words[max(0, a - 1):b + 1]]
            if not all(re.sub(r"\W", "", x).lower() in said for x in p["title"].split()):
                taste.append(f"{tag}: '{p['title']}' is not said like this at that moment — take a word exactly as spoken there that stands alone (a noun, or the word that carries the contrast)")
        if t == "label" and (not p.get("title") or len(p["title"]) > 26):
            errs.append(f"{tag}: label needs a title of at most 26 characters")
        if t == "label" and new:
            # "Themen, Text, Post" under a flow that already showed Thema, Text, Post (2026-12-17)
            shown = {x[:5] for q in ps[:n] for x in re.findall(r"\w{4,}", " ".join([q.get("title") or "", q.get("subtitle") or "", *(q.get("status_lines") or [])]).lower())}
            mine = re.findall(r"\w{4,}", p.get("title", "").lower())
            if mine and all(x[:5] in shown for x in mine):
                taste.append(f"{tag}: '{p['title']}' was already on screen in an earlier panel — let the speaker talk alone here")
            said = [_bare(w["word"]) for w in words if s - 0.3 <= w["start_sec"] < e]
            tokens = [x for x in map(_bare, (p.get("title") or "").split()) if x]
            # one word alone only helps if the ear needs help with it: a name like TrustMRR or n8n, not "Design"
            if (len(tokens) > 1 or tokens and not re.search(r"\d|\w[A-ZÄÖÜ]", p["title"])) and all(any(_same(x, y) for y in said) for x in tokens):
                taste.append(f"{tag}: '{p['title']}' only repeats the words the caption shows — show what they mean, or no card")
        if t == "ui_screenshot" and lay == "full" and wide_own(p):
            taste.append(f"{tag}: this recording is landscape and leaves two thirds of a full screen empty — use split")
        if lay == "card" and p.get("slot") and p["slot"] not in free:
            warns.append(f"{tag}: no free place '{p['slot']}' around the face -> {default_slot(free)}")
        if lay == "side" and not sides:
            errs.append(f"{tag}: the face is too close for a side scene — use card or full")
        if lay in ("card", "side"):
            rect = place(p, free, sides)
            if t == "checklist":
                room = int((rect["w"] - 70 - (68 if lay == "card" else 0)) / (0.58 * 32))   # CompactBody: tick + gap, card padding
                items = p.get("status_lines") or []
                if not 2 <= len(items) <= 3 or any(len(x) > min(room, 24) for x in items):
                    errs.append(f"{tag}: here a checklist has 2-3 items of at most {min(room, 24)} characters")
            if t == "stat_counter" and len(p.get("title") or "") > 12:
                errs.append(f"{tag}: stat title longer than 12 characters")
            if lay == "card" and n and cta is not None and e > cta + 0.1 and rect == stage["text"]:
                errs.append(f"{tag}: the CTA bar (from {cta:.1f}s) needs that place — end on solo, full or split")
        if t in APPS and lay != "card" and cta is not None and e > cta + 0.1:
            taste.append(f"{tag}: from {cta:.1f}s the CTA bar stands there and the comment is typed on screen by itself — end this screen before, and close on solo")
        if t in ("trend", "reveal") and lay == "card":
            errs.append(f"{tag}: {t} needs room — full or split"); continue
        if t == "reveal" and (not p.get("line_words") or len(p["line_words"]) != len(p.get("status_lines") or [])):
            taste.append(f"{tag}: reveal needs line_words, one per line — each point opens at the word that says it")
        if t == "trend" and new:   # a curve is a claim: it may only show a movement that is spoken there
            said = " ".join(w["word"].lower() for w in words if s - 2.5 <= w["start_sec"] < e + 0.5)
            if not re.search(MOVES.get(p.get("direction") or "", "$^"), said):
                taste.append(f"{tag}: direction '{p.get('direction')}' is not said there — trend only where the speaker says that something rises or falls")
        if t == "claude_window" and lay == "full" and not p.get("status_lines"):
            taste.append(f"{tag}: a big window that stays empty under the instruction — give it 1-3 status_lines (what is worked off, from what is said; one per second that is left after typing), or make it a split or a card")
        text = " ".join([p.get("title") or "", p.get("subtitle") or ""] + list(p.get("status_lines") or [])).strip()
        if t != "ui_screenshot" and len(text) / 17 + 0.4 > e - s:
            taste.append(f"{tag}: {len(text)} characters can't be read in {e - s:.1f}s — shorter text or a longer scene")
    if ps[0].get("layout") in ("card", "side"):
        errs.append("panel 0: the hook text needs the place of the card — open with solo or full")
    if ps[0].get("layout") == "full" and ps[0].get("type") in ("stat_counter", "text_mask"):
        taste.append("panel 0 is a big word over the darkened speaker: hook text on top of it, no face on the cover — open with solo and bring the number when it is said")
    if ps[0].get("type") in APPS:
        taste.append("panel 0 is a working screen: the hook text would lie on it and the face of the creator is missing on the cover — open with solo, the screen comes when it is talked about")
    if (ps[0].get("src") or "").startswith("/public/sites/"):
        taste.append("panel 0 is a website: the first second belongs to the face of the creator — open with solo and bring the page a few seconds later, when the tool is named again or explained")
    if ps[0].get("layout") == "split" and not wide_own(ps[0]):
        taste.append("panel 0 is split: the hook text covers the graphic, so the cover is a half-empty panel — open with solo, or full with an own recording")
    if win[0][1] < HOOK_MIN and plan.get("hook_band_text") and len(ps) > 1:
        taste.append(f"panel 0 lasts {win[0][1]:.1f}s — the hook text needs at least {HOOK_MIN:.0f}s")
    if plan.get("skin") and plan["skin"] not in SKINS:
        taste.append(f"skin '{plan['skin']}' unknown — one of {sorted(SKINS)}")
    if plan.get("skin") in WAITING_SKINS or any(p.get("type") in WAITING_PANELS for p in ps):
        taste.append(f"skin {'/'.join(WAITING_SKINS)} and the panels {'/'.join(WAITING_PANELS)} wait for the yes of the owner — choose something else")
    if plan.get("pace") and plan["pace"] not in PACES:
        taste.append(f"pace '{plan['pace']}' unknown — one of {list(PACES)}")
    if plan.get("mood") and plan["mood"] not in MOODS:
        taste.append(f"mood '{plan['mood']}' unknown — one of {sorted(MOODS)}")
    if plan.get("captions") and plan["captions"] not in CAPTIONS:
        taste.append(f"captions '{plan['captions']}' unknown — one of {sorted(CAPTIONS)}")
    want = {"drive": "karaoke", "cinema": "quiet"}.get(plan.get("mood") or "")
    if want and plan.get("captions") and plan["captions"] != want:
        taste.append(f"mood '{plan['mood']}' goes with captions '{want}' ({CAPTIONS[want].split(':')[0]}), not '{plan['captions']}'")
    pk = (plan.get("analysis") or {}).get("peak")
    if new and (not isinstance(pk, int) or not 0 <= pk < len(words)):
        taste.append("analysis.peak: word index of the one moment the video is about is missing")
    elif new:
        at = max(n for n, p in enumerate(ps) if n == 0 or p["word_index"] <= pk)
        if ps[at].get("layout") not in ("solo", "full") and not wide_own(ps[at]):
            taste.append(f"analysis.peak #{pk} falls into panel {at} ({ps[at].get('layout')}) — the strongest moment gets the speaker alone or the whole screen")
    lays = [p.get("layout") for p in ps]
    taste += rhythm(ps, win, style, cta, dur)
    for n in range(1, len(ps) - 1):
        if lays[n] == "solo" and win[n][1] - win[n][0] < 1.95:
            taste.append(f"panel {n}: only {win[n][1] - win[n][0]:.1f}s of speaker between two graphics looks like a flicker — drop one of the "
                         "graphics, let the first one stay until the second comes, or give the speaker 2 s")
    for n in range(len(ps) - 1):
        if lays[n] == lays[n + 1] == "full":
            taste.append(f"panels {n} and {n + 1} are both full — go back to the speaker in between")
        if lays[n] == lays[n + 1] == "solo":
            taste.append(f"panels {n} and {n + 1} are both solo — make them one")
        if lays[n:n + 3] == ["split"] * 3:
            taste.append(f"panels {n}-{n + 2} are split screen three times in a row — the speaker must come back full frame")
    if style in STYLES and all(x in DWELL for x in lays):
        sh = shares(ps, win)
        for k in ("solo", "split", "full"):
            a, b = STYLES[style][k]
            if not a - 0.02 <= sh[k] <= b + 0.02:
                taste.append(f"style '{style}': {k} takes {sh[k]:.0%} of the video, allowed {a:.0%}-{b:.0%}")
        most = int(dur / STYLES[style]["every"]) + 1
        if len(lays) - lays.count("solo") > most:
            taste.append(f"style '{style}': {len(lays) - lays.count('solo')} graphics in {dur:.0f}s, at most {most} — keep the strongest, drop the rest")
        least = int(dur / STYLES[style]["least"]) if dur > 15 else 0
        g = [p for p in ps if p.get("layout") != "solo"]
        if len(g) < least:
            taste.append(f"only {len(g)} graphics in {dur:.0f}s, at least {least} in style '{style}' — the creator: \"too little material, all the same\". Show more of what is talked about")
        kinds, seen = {p.get("type") for p in g}, [p for p in g if p.get("type") in SHOWS]
        if least and len(kinds) < min(6, least):
            taste.append(f"only {len(kinds)} kinds of graphics ({', '.join(sorted(kinds))}), at least {min(6, least)} — use other working screens, a logo, a website, a chart")
        if least and len(seen) < 0.6 * len(g):
            taste.append(f"{len(g) - len(seen)} of {len(g)} graphics are only text on a card — at least 60 % must SHOW something ({', '.join(APPS)}, website, logo, own recording, chart)")
        if g[0].get("type") == "label":
            taste.append("the first graphic is a text card: in the first seconds SHOW the thing that is named (logo, working screen, website), or leave the speaker alone until something can be shown")
        labels = sum(p.get("type") == "label" for p in ps)
        if labels > max(1, int(dur / 50)):
            taste.append(f"{labels} label cards, at most {max(1, int(dur / 50))} here — text cards are the cheapest graphic: let the speaker talk alone, or show the thing itself")
        taste += repeats(plan, win, cta)
        if sum(p.get("type") == "strike_card" for p in ps) > 1:
            taste.append("strike_card more than once — a second crossed-out word is the same joke again")
        if dur > 25 and len(set(lays)) < 3:
            taste.append(f"only the layouts {sorted(set(lays))} — use at least three different ones")
    return errs, warns


def rhythm(ps: list[dict], win: list[tuple[float, float]], style: str | None, cta: float | None, dur: float) -> list[str]:
    """Owner 2026-12-16: "nothing comes for a long time, then many graphics one after another, then nothing again". """
    out, gap = [], STYLES.get(style or "", {}).get("gap")
    if not gap or dur < 15:
        return out
    g = [n for n, p in enumerate(ps) if p.get("layout") != "solo"]
    pairs = [n for n in g if n + 1 in g]
    for t in {p.get("type") for p in ps} - {"speaker", "label", "ui_screenshot", None}:
        if sum(p.get("type") == t for p in ps) > 1:
            out.append(f"type {t} is used {sum(p.get('type') == t for p in ps)} times — the same box twice looks like a template: show one of them differently, or leave the speaker alone there")
    most = max(1, round(dur / (12 if style != "natural" else 30)))
    if len(pairs) > most or any(n + 1 in pairs for n in pairs):
        out.append(f"panels {', '.join(f'{n}+{n + 1}' for n in pairs)}: graphics directly after each other (at most {most} such pairs here, never three in a row) — spread them, the speaker alone for 2-{gap:g} s in between")
    stops = [(0.0, 0.0)] + [win[n] for n in g] + [(max(win[-1][1] if cta is None else cta, win[g[-1]][1] if g else 0.0),) * 2]
    for (_, a), (b, _) in zip(stops, stops[1:]):
        if b - a > gap + 0.3:
            out.append(f"{a:.1f}-{b:.1f}s: {b - a:.1f}s without any graphic, at most {gap:g} s in style '{style}' — move one there (the gaps should be alike) or choose a calmer style")
    return out


def frames_of(stage: dict, framing: dict) -> dict[str, dict]:
    """The shot sizes of this clip, as parts of the source: wide (all of it), mid, close. Head top and chin stay inside, the
    speaker is brought to the middle; how close is possible depends on how the clip was filmed."""
    f, c = framing["full"]["face"], stage["crop"]
    cx = (framing.get("face") or {}).get("median_cx") or (f["x0"] + f["x1"]) / 2
    out = {"wide": c}
    top = min(1.2, 0.8 * c["w"] / max(0.2, f["x1"] - f["x0"]))   # 1.3 until 2026-12-17
    for name, share in (("mid", 0.45), ("close", 1.0)):
        z = max(1.0, 1 + (top - 1) * share)
        while True:
            w, h = c["w"] / z, c["h"] / z
            y = max(f["y0"] - 0.1 * h, f["y1"] - h * (stage["caption_y"] - 60) / H)   # head near the top, chin above the caption
            y = min(max(y, c["y"]), c["y"] + c["h"] - h)
            if z <= 1.001 or ((f["y0"] - y) / h >= 0.05 and (f["y1"] - y) / h * H <= stage["caption_y"] - 40):
                break
            z = max(1.0, z - 0.02)
        x = min(max(cx - w / 2, c["x"]), c["x"] + c["w"] - w)
        out[name] = {"x": round(x, 4), "y": round(y, 4), "w": round(w, 4), "h": round(h, 4)}
    return out


JUMP = 30         # px of 1080: from here on a jump of the head at a cut is plainly seen
HOOK_MIN = 2.0    # seconds the hook text stands alone (32 characters at 17 per second)
SHOT_HOLD = 6.5   # seconds a shot size stands at least while the speaker is on screen


def shots(plan: dict, words: list[dict], win: list[tuple[float, float]], cuts: list[float], cta: float | None, jumps: dict[float, float] | None = None) -> list[dict]:
    """The camera while the speaker fills the screen. Owner 2026-12-17: "far too much zooming in and out" (there were 15 changes in 49 s,
    with a push-in and keyword zooms on top). Now it stands still. The size changes only
      - behind an insert that hides the speaker (nobody sees it change), or
      - on a real picture cut at the start of a sentence, after SHOT_HOLD seconds: there it hides the jump.
    Two sizes, wide and mid; close once, for the sentence with the peak. Beside a card above or next to the head the shot is wide."""
    ps = plan["panels"]
    pk = (plan.get("analysis") or {}).get("peak")
    starts = [i for i in range(1, len(words)) if re.search(r"[.!?:]$", words[i - 1]["word"])]
    peak_at = max([0] + [i for i in starts if isinstance(pk, int) and i <= pk])
    out = [(0.0, "wide" if ps[0].get("layout") == "solo" else "mid")]
    tight = [(s - 0.5, e) for p, (s, e) in zip(ps, win) if p.get("layout") == "side" or p.get("layout") == "card" and p.get("slot") in ("top", "left", "right")]

    def to(t: float, size: str) -> None:
        if size != out[-1][1]:
            out.append((t, size))
    for n, (p, (s, e)) in enumerate(zip(ps, win)):
        end = min(e, cta) if cta is not None else e
        if any(a <= s + 0.6 < b for a, b in tight):
            to(s, "wide")
        elif n and ps[n - 1].get("layout") in ("full", "split", "side") and p.get("layout") != "split":
            to(s, "mid" if out[-1][1] == "wide" and s - out[-1][0] >= SHOT_HOLD / 2 else out[-1][1] if out[-1][1] != "close" else "mid")
        if p.get("layout") != "solo":
            continue
        here = [(i, start_of(words, i, cuts)) for i in starts]
        px = {t: max([j for c, j in (jumps or {}).items() if abs(c - t) < 0.05] or [0]) for _, t in here}
        for i, t in here:
            if i != peak_at and any(t < u <= min(t + 4, end - 1.5) and px[u] > px[t] + 15 and px[u] > JUMP for u in px):
                continue   # the few changes of size go where they hide the biggest jump of the head
            if t <= s + 1.5 or t > end - 1.5 or not any(abs(t - c) < 0.05 for c in cuts) or t - out[-1][0] < SHOT_HOLD or any(a <= t < b for a, b in tight):
                continue
            if any(t < a < t + SHOT_HOLD / 2 for a, _ in tight):
                continue   # it would go back to wide a moment later for the card above the head
            to(t, "close" if i == peak_at else "wide" if out[-1][1] == "mid" else "mid")
    if cta is not None:
        while len(out) > 1 and cta - 2 < out[-1][0] < cta:
            out.pop()   # the CTA brings the wide shot anyway: no size in between for a blink
        last = next((n for n, (s, e) in enumerate(win) if s <= cta < e), len(ps) - 1)
        if ps[last].get("layout") == "solo":
            to(round(cta * FPS) / FPS, "wide")
    return [{"t": round(t, 4), "size": z} for t, z in sorted(out)]


def camera(plan: dict, words: list[dict], stage: dict, framing: dict | None, cuts: list[float], job: str) -> dict:
    """Only for clips cut without a framing change baked in (compose-5): two systems would fight each other."""
    edl = Path(os.environ.get("VE_JOBS", "/nonexistent")) / job / "edit/edl_render.json"
    if not (framing or {}).get("full") or not edl.exists() or json.loads(edl.read_text(encoding="utf-8")).get("punch") != 1:
        return {}
    win = times(plan, words, words[-1]["end_sec"], cuts)
    return {"frames": frames_of(stage, framing), "shots": shots(plan, words, win, cuts, cta_start(words, plan.get("cta_text")), speech_profile.jumps_of(job))}


def place(p: dict, free: dict, sides: dict) -> dict:
    if p.get("layout") == "side":
        return sides.get(p.get("slot") or "left") or sides.get("left") or {"x": SAFE_L, "y": 400, "w": 360, "h": 620}
    return free.get(p.get("slot") or "") or free[default_slot(free)]


def build(plan: dict, words: list[dict], stage: dict, public: Path | None, cuts: list[float] | None = None) -> list[dict]:
    """plan panels -> package.json scenes, everything resolved: seconds, pixels, media shape."""
    free, sides = slots(stage), side_places(stage)
    out = []
    for p, (s, e) in zip(plan["panels"], times(plan, words, words[-1]["end_sec"], cuts)):
        sc = {"layout": p["layout"], "start": round(s, 4), "end": round(e, 4)}
        if p["layout"] != "solo":
            sc["panel"] = p["type"]
            for k in ("title", "subtitle", "brand_name", "brand_initial", "src", "prompt_text", "dark", "status_lines", "direction"):
                if p.get(k):
                    sc[k] = p[k]
            lw = p.get("line_words")
            if lw and len(lw) == len(p.get("status_lines") or []) and all(isinstance(i, int) and 0 <= i < len(words) for i in lw) \
                    and sorted(set(lw)) == lw and s - 0.05 <= words[lw[0]]["start_sec"] and words[lw[-1]]["start_sec"] < e:
                sc["line_secs"] = [round(words[i]["start_sec"], 2) for i in lw]
            if p["layout"] == "card" and p["type"] == "strike_card" and answer_at(p, words, s, e):
                sc["line_secs"] = [round(answer_at(p, words, s, e), 2)]
        if p["layout"] == "side":
            sc["slot"] = p.get("slot") if p.get("slot") in sides else "left"
        if p["layout"] in ("card", "side"):
            sc["rect"] = place(p, free, sides)
            if p["layout"] == "card":
                sc["slot"] = next(k for k, v in free.items() if v == sc["rect"])
        if sc.get("src") and public:
            f = public / sc["src"].removeprefix("/public/")
            sc["tall"] = f.suffix != ".svg" and f.exists() and (own_media.is_tall(f) or (p["layout"] == "full" and own_media.fills_screen(f.name)))
        out.append(sc)
    return out


def recent_note(job: str, n: int = 6, tests: bool = False) -> str:
    """The last videos' styles, so that 30 videos a day do not all get the same shape."""
    seen = []
    for p in (ROOT / "projects").glob("*/plan.json"):
        if p.parent.name == job or (not tests and p.parent.name.startswith("_test")):
            continue
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("style"):
            seen.append((p.stat().st_mtime, f"{d['style']}, {d.get('skin', 'paper')}: " + " > ".join(x.get("layout") or "?" for x in d["panels"]), d.get("skin", "paper"), d["panels"][0].get("layout")))
    seen.sort(reverse=True)
    last = [x[1] for x in seen[:n]]
    worn = [f"skin '{k}'" for k in SKINS if [x[2] for x in seen[:2]] == [k, k]] + [
        f"opening with layout '{k}'" for k in ("solo", "full", "split") if [x[3] for x in seen[:2]] == [k, k]]
    stop = f"Both of the last two videos had: {'; '.join(worn)}. Choose something else this time.\n" if worn else ""
    return stop + ("\nTHE LAST VIDEOS OF THIS CHANNEL (make this one a different shape, above all a different opening, if the content allows it):\n"
            + "\n".join(f"- {x}" for x in last) + "\n") if last else ""


def jump_brief(words: list[dict], jumps: dict[float, float]) -> list[str]:
    big = sorted(((px, t) for t, px in jumps.items() if px > JUMP), reverse=True)[:8]
    if not big:
        return []
    at = sorted((min(range(len(words)), key=lambda i: abs(words[i]["start_sec"] - t)), px) for px, t in big)
    return ["", "## Cuts where the head jumps visibly (measured)",
            "An editor lays a graphic over such a spot. If a graphic fits there anyway, let it START or END exactly at this word, or let a `full` scene run across it; "
            "a `split` or `card` does not hide it. Never invent a graphic for it, the meaning decides.",
            "- " + ", ".join(f"#{i} {words[i]['word']} ({px:.0f} px)" for i, px in at)]


def brief(stage: dict, words: list[dict], style: str) -> list[str]:
    free, sides = slots(stage), side_places(stage)
    d = words[-1]["end_sec"]
    out = ["", "## How the screen is used (every panel needs `layout`)",
           "The speaker is the video. Graphics come and go: never from start to end, never only to fill space. A sentence that needs no "
           "picture gets none, but every thing, tool, file, message, step or result that is talked about is shown.",
           "- **solo**: only the speaker, full frame. type \"speaker\", no other fields. For feelings, opinions, the punchline, the CTA.",
           "  The camera stands still most of the time; liveliness comes from what is shown.",
           f"- **card**: speaker full frame plus ONE compact card. slot = one of {sorted(free)} (free places measured around this face; low = chest, top = above the head).",
           (f"- **side**: the speaker moves over, the graphic stands beside them. slot = left or right (where the graphic stands; vary it). Only for 2-3 "
            "points or an upright picture that fill the column; a logo or a single thing is a card. Very narrow: checklist items <= 13 chars, words <= 12 chars." if sides else "- (side is not possible in this clip: the face is too close)"),
           "- **full**: the insert covers the screen for 1.2-5 s while the speaker talks on, then back. The strongest moment for an own recording, a website or a working screen.",
           "  The creator's own recordings (/own/): names ending in -hoch or containing 'vollbild' fill the screen -> full. All others are landscape -> split.",
           "- **split**: graphic on top, speaker below. Only for what FILLS 40 % of the screen: a working screen, own recording, versus/before_after, chart, 3+ steps, list of 3, prompt with 2-3 answer lines. Never strike_card, stat_counter, brand_card, one short prompt or two steps.",
           "Types for card: " + "; ".join(f"{k} = {v}" for k, v in COMPACT.items()),
           f"Types for side: {', '.join(SIDE)} (a picture there is upright and fills the column well).",
           f"Working screens ({', '.join(APPS)}): full (big window over the dark speaker) or split (window above, speaker below); see the catalog. They are the heart of the edit: "
           "whatever is done on a screen in this video is SHOWN being done, each kind at most once.",
           "Types for full: " + "; ".join(f"{k} = {v}" for k, v in FULL.items()),
           "Seconds per scene: " + ", ".join(f"{k} {a}-{b}" for k, (a, b) in DWELL.items()) + f". The whole video is {d:.0f}s.",
           "Reading time, checked: all text of a graphic together may have (seconds - 0.4) x 17 characters: 1.6 s = 20, 2 s = 27, 2.5 s = 35, 3 s = 44. "
           "Between two graphics the speaker is alone for at least 2 s, or not at all.",
           "A scene lasts until the next panel's word. To take a graphic away, add a solo panel at the word where it should go. Come and go at the "
           "start of a sentence or clause, or exactly on the word that is shown.",
           f"Panel 0 is solo or full (split only for an own landscape recording) (the hook text stands in the {default_slot(free)} place) and lasts at least {HOOK_MIN:.0f} s. The viewer decides within about 3 s whether to stay: if the first sentence names a thing (a tool, an app, money, a file, a person), panel 0 stays solo and panel 1 SHOWS it at that word, best between 2 and 3.2 s (logo, website, working screen; a `label` is refused there); if it names nothing, the first graphic comes with the second sentence, never a filler card. Never two full in a row, never more than two split in a row.",
           f"From the CTA on: no card in the {default_slot(free)} place.",
           f"`skin` = how cards look: " + "; ".join(f"{k} = {v}" for k, v in SKINS.items() if k not in WAITING_SKINS) + ".",
           "`pace` = how quickly things move in and out: calm (a story, a confession, a careful explanation), fast (a hard claim, a warning, a list told "
           "quickly), normal (only if neither fits).",
           "`mood` = light and energy of the whole edit: " + "; ".join(f"{k} = {v}" for k, v in MOODS.items()) + ". It must fit what is said; most explaining videos are clean.",
           "`captions` = how the spoken text looks: " + "; ".join(f"{k} = {v}" for k, v in CAPTIONS.items()) + ".",
           "`style` (shares of the whole duration and the number of graphics are checked):"]
    for k, v in STYLES.items():
        out.append(f"- **{k}**: {v['when']}. solo {v['solo'][0]:.0%}-{v['solo'][1]:.0%}, split up to {v['split'][1]:.0%}, full {v['full'][0]:.0%}-{v['full'][1]:.0%}, {int(d / v['least'])} to {int(d / v['every']) + 1} graphics here, never longer than {v['gap']} s without one (before the CTA), at most {max(1, round(d / (30 if k == 'natural' else 12)))} pair(s) of graphics directly after each other, never three in a row. {v['inserts']}.")
    if style in STYLES:
        out.append(f"This creator always wants style \"{style}\".")
    return out


def windows(pkg: dict) -> list[tuple[str, float, float]]:
    return [(s.get("panel") or "speaker", s["start"], s["end"]) for s in pkg.get("scenes") or []]
