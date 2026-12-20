import { lightTokens } from "../designTokens";
import { flowPosition } from "../animations";
import { ConceptProps } from "./types";

const SEQUENCE_FRAMES = 55; // 1 lights, arrow draws, 2 lights
const HOLD_FRAMES = 25; // both lit, flowing dot keeps moving
const CYCLE_FRAMES = SEQUENCE_FRAMES + HOLD_FRAMES;
const FLOW_PERIOD_FRAMES = 30;

// "Reihenfolge" — step 1 lights up, the arrow draws across, then step 2
// lights up — an actual sequence playing out. Loops continuously (not a
// one-shot reveal): once both are lit, a small dot keeps flowing 1→2 along
// the line for the rest of the hold, then the whole thing resets and plays
// again.
export const OrderFlow: React.FC<ConceptProps> = ({ frame }) => {
  const cycleFrame = frame % CYCLE_FRAMES;
  const sequenceProgress = Math.min(1, cycleFrame / SEQUENCE_FRAMES);
  const arrowProgress = Math.max(0, Math.min(1, (sequenceProgress - 0.25) * 2.5));
  const secondLit = sequenceProgress > 0.75;
  const holding = cycleFrame >= SEQUENCE_FRAMES;
  const flowT = holding ? flowPosition(cycleFrame - SEQUENCE_FRAMES, FLOW_PERIOD_FRAMES) : 0;
  const dotX = -16 + 48 * flowT;

  return (
    <svg viewBox="-50 -20 100 40" width="80%" height="80%">
      <circle cx={-32} cy={0} r={14} fill={lightTokens.color.inkNavy} />
      <text x={-32} y={5} textAnchor="middle" fontSize={14} fontWeight={800} fill={lightTokens.color.bgCream}>
        1
      </text>
      <line
        x1={-16}
        y1={0}
        x2={-16 + 32 * arrowProgress}
        y2={0}
        stroke={lightTokens.color.accentTerracotta}
        strokeWidth={3}
      />
      {arrowProgress > 0.85 ? (
        <path d="M14 -5 L22 0 L14 5 Z" fill={lightTokens.color.accentTerracotta} />
      ) : null}
      {holding ? <circle cx={dotX} cy={0} r={4} fill={lightTokens.color.inkNavy} /> : null}
      <circle
        cx={32}
        cy={0}
        r={14}
        fill={secondLit ? lightTokens.color.accentTerracotta : "none"}
        stroke={lightTokens.color.inkNavy}
        strokeWidth={2.4}
      />
      <text x={32} y={5} textAnchor="middle" fontSize={14} fontWeight={800} fill={secondLit ? lightTokens.color.bgCream : lightTokens.color.inkNavy}>
        2
      </text>
    </svg>
  );
};
