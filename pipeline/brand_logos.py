#!/usr/bin/env python3
"""Real brand / platform logos for brand_card panels (owner decision 2026-12-14: logos ON for new jobs).

Source: Simple Icons (CC0-1.0, https://simpleicons.org), vendored on the SSD at
$VE_WORK/vendor/simple-icons/package/icons/<slug>.svg (not installed into remotion/node_modules).
Trademarks stay with their owners; we show a logo only when the brand is SPOKEN in the video
(nominative use: "I use Instagram" -> Instagram logo), never as decoration.

Rules (enforced here + in plan_beats.validate):
  - curated alias map below, matched on WHOLE spoken tokens (never substring: "Meta" must not fire on
    "Metadaten", "Notion" not on "Emotion"); risky common words (make, x, cursor, linear...) need a
    multi-word alias or are left out
  - the glyph is rendered unmodified in its brand colour on a neutral white tile; strike_card stays generic
    (no red line through a real trademark)
  - a brand without a vendored icon (LinkedIn, OpenAI, Canva, Slack ... were removed from Simple Icons)
    falls back to the generic initial tile — never fetched from the web

CLI:  python3 pipeline/brand_logos.py --job <job>      # list brands spoken in the job that have a logo
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VE_WORK = Path(os.environ.get("VE_WORK", str(Path.home() / "reel-editor-work")))
ICON_DIR = VE_WORK / "vendor/simple-icons/package/icons"
DATA_JSON = VE_WORK / "vendor/simple-icons/package/data/simple-icons.json"

# slug -> spoken aliases (each alias = one or more whole tokens, lower-case, ASR variants included)
BRANDS: dict[str, list[str]] = {
    "instagram": ["instagram", "insta", "instagram reels"],
    "youtube": ["youtube", "youtube shorts"],
    "meta": ["meta", "meta ads", "meta business suite"],
    "facebook": ["facebook", "facebook ads"],
    "tiktok": ["tiktok", "tik tok"],
    "whatsapp": ["whatsapp", "whats app"],
    "x": ["twitter"],                       # the letter "x" is too common to match on its own
    "threads": ["threads app"],
    "pinterest": ["pinterest"],
    "snapchat": ["snapchat"],
    "telegram": ["telegram"],
    "discord": ["discord"],
    "reddit": ["reddit"],
    "claude": ["claude", "claude code", "cloudcode", "cloud code", "klod"],
    "anthropic": ["anthropic"],
    "googlegemini": ["gemini", "google gemini"],
    "google": ["google"],
    "googleads": ["google ads"],
    "googleanalytics": ["google analytics"],
    "googlesheets": ["google sheets"],
    "googledrive": ["google drive"],
    "gmail": ["gmail"],
    "perplexity": ["perplexity"],
    "cursor": ["cursor ai", "cursor editor"],
    "elevenlabs": ["elevenlabs", "eleven labs"],
    "notion": ["notion"],
    "figma": ["figma"],
    "framer": ["framer"],
    "webflow": ["webflow"],
    "wordpress": ["wordpress"],
    "wix": ["wix"],
    "shopify": ["shopify"],
    "stripe": ["stripe"],
    "paypal": ["paypal"],
    "n8n": ["n8n"],
    "zapier": ["zapier"],
    "make": ["make.com", "make com"],
    "github": ["github"],
    "vercel": ["vercel"],
    "netlify": ["netlify"],
    "supabase": ["supabase"],
    "airtable": ["airtable"],
    "hubspot": ["hubspot"],
    "mailchimp": ["mailchimp"],
    "calendly": ["calendly"],
    "apple": ["apple", "iphone", "macbook"],
    # android: icon is CC-BY-3.0 (attribution required) — left out on purpose; everything here is CC0
    "spotify": ["spotify"],
    "netflix": ["netflix"],
    "airbnb": ["airbnb"],
    "uber": ["uber"],
    "ebay": ["ebay"],
    "etsy": ["etsy"],
    "zalando": ["zalando"],
    "lieferando": ["lieferando"],
    "huggingface": ["hugging face", "huggingface"],
    "python": ["python"],
    "docker": ["docker"],
    "trello": ["trello"],
    "asana": ["asana"],
    "zoom": ["zoom call", "zoom meeting"],
    "higgsfield": ["higgsfield"],
}


def norm_tokens(text: str) -> list[str]:
    """Whole lower-case tokens; hyphens/slashes split ('Instagram-Reels' -> instagram, reels)."""
    return [t for t in re.split(r"[^\w.]+|(?<!\w)\.|\.(?!\w)", text.lower().replace("_", " ")) if t]


# a hyphen compound keeps its brand part only with one of these partners ("Instagram-Reels", "Meta-Ads");
# otherwise it stays ONE token ("Meta-Tags", "Meta-Beschreibung", "Google-Suche" -> no logo)
PARTNERS = {"ads", "ad", "reels", "reel", "shorts", "short", "kanal", "account", "konto", "post", "posts", "story",
            "stories", "profil", "video", "videos", "app", "werbung", "kampagne", "kampagnen", "algorithmus",
            "creator", "business", "shop", "store", "seite", "page", "gruppe", "community", "live", "feed"}


def spoken_tokens(words: list[dict]) -> list[str]:
    toks: list[str] = []
    for w in words:
        for part in re.split(r"\s+", w["word"]):
            pieces = [x for x in re.split(r"[-–/]", part) if x]
            if len(pieces) > 1 and not all(norm_tokens(x) and norm_tokens(x)[-1] in PARTNERS for x in pieces[1:]):
                toks += ["".join(norm_tokens(part.replace("-", "").replace("–", "").replace("/", "")))]
            else:
                for x in pieces:
                    toks += norm_tokens(x)
    return toks


def _phrase_in(tokens: list[str], phrase: list[str]) -> bool:
    n = len(phrase)
    return any(tokens[i:i + n] == phrase for i in range(len(tokens) - n + 1))


def available(slug: str) -> bool:
    return (ICON_DIR / f"{slug}.svg").exists()


def resolve(brand_name: str) -> str | None:
    """brand_name (as the planner wrote it) -> slug, longest alias wins ('Google Ads' -> googleads)."""
    toks = norm_tokens(brand_name)
    best, best_len = None, 0
    for slug, aliases in BRANDS.items():
        for al in aliases:
            ph = norm_tokens(al)
            if len(ph) > best_len and _phrase_in(toks, ph):
                best, best_len = slug, len(ph)
    return best


def spoken(slug: str, words: list[dict]) -> bool:
    toks = spoken_tokens(words)
    return any(_phrase_in(toks, norm_tokens(al)) for al in BRANDS.get(slug, []))


def spoken_brands(words: list[dict]) -> list[str]:
    return [s for s in BRANDS if available(s) and spoken(s, words)]


def brand_hex(slug: str) -> str:
    try:
        for it in json.loads(DATA_JSON.read_text(encoding="utf-8")):
            if it.get("slug") == slug or it.get("title", "").lower().replace(" ", "") == slug:
                return "#" + it["hex"]
    except (OSError, json.JSONDecodeError, KeyError):
        pass
    return "#16171A"


def title(slug: str) -> str:
    try:
        for it in json.loads(DATA_JSON.read_text(encoding="utf-8")):
            if it.get("slug") == slug:
                return it["title"]
    except (OSError, json.JSONDecodeError, KeyError):
        pass
    return slug


def install(slug: str, public_dir: Path) -> str:
    """Write a coloured copy of the icon into <public>/logos/<slug>.svg (real file, not a symlink —
    Remotion 404s on symlinked public files). Returns the /public/... src."""
    svg = (ICON_DIR / f"{slug}.svg").read_text(encoding="utf-8")
    hx = brand_hex(slug)
    # near-white brand colours would vanish on the white tile
    if hx.upper() in ("#FFFFFF", "#FFFFFE", "#FFFC00"):
        hx = "#16171A"
    svg = svg.replace("<svg ", f'<svg fill="{hx}" ', 1)
    out = public_dir / "logos" / f"{slug}.svg"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists() or out.read_text(encoding="utf-8") != svg:
        out.write_text(svg, encoding="utf-8")
    return f"/public/logos/{slug}.svg"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job", required=True)
    a = ap.parse_args()
    words = json.loads((ROOT / "projects" / a.job / "word_timings.json").read_text(encoding="utf-8"))
    words = words.get("words", words) if isinstance(words, dict) else words
    if not ICON_DIR.is_dir():
        print(f"no icon library at {ICON_DIR}"); return 1
    found = spoken_brands(words)
    missing = [s for s in BRANDS if not available(s) and spoken(s, words)]
    print("spoken brands with logo:", ", ".join(found) or "-")
    if missing:
        print("spoken but no icon (generic tile):", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
