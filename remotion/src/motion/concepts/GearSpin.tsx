import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

const TEETH = 8;

// "System" — a gear that actually spins continuously, not a static photo of one.
export const GearSpin: React.FC<ConceptProps> = ({ frame, fps }) => {
  const rotation = (frame / fps) * 50;
  return (
    <svg viewBox="-60 -60 120 120" width="70%" height="70%">
      <g style={{ transform: `rotate(${rotation}deg)`, transformOrigin: "0px 0px" }}>
        <circle r="30" fill={lightTokens.color.inkNavy} />
        {Array.from({ length: TEETH }).map((_, i) => (
          <rect
            key={i}
            x={-6}
            y={-44}
            width={12}
            height={18}
            rx={2}
            fill={lightTokens.color.inkNavy}
            transform={`rotate(${(i / TEETH) * 360})`}
          />
        ))}
        <circle r="17" fill={lightTokens.color.bgCream} />
        <circle r="10" fill={lightTokens.color.accentTerracotta} />
      </g>
    </svg>
  );
};
