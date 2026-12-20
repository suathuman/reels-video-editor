import { useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { fadeSlideUp } from "./animations";
import { MockupPlacement } from "./types";

export interface ModelViewer3DContent {
  label?: string;
}

const ROTATION_PERIOD_SEC = 7;
const BOB_PERIOD_SEC = 2.4;
const BOB_AMPLITUDE_PX = 13;
const BOX_W = 176;
const BOX_H = 216;
const BOX_D = 132;
const PANEL_SIZE = 440;

// A real shaded cuboid (6 distinct faces, lit as if from above-front) instead
// of a flat 4-panel loop — plus a gentle idle bob with a ground shadow that
// breathes with it, so it reads as a floating product render, not a spinning
// decal. Still pure CSS 3D (no three.js), but built to hold up as the
// system's main "3D mockup" moment, not a placeholder.
export const ModelViewer3D: React.FC<{ content: ModelViewer3DContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, translateY } = fadeSlideUp(local, fps, placement.durationInFrames, 30);
  const t = frame / fps;
  const rotationDeg = ((t / ROTATION_PERIOD_SEC) % 1) * 360;
  const bob = Math.sin((t / BOB_PERIOD_SEC) * Math.PI * 2);
  const bobPx = bob * BOB_AMPLITUDE_PX;
  const shadowScale = 1 - bob * 0.12;
  const shadowOpacity = 0.4 - bob * 0.14;

  const faces: { transform: string; color: string; width: number; height: number }[] = [
    { transform: `translateZ(${BOX_D / 2}px)`, color: "#e8916b", width: BOX_W, height: BOX_H }, // front — brightest
    { transform: `rotateY(180deg) translateZ(${BOX_D / 2}px)`, color: "#6b3324", width: BOX_W, height: BOX_H }, // back
    { transform: `rotateY(90deg) translateZ(${BOX_W / 2}px)`, color: "#c06840", width: BOX_D, height: BOX_H }, // right
    { transform: `rotateY(-90deg) translateZ(${BOX_W / 2}px)`, color: "#a85940", width: BOX_D, height: BOX_H }, // left
    { transform: `rotateX(90deg) translateZ(${BOX_H / 2}px)`, color: "#f2b491", width: BOX_W, height: BOX_D }, // top — key light
    { transform: `rotateX(-90deg) translateZ(${BOX_H / 2}px)`, color: "#4a2418", width: BOX_W, height: BOX_D }, // bottom
  ];

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: `translate(-50%, calc(-50% + ${translateY}px))`,
        opacity,
        width: PANEL_SIZE,
        height: PANEL_SIZE,
        borderRadius: tokens.radius.window,
        backgroundColor: tokens.color.windowBg,
        border: `1px solid ${tokens.color.border}`,
        boxShadow: "0 28px 60px rgba(0,0,0,0.5)",
        overflow: "hidden",
        perspective: 1000,
      }}
    >
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `linear-gradient(${tokens.color.border} 1px, transparent 1px), linear-gradient(90deg, ${tokens.color.border} 1px, transparent 1px)`,
          backgroundSize: "30px 30px",
          opacity: 0.4,
        }}
      />

      <div
        style={{
          position: "absolute",
          bottom: 108,
          left: "50%",
          width: 210,
          height: 34,
          borderRadius: "50%",
          backgroundColor: "black",
          opacity: shadowOpacity,
          filter: "blur(10px)",
          transform: `translateX(-50%) scale(${shadowScale})`,
        }}
      />

      <div
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          width: BOX_W,
          height: BOX_H,
          transformStyle: "preserve-3d",
          transform: `translate(-50%, calc(-50% + ${bobPx}px)) rotateX(-16deg) rotateY(${rotationDeg}deg)`,
        }}
      >
        {faces.map((face, i) => (
          <div
            key={i}
            style={{
              position: "absolute",
              width: face.width,
              height: face.height,
              left: (BOX_W - face.width) / 2,
              top: (BOX_H - face.height) / 2,
              backgroundColor: face.color,
              border: "1px solid rgba(0,0,0,0.25)",
              transform: face.transform,
            }}
          />
        ))}
      </div>

      {content.label ? (
        <div
          style={{
            position: "absolute",
            bottom: 22,
            left: 0,
            right: 0,
            textAlign: "center",
            fontFamily: tokens.font.mono,
            fontSize: 18,
            fontWeight: 600,
            color: tokens.color.textDim,
          }}
        >
          {content.label}
        </div>
      ) : null}
    </div>
  );
};
