#!/usr/bin/env python3
"""Automatic, capped Higgsfield image generation for ui_screenshot panels (owner opt-in 2026-12-14).

The planner may give a ui_screenshot panel an `image_prompt` (English SUBJECT only, e.g. "a stack of
appointment cards flowing into a calendar") instead of a `src`. After the plan validates, this module:
  1. wraps the subject in the project's standing "Premium cinematic 3D" formula (CLAUDE.md), which ends
     in "no text, no logos" — logos come only from brand_card (brand_logos.py), never from a generator
  2. looks the exact request up in the SSD cache ($VE_WORK/cache/higgsfield/<sha>.png): a hit costs 0
     credits, so --redo / re-renders never pay twice
  3. otherwise asks `higgsfield generate cost` first and refuses when the video's credit cap or image
     cap would be exceeded (profile "auto_images")
  4. generates, downloads, and runs an on-device OCR check (pipeline/ocr_text.swift, macOS Vision):
     an image with legible text/wordmarks is rejected (one retry with a harder negative), never shipped
  5. copies the image to <public>/<job>/gen/<sha>.png (real file) and sets the panel's src
A panel whose image could not be made (cap, test job, error, legible text) falls back to a
pixel_terminal with the panel's `title` — the video never waits on, or breaks because of, generation.

Test jobs (`_test-*`) never spend credits unless VE_FORCE_GEN=1. Ledger: projects/<job>/gen_images.json.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VE_WORK = Path(os.environ.get("VE_WORK", str(Path.home() / "reel-editor-work")))
CACHE = VE_WORK / "cache/higgsfield"
OCR_BIN = VE_WORK / "bin/ocr_text"

DEFAULTS = {"enabled": False, "max_per_video": 4, "max_credits_per_video": 12.0, "max_credits_per_day": 100.0,
            "model": "gpt_image_2_6",
            "quality": "high", "resolution": "1k",  # 1024x688, shown at 1080 px width; 2k costs 60 % more
            "aspect_ratio": "3:2"}

FORMULA = ("Premium cinematic 3D render of {subject}, physically-based materials with subtle specular highlights "
           "and warm rim lighting on beveled edges, soft studio three-point lighting, diffused ground shadow with "
           "ambient occlusion, shallow depth of field, floating light particles, dramatic clean product-render "
           "quality like an Apple keynote 3D asset, {palette} color "
           "palette, ultra high production value, no text, no letters, no numbers, no logos, no people")
# one per colour look (remotion/src/motion/looks.ts), so a picture matches the panels around it
PALETTES = {"terracotta": "warm cream background, terracotta orange and dark navy",
            "emerald": "soft pale green background, emerald green and dark navy",
            "cobalt": "soft pale blue background, cobalt blue and dark navy",
            "teal": "soft pale teal background, deep teal and dark navy",
            "plum": "soft pale pink background, plum purple and dark navy",
            "indigo": "soft lavender background, indigo violet and dark navy"}
HARDER = (", completely blank surfaces, no icons, no labels, no signage, no writing of any kind")


def config(profile: str) -> dict:
    p = ROOT / "profiles" / f"{profile}.json"
    prof = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    return {**DEFAULTS, **{k: v for k, v in (prof.get("auto_images") or {}).items() if not k.startswith("_")}}


def full_prompt(cfg: dict, subject: str) -> str:
    return FORMULA.format(subject=subject.strip().rstrip("."), palette=PALETTES.get(cfg.get("look") or "", PALETTES["terracotta"]))


def _hf(args: list[str], timeout: int) -> dict:
    r = subprocess.run(["higgsfield", *args, "--json"], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-400:])
    return json.loads(r.stdout)


def _params(cfg: dict, prompt: str) -> list[str]:
    return [cfg["model"], "--prompt", prompt, "--aspect_ratio", cfg["aspect_ratio"], "--quality", cfg["quality"],
            "--resolution", cfg["resolution"]]


def _urls(obj) -> list[str]:
    out = []
    if isinstance(obj, dict):
        for v in obj.values():
            out += _urls(v)
    elif isinstance(obj, list):
        for v in obj:
            out += _urls(v)
    elif isinstance(obj, str) and re.match(r"https?://\S+\.(png|jpe?g|webp)(\?\S*)?$", obj, re.I):
        out.append(obj)
    return out


def ocr(path: Path) -> dict:
    if not OCR_BIN.exists():
        return {"legible": None, "error": f"no OCR binary at {OCR_BIN} (swiftc -O pipeline/ocr_text.swift -o ...)"}
    r = subprocess.run([str(OCR_BIN), str(path)], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"legible": None, "error": r.stderr[-200:]}


def _key(cfg: dict, prompt: str) -> str:
    raw = json.dumps([cfg["model"], cfg["quality"], cfg["resolution"], cfg["aspect_ratio"], prompt])
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def cached(cfg: dict, subject: str) -> Path | None:
    """A clean cached image for this exact request (either prompt variant) — costs nothing, allowed even
    when spending is blocked (test job, cap reached)."""
    for res in dict.fromkeys((cfg["resolution"], "2k", "1k")):   # a picture paid for in another size is as good
        for extra in ("", HARDER):
            key = _key({**cfg, "resolution": res}, full_prompt(cfg, subject) + extra)
            img, meta = CACHE / f"{key}.png", CACHE / f"{key}.json"
            if img.exists() and meta.exists() and json.loads(meta.read_text(encoding="utf-8")).get("ocr", {}).get("legible") is False:
                return img
    return None


def library(job: str, recent: int = 8) -> list[dict]:
    """Clean pictures already paid for that none of the last `recent` videos shows: [{subject, look, img}]. Used when this video
    may not buy (enough) new ones, so the 40th video of a day is not left without pictures."""
    used = []
    for p in (ROOT / "projects").glob("*/gen_images.json"):
        if p.parent.name != job and not p.parent.name.startswith("_test"):
            srcs = {Path(x["src"]).stem for r in json.loads(p.read_text(encoding="utf-8"))["runs"] for x in r["panels"] if x.get("src")}
            used.append((p.stat().st_mtime, srcs))
    taken = set().union(*(s for _, s in sorted(used, key=lambda x: -x[0])[:recent]))
    out = {}
    for m in sorted(CACHE.glob("*.json")):
        d = json.loads(m.read_text(encoding="utf-8"))
        if m.stem not in taken and d.get("ocr", {}).get("legible") is False and m.with_suffix(".png").exists():
            out.setdefault(d["subject"], {"subject": d["subject"], "look": (d.get("cfg") or {}).get("look") or "terracotta",
                                           "aspect": (d.get("cfg") or {}).get("aspect_ratio") or "3:2", "img": m.with_suffix(".png")})
    return list(out.values())


class Budget:
    """Credits left for this video, shared by the parallel image threads."""

    def __init__(self, left: float):
        self.left, self._lock = left, threading.Lock()

    def take(self, cost: float) -> bool:
        with self._lock:
            if cost > self.left:
                return False
            self.left -= cost
            return True


def price_of(cfg: dict) -> float:
    return float(_hf(["generate", "cost", *_params(cfg, "x")], 60).get("credits", 0))   # depends on size and quality, not on the text


def make_one(cfg: dict, subject: str, budget: Budget, cost: float, log: list) -> tuple[Path | None, float, str]:
    """-> (cached image path or None, credits spent, note). The first picture is already reserved in `budget` by the caller."""
    CACHE.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    for attempt, extra in enumerate(("", HARDER)):
        prompt = full_prompt(cfg, subject) + extra
        key = _key(cfg, prompt)
        img, meta = CACHE / f"{key}.png", CACHE / f"{key}.json"
        if img.exists() and meta.exists():
            m = json.loads(meta.read_text(encoding="utf-8"))
            if m.get("ocr", {}).get("legible") is False:
                return img, spent, f"cache hit {key} (0 credits)"
            log.append(f"cached {key} has legible text — trying the harder prompt")
            continue
        if spent and not budget.take(cost):
            return None, spent, f"cost {cost} > remaining budget {budget.left:.2f}"
        res = _hf(["generate", "create", *_params(cfg, prompt), "--wait", "--wait-timeout", "6m"], 420)
        spent += cost
        urls = _urls(res)
        if not urls:
            return None, spent, f"no image url in result: {str(res)[:200]}"
        rec = {"prompt": prompt, "subject": subject, "cfg": cfg, "credits": cost, "url": urls[0], "ocr": {"legible": None},
               "created": dt.datetime.now().isoformat(timespec="seconds")}
        meta.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")   # paid: on record before anything can fail
        tmp = img.with_suffix(".part")
        try:
            with urllib.request.urlopen(urls[0], timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
        except OSError as e:
            return None, spent, f"paid for {key} but the download failed ({e}); url kept in {meta.name}"
        tmp.rename(img)
        o = rec["ocr"] = ocr(img)
        meta.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        if o.get("legible") is False:
            return img, spent, f"generated {key} ({cost} credits), OCR clean"
        if o.get("legible") is None:
            return None, spent, f"generated {key} but OCR unavailable ({o.get('error')}) — not shipped unchecked"
        log.append(f"attempt {attempt + 1}: legible text {[l['text'] for l in o.get('lines', [])][:4]} — rejected")
    return None, spent, "legible text in every attempt"


def spent_today() -> float:
    """Credits spent today over ALL jobs — every image writes a cache record with its price and creation time, so the
    sum survives crashes (a queue of 50 videos at the per-video cap would otherwise spend 500 credits a day)."""
    today = dt.date.today().isoformat()
    total = 0.0
    for m in CACHE.glob("*.json"):
        try:
            d = json.loads(m.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if str(d.get("created", "")).startswith(today):
            total += float(d.get("credits") or 0)
    return total


def blocked_reason(job: str, cfg: dict) -> str | None:
    """Why no NEW image may be generated for this job right now (cached ones stay free), or None."""
    if not cfg["enabled"]:
        return "auto_images disabled in profile"
    if job.startswith("_test-") and os.environ.get("VE_FORCE_GEN") != "1":
        return "test job (set VE_FORCE_GEN=1 to spend credits)"
    if not shutil.which("higgsfield"):
        return "higgsfield CLI not found"
    if not OCR_BIN.exists():
        return f"no OCR binary at {OCR_BIN} — build it first (swiftc -O pipeline/ocr_text.swift -o ...)"
    if spent_today() >= cfg["max_credits_per_day"]:
        return f"daily credit cap {cfg['max_credits_per_day']:g} reached"
    return None


def planner_note(job: str, profile: str) -> str:
    """Told to the planner up front: a plan built on images that can't be made ends in empty fallback panels."""
    cfg = config(profile)
    if not cfg["enabled"]:
        return ""   # the planner is never told that pictures could be made
    why = blocked_reason(job, cfg)
    n = 0 if why else images_allowed(job, cfg)
    if n >= cfg["max_per_video"]:
        return ""
    note = (f"\nNEW IMAGES ARE NOT AVAILABLE for this video ({why or 'credits for today are shared out'})" if not n else
            f"\nAT MOST {n} NEW image_prompt PANEL(S) in this video (the day's credits are shared between all videos); use it where a picture "
            "helps most, best in the first half") + ": show other ideas with other panel types.\n"
    lib = library(job)
    if lib:
        note += ("FREE PICTURES, already made. If one shows exactly what is being said, use it by copying its text word for word as image_prompt "
                 "(max 2 of them); never bend a sentence to fit a picture. The colour in brackets must be the look of this video (an orange picture in a blue video looks foreign):\n" + "\n".join(f"- {x['subject']}   [{x['look']}]" + ("" if x["aspect"] == "9:16" else "   [landscape: for card or split, never full]") for x in lib) + "\n")
    return note


