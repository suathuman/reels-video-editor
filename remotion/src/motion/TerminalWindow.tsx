import { useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { MacWindowChrome } from "./MacWindowChrome";
import { fadeSlideUp, staggerFrame, scaleIn } from "./animations";
import { MockupPlacement } from "./types";

export interface TerminalLine {
  text: string;
  tone?: "default" | "success" | "accent";
}

export interface TerminalWindowContent {
  title: string;
  lines: TerminalLine[];
}

const toneColor = (tone: TerminalLine["tone"]) => {
  if (tone === "success") return tokens.color.success;
  if (tone === "accent") return tokens.color.accent;
  return tokens.color.text;
};

// Tip 2: a mac-chrome terminal window whose lines reveal top-half of frame,
// one row at a time (staggered, not per-character) — the "typing-adjacent"
// feel described in the spec without a literal character-by-character type-on.
export const TerminalWindow: React.FC<{ content: TerminalWindowContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, translateY } = fadeSlideUp(local, fps, placement.durationInFrames, 40);

  return (
    <div
      style={{
        position: "absolute",
        top: 90,
        left: "50%",
        width: "82%",
        transform: `translateX(-50%) translateY(${translateY}px)`,
        opacity,
        borderRadius: tokens.radius.window,
        overflow: "hidden",
        boxShadow: "0 20px 44px rgba(0,0,0,0.45)",
        border: `1px solid ${tokens.color.border}`,
      }}
    >
      <MacWindowChrome title={content.title} />
      <div style={{ backgroundColor: tokens.color.windowBg, padding: "20px 22px", display: "flex", flexDirection: "column", gap: 10 }}>
        {content.lines.map((line, i) => {
          const delay = staggerFrame(i, 7);
          const { opacity: lineOpacity, translateY: lineY } = scaleIn(local - delay, fps, placement.durationInFrames);
          return (
            <div
              key={i}
              style={{
                opacity: local >= delay ? lineOpacity : 0,
                transform: `translateY(${lineY}px)`,
                fontFamily: tokens.font.mono,
                fontSize: 20,
                lineHeight: 1.5,
                color: toneColor(line.tone),
                fontWeight: line.tone && line.tone !== "default" ? 700 : 400,
              }}
            >
              {line.text}
            </div>
          );
        })}
      </div>
    </div>
  );
};
