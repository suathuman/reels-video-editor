import { useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { staggerFrame, scaleIn } from "./animations";
import { MockupPlacement } from "./types";

export interface IntegrationCardItem {
  label: string;
  initial: string;
}

export interface IntegrationCardsContent {
  items: IntegrationCardItem[];
}

// Tip 3: small logo+label cards enter in a soldan-sağa stagger, connected by
// thin connector lines to read as one integration network rather than a
// disconnected row of icons.
export const IntegrationCards: React.FC<{ content: IntegrationCardsContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const cardWidth = 132;
  const gap = 28;
  const totalWidth = content.items.length * cardWidth + (content.items.length - 1) * gap;

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        width: totalWidth,
        transform: "translate(-50%, -50%)",
        display: "flex",
        alignItems: "center",
        gap,
      }}
    >
      <svg
        style={{ position: "absolute", top: "50%", left: 0, width: "100%", height: 2, transform: "translateY(-50%)" }}
      >
        <line
          x1={cardWidth / 2}
          x2={totalWidth - cardWidth / 2}
          y1={1}
          y2={1}
          stroke={tokens.color.accentDim}
          strokeWidth={2}
          strokeDasharray="6 6"
        />
      </svg>

      {content.items.map((item, i) => {
        const delay = staggerFrame(i, 8);
        const { opacity, scale } = scaleIn(local - delay, fps, placement.durationInFrames);
        return (
          <div
            key={i}
            style={{
              opacity: local >= delay ? opacity : 0,
              transform: `scale(${scale})`,
              width: cardWidth,
              backgroundColor: tokens.color.windowBg,
              border: `1px solid ${tokens.color.border}`,
              borderRadius: tokens.radius.card,
              padding: "18px 12px",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 10,
              boxShadow: "0 12px 28px rgba(0,0,0,0.4)",
              zIndex: 1,
            }}
          >
            <div
              style={{
                width: 46,
                height: 46,
                borderRadius: 12,
                backgroundColor: tokens.color.accentDim,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontFamily: tokens.font.ui,
                fontWeight: 800,
                fontSize: 20,
                color: tokens.color.accent,
              }}
            >
              {item.initial}
            </div>
            <div
              style={{
                fontFamily: tokens.font.ui,
                fontWeight: 700,
                fontSize: 14,
                color: tokens.color.text,
                textAlign: "center",
              }}
            >
              {item.label}
            </div>
          </div>
        );
      })}
    </div>
  );
};
