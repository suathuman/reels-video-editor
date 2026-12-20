#!/usr/bin/env python3
"""Assemble a projects/<job>/package.json from a manually-supplied script + topic.

Schema and rules follow docs/dach-video-kurgu-rehberi.md:
- duration target 25-40s (section 2)
- at most 2 proof cutaways, 1.5-2.5s each (section 4)
- at most 1 keyword emphasis per caption is enforced later by the Remotion
  CaptionTrack component, not here — this just carries the candidate list.

This does not call any LLM; the script/topic are given directly by the user.
Automatic script generation (mentioned as `pipeline/package_generator.py` in
the guide) is future scope.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DURATION_RANGE_SEC = (25, 40)
MAX_PROOF_CUTAWAYS = 2
PROOF_CUTAWAY_DURATION_RANGE_SEC = (1.5, 2.5)
CAPTION_STYLES = {"bold-pop", "boxed-karaoke", "outline-classic", "neon-glow", "minimal-gray"}
ICON_NAMES = {"video", "document", "layers", "image", "comment", "clip", "cycle", "spark"}
MEDIA_CHROME_STYLES = {"none", "browser", "terminal", "logo-card"}
MEDIA_POSITIONS = {"top", "center", "corner-tl", "corner-tr"}
CONCEPT_NAMES = {
    "gear-spin",
    "sequence-panels",
    "scene-grid",
    "file-write",
    "order-flow",
    "lightbulb-spark",
    "laptop-open",
    "product-3d",
    "camera-shutter",
    "checkmark-pop",
}
PANEL_TYPES = {
    "pixel_terminal",
    "brand_card",
    "strike_card",
    "ui_screenshot",
    "prompt_bar",
    "object_showcase",
    "stat_counter",   # 2026-12-14 generic: TITLE = the number ("19.000 €"), SUBTITLE = meaning
    "checklist",      # 2026-12-14 generic: STATUS_LINES = the 2-4 items, TITLE = optional heading
    "flow",           # 2026-12-16: STATUS_LINES = 2-4 stations in order, TITLE optional
    "text_mask",      # 2026-12-14: TITLE = one punch word, footage (SRC, optional) seen through its letters
    "bar_chart",      # 2026-12-14: STATUS_LINES "Label: value" (2-4), TITLE optional
    "versus",         # 2026-12-14: SUBTITLE "Left / Right", STATUS_LINES "Criterion: l / r"
    "percent_ring",   # 2026-12-14: TITLE "87 %", SUBTITLE meaning
    "before_after",   # 2026-12-14: STATUS_LINES exactly 2 "Label: value"
}

# Average speaking pace varies by language; used only to estimate duration when
# --duration-sec isn't given and there's no real talking_head_src yet to measure.
WORDS_PER_MINUTE_BY_LANGUAGE = {"de": 140, "tr": 150, "en": 150}


@dataclass
class ProofCutaway:
    duration_sec: float
    caption: str | None = None
    src: str | None = None
    at_fraction_of_body: float | None = None


@dataclass
class ListOverlay:
    items: list[str]
    start_sec: float
    per_item_sec: float


@dataclass
class TopInsetPanel:
    start_sec: float
    duration_sec: float
    src: str | None = None
    text: str | None = None
    caption: str | None = None


@dataclass
class StatusBadge:
    start_sec: float
    duration_sec: float
    label: str
    icon_src: str | None = None


@dataclass
class WordTiming:
    word: str
    start_sec: float
    end_sec: float


@dataclass
class IconBeat:
    word: str
    icon: str
    occurrence: int = 0


@dataclass
class MediaBeat:
    word: str
    src: str
    occurrence: int = 0
    chrome: str = "none"
    position: str = "top"
    title: str | None = None


@dataclass
class ConceptBeat:
    word: str
    concept: str
    occurrence: int = 0


@dataclass
class PanelBeat:
    word: str
    panel: str
    occurrence: int = 0
    title: str | None = None
    subtitle: str | None = None
    brand_name: str | None = None
    brand_initial: str | None = None
    src: str | None = None
    prompt_text: str | None = None
    object_label: str | None = None
    dark: bool = False
    # live readout lines for the panel, taken from the SCRIPT (never generic filler); [] = non-verbal idle
    status_lines: list[str] = field(default_factory=list)
    # video second at which each status line is spoken; None = not given
    line_secs: list[float] | None = None


@dataclass
class ReelPackage:
    hook_text: str
    full_script: str
    duration_target_sec: float
    hook_band_text: str | None = None
    hook_visual: str | None = None
    shooting_notes: str | None = None
    keyword_emphasis: list[str] = field(default_factory=list)
    proof_cutaways: list[ProofCutaway] = field(default_factory=list)
    brand_mark_src: str | None = None
    talking_head_src: str | None = None
    list_overlay: ListOverlay | None = None
    top_inset_panels: list[TopInsetPanel] = field(default_factory=list)
    status_badges: list[StatusBadge] = field(default_factory=list)
    word_timings: list[WordTiming] = field(default_factory=list)
    caption_style: str | None = None
    icon_beats: list[IconBeat] = field(default_factory=list)
    media_beats: list[MediaBeat] = field(default_factory=list)
    concept_beats: list[ConceptBeat] = field(default_factory=list)
    panel_beats: list[PanelBeat] = field(default_factory=list)
    cta_keyword: str | None = None
    cta_text: str | None = None
    brand_badge_initial: str | None = None
    # face-aware crop of the talking head (pipeline/analyze_framing.py), read by SplitScreenReel
    framing: dict | None = None
    # event-bound sound effects (remotion/src/SfxTrack.tsx), opt-in
    sfx: bool = False
    # mixed edit (pipeline/scenes.py); always written, [] = split screen all the way
    scenes: list = field(default_factory=list)
    stage: dict | None = None
    # colour look (remotion/src/motion/looks.ts); None = the original terracotta
    look: str | None = None


def require_public_path(label: str, path: str | None) -> None:
    """A wrong path here doesn't fail until minutes into a render — reject it now instead."""
    if path and not path.startswith("/public/"):
        raise SystemExit(
            f"error: {label} '{path}' doesn't start with /public/ — "
            "remotion render's asset server only serves files under remotion/public/, "
            "referenced as /public/<...>. Copy the file into remotion/public/ first, "
            "then pass the /public/... path."
        )


