import { useCurrentFrame, useVideoConfig } from "remotion";
import { ReelPackage, ConceptName } from "./types";
import { FPS } from "./timing";
import { findWordWindow } from "./wordSync";
import { lightTokens } from "./motion/designTokens";
import { GlowBackdrop } from "./motion/GlowBackdrop";
import { measuredEnter, measuredExit } from "./motion/animations";
import { GearSpin } from "./motion/concepts/GearSpin";
import { SequencePanels } from "./motion/concepts/SequencePanels";
import { SceneGrid } from "./motion/concepts/SceneGrid";
import { FileWrite } from "./motion/concepts/FileWrite";
import { OrderFlow } from "./motion/concepts/OrderFlow";
import { LightbulbSpark } from "./motion/concepts/LightbulbSpark";
import { CameraShutter } from "./motion/concepts/CameraShutter";
import { CheckmarkPop } from "./motion/concepts/CheckmarkPop";
import { ModelViewer3D } from "./motion/ModelViewer3D";
import { LaptopMockup3D } from "./motion/LaptopMockup3D";

// Real, code-driven motion (never a static image) — per the user's explicit
// correction: a gear that spins, panels that light up in sequence, a file
// that writes itself, not a still picture popping in and out. Held longer by
// default per later feedback: future scripts should carry many more of these
// beats, covering most sections of the video, each with room to actually read.
const HOLD_AFTER_WORD_SEC = 3.6;
const CARD_WIDTH_FRACTION = 0.78;

// laptop-open/product-3d are handled as standalone early-returns above (see
// ConceptBeats), not through this map — they don't fit the generic card.
const CONCEPT_COMPONENTS: Partial<Record<ConceptName, React.FC<{ frame: number; fps: number; progress: number }>>> = {
  "gear-spin": GearSpin,
  "sequence-panels": SequencePanels,
  "scene-grid": SceneGrid,
  "file-write": FileWrite,
  "order-flow": OrderFlow,
  "lightbulb-spark": LightbulbSpark,
  "camera-shutter": CameraShutter,
  "checkmark-pop": CheckmarkPop,
};

// Alternating vertical placement so a beat never lands on the same spot every
// time (per the user's explicit note: don't always sit right on the eyes).
// "upper" sits in the hairline/forehead band; "lower" sits below the chin in
// the chest band — both avoid the eye-line, and which one is used alternates.
const POSITION_VARIANTS = [
  { top: "10%", cardHeight: 320 },
  { top: "55%", cardHeight: 380 },
] as const;

export const ConceptBeats: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const currentSec = frame / fps;

  const beats = pkg.concept_beats ?? [];
  const words = pkg.word_timings ?? [];
  if (beats.length === 0 || words.length === 0) {
    return null;
  }

  const resolved = beats
    .map((beat, i) => {
      const window = findWordWindow(words, beat.word, beat.occurrence ?? 0);
      if (!window) return null;
      return { beat, index: i, from: window.start_sec, to: window.end_sec + HOLD_AFTER_WORD_SEC };
    })
    .filter((x): x is { beat: (typeof beats)[number]; index: number; from: number; to: number } => x !== null);

  const active = resolved.find((x) => currentSec >= x.from && currentSec < x.to);
  if (!active) {
    return null;
  }

  // These two are the "give 3D real weight" flagship mockups — self-contained
  // components with their own chrome/sizing, not a fit for the generic cream
  // card below, so they render standalone instead.
  const standalonePlacement = {
    startFrame: Math.round(active.from * FPS),
    durationInFrames: Math.round((active.to - active.from) * FPS),
  };
  if (active.beat.concept === "laptop-open") {
    return (
      <LaptopMockup3D
        content={{ screenLabel: active.beat.word, screenLines: ["$ render.mp4", "✓ fertig"] }}
        placement={standalonePlacement}
      />
    );
  }
  if (active.beat.concept === "product-3d") {
    return <ModelViewer3D content={{ label: active.beat.word }} placement={standalonePlacement} />;
  }

  const localFrame = Math.round((currentSec - active.from) * FPS);
  const windowFrames = Math.round((active.to - active.from) * FPS);
  const progress = Math.max(0, Math.min(1, localFrame / windowFrames));

  // ANIMATION-SYSTEM.md M3 curve (measured, 9f enter/6f exit, no spring —
  // see animations.ts's `panelEnter`/`fadeSlideUp` comments for why spring()
  // is deliberately avoided here as of 2026-07-17).
  const enter = measuredEnter(localFrame);
  const exit = measuredExit(localFrame, windowFrames);
  const entranceProgress = Math.min(enter, exit);

  const cardWidth = width * CARD_WIDTH_FRACTION;
  const variant = POSITION_VARIANTS[active.index % POSITION_VARIANTS.length];
  const ConceptComponent = CONCEPT_COMPONENTS[active.beat.concept];
  if (!ConceptComponent) {
    return null;
  }

  return (
    <div
      style={{
        position: "absolute",
        top: variant.top,
        left: "50%",
        width: cardWidth,
        height: variant.cardHeight,
        transform: `translate(-50%, 0) scale(${0.88 + entranceProgress * 0.12})`,
        opacity: entranceProgress,
        backgroundColor: lightTokens.color.bgCream,
        borderRadius: lightTokens.radius.card,
        border: "1px solid rgba(29,35,51,0.12)",
        borderTop: `4px solid ${lightTokens.color.accentTerracotta}`,
        boxShadow: "0 32px 64px rgba(0,0,0,0.45)",
        overflow: "hidden",
        display: "flex",
        flexDirection: "column",
      }}
    >
      <GlowBackdrop opacity={entranceProgress} />
      <div
        style={{
          padding: "18px 24px 0",
          fontFamily: lightTokens.font.sans,
          fontWeight: 800,
          fontSize: 22,
          letterSpacing: 0.4,
          textTransform: "uppercase",
          color: lightTokens.color.inkNavy,
          opacity: 0.55,
        }}
      >
        {active.beat.word.replace(/[.,!?"„“]/g, "")}
      </div>
      <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <ConceptComponent frame={localFrame} fps={fps} progress={progress} />
      </div>
    </div>
  );
};
