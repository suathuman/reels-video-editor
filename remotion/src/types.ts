export interface VideoSegment {
  src: string;
  start_from_sec?: number;
}

export interface ProofCutaway {
  src?: string;
  duration_sec: number;
  caption?: string;
  at_fraction_of_body?: number;
}

export interface ListOverlay {
  items: string[];
  start_sec: number;
  per_item_sec: number;
}

export interface TopInsetPanel {
  start_sec: number;
  duration_sec: number;
  src?: string;
  text?: string;
  caption?: string;
}

export interface StatusBadge {
  start_sec: number;
  duration_sec: number;
  label: string;
  icon_src?: string;
}

export interface WordTiming {
  word: string;
  start_sec: number;
  end_sec: number;
}

export type IconName =
  | "video"
  | "document"
  | "layers"
  | "image"
  | "comment"
  | "clip"
  | "cycle"
  | "spark";

export interface IconBeat {
  word: string;
  icon: IconName;
  occurrence?: number;
}

export type MediaChromeStyle = "none" | "browser" | "terminal" | "logo-card";
export type MediaBeatPosition = "top" | "center" | "corner-tl" | "corner-tr";

export interface MediaBeat {
  word: string;
  src: string;
  occurrence?: number;
  chrome?: MediaChromeStyle;
  position?: MediaBeatPosition;
  title?: string;
  hold_after_sec?: number;
}

export type ConceptName =
  | "gear-spin"
  | "sequence-panels"
  | "scene-grid"
  | "file-write"
  | "order-flow"
  | "lightbulb-spark"
  | "laptop-open"
  | "product-3d"
  | "camera-shutter"
  | "checkmark-pop";

export interface ConceptBeat {
  word: string;
  concept: ConceptName;
  occurrence?: number;
}

export type PanelType =
  | "pixel_terminal"
  | "brand_card"
  | "strike_card"
  | "ui_screenshot"
  | "prompt_bar"
  | "object_showcase"
  | "stat_counter"
  | "checklist"
  | "flow"
  | "text_mask"
  | "bar_chart"
  | "versus"
  | "percent_ring"
  | "before_after";

export interface PanelBeat {
  word: string;
  panel: PanelType;
  occurrence?: number;
  title?: string;
  subtitle?: string;
  brand_name?: string;
  brand_initial?: string;
  src?: string;
  prompt_text?: string;
  object_label?: string;
  dark?: boolean;
  /** content-specific lines for the panel's live readout (from the script); [] -> non-verbal idle motion */
  status_lines?: string[];
  /** video second at which each status line is spoken (from plan.json line_words) */
  line_secs?: number[];
}

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Working screens of a mixed edit (motion/AppScenes.tsx): full, split or (claude_window) card. */
export type AppPanelType = "claude_window" | "workflow" | "chat" | "file" | "code_scan" | "app_build" | "calendar" | "ad_post" | "people" | "trend" | "reveal";

/** One stretch of a mixed edit, resolved by pipeline/scenes.py (seconds, pixels). */
export interface Scene extends Partial<Omit<PanelBeat, "word" | "occurrence" | "panel">> {
  layout: "solo" | "card" | "side" | "full" | "split";
  start: number;
  end: number;
  panel?: PanelType | AppPanelType | "label";
  slot?: "low" | "top" | "left" | "right";
  rect?: Rect;
  /** portrait picture or recording */
  tall?: boolean;
  /** trend: what the spoken sentence says the thing does */
  direction?: "up" | "down";
}

export interface Stage {
  /** part of the source that fills the whole screen */
  crop: Rect;
  /** where the head can be during the video, hair included (px) */
  face: { x0: number; x1: number; y0: number; y1: number };
  caption_y: number;
  /** shot sizes of this clip and when each starts (scenes.py); absent: framing is baked into the clip */
  frames?: Record<"wide" | "mid" | "close", Rect>;
  shots?: { t: number; size: "wide" | "mid" | "close" }[];
  /** place of the hook text and the CTA bar */
  text: Rect;
  side_scale: number | null;
  /** the speaker of the opening as a transparent clip (person_layer.py): the hook text stands behind the head */
  person?: string;
  /** look of the small cards */
  skin?: "paper" | "glass" | "bare" | "studio";
  /** light and energy of the whole edit: clean, cinema (darker, soft, wide black edges fading in), drive (contrast, snap cuts) */
  mood?: "clean" | "cinema" | "drive";
  /** how quickly things move */
  pace?: "calm" | "normal" | "fast";
  /** look of the captions; absent: spoken word yellow + keyword orange (before 2026-12-16 night) */
  captions?: "quiet" | "key" | "karaoke";
  cta_start: number | null;
  /** second of the one strongest moment */
  peak_sec?: number;
}

export type CaptionStyleName =
  | "bold-pop"
  | "boxed-karaoke"
  | "outline-classic"
  | "neon-glow"
  | "minimal-gray";

export interface ReelPackage {
  [key: string]: unknown;
  hook_text: string;
  /** colour look, see motion/looks.ts; absent = the original terracotta */
  look?: string;
  hook_visual?: string;
  full_script: string;
  shooting_notes?: string;
  duration_target_sec: number;
  talking_head_src?: string;
  hook_segment?: VideoSegment;
  body_segments?: VideoSegment[];
  bridge_segment?: VideoSegment;
  cta_segment?: VideoSegment;
  proof_cutaways?: ProofCutaway[];
  keyword_emphasis?: string[];
  brand_mark_src?: string;
  list_overlay?: ListOverlay;
  top_inset_panels?: TopInsetPanel[];
  status_badges?: StatusBadge[];
  word_timings?: WordTiming[];
  caption_style?: CaptionStyleName;
  icon_beats?: IconBeat[];
  media_beats?: MediaBeat[];
  concept_beats?: ConceptBeat[];
  cta_keyword?: string;
  cta_text?: string;
  /** "sentence" (default — keeps German noun capitalisation) or "lower" (pre-2026-12-13 look). */
  caption_case?: "sentence" | "lower";
  /** split-screen hook band over the panel for the first seconds (default true when hook_text set). */
  hook_band?: boolean;
  /** Text shown in the split-screen HookBand (3-7 words, <=32 chars, digits + U+00A0 before units).
   *  Distilled, NOT the spoken sentence. If absent, the band shows hook_text only when it is <=48 chars
   *  (older packages copied the full first sentence into hook_text — 70-127 chars — too long for a band). */
  hook_band_text?: string;
  /** face-aware talking-head crop (pipeline/analyze_framing.py), normalized to the SOURCE frame;
   *  rectangle has the window's aspect ratio. Absent -> legacy fixed crop. */
  framing?: {
    crop: { x: number; y: number; w: number; h: number };
    zoom?: number;
    // measured face anchor (source-normalized): horizontal centre + eye line — origin for emphasis zooms
    face?: { cx: number; eye_y: number };
  };
  // emphasis zooms on planned keywords (EmphasisZoom.tsx); false = off
  emphasis_zoom?: boolean;
  // event-bound sound effects (SfxTrack.tsx) — opt-in, default off
  sfx?: boolean;
  /** panel-switch transitions: "auto" (default, chosen per panel type) | "fade" (old single crossfade) */
  transition_style?: "auto" | "fade";
  brand_badge_initial?: string;
  panel_beats?: PanelBeat[];
  /** mixed edit (2026-12-16); empty = split screen from start to end */
  scenes?: Scene[];
  stage?: Stage;
}
