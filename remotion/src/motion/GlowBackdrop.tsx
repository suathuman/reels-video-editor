import { lightTokens } from "./designTokens";

// Soft blurred color glow behind a floating panel — the depth/glassmorphism
// cue seen in premium reference screenshots (a blurred colored blob behind a
// terminal/chat window) that a flat drop-shadow card doesn't give you.
export const GlowBackdrop: React.FC<{ opacity?: number; color?: string }> = ({
  opacity = 1,
  color = lightTokens.color.accentTerracotta,
}) => (
  <div
    style={{
      position: "absolute",
      inset: "-18%",
      opacity: opacity * 0.45,
      background: `radial-gradient(circle at 50% 45%, ${color} 0%, transparent 68%)`,
      filter: "blur(40px)",
      zIndex: -1,
    }}
  />
);
