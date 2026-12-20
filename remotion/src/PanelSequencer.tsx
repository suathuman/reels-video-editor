import { useCurrentFrame, useVideoConfig } from "remotion";
import { ReelPackage } from "./types";
import { findWordWindow } from "./wordSync";
import { PixelTerminalPanel } from "./motion/panels/PixelTerminalPanel";
import { BrandCardPanel } from "./motion/panels/BrandCardPanel";
import { StrikeCardPanel } from "./motion/panels/StrikeCardPanel";
import { UIScreenshotPanel } from "./motion/panels/UIScreenshotPanel";
import { PromptBarPanel } from "./motion/panels/PromptBarPanel";
import { ObjectShowcasePanel } from "./motion/panels/ObjectShowcasePanel";
import { StatCounterPanel } from "./motion/panels/StatCounterPanel";
import { ChecklistPanel } from "./motion/panels/ChecklistPanel";
import { TextMaskPanel } from "./motion/panels/TextMaskPanel";
import { PanelBeatContent, PanelProps, PanelType } from "./motion/panels/types";
import { panelEnter, PANEL_ENTER_FRAMES, MEASURED_ENTER_EASING } from "./motion/animations";
import { BarChartPanel } from "./motion/panels/BarChartPanel";
import { VersusPanel } from "./motion/panels/VersusPanel";
import { PercentRingPanel } from "./motion/panels/PercentRingPanel";
import { FlowPanel } from "./motion/panels/FlowPanel";
import { BeforeAfterPanel } from "./motion/panels/BeforeAfterPanel";
import { CtaFromContext, ForegroundRevealContext } from "./motion/panels/panelKit";

export const PANEL_COMPONENTS: Record<PanelType, React.FC<PanelProps>> = {
  pixel_terminal: PixelTerminalPanel,
  brand_card: BrandCardPanel,
  strike_card: StrikeCardPanel,
  ui_screenshot: UIScreenshotPanel,
  prompt_bar: PromptBarPanel,
  object_showcase: ObjectShowcasePanel,
  stat_counter: StatCounterPanel, // 2026-12-14: generic (any topic) — title = the number
  flow: FlowPanel, //                2026-12-16: status_lines = 2-4 stations A -> B -> C
  checklist: ChecklistPanel, //      2026-12-14: generic — status_lines = the items
  text_mask: TextMaskPanel, //      2026-12-14: footage seen through one huge word (title), src optional
  bar_chart: BarChartPanel, //      2026-12-14: status_lines "Label: value" -> bars, last row = accent
  versus: VersusPanel, //            2026-12-14: subtitle "A / B" heads, rows "Criterion: a / b"
  percent_ring: PercentRingPanel, // 2026-12-14: title "87 %", ring fills
  before_after: BeforeAfterPanel, // 2026-12-14: status_lines [before, after] "Label: value"
};