def first_sentence(script: str) -> str:
    match = re.search(r".+?[.!?](\s|$)", script)
    return match.group(0).strip() if match else script.strip()


def estimate_duration_sec(script: str, language: str) -> float:
    word_count = len(script.split())
    wpm = WORDS_PER_MINUTE_BY_LANGUAGE.get(language, WORDS_PER_MINUTE_BY_LANGUAGE["de"])
    estimated = word_count / wpm * 60
    low, high = DURATION_RANGE_SEC
    return min(max(estimated, low), high)


def build_package(
    script: str,
    hook_text: str | None,
    hook_visual: str | None,
    shooting_notes: str | None,
    duration_sec: float | None,
    keywords: list[str],
    proof_cutaways: list[ProofCutaway],
    talking_head_src: str | None = None,
    list_overlay: ListOverlay | None = None,
    top_inset_panels: list[TopInsetPanel] | None = None,
    status_badges: list[StatusBadge] | None = None,
    word_timings: list[WordTiming] | None = None,
    caption_style: str | None = None,
    language: str = "de",
    icon_beats: list[IconBeat] | None = None,
    media_beats: list[MediaBeat] | None = None,
    concept_beats: list[ConceptBeat] | None = None,
    panel_beats: list[PanelBeat] | None = None,
    cta_keyword: str | None = None,
    cta_text: str | None = None,
    brand_badge_initial: str | None = None,
    hook_band_text: str | None = None,
) -> ReelPackage:
    if caption_style and caption_style not in CAPTION_STYLES:
        raise SystemExit(f"error: --caption-style must be one of {sorted(CAPTION_STYLES)}")
    for beat in icon_beats or []:
        if beat.icon not in ICON_NAMES:
            raise SystemExit(f"error: --icon-beat icon must be one of {sorted(ICON_NAMES)}")
    for media_beat in media_beats or []:
        if media_beat.chrome not in MEDIA_CHROME_STYLES:
            raise SystemExit(f"error: --media-beat chrome must be one of {sorted(MEDIA_CHROME_STYLES)}")
        if media_beat.position not in MEDIA_POSITIONS:
            raise SystemExit(f"error: --media-beat position must be one of {sorted(MEDIA_POSITIONS)}")
    for concept_beat in concept_beats or []:
        if concept_beat.concept not in CONCEPT_NAMES:
            raise SystemExit(f"error: --concept-beat concept must be one of {sorted(CONCEPT_NAMES)}")
    for panel_beat in panel_beats or []:
        if panel_beat.panel not in PANEL_TYPES:
            raise SystemExit(f"error: --panel-beat panel must be one of {sorted(PANEL_TYPES)}")
    if len(proof_cutaways) > MAX_PROOF_CUTAWAYS:
        print(
            f"warning: {len(proof_cutaways)} proof cutaways given, "
            f"truncating to {MAX_PROOF_CUTAWAYS} per the guide's hard rule",
            file=sys.stderr,
        )
        proof_cutaways = proof_cutaways[:MAX_PROOF_CUTAWAYS]

    low, high = PROOF_CUTAWAY_DURATION_RANGE_SEC
    for cutaway in proof_cutaways:
        if not (low <= cutaway.duration_sec <= high):
            print(
                f"warning: proof cutaway duration {cutaway.duration_sec}s outside "
                f"the guide's {low}-{high}s range",
                file=sys.stderr,
            )

    require_public_path("--talking-head-src", talking_head_src)
    for cutaway in proof_cutaways:
        require_public_path("--proof-cutaway src", cutaway.src)
    for panel in top_inset_panels or []:
        require_public_path("--top-inset-panel src", panel.src)
    for badge in status_badges or []:
        require_public_path("--status-badge icon", badge.icon_src)
    for media_beat in media_beats or []:
        require_public_path("--media-beat src", media_beat.src)
    for panel_beat in panel_beats or []:
        if panel_beat.panel == "ui_screenshot":
            require_public_path("--panel-beat src", panel_beat.src)

    return ReelPackage(
        hook_text=hook_text or first_sentence(script),
        hook_band_text=hook_band_text,
        full_script=script,
        duration_target_sec=duration_sec or estimate_duration_sec(script, language),
        hook_visual=hook_visual,
        shooting_notes=shooting_notes,
        keyword_emphasis=keywords,
        proof_cutaways=proof_cutaways,
        talking_head_src=talking_head_src,
        list_overlay=list_overlay,
        top_inset_panels=top_inset_panels or [],
        status_badges=status_badges or [],
        word_timings=word_timings or [],
        caption_style=caption_style,
        icon_beats=icon_beats or [],
        media_beats=media_beats or [],
        concept_beats=concept_beats or [],
        panel_beats=panel_beats or [],
        cta_keyword=cta_keyword,
        cta_text=cta_text,
        brand_badge_initial=brand_badge_initial,
    )


