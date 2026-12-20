import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

const COLS = 3;
const ROWS = 2;
const CELL_HOLD_FRAMES = 12; // continuous loop, not a one-shot sweep

// "Szenen" — a grid of scene frames with a highlight that keeps sweeping
// through them on a continuous loop (never stops at the last cell and
// freezes) — reads as "multiple scenes actively cycling", real ongoing
// action for the entire hold.
export const SceneGrid: React.FC<ConceptProps> = ({ frame }) => {
  const cellW = 34;
  const cellH = 24;
  const gap = 6;
  const totalW = COLS * cellW + (COLS - 1) * gap;
  const totalH = ROWS * cellH + (ROWS - 1) * gap;
  const activeIndex = Math.floor(frame / CELL_HOLD_FRAMES) % (COLS * ROWS);

  return (
    <svg viewBox={`${-totalW / 2 - 4} ${-totalH / 2 - 4} ${totalW + 8} ${totalH + 8}`} width="88%" height="88%">
      {Array.from({ length: ROWS * COLS }).map((_, i) => {
        const col = i % COLS;
        const row = Math.floor(i / COLS);
        const x = -totalW / 2 + col * (cellW + gap);
        const y = -totalH / 2 + row * (cellH + gap);
        const active = i === activeIndex;
        return (
          <rect
            key={i}
            x={x}
            y={y}
            width={cellW}
            height={cellH}
            rx={2.5}
            fill={active ? lightTokens.color.accentTerracotta : "none"}
            stroke={lightTokens.color.inkNavy}
            strokeWidth={active ? 2.5 : 1.3}
          />
        );
      })}
    </svg>
  );
};
