// Shared prop shape for every mockup component in the motion-graphics system
// (spec section 5: startFrame/durationInFrames/content/position, parametric
// so a future package.json-style config can drive scene composition).
export type MockupPosition = "left" | "right" | "center";

export interface MockupPlacement {
  startFrame: number;
  durationInFrames: number;
  position?: MockupPosition;
}

export const positionStyle = (position: MockupPosition | undefined): React.CSSProperties => {
  switch (position) {
    case "left":
      return { left: 48, right: "auto" };
    case "center":
      return { left: "50%", transform: "translateX(-50%)" };
    case "right":
    default:
      return { right: 48, left: "auto" };
  }
};
