#!/usr/bin/env python3
"""The REAL public website of a brand that is spoken in the video (owner 2026-12-16: "bring their logos, their sites, their apps, good
quality"; invented pictures looked like AI). One phone-width picture of the start page per brand, cached on the SSD for 30 days.

Same rule as for logos: only a brand that is SAID, as the thing that is talked about, never as decoration or as a partner. Nothing behind a
login, no search results, no social media profiles (other people's content).
  python3.12 pipeline/brand_sites.py --job <job>
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_logos  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("VE_WORK", str(Path.home() / "reel-editor-work")))
CACHE, LIB = WORK / "cache/sites", WORK / "vendor/playwright/node_modules/playwright-core"
DAYS = 30
# looked at one by one on 2026-12-16; left out: airtable, make, asana, webflow (cookie wall stays), cursor (page is about another product),
# gemini (empty), calendly (mixed languages), higgsfield (strangers' videos), perplexity, paypal (block automated visits)
SITES = {"claude": "https://claude.com/product/claude-code", "anthropic": "https://www.anthropic.com", "n8n": "https://n8n.io", "stripe": "https://stripe.com/de",
         "shopify": "https://www.shopify.com/de", "zapier": "https://zapier.com", "notion": "https://www.notion.com/de",
         "figma": "https://www.figma.com/de-de/", "framer": "https://www.framer.com", "wordpress": "https://wordpress.org",
         "elevenlabs": "https://elevenlabs.io/de", "github": "https://github.com",
         "vercel": "https://vercel.com", "netlify": "https://www.netlify.com", "supabase": "https://supabase.com", "hubspot": "https://www.hubspot.de", "mailchimp": "https://mailchimp.com/de/", "googleads": "https://ads.google.com/intl/de_de/home/", "huggingface": "https://huggingface.co", "trello": "https://trello.com/de", }

# pages the creator makes videos about that have no icon in the logo library: address, name in the window, how it is said
OWN = {"trustmrr": ("https://trustmrr.com", "TrustMRR", ["trust mrr", "trustmrr"])}
SITES.update({k: v[0] for k, v in OWN.items()})
GLOBE = ('<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg" fill="none" stroke="#5B5E66" stroke-width="1.8"><circle cx="12" cy="12" r="9"/>'
         '<path d="M3 12h18M12 3c3.2 3.2 3.2 14.8 0 18M12 3c-3.2 3.2-3.2 14.8 0 18"/></svg>')


def spoken(slug: str, words: list[dict]) -> bool:
    if slug in OWN:
        toks = brand_logos.spoken_tokens(words)
        return any(brand_logos._phrase_in(toks, brand_logos.norm_tokens(x)) for x in OWN[slug][2])
    return brand_logos.spoken(slug, words)


def title(slug: str) -> str:
    return OWN[slug][1] if slug in OWN else brand_logos.title(slug)


def install_icon(slug: str, public: Path) -> None:
    """The small sign in the address bar; a missing file would stop the render."""
    if slug not in OWN:
        brand_logos.install(slug, public)
        return
    f = public / "logos" / f"{slug}.svg"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(GLOBE, encoding="utf-8")


def chrome() -> Path | None:
    found = sorted((Path.home() / "Library/Caches/ms-playwright").glob("chromium_headless_shell-*/*/chrome-headless-shell"))
    return found[-1] if found else None


def shot(slug: str) -> Path | None:
    """The cached picture, taken now if there is none. A page that fails is simply not offered."""
    out, bad = CACHE / f"{slug}.png", CACHE / f"{slug}.failed"
    if out.exists() and time.time() - out.stat().st_mtime < DAYS * 86400:
        return out
    if slug not in SITES or not LIB.is_dir() or not chrome() or (bad.exists() and time.time() - bad.stat().st_mtime < 86400):
        return out if out.exists() else None
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = CACHE / f".{slug}.{os.getpid()}.png"
    try:
        r = subprocess.run(["node", str(ROOT / "pipeline/site_shot.mjs"), SITES[slug], str(tmp), str(LIB), str(chrome())], capture_output=True, text=True, timeout=90)
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, json.JSONDecodeError, IndexError, OSError) as e:
        d = {"ok": False, "error": str(e)[:200]}
    # a wall ("are you human", an error page) has next to no text of its own
    wall = any(x in (d.get("title", "") + d.get("text", "")).lower() for x in ("just a moment", "verify you are human", "access denied", "are you a robot", "captcha"))
    if not d.get("ok") or wall or len(d.get("text", "")) < 120 or not tmp.exists():
        bad.write_text(json.dumps(d, ensure_ascii=False))
        return out if out.exists() else None
    os.replace(tmp, out)
    return out


def listed(words: list[dict], public: Path) -> list[str]:
    out = []
    for slug in [*brand_logos.spoken_brands(words), *(k for k in OWN if spoken(k, words))]:
        p = shot(slug)
        if p:
            dst = public / "sites" / f"{slug}.png"
            if not dst.exists() or dst.stat().st_mtime < p.stat().st_mtime:
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_name(f".{slug}.{os.getpid()}.png")
                tmp.write_bytes(p.read_bytes())
                os.replace(tmp, dst)
            out.append(f"/public/sites/{slug}.png")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--job")
    ap.add_argument("--all", action="store_true", help="take every picture in the table (checks the table)")
    a = ap.parse_args()
    if a.all:
        for s in SITES:
            print(s, shot(s) or "FAILED", flush=True)
        return 0
    words = json.loads((ROOT / "projects" / a.job / "word_timings.json").read_text(encoding="utf-8"))
    print("\n".join(listed(words, WORK / "remotion-public")) or "no site")
    return 0


if __name__ == "__main__":
    sys.exit(main())
