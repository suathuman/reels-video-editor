import { useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { fadeSlideUp, flowPosition } from "./animations";
import { MockupPlacement } from "./types";

export interface WorkflowNode {
  label: string;
  x: number; // 0..1 within the panel
  y: number; // 0..1 within the panel
}

export interface WorkflowDiagramContent {
  nodes: WorkflowNode[];
  edges: [number, number][];
  activeStepFrames?: number; // frames between one node activating and the next
}

const PANEL_WIDTH = 380;
const PANEL_HEIGHT = 340;
const FLOW_PERIOD_FRAMES = 50;

// Tip 7: boxes + connecting edges, with a small dot continuously travelling
// each edge (data-flow pulse) and nodes lighting up in sequence so the diagram
// reads as "running", not a static chart.
export const WorkflowDiagram: React.FC<{ content: WorkflowDiagramContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, translateY } = fadeSlideUp(local, fps, placement.durationInFrames, 30);
  const stepFrames = content.activeStepFrames ?? 22;
  const activeNodeIndex = Math.floor(local / stepFrames) % Math.max(content.nodes.length, 1);

  const point = (n: WorkflowNode) => ({ x: n.x * PANEL_WIDTH, y: n.y * PANEL_HEIGHT });

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: `translate(-50%, calc(-50% + ${translateY}px))`,
        opacity,
        width: PANEL_WIDTH,
        height: PANEL_HEIGHT,
        borderRadius: tokens.radius.window,
        backgroundColor: tokens.color.windowBg,
        border: `1px solid ${tokens.color.border}`,
        boxShadow: "0 20px 44px rgba(0,0,0,0.45)",
        overflow: "hidden",
      }}
    >
      <svg width={PANEL_WIDTH} height={PANEL_HEIGHT} style={{ position: "absolute", inset: 0 }}>
        {content.edges.map(([fromIdx, toIdx], i) => {
          const from = point(content.nodes[fromIdx]);
          const to = point(content.nodes[toIdx]);
          const t = flowPosition(local, FLOW_PERIOD_FRAMES);
          const dotX = from.x + (to.x - from.x) * t;
          const dotY = from.y + (to.y - from.y) * t;
          return (
            <g key={i}>
              <line x1={from.x} y1={from.y} x2={to.x} y2={to.y} stroke={tokens.color.border} strokeWidth={2} />
              <circle cx={dotX} cy={dotY} r={4} fill={tokens.color.accent} />
            </g>
          );
        })}
      </svg>

      {content.nodes.map((node, i) => {
        const { x, y } = point(node);
        const isActive = i === activeNodeIndex;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: x,
              top: y,
              transform: "translate(-50%, -50%)",
              padding: "8px 14px",
              borderRadius: 10,
              backgroundColor: isActive ? tokens.color.accentDim : tokens.color.windowBgAlt,
              border: `1.5px solid ${isActive ? tokens.color.accent : tokens.color.border}`,
              fontFamily: tokens.font.ui,
              fontWeight: 700,
              fontSize: 13,
              color: isActive ? tokens.color.text : tokens.color.textDim,
              whiteSpace: "nowrap",
              transition: "none",
            }}
          >
            {node.label}
          </div>
        );
      })}
    </div>
  );
};