def package_to_json(pkg: ReelPackage) -> dict:
    data = asdict(pkg)
    data["proof_cutaways"] = [
        {k: v for k, v in asdict(c).items() if v is not None} for c in pkg.proof_cutaways
    ]
    data["top_inset_panels"] = [
        {k: v for k, v in asdict(p).items() if v is not None} for p in pkg.top_inset_panels
    ]
    data["status_badges"] = [
        {k: v for k, v in asdict(b).items() if v is not None} for b in pkg.status_badges
    ]
    data["word_timings"] = [asdict(w) for w in pkg.word_timings]
    data["icon_beats"] = [asdict(b) for b in pkg.icon_beats]
    data["media_beats"] = [
        {k: v for k, v in asdict(b).items() if v is not None} for b in pkg.media_beats
    ]
    data["concept_beats"] = [asdict(b) for b in pkg.concept_beats]
    data["panel_beats"] = [
        {k: v for k, v in asdict(b).items() if v is not None and v is not False} for b in pkg.panel_beats
    ]
    if pkg.list_overlay:
        data["list_overlay"] = asdict(pkg.list_overlay)
    # Only drop None (genuinely-unset optional scalars, e.g. cta_text) --
    # NEVER drop an empty list. Remotion's `--props` does a SHALLOW merge
    # with the composition's defaultProps (remotion/public/sample-package.json,
    # used by both DachReel and SplitScreenReel); a list field that's simply
    # absent from this JSON lets the sample's own value silently show through
    # at render time instead. Caught for real 2026-07-17: an empty
    # proof_cutaways=[] here got stripped to "key absent", and sample-package.json's
    # own sample proof_cutaway ("Das Ergebnis" placeholder card, no talking-head
    # video) rendered into the middle of a real job instead of nothing. Same bug
    # class as the InstaPost slide-JSON defaultProps leak documented in CLAUDE.md
    # ("Gotcha: npx remotion still's --props does a shallow MERGE...").
    return {k: v for k, v in data.items() if v is not None}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True, help="job name, matches projects/<job>/")
    parser.add_argument("--script", required=True, help="path to a text file with the full script")
    parser.add_argument("--hook-text", help="overrides the auto-derived hook (first sentence)")
    parser.add_argument("--look", help="colour look, see remotion/src/motion/looks.ts")
    parser.add_argument("--scenes", help="JSON from plan_beats.py apply: {scenes, stage} of a mixed edit")
    parser.add_argument("--sfx", action="store_true", help="event-bound sound effects (whoosh on panel switch, pop on emphasis zoom)")
    parser.add_argument("--framing", help="framing JSON from pipeline/analyze_framing.py (default: projects/<job>/framing.json)")
    parser.add_argument("--hook-band-text", help="split-screen HookBand text: 3-7 words, <=32 chars, digits "
                        "with a no-break space before units ('19.000\u00a0€'). Distilled, not the spoken line. "
                        "Without it the band only shows hook_text if that is <=48 chars.")
    parser.add_argument("--hook-visual", help="shooting note for how the hook should look")
    parser.add_argument("--shooting-notes", help="freeform notes for the editor/videographer")
    parser.add_argument("--duration-sec", type=float, help="overrides the estimated duration")
    parser.add_argument("--keyword", action="append", default=[], help="repeatable; caption emphasis candidates")
    parser.add_argument(
        "--proof-cutaway",
        action="append",
        default=[],
        metavar="DURATION_SEC[|CAPTION[|SRC]]",
        help="repeatable, pipe-separated (not colon — captions may contain colons), "
        "e.g. --proof-cutaway '2|Das Ergebnis: fertig|/public/<job>/proof1.png'",
    )
    parser.add_argument(
        "--talking-head-src",
        help="path to the clean, cut talking-head video, as served by remotion "
        "(must start with /public/ — copy the file into remotion/public/<job>/ first)",
    )
    parser.add_argument("--list-overlay-item", action="append", default=[], help="repeatable, e.g. Frontend")
    parser.add_argument("--list-overlay-start-sec", type=float, help="when the first list-overlay item appears")
    parser.add_argument(
        "--list-overlay-per-item-sec", type=float, default=1.5, help="how long each list-overlay item shows"
    )
    parser.add_argument(
        "--top-inset-panel",
        action="append",
        default=[],
        metavar="START_SEC|DURATION_SEC|SRC_OR_TEXT[|CAPTION]",
        help="repeatable, pipe-separated, split-screen top panel (screenshot/diagram/logo, or a bold "
        "title card if SRC_OR_TEXT isn't a /public/ path), e.g. "
        "--top-inset-panel '5|4|/public/<job>/demo.png|saniyede' or --top-inset-panel '12|3|CLAUDE CODE'",
    )
    parser.add_argument(
        "--status-badge",
        action="append",
        default=[],
        metavar="START_SEC|DURATION_SEC|LABEL[|ICON_SRC]",
        help="repeatable, pipe-separated, small rounded badge, e.g. "
        "--status-badge '6|2|oluşturuyor|/public/<job>/logo.png'",
    )
    parser.add_argument(
        "--word-timings",
        help="path to a JSON file: [{\"word\": ..., \"start_sec\": ..., \"end_sec\": ...}, ...], "
        "already remapped to the cut timeline (see map_timestamp.py). Enables real word-by-word "
        "karaoke captions instead of the sentence-level fallback.",
    )
    parser.add_argument(
        "--caption-style",
        choices=sorted(CAPTION_STYLES),
        help="one of the 5 word-caption presets; only used with --word-timings",
    )
    parser.add_argument(
        "--language",
        choices=sorted(WORDS_PER_MINUTE_BY_LANGUAGE),
        default="de",
        help="affects only the word-count-based duration estimate (default de)",
    )
    parser.add_argument(
        "--icon-beat",
        action="append",
        default=[],
        metavar="WORD|ICON[|OCCURRENCE]",
        help="repeatable, only used with --word-timings. Shows a small icon exactly when WORD is "
        f"spoken (timing looked up automatically). ICON one of {sorted(ICON_NAMES)}. OCCURRENCE "
        "(default 0) picks the Nth time WORD appears if it's said more than once. E.g. "
        "--icon-beat 'Bild|image' --icon-beat 'Video|video|1'",
    )
    parser.add_argument(
        "--cta-keyword",
        help="deprecated: use --cta-text instead (this rendered a hardcoded Turkish phrase "
        "regardless of the video's actual language, which was a bug for non-Turkish videos)",
    )
    parser.add_argument(
        "--cta-text",
        help="literal CTA text (in the video's own language!) shown briefly during the CTA "
        "scene only, e.g. --cta-text 'Schreib \"VIDEO\" in die Kommentare ✅'",
    )
    parser.add_argument(
        "--brand-badge-initial",
        help="if set, renders a fixed corner brand badge with this 1-2 char initial for the whole video",
    )
    parser.add_argument(
        "--media-beat",
        action="append",
        default=[],
        metavar="WORD|SRC[|OCCURRENCE[|CHROME[|POSITION[|TITLE]]]]",
        help="repeatable, only used with --word-timings. Shows a real screenshot/logo image (SRC, "
        "must start with /public/) exactly when WORD is spoken. OCCURRENCE (default 0) picks the "
        f"Nth time WORD appears. CHROME one of {sorted(MEDIA_CHROME_STYLES)} (default none). "
        f"POSITION one of {sorted(MEDIA_POSITIONS)} (default top). E.g. "
        "--media-beat 'Terminal|/public/<job>/cli-shot.png|0|terminal|top|claude-code — zsh'",
    )
    parser.add_argument(
        "--concept-beat",
        action="append",
        default=[],
        metavar="WORD|CONCEPT[|OCCURRENCE]",
        help="repeatable, only used with --word-timings. Shows a real code-driven ANIMATION "
        f"(never a static image) exactly when WORD is spoken. CONCEPT one of {sorted(CONCEPT_NAMES)}. "
        "E.g. --concept-beat 'Struktur|sequence-panels' --concept-beat 'System|gear-spin'",
    )
    parser.add_argument(
        "--panel-beat",
        action="append",
        default=[],
        metavar="WORD|PANEL|OCCURRENCE|TITLE|SUBTITLE|BRAND_NAME|BRAND_INITIAL|SRC|PROMPT_TEXT|OBJECT_LABEL|DARK|STATUS_LINES",
        help="repeatable, only used with the split-screen layout (--layout split-screen) + "
        "--word-timings. Switches the top-region content panel exactly when WORD is spoken; the "
        "first panel_beat covers from t=0 (spec: video opens with panel 1). STATUS_LINES: ';'-separated "
        "content-specific readout lines from the script (e.g. 'Komponenten generiert;Live in 4 Minuten'), "
        "shown as the panel's live readout / prompt_bar responses; omit for non-verbal idle motion. "
        "All fields after PANEL "
        f"are pipe-delimited and trailing-optional (use empty segments to skip). PANEL one of "
        f"{sorted(PANEL_TYPES)}. DARK is 'true'/'false' (default false), only used by brand_card/"
        "strike_card. E.g. --panel-beat 'System|brand_card|0|||System|S' or "
        "--panel-beat 'Trick|strike_card|0|||1 Klick|1||||true'",
    )
    parser.add_argument(
        "--layout",
        choices=["overlay", "split-screen"],
        default="overlay",
        help="'overlay' (default) renders via the DachReel composition (small cards over "
        "full-frame talking head). 'split-screen' renders via SplitScreenReel (top-region "
        "content panel + bottom-region talking head, caption on the seam) — only meaningful "
        "when the render step actually picks the matching Remotion composition id.",
    )
    args = parser.parse_args()

    script_path = Path(args.script)
    if not script_path.is_file():
        parser.error(f"script file not found: {script_path}")
    script = script_path.read_text(encoding="utf-8").strip()
    if not script:
        parser.error("script file is empty")

    proof_cutaways = []
    for raw in args.proof_cutaway:
        parts = raw.split("|")
        duration_str = parts[0]
        caption = parts[1] if len(parts) > 1 else None
        src = parts[2] if len(parts) > 2 else None
        proof_cutaways.append(
            ProofCutaway(duration_sec=float(duration_str), caption=caption or None, src=src or None)
        )

    list_overlay = None
    if args.list_overlay_item:
        if args.list_overlay_start_sec is None:
            parser.error("--list-overlay-start-sec is required when --list-overlay-item is given")
        list_overlay = ListOverlay(
            items=args.list_overlay_item,
            start_sec=args.list_overlay_start_sec,
            per_item_sec=args.list_overlay_per_item_sec,
        )

    top_inset_panels = []
    for raw in args.top_inset_panel:
        parts = raw.split("|")
        start_str, duration_str, src_or_text = parts[0], parts[1], parts[2]
        caption = parts[3] if len(parts) > 3 else None
        is_media_path = src_or_text.startswith("/public/")
        top_inset_panels.append(
            TopInsetPanel(
                start_sec=float(start_str),
                duration_sec=float(duration_str),
                src=src_or_text if is_media_path else None,
                text=None if is_media_path else src_or_text,
                caption=caption or None,
            )
        )

    status_badges = []
    for raw in args.status_badge:
        parts = raw.split("|")
        start_str, duration_str, label = parts[0], parts[1], parts[2]
        icon_src = parts[3] if len(parts) > 3 else None
        status_badges.append(
            StatusBadge(
                start_sec=float(start_str),
                duration_sec=float(duration_str),
                label=label,
                icon_src=icon_src or None,
            )
        )

    word_timings = None
    if args.word_timings:
        word_timings_path = Path(args.word_timings)
        if not word_timings_path.is_file():
            parser.error(f"--word-timings file not found: {word_timings_path}")
        raw_words = json.loads(word_timings_path.read_text(encoding="utf-8"))
        word_timings = [
            WordTiming(word=w["word"], start_sec=w["start_sec"], end_sec=w["end_sec"]) for w in raw_words
        ]

    icon_beats = []
    for raw in args.icon_beat:
        parts = raw.split("|")
        word, icon = parts[0], parts[1]
        occurrence = int(parts[2]) if len(parts) > 2 else 0
        icon_beats.append(IconBeat(word=word, icon=icon, occurrence=occurrence))

    media_beats = []
    for raw in args.media_beat:
        parts = raw.split("|")
        word, src = parts[0], parts[1]
        occurrence = int(parts[2]) if len(parts) > 2 and parts[2] else 0
        chrome = parts[3] if len(parts) > 3 and parts[3] else "none"
        position = parts[4] if len(parts) > 4 and parts[4] else "top"
        title = parts[5] if len(parts) > 5 and parts[5] else None
        media_beats.append(
            MediaBeat(word=word, src=src, occurrence=occurrence, chrome=chrome, position=position, title=title)
        )

    concept_beats = []
    for raw in args.concept_beat:
        parts = raw.split("|")
        word, concept = parts[0], parts[1]
        occurrence = int(parts[2]) if len(parts) > 2 and parts[2] else 0
        concept_beats.append(ConceptBeat(word=word, concept=concept, occurrence=occurrence))

    panel_beats = []
    for raw in args.panel_beat:
        parts = raw.split("|")
        word, panel = parts[0], parts[1]
        get = lambda i: parts[i] if len(parts) > i and parts[i] else None  # noqa: E731
        panel_beats.append(
            PanelBeat(
                word=word,
                panel=panel,
                occurrence=int(get(2) or 0),
                title=get(3),
                subtitle=get(4),
                brand_name=get(5),
                brand_initial=get(6),
                src=get(7),
                prompt_text=get(8),
                object_label=get(9),
                dark=(get(10) or "false").lower() == "true",
                status_lines=[x.strip() for x in (get(11) or "").split(";") if x.strip()],
                line_secs=[float(x) for x in get(12).split(";")] if get(12) else None,
            )
        )
    if panel_beats and args.layout != "split-screen":
        print(
            "warning: --panel-beat given but --layout is 'overlay' — panel_beats are only read by "
            "the SplitScreenReel composition, DachReel ignores them",
            file=sys.stderr,
        )

    pkg = build_package(
        script=script,
        hook_text=args.hook_text,
        hook_visual=args.hook_visual,
        hook_band_text=args.hook_band_text,
        shooting_notes=args.shooting_notes,
        duration_sec=args.duration_sec,
        word_timings=word_timings,
        caption_style=args.caption_style,
        language=args.language,
        keywords=args.keyword,
        proof_cutaways=proof_cutaways,
        talking_head_src=args.talking_head_src,
        list_overlay=list_overlay,
        top_inset_panels=top_inset_panels,
        status_badges=status_badges,
        icon_beats=icon_beats,
        media_beats=media_beats,
        concept_beats=concept_beats,
        panel_beats=panel_beats,
        cta_keyword=args.cta_keyword,
        cta_text=args.cta_text,
        brand_badge_initial=args.brand_badge_initial,
    )

    job_dir = REPO_ROOT / "projects" / args.job
    job_dir.mkdir(parents=True, exist_ok=True)
    # framing.json is written by run_stage1 finalize (pipeline/analyze_framing.py); without it the
    # composition falls back to the old fixed crop, which only fits one creator's camera setup.
    pkg.sfx = bool(args.sfx)
    pkg.look = args.look
    if args.scenes:
        mixed = json.loads(Path(args.scenes).read_text(encoding="utf-8"))
        pkg.scenes, pkg.stage = mixed["scenes"], mixed["stage"]
    framing_path = Path(args.framing) if args.framing else job_dir / "framing.json"
    if framing_path.exists():
        fr = json.loads(framing_path.read_text(encoding="utf-8"))
        pkg.framing = {"crop": fr["crop"], "zoom": fr.get("zoom", 1.0)}
        f = fr.get("face") or {}
        if "median_cx" in f and "hair_p2" in f and "chin_p98" in f:
            # eye line ~45% down from the top of the hair to the chin (emphasis-zoom origin)
            pkg.framing["face"] = {"cx": f["median_cx"],
                                   "eye_y": round(f["hair_p2"] + 0.45 * (f["chin_p98"] - f["hair_p2"]), 4)}
        for w in fr.get("warnings", []):
            print(f"framing warning: {w}", file=sys.stderr)
    elif args.layout == "split-screen" and args.talking_head_src:
        print("warning: no framing.json — the talking head uses the old fixed crop (tuned to ONE camera "
              "setup). Run: $VE_PY pipeline/analyze_framing.py <clean.mp4> -o projects/<job>/framing.json",
              file=sys.stderr)
    out_path = job_dir / "package.json"
    out_path.write_text(json.dumps(package_to_json(pkg), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    if args.layout == "split-screen":
        if not args.hook_band_text and len(pkg.hook_text) > 48:
            print("note: no --hook-band-text and hook_text is long -> no HookBand will show. "
                  "Write a 3-7 word band text (python3.12 pipeline/verify_copy.py --job ... checks it).", file=sys.stderr)
        print(f"Check + render with: python3.12 pipeline/verify_copy.py --job {args.job} && "
              f"source pipeline/ssd_env.sh && python3.12 pipeline/render_reel.py --job {args.job}")


if __name__ == "__main__":
    main()
