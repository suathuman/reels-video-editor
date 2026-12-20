import { useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { scaleIn, typedText } from "./animations";
import { MockupPlacement } from "./types";
import { GlowBackdrop } from "./GlowBackdrop";

export interface InstallCardContent {
  heading: string;
  headingAccent?: string; // the part of the heading rendered in the accent color
  subheading?: string;
  command: string;
}

// Matches the one genuinely hand-designed graphic found in the reference
// footage (not a screenshot): a dark title card — two-tone heading, a muted
// subheading line, and a code/command block underneath (e.g. "Terminal
// Üzerinden Kurulum" / "$ npm install -g @anthropic-ai/claude-code").
export const InstallCard: React.FC<{ content: InstallCardContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, scale } = scaleIn(local, fps, placement.durationInFrames);
  const commandTypeStart = 16; // let the card land first, then start typing
  const typedCommand = typedText(content.command, Math.max(0, local - commandTypeStart), fps, 22);
  // Once typing finishes the caret keeps blinking (a real terminal prompt
  // waiting for input) instead of the line going static for the rest of the hold.
  const showCaret = Math.floor(local / 10) % 2 === 0;

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: `translate(-50%, -50%) scale(${scale})`,
        opacity,
        width: "80%",
        backgroundColor: tokens.color.windowBg,
        border: `1px solid ${tokens.color.border}`,
        borderRadius: tokens.radius.window,
        boxShadow: "0 20px 44px rgba(0,0,0,0.45)",
        padding: "32px 30px",
        display: "flex",
        flexDirection: "column",
        gap: 16,
      }}
    >
      <GlowBackdrop opacity={opacity} />
      <div style={{ fontFamily: tokens.font.ui, fontWeight: 800, fontSize: 30, lineHeight: 1.2 }}>
        <span style={{ color: tokens.color.text }}>{content.heading} </span>
        {content.headingAccent ? <span style={{ color: tokens.color.accent }}>{content.headingAccent}</span> : null}
      </div>
      {content.subheading ? (
        <div style={{ fontFamily: tokens.font.ui, fontWeight: 500, fontSize: 16, color: tokens.color.textDim }}>
          {content.subheading}
        </div>
      ) : null}
      <div
        style={{
          backgroundColor: "#0e0e10",
          border: `1px solid ${tokens.color.border}`,
          borderRadius: 10,
          padding: "12px 16px",
          fontFamily: tokens.font.mono,
          fontSize: 17,
          color: tokens.color.success,
        }}
      >
        $ {typedCommand}
        {showCaret ? <span style={{ opacity: 0.8 }}>▌</span> : null}
      </div>
    </div>
  );
};
