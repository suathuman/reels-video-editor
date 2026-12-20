import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

const LINES = 4;
const WRITE_FRAMES = 60; // ~2s to write all 4 lines
const HOLD_FRAMES = 24; // pause while fully written
const CURSOR_BLINK_FRAMES = 14;
const CYCLE_FRAMES = WRITE_FRAMES + HOLD_FRAMES;

// "Datei" — a document that visibly writes itself line by line, matching
// "als Datei aufgeschrieben" instead of showing an already-finished file.
// Loops continuously (write → hold → clear → write again) so it's never a
// one-shot reveal that goes static for the rest of the hold — a blinking
// caret rides the tip of the line currently being written.
export const FileWrite: React.FC<ConceptProps> = ({ frame }) => {
  const cycleFrame = frame % CYCLE_FRAMES;
  const writeProgress = Math.min(1, cycleFrame / WRITE_FRAMES);
  const cursorOn = Math.floor(frame / CURSOR_BLINK_FRAMES) % 2 === 0;

  let caretX: number | null = null;
  let caretY = 0;

  return (
    <svg viewBox="-30 -38 60 76" width="55%" height="88%">
      <path
        d="M-18 -36 L6 -36 L18 -24 L18 36 L-18 36 Z"
        fill="none"
        stroke={lightTokens.color.inkNavy}
        strokeWidth={2.4}
        strokeLinejoin="round"
      />
      <path d="M6 -36 L6 -24 L18 -24" fill="none" stroke={lightTokens.color.inkNavy} strokeWidth={2.4} strokeLinejoin="round" />
      {Array.from({ length: LINES }).map((_, i) => {
        const lineStart = i / LINES;
        const lineLocal = Math.max(0, Math.min(1, (writeProgress - lineStart) * LINES * 1.6));
        const fullWidth = 26;
        const y = -8 + i * 12;
        if (lineLocal > 0 && lineLocal < 1) {
          caretX = -11 + fullWidth * lineLocal;
          caretY = y;
        }
        return (
          <rect
            key={i}
            x={-11}
            y={y}
            width={fullWidth * lineLocal}
            height={4}
            rx={2}
            fill={lightTokens.color.accentTerracotta}
          />
        );
      })}
      {caretX !== null && cursorOn ? (
        <rect x={caretX} y={caretY - 1} width={2} height={6} fill={lightTokens.color.inkNavy} />
      ) : null}
    </svg>
  );
};
