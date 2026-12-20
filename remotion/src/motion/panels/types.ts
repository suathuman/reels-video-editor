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

export interface PanelBeatContent {
  title?: string;
  subtitle?: string;
  brandName?: string;
  brandInitial?: string;
  src?: string;
  promptText?: string;
  objectLabel?: string;
  dark?: boolean;
  /** Content-specific lines for the panel's "always active" status/response readout, taken from the
   *  script (package field panel_beats[].status_lines). Empty/absent -> non-verbal idle motion, never
   *  the old hard-coded filler strings (identical in every video = the main "templated" tell). */
  statusLines?: string[];
  /** video second at which each status line is SAID (checklist: the row is ticked then) */
  lineSecs?: number[];
}

// Every P1-P6 panel gets the same props: `frame` is local to when this panel
// became the active top-region content, `durationInFrames` is its full hold
// (needed because idle motion — M8 — runs for the entire visible duration,
// not a short entrance window), `zoomDirection` alternates per panel switch.
// `skipEntranceStagger`: true only for the very first panel of the video
// (idx 0) — per HOOK-SYSTEM.md's first-frame-as-cover rule, frame 0 must
// already show a fully-formed panel, so internal sub-element staggers
// (icon-then-text, line-by-line reveal) must render already-settled rather
// than fading in from frame 0 like every other panel switch does.
export interface PanelProps {
  frame: number;
  fps: number;
  durationInFrames: number;
  zoomDirection: 1 | -1;
  content: PanelBeatContent;
  skipEntranceStagger?: boolean;
}
