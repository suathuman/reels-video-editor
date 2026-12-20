import { Img, useCurrentFrame } from "remotion";
import { StatusBadge as StatusBadgeData } from "./types";
import { FPS } from "./timing";
import { scaleIn } from "./motion/animations";

export const StatusBadge: React.FC<{ badge: StatusBadgeData; sceneFrom: number }> = ({
  badge,
  sceneFrom,
}) => {
  const frame = useCurrentFrame();

  const startFrame = Math.round(badge.start_sec * FPS) - sceneFrom;
  const durationFrames = Math.round(badge.duration_sec * FPS);
  const localFrame = frame - startFrame;

  if (localFrame < 0 || localFrame >= durationFrames) {
    return null;
  }

  // Measured curve (M6: "Aktif dot rengi değişimi: 5 frame fade"), not
  // spring() — 2026-07-17 system-wide pass, see animations.ts.
  const { opacity: progress, scale: scaleProgress } = scaleIn(localFrame, FPS, durationFrames);

  return (
    <div
      style={{
        position: "absolute",
        top: "39%",
        left: "50%",
        transform: `translateX(-50%) scale(${scaleProgress})`,
        opacity: progress,
        display: "flex",
        alignItems: "center",
        gap: 10,
        backgroundColor: "rgba(20,20,26,0.8)",
        borderRadius: 999,
        padding: "10px 24px",
      }}
    >
      {badge.icon_src ? (
        <Img src={badge.icon_src} style={{ width: 28, height: 28, borderRadius: 6 }} />
      ) : null}
      <span
        style={{
          fontFamily: "sans-serif",
          fontWeight: 700,
          fontSize: 26,
          color: "white",
        }}
      >
        {badge.label}
      </span>
    </div>
  );
};
