#!/usr/bin/env python3
"""verify_copy.py — lint the on-screen COPY of a job (hook_text, cta_text) before rendering.

Rules from docs/research/2026-12-13-hook-cta-german.md ("10 most useful rules") + HOOK-SYSTEM.md:
  hook_band_text, or hook_text if <=48 chars (the split-screen HookBand text, NOT the spoken line)
    - 3-7 words, <= 32 chars (warn); > 60 chars = it's a copied sentence, not a band text (warn loudly)
    - every word <= 18 chars (German compounds: hyphenate per Duden, break at the joint)
    - numbers as digits with a NO-BREAK space before the unit ("19.000 €", "50 %")
    - no "ß" if the text is ALL CAPS (CSS/JS uppercase turns ß into SS)
    - clichés flagged (Niemand redet darüber, Hör auf, Dieser Trick, Geheimtipp, Wusstest du)
  cta_text
    - keyword in quotes, 4-8 plain ASCII letters (no ä/ö/ü/ß)
    - keyword must NOT occur inside another word of the script (VIDEO in "Video", FLOW in "Workflow",
      KALT in "kalte") nor in common praise words — comment automations match substrings
    - the keyword should actually be spoken (CTA timing in SplitScreenReel keys off it)
    - du-singular: "Folgt"/"Schreibt"/"Kommentiert" in a du-script is a register slip
Advisory only: always exits 0 (copy is an editorial call — e.g. "Folg mir für Teil 2" is a valid CTA
without a keyword); the warnings are for the reviewer.
Usage: python3.12 pipeline/verify_copy.py --job <job>
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLICHES = ["niemand redet darüber", "hör auf", "dieser trick", "geheimtipp", "wusstest du", "in nur 5 minuten"]
PRAISE = ["video", "super", "danke", "mega", "nice", "top", "geil", "stark", "cool", "info", "hilfreich"]
PLURAL_IMPERATIVE = re.compile(r"\b(folgt|schreibt|kommentiert|speichert|teilt)\b", re.I)


def script_words(pkg: dict) -> list[str]:
    if pkg.get("word_timings"):
        return [w["word"] for w in pkg["word_timings"]]
    return re.findall(r"[\wÄÖÜäöüß-]+", pkg.get("full_script", ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    a = ap.parse_args()
    jd = ROOT / "projects" / a.job
    pkg = json.loads((jd / "package.json").read_text())
    if not pkg.get("word_timings") and (jd / "word_timings.json").exists():
        pkg["word_timings"] = json.loads((jd / "word_timings.json").read_text())
    errs, warns = [], []

    hook = (pkg.get("hook_band_text") or "").strip()
    if not hook and len((pkg.get("hook_text") or "").strip()) <= 48:
        hook = (pkg.get("hook_text") or "").strip()
    if not hook and pkg.get("hook_band") is not False:
        warns.append("no HookBand: hook_text is too long for a band and no hook_band_text — add --hook-band-text (3-7 words)")
    if hook and pkg.get("hook_band") is not False:
        words = re.split(r"[ \t\n]+", hook)
        if len(hook) > 60:
            warns.append(f"hook_text is {len(hook)} chars / {len(words)} words — that's a copied sentence, not band text "
                         f"(target 3-7 words, <=32 chars; pass --hook-text explicitly)")
        elif len(words) > 7 or len(hook) > 32:
            warns.append(f"hook_text {len(words)} words / {len(hook)} chars (target 3-7 words, <=32 chars)")
        for w in words:
            if len(w.strip(".,!?:;\"„“")) > 18:
                warns.append(f"hook word '{w}' > 18 chars — hyphenate the compound at its joint (Duden)")
        if re.search(r"\d[\d.,]*\s?(€|%|Sek|Min|Std|x\b)", hook) and not re.search(r"\d (€|%|Sek|Min|Std|x\b)", hook):
            if re.search(r"\d (€|%|Sek|Min|Std)", hook):
                warns.append("number + unit separated by a normal space — use U+00A0 so '19.000 €' never breaks")
        if re.search(r"\b(null|eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|zwanzig|hundert|tausend)\b", hook, re.I):
            warns.append("hook_text spells a number out — use digits on screen (only the spoken script spells them out)")
        if "ß" in hook and hook.upper() == hook:
            warns.append("ALL-CAPS hook contains ß (uppercasing turns it into SS) — use sentence case")
        for c in CLICHES:
            if c in hook.lower():
                warns.append(f"cliché in hook: '{c}' (see phrase bank in docs/research/2026-12-13-hook-cta-german.md)")

    cta = (pkg.get("cta_text") or "").strip()
    sw = script_words(pkg)
    if cta:
        m = re.search(r"[\"„“”']([^\"„“”']+)[\"„“”']", cta)
        if not m:
            warns.append(f"cta_text has no quoted keyword: {cta!r} — fine for a follow/share CTA; a comment-to-DM CTA "
                         f"needs „WORT“ (automation + CTA timing key off it)")
        else:
            kw = m.group(1)
            if not re.fullmatch(r"[A-Za-z]{4,8}", kw):
                warns.append(f"CTA keyword '{kw}' should be 4-8 plain ASCII letters (no umlaut/ß/digits/spaces)")
            k = kw.lower()
            exact = [w for w in sw if w.lower().strip(".,!?:;\"„“") == k]
            inside = sorted({w for w in sw if k in w.lower() and w.lower().strip(".,!?:;\"„“") != k})
            if inside:
                warns.append(f"CTA keyword '{kw}' occurs inside other script words {inside[:4]} — comment automations "
                             f"match substrings, viewers' topic comments will trigger it")
            if k in PRAISE:
                warns.append(f"CTA keyword '{kw}' is a common praise word — every 'tolles {kw}' comment fires the DM")
            if exact and len(exact) > 1:
                warns.append(f"CTA keyword '{kw}' is spoken {len(exact)}x — it's a topic word, pick a deliverable word (BAUPLAN, VORLAGE…)")
            if sw and not exact:
                warns.append(f"CTA keyword '{kw}' is never spoken — CTA bar timing falls back to the last 4s")
        if PLURAL_IMPERATIVE.search(cta):
            warns.append(f"plural imperative in cta_text ({PLURAL_IMPERATIVE.search(cta).group(0)}) — du-singular: Folg/Schreib/Kommentier")
    else:
        warns.append("no cta_text — no CTA bar will render")
    spoken = " ".join(sw)
    if PLURAL_IMPERATIVE.search(spoken[-400:]):
        warns.append(f"spoken outro uses plural '{PLURAL_IMPERATIVE.search(spoken[-400:]).group(0)}' in a du-script (note for next recording)")

    print(f"verify_copy [{a.job}] -> {'FAIL' if errs else ('WARN' if warns else 'PASS')}")
    for m in errs:
        print("  FAIL", m)
    for m in warns:
        print("  warn", m)
    raise SystemExit(1 if errs else 0)


if __name__ == "__main__":
    main()