def images_allowed(job: str, cfg: dict) -> int:
    """New + already paid pictures this video may have, by its credit budget."""
    try:
        price = price_of(cfg) or 2.0
    except (RuntimeError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
        price = 2.0
    p = ROOT / "projects" / job / "gen_images.json"
    runs = json.loads(p.read_text(encoding="utf-8"))["runs"] if p.exists() else []
    have = len({x["src"] for r in runs for x in r["panels"] if x.get("src")})
    return min(cfg["max_per_video"], have + int(max(0.0, video_budget(cfg, sum(float(r.get("credits_total", 0)) for r in runs))) / price + 1e-6))


def video_budget(cfg: dict, spent_before: float) -> float:
    """Credits this video may still spend: its own cap, what is left of the day, and its share if the queue set one."""
    share = float(os.environ.get("VE_IMAGE_CREDITS") or cfg["max_credits_per_video"])
    return min(min(cfg["max_credits_per_video"], share) - spent_before, cfg["max_credits_per_day"] - spent_today())


def run(plan: dict, job: str, public_dir: Path, profile: str = "default", look: str | None = None) -> list[str]:
    """Fill src for ui_screenshot panels that carry image_prompt. Mutates plan. Returns report lines."""
    todo = [p for p in plan.get("panels") or [] if p.get("type") == "ui_screenshot" and p.get("image_prompt")
            and not p.get("src")]
    if not todo:
        return []
    cfg = {**config(profile), "look": look}
    notes: list[str] = []
    ledger_p = ROOT / "projects" / job / "gen_images.json"
    ledger = json.loads(ledger_p.read_text(encoding="utf-8")) if ledger_p.exists() else {"runs": []}
    run_rec = {"at": dt.datetime.now().isoformat(timespec="seconds"), "cfg": cfg, "panels": []}
    blocked = blocked_reason(job, cfg)
    # the cap is per VIDEO, not per run: re-plans / --redo plan add to what this job already spent
    spent_before = sum(float(r.get("credits_total", 0)) for r in ledger["runs"])
    spent, made = spent_before, 0
    budget = Budget(video_budget(cfg, spent_before))
    lib = {x["subject"]: x for x in library(job)}

    def cfg_for(p: dict) -> dict:
        return {**cfg, "aspect_ratio": "9:16"} if p.get("layout") == "full" else cfg   # fills the upright screen

    def source(i: int, p: dict):
        """-> a finished answer, or the price that was reserved for a new picture. In panel order, so the first ideas win."""
        hit, log = cached(cfg_for(p), p["image_prompt"]), []
        if hit:
            return hit, 0.0, f"cache hit {hit.stem} (0 credits)", log
        old = lib.get(p["image_prompt"])
        if old and old["aspect"] != cfg_for(p)["aspect_ratio"]:
            old = None   # a landscape picture on the whole screen = a band between two blurred bars
        if old and (blocked or old["look"] == (look or "terracotta") or budget.left < cfg["max_credits_per_video"]):
            return old["img"], 0.0, f"from the library {old['img'].stem} (0 credits)", log
        if blocked:
            return None, 0.0, blocked, log
        if i >= cfg["max_per_video"]:
            return None, 0.0, f"image cap {cfg['max_per_video']} reached", log
        try:
            cost = price_of(cfg)
        except (RuntimeError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            return None, 0.0, f"generation failed: {e}", log
        return cost if budget.take(cost) else (None, 0.0, f"cost {cost} > remaining budget {budget.left:.2f}", log)

    def fetch(p: dict, got) -> tuple[Path | None, float, str, list]:
        if isinstance(got, tuple):
            return got
        log: list = []
        try:
            return (*make_one(cfg_for(p), p["image_prompt"], budget, got, log), log)
        except (RuntimeError, OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
            return None, 0.0, f"generation failed: {e}", log

    sources = [source(i, p) for i, p in enumerate(todo)]
    with ThreadPoolExecutor(3) as ex:   # waiting on the network, no load on this Mac
        results = list(ex.map(fetch, todo, sources))
    for p, (img, cost, note, log) in zip(todo, results):
        rec = {"word_index": p.get("word_index"), "subject": p["image_prompt"]}
        spent += cost
        rec.update(credits=cost, note=note, log=log)
        if img:
            made += 1
            dst = public_dir / job / "gen" / img.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if not dst.exists():
                try:
                    os.link(img, dst)
                except OSError:
                    shutil.copy2(img, dst)
            p["src"] = f"/public/{job}/gen/{img.name}"
            rec["src"] = p["src"]
            notes.append(f"image #{p.get('word_index')}: {note}")
        else:
            title = (p.get("title") or p["image_prompt"].split(",")[0])[:28]
            for k in ("image_prompt", "src"):
                p.pop(k, None)
            # mixed edit: no picture -> simply the speaker; split screen: its panel can't stay empty
            fallback = "pixel_terminal" if p.get("layout") in (None, "split") else "speaker"
            if fallback == "speaker":
                p.pop("title", None); p.pop("slot", None)
                p.update(type="speaker", layout="solo")
            else:
                p.update(type="pixel_terminal", title=title)
            rec["fallback"] = fallback
            notes.append(f"image #{rec['word_index']}: {note} -> fallback {fallback} '{title}'")
        run_rec["panels"].append(rec)
    run_rec["credits_total"] = spent - spent_before
    ledger["runs"].append(run_rec)
    ledger_p.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    notes.append(f"auto images: {made} used, {spent - spent_before:g} credits this run, {spent:g} for this video "
                 f"(cap {cfg['max_credits_per_video']:g})")
    return notes
