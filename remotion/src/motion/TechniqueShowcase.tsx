import { useCurrentFrame } from "remotion";
import { tokens } from "./designTokens";
import {
  arcSlideIn,
  velocityBlurPx,
  anticipationOffset,
  hashNoise,
  measuredEnter,
  measuredExit,
  MEASURED_ENTER_FRAMES,
} from "./animations";
import { MockupPlacement } from "./types";

export interface TechniqueShowcaseContent {
  title: string;
  subtitle?: string;
}

const PREP_FRAMES = 5;
const PREP_DISTANCE_PX = 8;
const CARD_W = 460;
const CARD_H = 200;

// Demo card proving out the 2026-07-18 research pass's four new primitives
// together on one element (docs/ADVANCED-MOTION-TECHNIQUES.md): anticipation
// (small backward dip) before an arc-slide entrance (curved path, not a
// straight line), motion blur derived from the card's own per-frame
// velocity during that fast travel, then — once settled — a hash-noise
// idle sway so it never goes fully static for the rest of its hold
// (continuous-motion rule).
export const TechniqueShowcase: React.FC<{ content: TechniqueShowcaseContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const rawLocal = frame - placement.startFrame;
  if (rawLocal < 0 || rawLocal > placement.durationInFrames) return null;

  const local = rawLocal - PREP_FRAMES;
  const arcDuration = placement.durationInFrames - PREP_FRAMES;
  const anticipationY = anticipationOffset(rawLocal, PREP_FRAMES, PREP_DISTANCE_PX);
  const arc = arcSlideIn(local, arcDuration);
  const arcPrev = arcSlideIn(local - 1, arcDuration);

  // Opacity is driven continuously across the WHOLE prep+arc window (not
  // arc's own opacity, which is 0 for the entire prep phase) — otherwise the
  // anticipation dip happens while fully invisible and the viewer never
  // actually sees the "wind up," defeating the point of adding it. Caught by
  // rendering frame-by-frame during this same research pass: the first cut
  // of this component showed a dead-black frame through all of prep.
  const enterProgress = measuredEnter(rawLocal, 0, PREP_FRAMES + MEASURED_ENTER_FRAMES);
  const exitProgress = measuredExit(rawLocal, placement.durationInFrames);
  const opacity = Math.min(enterProgress, exitProgress);

  const translateY = anticipationY + arc.translateY;
  const blur =
    velocityBlurPx(arc.translateY, arcPrev.translateY, 8, 0.6) +
    velocityBlurPx(arc.translateX, arcPrev.translateX, 8, 0.6);

  // Once fully arrived, layer a slow hash-noise sway so the card keeps
  // breathing for the rest of its hold instead of freezing solid.
  const settled = opacity >= 0.999 && rawLocal > PREP_FRAMES + MEASURED_ENTER_FRAMES;
  const idleSwayDeg = settled ? hashNoise(frame, 1, 0.03) * 1.2 : 0;
  const idleLiftPx = settled ? hashNoise(frame, 2, 0.02) * 3 : 0;

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: `translate(calc(-50% + ${arc.translateX}px), calc(-50% + ${translateY + idleLiftPx}px)) rotate(${idleSwayDeg}deg)`,
        opacity,
        filter: `blur(${blur}px)`,
        width: CARD_W,
        height: CARD_H,
        borderRadius: tokens.radius.card,
        backgroundColor: tokens.color.windowBg,
        border: `1px solid ${tokens.color.border}`,
        boxShadow: "0 24px 50px rgba(0,0,0,0.45)",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 10,
        padding: 24,
      }}
    >
      <div
        style={{
          width: 44,
          height: 44,
          borderRadius: "50%",
          backgroundColor: tokens.color.accentDim,
          border: `2px solid ${tokens.color.accent}`,
        }}
      />
      <div
        style={{
          fontFamily: tokens.font.ui,
          fontSize: 26,
          fontWeight: 700,
          color: tokens.color.text,
          textAlign: "center",
        }}
      >
        {content.title}
      </div>
      {content.subtitle ? (
        <div
          style={{
            fontFamily: tokens.font.ui,
            fontSize: 16,
            color: tokens.color.textDim,
            textAlign: "center",
          }}
        >
          {content.subtitle}
        </div>
      ) : null}
    </div>
  );
};
