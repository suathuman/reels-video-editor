import { useCurrentFrame } from "remotion";
import { tokens } from "./designTokens";
import { MockupPlacement } from "./types";

export interface StepGuideStep {
  title: string;
  description: string;
}

export interface StepGuideContent {
  steps: StepGuideStep[];
}

const CROSSFADE_FRAMES = 9;

// Tip 4: numbered step cards, one at a time — the outgoing card shrinks/fades
// while the incoming one grows in, overlapping for CROSSFADE_FRAMES so it never
// hard-cuts between steps.
export const StepGuide: React.FC<{ content: StepGuideContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames || content.steps.length === 0) return null;

  const perStepFrames = placement.durationInFrames / content.steps.length;
  const rawIndex = local / perStepFrames;
  const currentIndex = Math.min(content.steps.length - 1, Math.floor(rawIndex));
  const withinStep = local - currentIndex * perStepFrames;

  const renderCard = (index: number, opacity: number, scale: number, translateY: number) => {
    const step = content.steps[index];
    if (!step) return null;
    return (
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          opacity,
          transform: `scale(${scale}) translateY(${translateY}px)`,
          display: "flex",
          alignItems: "flex-start",
          gap: 18,
          backgroundColor: tokens.color.windowBg,
          border: `1px solid ${tokens.color.border}`,
          borderRadius: tokens.radius.window,
          padding: "26px 30px",
          boxShadow: "0 16px 36px rgba(0,0,0,0.4)",
        }}
      >
        <div
          style={{
            width: 46,
            height: 46,
            flexShrink: 0,
            borderRadius: "50%",
            backgroundColor: tokens.color.accent,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontFamily: tokens.font.ui,
            fontWeight: 800,
            fontSize: 22,
            color: "white",
          }}
        >
          {index + 1}
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ fontFamily: tokens.font.ui, fontWeight: 800, fontSize: 24, color: tokens.color.text }}>
            {step.title}
          </div>
          <div style={{ fontFamily: tokens.font.ui, fontWeight: 500, fontSize: 17, color: tokens.color.textDim }}>
            {step.description}
          </div>
        </div>
      </div>
    );
  };

  const isTransitioning = withinStep < CROSSFADE_FRAMES && currentIndex > 0;
  const transitionT = isTransitioning ? withinStep / CROSSFADE_FRAMES : 1;

  return (
    <div style={{ position: "absolute", top: "62%", left: "50%", width: "84%", transform: "translate(-50%, -50%)" }}>
      {isTransitioning ? renderCard(currentIndex - 1, 1 - transitionT, 1 - transitionT * 0.08, -transitionT * 14) : null}
      {renderCard(currentIndex, isTransitioning ? transitionT : 1, isTransitioning ? 0.92 + transitionT * 0.08 : 1, isTransitioning ? (1 - transitionT) * 14 : 0)}
    </div>
  );
};
