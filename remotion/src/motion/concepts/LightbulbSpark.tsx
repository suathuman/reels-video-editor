import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

// "Trick" — a lightbulb that actually glows/pulses with a twinkling spark,
// instead of a still photo of a lightbulb.
export const LightbulbSpark: React.FC<ConceptProps> = ({ frame, fps }) => {
  const glow = 0.6 + Math.sin((frame / fps) * Math.PI * 2.2) * 0.4;
  const twinkle = 0.5 + Math.sin((frame / fps) * Math.PI * 3.4 + 1.2) * 0.5;

  return (
    <svg viewBox="-30 -34 60 68" width="60%" height="88%">
      <circle cx={0} cy={-6} r={17} fill={lightTokens.color.accentTerracotta} opacity={glow} />
      <circle cx={0} cy={-6} r={17} fill="none" stroke={lightTokens.color.inkNavy} strokeWidth={2.2} />
      <rect x={-6} y={10} width={12} height={8} rx={2} fill={lightTokens.color.inkNavy} />
      <line x1={-6} y1={16} x2={6} y2={16} stroke={lightTokens.color.bgCream} strokeWidth={1.2} />
      <path
        d="M20 -30 L23 -22 L31 -19 L23 -16 L20 -8 L17 -16 L9 -19 L17 -22 Z"
        fill={lightTokens.color.inkNavy}
        opacity={twinkle}
      />
    </svg>
  );
};
