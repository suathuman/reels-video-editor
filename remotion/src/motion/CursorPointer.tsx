import { interpolate, spring, useVideoConfig } from "remotion";
import { lightTokens } from "./designTokens";

// A cursor that glides to a target point and "clicks" it (ripple + a small
// press-down bump) — the "someone is actually using this app" realism seen in
// real product-demo screen recordings, not just a static screenshot.
export const CursorPointer: React.FC<{
  frame: number;
  from: { x: number; y: number };
  to: { x: number; y: number };
  moveDurationFrames?: number;
}> = ({ frame, from, to, moveDurationFrames = 20 }) => {
  const { fps } = useVideoConfig();
  const moveProgress = interpolate(frame, [0, moveDurationFrames], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const eased = moveProgress < 1 ? 1 - (1 - moveProgress) ** 3 : 1;
  const x = from.x + (to.x - from.x) * eased;
  const y = from.y + (to.y - from.y) * eased;

  const framesSinceArrival = frame - moveDurationFrames;
  const clickBump = framesSinceArrival >= 0 ? spring({ frame: framesSinceArrival, fps, config: { damping: 6, mass: 0.3 }, durationInFrames: 8 }) : 0;
  const pressScale = 1 - Math.sin(Math.min(1, clickBump) * Math.PI) * 0.22;

  const rippleProgress =
    framesSinceArrival >= 0 ? interpolate(framesSinceArrival, [0, 18], [0, 1], { extrapolateRight: "clamp" }) : 0;

  return (
    <div style={{ position: "absolute", left: x, top: y, transform: "translate(-15%, -10%)" }}>
      {framesSinceArrival >= 0 ? (
        <div
          style={{
            position: "absolute",
            left: 10,
            top: 8,
            width: 30,
            height: 30,
            borderRadius: "50%",
            border: `2px solid ${lightTokens.color.accentTerracotta}`,
            opacity: 1 - rippleProgress,
            transform: `translate(-50%, -50%) scale(${0.4 + rippleProgress * 1.6})`,
          }}
        />
      ) : null}
      <svg width="28" height="28" viewBox="0 0 24 24" style={{ transform: `scale(${pressScale})`, transformOrigin: "10% 8%" }}>
        <path
          d="M4 2 L4 20 L9 15.5 L12.5 22 L15 20.5 L11.5 14 L18 13.5 Z"
          fill={lightTokens.color.inkNavy}
          stroke={lightTokens.color.bgCream}
          strokeWidth={1.2}
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
};
