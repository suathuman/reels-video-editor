import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

const BLADES = 8;
const R = 56;

// "Bild" — an aperture that actually opens and closes like a camera shutter,
// with a bright flash at the moment it's fully open, instead of a static
// camera-icon glyph.
export const CameraShutter: React.FC<ConceptProps> = ({ progress }) => {
  const cycle = progress < 0.5 ? progress / 0.5 : 1 - (progress - 0.5) / 0.5;
  const openness = Math.min(1, cycle * 1.5);
  const flash = Math.max(0, 1 - Math.abs(progress - 0.5) * 9);

  const blades = Array.from({ length: BLADES }).map((_, i) => {
    const angle = (i / BLADES) * 360;
    const rad = (angle * Math.PI) / 180;
    const spread = (Math.PI / BLADES) * 0.92;
    const b1x = R * Math.cos(rad - spread);
    const b1y = R * Math.sin(rad - spread);
    const b2x = R * Math.cos(rad + spread);
    const b2y = R * Math.sin(rad + spread);
    const tipR = R * (1 - openness);
    const tipx = tipR * Math.cos(rad);
    const tipy = tipR * Math.sin(rad);
    return `${b1x},${b1y} ${tipx},${tipy} ${b2x},${b2y}`;
  });

  return (
    <svg viewBox="-72 -72 144 144" width="62%" height="62%">
      <circle r={R + 8} fill="none" stroke={lightTokens.color.inkNavy} strokeWidth={3} />
      <circle r={R * openness * 0.85} fill={lightTokens.color.accentTerracotta} opacity={0.55} />
      {blades.map((pts, i) => (
        <polygon
          key={i}
          points={pts}
          fill={lightTokens.color.inkNavy}
          stroke={lightTokens.color.bgCream}
          strokeWidth={1.2}
        />
      ))}
      <circle r={R + 14} fill="white" opacity={flash * 0.85} />
    </svg>
  );
};