// ---- Panel-switch transitions (2026-12-14, own code — @remotion/transitions NOT installed, owner decision open).
// Chosen deterministically from the INCOMING panel's type, never the same style twice in a row; every style
// keeps the frame fully covered (outgoing panel stays underneath or is pushed out exactly as the new one
// comes in). pkg.transition_style = "fade" restores the old single crossfade everywhere.
export type TransitionKind = "fade" | "push" | "wipe" | "circle" | "zoom";
export const TRANSITION_FRAMES: Record<TransitionKind, number> = { fade: PANEL_ENTER_FRAMES, push: 12, wipe: 12, circle: 13, zoom: 11 };
const PREFERRED: Partial<Record<PanelType, TransitionKind>> = {
  text_mask: "circle",
  stat_counter: "zoom",
  percent_ring: "zoom",
  bar_chart: "wipe",
  versus: "push",
  before_after: "wipe",
  strike_card: "wipe",
};
const ROTATION: TransitionKind[] = ["push", "zoom", "wipe", "fade"];
export const transitionsFor = (types: PanelType[], style?: string): TransitionKind[] => {
  const out: TransitionKind[] = [];
  types.forEach((t, i) => {
    if (i === 0 || style === "fade") return out.push("fade");
    let k = PREFERRED[t] ?? ROTATION[i % ROTATION.length];
    if (k === out[i - 1]) k = ROTATION.find((r) => r !== out[i - 1] && r !== k) ?? "fade";
    out.push(k);
  });
  return out;
};
export const enterStyle = (kind: TransitionKind, localFrame: number): React.CSSProperties => {
  const n = TRANSITION_FRAMES[kind];
  const p = MEASURED_ENTER_EASING(Math.min(1, Math.max(0, localFrame / n)));
  switch (kind) {
    case "push":
      return { transform: `translateX(${(1 - p) * 100}%)` };
    case "wipe":
      return { clipPath: `inset(0 ${(1 - p) * 100}% 0 0)` };
    case "circle":
      return { clipPath: `circle(${p * 80}% at 50% 62%)` };
    case "zoom":
      return { opacity: Math.min(1, p * 1.6), transform: `scale(${1.14 - 0.14 * p})` };
    default: {
      const e = panelEnter(localFrame);
      return { opacity: e.opacity, transform: `translateY(${e.translateY}px) scale(${e.scale})` };
    }
  }
};
export const exitStyle = (kind: TransitionKind, localFrame: number): React.CSSProperties => {
  const p = MEASURED_ENTER_EASING(Math.min(1, Math.max(0, localFrame / TRANSITION_FRAMES[kind])));
  if (kind === "push") return { transform: `translateX(${-p * 100}%)` };
  if (kind === "zoom") return { transform: `scale(${1 + 0.06 * p})` };
  return {};
};


export const contentOf = (beat: Omit<NonNullable<ReelPackage["panel_beats"]>[number], "word" | "panel">): PanelBeatContent => ({
  title: beat.title,
  subtitle: beat.subtitle,
  brandName: beat.brand_name,
  brandInitial: beat.brand_initial,
  src: beat.src,
  promptText: beat.prompt_text,
  objectLabel: beat.object_label,
  dark: beat.dark,
  statusLines: beat.status_lines ?? [],
  lineSecs: beat.line_secs,
});

