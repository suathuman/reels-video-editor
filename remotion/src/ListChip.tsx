import { useCurrentFrame, useVideoConfig } from "remotion";
import { ReelPackage } from "./types";
import { measuredEnter, measuredExit } from "./motion/animations";

export const ListChip: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const overlay = pkg.list_overlay;
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!overlay || overlay.items.length === 0) {
    return null;
  }

  const startFrame = Math.round(overlay.start_sec * fps);
  const perItemFrames = Math.round(overlay.per_item_sec * fps);
  const totalFrames = perItemFrames * overlay.items.length;
  const localFrame = frame - startFrame;

  if (localFrame < 0 || localFrame >= totalFrames) {
    return null;
  }

  const index = Math.min(Math.floor(localFrame / perItemFrames), overlay.items.length - 1);
  const withinItemFrame = localFrame - index * perItemFrames;
  // Measured curve (M6: "8 frame slide-in... overshoot yok"), not spring() —
  // 2026-07-17 system-wide pass, see animations.ts.
  const enter = measuredEnter(withinItemFrame, 0, 8);
  const exit = measuredExit(withinItemFrame, perItemFrames, 6);
  const progress = Math.min(enter, exit);

  return (
    <div
      style={{
        position: "absolute",
        top: "12%",
        left: 60,
        opacity: progress,
        transform: `translateX(${(1 - progress) * -24}px)`,
        backgroundColor: "rgba(0,0,0,0.55)",
        borderRadius: 12,
        padding: "10px 22px",
        fontFamily: "sans-serif",
        fontWeight: 700,
        fontSize: 32,
        color: "white",
      }}
    >
      {overlay.items[index]}
    </div>
  );
};
