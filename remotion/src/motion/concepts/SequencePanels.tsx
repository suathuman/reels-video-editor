import { lightTokens } from "../designTokens";
import { ConceptProps } from "./types";

const PANEL_COUNT = 5;
const CHASE_PERIOD_FRAMES = 45;

// "Struktur" — five panels light up one after another (not a static grid),
// matching the "5 Szenen" structure the script describes. Once all panels
// are lit, a bright highlight keeps chasing across them on a loop — real
// ongoing action for the rest of the hold, not a freeze once revealed.
export const SequencePanels: React.FC<ConceptProps> = ({ frame, progress }) => {
  const panelW = 15;
  const gap = 5;
  const totalW = PANEL_COUNT * panelW + (PANEL_COUNT - 1) * gap;
  const startX = -totalW / 2;
  const allLit = progress >= 0.95;
  const chasePos = allLit ? (frame % CHASE_PERIOD_FRAMES) / CHASE_PERIOD_FRAMES : -1;

  return (
    <svg viewBox="-60 -30 120 60" width="88%" height="88%">
      {Array.from({ length: PANEL_COUNT }).map((_, i) => {
        const litAt = i / PANEL_COUNT;
        const localLit = Math.max(0, Math.min(1, (progress - litAt) * PANEL_COUNT * 2));
        const x = startX + i * (panelW + gap);
        const chaseDist = Math.abs(i / (PANEL_COUNT - 1) - chasePos);
        const chaseHighlight = allLit ? Math.max(0, 1 - chaseDist * 4) : 0;
        return (
          <g key={i}>
            <rect
              x={x}
              y={-15}
              width={panelW}
              height={30}
              rx={3}
              fill={lightTokens.color.accentTerracotta}
              opacity={localLit}
            />
            <rect
              x={x}
              y={-15}
              width={panelW}
              height={30}
              rx={3}
              fill={lightTokens.color.bgCream}
              opacity={chaseHighlight * 0.55}
            />
            <rect
              x={x}
              y={-15}
              width={panelW}
              height={30}
              rx={3}
              fill="none"
              stroke={lightTokens.color.inkNavy}
              strokeWidth={1.5}
            />
            {i < PANEL_COUNT - 1 ? (
              <path
                d={`M${x + panelW + 1} 0 L${x + panelW + gap - 1} 0`}
                stroke={lightTokens.color.inkNavy}
                strokeWidth={1.5}
                markerEnd="url(#arrowhead)"
              />
            ) : null}
          </g>
        );
      })}
      <defs>
        <marker id="arrowhead" markerWidth="6" markerHeight="6" refX="4" refY="3" orient="auto">
          <path d="M0 0 L5 3 L0 6 Z" fill={lightTokens.color.inkNavy} />
        </marker>
      </defs>
    </svg>
  );
};