// Per spec: the top region is full almost always, switching between P1-P6 on
// word triggers. Unlike icon_beats/concept_beats (isolated pop-in/hold/out
// islands), panels here are *sequential* — panel[i] covers the timeline from
// its own trigger word to the next panel's trigger (or to the end for the
// last one), and the first panel covers from t=0 (spec rule 1: "video P1 ile
// açılır"). This is what keeps the top region continuously filled.
// `panel0RevealFrame`: global frame at which panel foregrounds (text) may appear — set by SplitScreenReel
// to the HookBand exit. Applies to EVERY panel (any panel triggered under the band stays ambient until the
// band leaves; after that frame the reveal factor is 1, so later panels are unaffected). 0 = no band.
export const PanelSequencer: React.FC<{ pkg: ReelPackage; panel0RevealFrame?: number; ctaFromFrame?: number | null }> = ({
  pkg,
  panel0RevealFrame = 0,
  ctaFromFrame = null,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames: compositionFrames } = useVideoConfig();
  const currentSec = frame / fps;

  const beats = pkg.panel_beats ?? [];
  const words = pkg.word_timings ?? [];
  if (beats.length === 0 || words.length === 0) return null;

  const resolved = beats
    .map((beat, i) => {
      const window = findWordWindow(words, beat.word, beat.occurrence ?? 0);
      if (!window) return null;
      return { beat, index: i, triggerSec: window.start_sec };
    })
    .filter((x): x is { beat: (typeof beats)[number]; index: number; triggerSec: number } => x !== null)
    .sort((a, b) => a.triggerSec - b.triggerSec);

  if (resolved.length === 0) return null;

  let activeIdx = 0;
  for (let i = 0; i < resolved.length; i++) {
    if (currentSec >= resolved[i].triggerSec) activeIdx = i;
  }
  const active = resolved[activeIdx];
  const segmentStartSec = activeIdx === 0 ? 0 : active.triggerSec;
  const segmentEndSec = resolved[activeIdx + 1]?.triggerSec;

  const localFrame = Math.round((currentSec - segmentStartSec) * fps);
  // last panel: its real remaining time (a nominal 10s made Ken Burns clamp and freeze on longer outros — M8)
  const durationInFrames = segmentEndSec
    ? Math.round((segmentEndSec - segmentStartSec) * fps)
    : Math.max(1, compositionFrames - Math.round(segmentStartSec * fps));

  const PanelComponent = PANEL_COMPONENTS[active.beat.panel];
  const zoomDirection: 1 | -1 = activeIdx % 2 === 0 ? 1 : -1;

  const content = contentOf(active.beat);

  // Crossfade entrance (ANIMATION-SYSTEM.md M3, see animations.ts `panelEnter`):
  // the FIRST panel (idx 0) renders fully settled from frame 0 — per
  // HOOK-SYSTEM.md's first-frame-as-cover rule, the opening frame must never
  // be blank/mid-entrance. Every subsequent panel switch crossfades: the
  // PREVIOUS panel keeps rendering underneath, unanimated, as a solid
  // backdrop, while the active panel eases in on top over PANEL_ENTER_FRAMES
  // (9f/~300ms) — this guarantees full opacity coverage at every single
  // frame (no blank/black flash at the cut) without needing a separately
  // choreographed exit fade on the outgoing panel, since it's fully covered
  // well before it would otherwise need to disappear.
  const kinds = transitionsFor(resolved.map((r) => r.beat.panel), pkg.transition_style as string | undefined);
  const kind = kinds[activeIdx];
  const isEntering = activeIdx > 0 && localFrame < TRANSITION_FRAMES[kind];
  const enter: React.CSSProperties = isEntering ? enterStyle(kind, localFrame) : {};

  const activePanel = (
    <div
      style={{
        position: "absolute",
        inset: 0,
        ...enter,
      }}
    >
      <ForegroundRevealContext.Provider value={panel0RevealFrame}>
        <PanelComponent
          frame={localFrame}
          fps={fps}
          durationInFrames={durationInFrames}
          zoomDirection={zoomDirection}
          content={content}
          skipEntranceStagger={activeIdx === 0}
        />
      </ForegroundRevealContext.Provider>
    </div>
  );

  if (!isEntering) {
    return <CtaFromContext.Provider value={ctaFromFrame}>{activePanel}</CtaFromContext.Provider>;
  }

  const prev = resolved[activeIdx - 1];
  const prevPanelStartSec = activeIdx - 1 === 0 ? 0 : prev.triggerSec;
  const PrevPanelComponent = PANEL_COMPONENTS[prev.beat.panel];
  const prevContent = contentOf(prev.beat);
  const prevZoomDirection: 1 | -1 = (activeIdx - 1) % 2 === 0 ? 1 : -1;
  const prevLocalFrame = Math.round((currentSec - prevPanelStartSec) * fps);
  const prevDurationInFrames = Math.round((active.triggerSec - prevPanelStartSec) * fps);

  return (
    <CtaFromContext.Provider value={ctaFromFrame}>
      <div style={{ position: "absolute", inset: 0, ...exitStyle(kind, localFrame) }}>
        <ForegroundRevealContext.Provider value={panel0RevealFrame}>
          <PrevPanelComponent
            frame={prevLocalFrame}
            fps={fps}
            durationInFrames={prevDurationInFrames}
            zoomDirection={prevZoomDirection}
            content={prevContent}
            skipEntranceStagger={activeIdx - 1 === 0}
          />
        </ForegroundRevealContext.Provider>
      </div>
      {activePanel}
    </CtaFromContext.Provider>
  );
};
