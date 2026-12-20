import { lightTokens, tokens } from "./designTokens";
import { MacWindowChrome } from "./MacWindowChrome";
import { typedText, typingDurationFrames } from "./animations";
import { GlowBackdrop } from "./GlowBackdrop";

export interface ClaudeCodePanelContent {
  windowTitle: string;
  promptText: string;
  toolLabel: string;
  subLines: string[];
  thoughtSeconds?: number;
}

const FADE_IN_FRAMES = 10;
const GAP_AFTER_TYPING_FRAMES = 12;
const THOUGHT_HOLD_FRAMES = 18;
const SUBLINE_STAGGER_FRAMES = 9;

// The "AI panel opens and types itself" moment the user explicitly asked
// for — a believable Claude-Code-CLI-style window: avatar, status line, a
// prompt that actually types out character by character, a "Thought for Xs"
// line, then a tool-call/output tree revealing line by line. Every piece of
// text is real, driven by frame/fps — nothing here is a static screenshot.
export const ClaudeCodePanel: React.FC<{ frame: number; fps: number; content: ClaudeCodePanelContent }> = ({
  frame,
  fps,
  content,
}) => {
  const headerOpacity = Math.min(1, frame / FADE_IN_FRAMES);

  const promptStart = FADE_IN_FRAMES;
  const promptFrame = Math.max(0, frame - promptStart);
  const typedPrompt = typedText(content.promptText, promptFrame, fps);
  const promptTypingFrames = typingDurationFrames(content.promptText, fps);
  const promptDone = promptFrame >= promptTypingFrames;
  const showCaret = !promptDone || Math.floor(frame / 12) % 2 === 0;

  const thoughtStart = promptStart + promptTypingFrames + GAP_AFTER_TYPING_FRAMES;
  const thoughtVisible = frame >= thoughtStart;
  const thoughtOpacity = thoughtVisible ? Math.min(1, (frame - thoughtStart) / 8) : 0;

  const toolStart = thoughtStart + THOUGHT_HOLD_FRAMES;
  const toolVisible = frame >= toolStart;
  const toolOpacity = toolVisible ? Math.min(1, (frame - toolStart) / 8) : 0;

  // Once every reveal has played, a fresh blinking prompt keeps the panel
  // visibly "alive" for the rest of its hold instead of sitting static —
  // reads as the CLI waiting for the next command.
  const allRevealsDoneFrame = toolStart + content.subLines.length * SUBLINE_STAGGER_FRAMES + 10;
  const readyPromptVisible = frame >= allRevealsDoneFrame;
  const readyPromptOpacity = readyPromptVisible ? Math.min(1, (frame - allRevealsDoneFrame) / 6) : 0;
  const readyCaretOn = Math.floor(frame / 14) % 2 === 0;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        borderRadius: tokens.radius.window,
        overflow: "hidden",
        boxShadow: "0 28px 60px rgba(0,0,0,0.5)",
        border: `1px solid ${tokens.color.border}`,
      }}
    >
      <GlowBackdrop opacity={headerOpacity} color={lightTokens.color.accentTerracotta} />
      <MacWindowChrome title={content.windowTitle} />
      <div style={{ backgroundColor: tokens.color.windowBg, padding: "20px 22px", display: "flex", flexDirection: "column", gap: 14 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, opacity: headerOpacity }}>
          <div
            style={{
              width: 40,
              height: 40,
              borderRadius: 12,
              backgroundColor: lightTokens.color.accentTerracotta,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <svg width="20" height="20" viewBox="0 0 24 24">
              <path
                d="M12 2 L14 10 L22 12 L14 14 L12 22 L10 14 L2 12 L10 10 Z"
                fill={tokens.color.windowBg}
              />
            </svg>
          </div>
          <div>
            <div style={{ fontFamily: tokens.font.ui, fontWeight: 700, fontSize: 18, color: tokens.color.text }}>
              Claude Code
            </div>
            <div style={{ fontFamily: tokens.font.mono, fontSize: 12, color: tokens.color.textDim }}>
              Opus 4.8 · ~/acme
            </div>
          </div>
        </div>

        <div
          style={{
            fontFamily: tokens.font.mono,
            fontSize: 15,
            color: tokens.color.text,
            opacity: headerOpacity,
            borderTop: `1px solid ${tokens.color.border}`,
            borderBottom: `1px solid ${tokens.color.border}`,
            padding: "8px 0",
          }}
        >
          <span style={{ color: tokens.color.accent }}>&gt;</span> {typedPrompt}
          {showCaret ? <span style={{ opacity: 0.8 }}>▌</span> : null}
        </div>

        {content.thoughtSeconds ? (
          <div
            style={{
              fontFamily: tokens.font.mono,
              fontSize: 13,
              fontStyle: "italic",
              color: tokens.color.textDim,
              opacity: thoughtOpacity,
            }}
          >
            Thought for {content.thoughtSeconds}s (ctrl+o to expand)
          </div>
        ) : null}

        <div style={{ opacity: toolOpacity, display: "flex", flexDirection: "column", gap: 4 }}>
          <div style={{ fontFamily: tokens.font.mono, fontSize: 14, fontWeight: 700, color: tokens.color.success }}>
            {content.toolLabel}
          </div>
          {content.subLines.map((line, i) => {
            const lineDelay = i * SUBLINE_STAGGER_FRAMES;
            const lineOpacity = toolVisible ? Math.min(1, Math.max(0, (frame - toolStart - lineDelay) / 6)) : 0;
            return (
              <div
                key={i}
                style={{
                  fontFamily: tokens.font.mono,
                  fontSize: 13,
                  color: tokens.color.textDim,
                  opacity: lineOpacity,
                  paddingLeft: 14,
                }}
              >
                └ {line}
              </div>
            );
          })}
        </div>

        <div
          style={{
            fontFamily: tokens.font.mono,
            fontSize: 15,
            color: tokens.color.text,
            opacity: readyPromptOpacity,
            paddingTop: 2,
          }}
        >
          <span style={{ color: tokens.color.accent }}>&gt;</span>{" "}
          {readyCaretOn ? <span style={{ opacity: 0.8 }}>▌</span> : null}
        </div>
      </div>
    </div>
  );
};
