import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

const PATH_LENGTH = 80;
const PING_PERIOD_FRAMES = 36;

// A checkmark that draws itself stroke-by-stroke, then pops with a small
// bounce and radiating sparks. After the initial pop, a soft "success ping"
// ring keeps expanding and fading on a loop for the rest of the hold —
// continuous ongoing motion instead of settling into a static glyph.
export const CheckmarkPop: React.FC<ConceptProps> = ({ frame, progress }) => {
  const drawProgress = Math.min(1, progress * 3);
  const popBounce = progress > 0.33 ? Math.max(0, 0.22 - (progress - 0.33) * 1.6) : 0;
  const scale = 0.88 + drawProgress * 0.12 + popBounce;
  const sparkProgress = progress > 0.35 ? Math.min(1, (progress - 0.35) * 2.2) : 0;
  const sparkOpacity = Math.max(0, 1 - Math.max(0, progress - 0.35) * 1.6);

  const pingActive = drawProgress >= 1;
  const pingFrame = pingActive ? frame % PING_PERIOD_FRAMES : 0;
  const pingT = pingFrame / PING_PERIOD_FRAMES;
  const pingRadius = 46 + pingT * 30;
  const pingOpacity = pingActive ? (1 - pingT) * 0.5 : 0;

  return (
    <svg viewBox="-56 -56 112 112" width="55%" height="55%" style={{ transform: `scale(${scale})` }}>
      <circle r={46} fill="none" stroke={lightTokens.color.inkNavy} strokeWidth={2.5} opacity={0.16} />
      {pingActive ? (
        <circle r={pingRadius} fill="none" stroke={lightTokens.color.accentTerracotta} strokeWidth={2.5} opacity={pingOpacity} />
      ) : null}
      {Array.from({ length: 8 }).map((_, i) => {
        const angle = (i / 8) * 360;
        const rad = (angle * Math.PI) / 180;
        const r1 = 48 + sparkProgress * 8;
        const r2 = r1 + 12;
        return (
          <line
            key={i}
            x1={Math.cos(rad) * r1}
            y1={Math.sin(rad) * r1}
            x2={Math.cos(rad) * r2}
            y2={Math.sin(rad) * r2}
            stroke={lightTokens.color.accentTerracotta}
            strokeWidth={3}
            strokeLinecap="round"
            opacity={sparkOpacity}
          />
        );
      })}
      <path
        d="M-24 2 L-6 20 L26 -22"
        fill="none"
        stroke={lightTokens.color.accentTerracotta}
        strokeWidth={9}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray={PATH_LENGTH}
        strokeDashoffset={PATH_LENGTH * (1 - drawProgress)}
      />
    </svg>
  );
};
