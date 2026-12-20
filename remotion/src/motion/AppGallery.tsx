import { useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { staggerFrame, scaleIn, pulse } from "./animations";
import { MockupPlacement } from "./types";

export interface AppGalleryContent {
  items: string[];
  focusIndex?: number;
}

// Tip 5: a horizontal row of thumbnail cards with slight perspective (coverflow
// feel via scale/opacity falloff from center) and a pulsing highlight border on
// the "selected" card.
export const AppGallery: React.FC<{ content: AppGalleryContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const focus = content.focusIndex ?? Math.floor(content.items.length / 2);
  const cardWidth = 150;
  const gap = 22;

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: "translate(-50%, -50%)",
        display: "flex",
        alignItems: "center",
        gap,
      }}
    >
      {content.items.map((label, i) => {
        const delay = staggerFrame(i, 5);
        const { opacity, scale: entranceScale } = scaleIn(local - delay, fps, placement.durationInFrames);
        const distanceFromFocus = Math.abs(i - focus);
        const perspectiveScale = 1 - distanceFromFocus * 0.12;
        const isFocused = i === focus;
        const glow = isFocused ? 0.55 + pulse(local, 40) * 0.45 : 0;

        return (
          <div
            key={i}
            style={{
              opacity: local >= delay ? opacity : 0,
              transform: `scale(${entranceScale * perspectiveScale})`,
              width: cardWidth,
              height: cardWidth * 1.3,
              borderRadius: tokens.radius.card,
              backgroundColor: tokens.color.windowBgAlt,
              border: isFocused ? `3px solid ${tokens.color.accent}` : `1px solid ${tokens.color.border}`,
              boxShadow: isFocused ? `0 0 ${18 + glow * 20}px ${tokens.color.accentDim}` : "0 10px 22px rgba(0,0,0,0.35)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              padding: 10,
              zIndex: cardWidth - distanceFromFocus,
            }}
          >
            <div
              style={{
                fontFamily: tokens.font.ui,
                fontWeight: 700,
                fontSize: 15,
                color: isFocused ? tokens.color.text : tokens.color.textDim,
                textAlign: "center",
              }}
            >
              {label}
            </div>
          </div>
        );
      })}
    </div>
  );
};
