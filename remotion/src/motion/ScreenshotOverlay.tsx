import { Img, OffthreadVideo, useCurrentFrame, useVideoConfig, spring } from "remotion";
import { tokens } from "./designTokens";
import { MacWindowChrome } from "./MacWindowChrome";
import { scaleIn, kenBurnsScale } from "./animations";
import { GlowBackdrop } from "./GlowBackdrop";
import { CursorPointer } from "./CursorPointer";
import { ClaudeCodePanel, ClaudeCodePanelContent } from "./ClaudeCodePanel";

// Corrected against real reference footage (the user's own past reels): there is
// no dramatic slide-in swoop and no fixed alternating left/right rule — real
// screenshots/logos simply fade+scale in (~250-300ms), hold, fade+scale out,
// positioned wherever fits the shot (top strip, dead center, or a small corner)
// without covering the face. This one component covers every mockup type that
// turned out to just be "a real screenshot in a frame" once actually inspected
// frame-by-frame: CLI/terminal captures, website/app screenshots, logo cards.
export type ChromeStyle = "none" | "browser" | "terminal" | "logo-card";
export type MediaPosition = "top" | "center" | "corner-tl" | "corner-tr";

export interface ScreenshotOverlayContent {
  src?: string;
  chrome?: ChromeStyle;
  title?: string;
  // Premium upgrades — real motion instead of a still image, per explicit
  // feedback ("AI panel açılıp klavyeden yazıyor gibi olsun").
  claudePanel?: ClaudeCodePanelContent;
  cursorClick?: { from: { x: number; y: number }; to: { x: number; y: number } };
  glow?: boolean;
  // 3D flip-in: card tips down from a vertical hinge at its top edge instead
  // of a flat fade+scale — a "more advanced 3D" entrance for the mockup system.
  entrance3D?: boolean;
}

export interface ScreenshotPlacement {
  startFrame: number;
  durationInFrames: number;
  position?: MediaPosition;
}

const isVideoSrc = (src: string) => /\.(mp4|mov|webm)$/i.test(src);

const boxStyleForPosition = (position: MediaPosition): React.CSSProperties => {
  switch (position) {
    case "center":
      return { top: "50%", left: "50%", width: "82%", transform: "translate(-50%, -50%)" };
    case "corner-tl":
      return { top: 64, left: 40, width: "46%" };
    case "corner-tr":
      return { top: 64, right: 40, width: "46%" };
    case "top":
    default:
      return { top: 90, left: "50%", width: "78%", transform: "translateX(-50%)" };
  }
};

export const ScreenshotOverlay: React.FC<{
  content: ScreenshotOverlayContent;
  placement: ScreenshotPlacement;
}> = ({ content, placement }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, scale } = scaleIn(local, fps, placement.durationInFrames);
  const chrome = content.chrome ?? "none";
  const box = boxStyleForPosition(placement.position ?? "top");
  const existingTransform = box.transform ? `${box.transform} ` : "";

  const flipProgress = content.entrance3D
    ? spring({ frame: local, fps, config: { damping: 14, mass: 0.6 }, durationInFrames: 16 })
    : 1;
  const flipDeg = content.entrance3D ? -78 * (1 - flipProgress) : 0;
  const flipTransform = content.entrance3D ? `perspective(1000px) rotateX(${flipDeg}deg) ` : "";
  const flipOrigin: React.CSSProperties = content.entrance3D ? { transformOrigin: "50% 0%" } : {};

  // Real screenshots/logos get a continuous slow Ken Burns for the whole
  // hold (ANIMATION-SYSTEM.md's M4 rule) so they never sit fully still once
  // the entrance settles — direction ties to the placement's startFrame so
  // consecutive beats don't all zoom the same way.
  const mediaZoomDirection: 1 | -1 = Math.floor(placement.startFrame / 30) % 2 === 0 ? 1 : -1;
  const mediaScale = kenBurnsScale(local, placement.durationInFrames, mediaZoomDirection, 1.0, 1.06);
  const media = content.src ? (
    isVideoSrc(content.src) ? (
      <OffthreadVideo src={content.src} style={{ width: "100%", display: "block", transform: `scale(${mediaScale})` }} />
    ) : (
      <Img src={content.src} style={{ width: "100%", display: "block", transform: `scale(${mediaScale})` }} />
    )
  ) : null;

  if (content.claudePanel) {
    return (
      <div
        style={{
          position: "absolute",
          ...box,
          transform: `${existingTransform}scale(${scale})`,
          opacity,
        }}
      >
        <ClaudeCodePanel frame={local} fps={fps} content={content.claudePanel} />
      </div>
    );
  }

  if (chrome === "logo-card") {
    return (
      <div
        style={{
          position: "absolute",
          ...box,
          ...flipOrigin,
          transform: `${existingTransform}${flipTransform}scale(${scale})`,
          opacity,
          width: 220,
          backgroundColor: tokens.color.windowBg,
          border: `1px solid ${tokens.color.border}`,
          borderRadius: tokens.radius.card,
          boxShadow: "0 16px 34px rgba(0,0,0,0.4)",
          padding: "20px 18px",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 12,
        }}
      >
        {content.glow ? <GlowBackdrop opacity={opacity} /> : null}
        <div style={{ width: 120, height: 68, display: "flex", alignItems: "center", justifyContent: "center" }}>
          {media}
        </div>
        {content.title ? (
          <div
            style={{
              fontFamily: tokens.font.ui,
              fontWeight: 700,
              fontSize: 17,
              color: tokens.color.text,
              textAlign: "center",
            }}
          >
            {content.title}
          </div>
        ) : null}
      </div>
    );
  }

  return (
    <div
      style={{
        position: "absolute",
        ...box,
        ...flipOrigin,
        transform: `${existingTransform}${flipTransform}scale(${scale})`,
        opacity,
        borderRadius: tokens.radius.window,
        overflow: "hidden",
        boxShadow: "0 20px 44px rgba(0,0,0,0.45)",
        border: `1px solid ${tokens.color.border}`,
      }}
    >
      {content.glow ? <GlowBackdrop opacity={opacity} /> : null}
      {chrome === "terminal" ? <MacWindowChrome title={content.title} /> : null}
      {chrome === "browser" ? (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            padding: "10px 14px",
            backgroundColor: "#e9e9ea",
            borderBottom: `1px solid ${tokens.color.border}`,
          }}
        >
          <div style={{ display: "flex", gap: 6 }}>
            <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#ff5f56" }} />
            <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#ffbd2e" }} />
            <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#27c93f" }} />
          </div>
          <div
            style={{
              flex: 1,
              backgroundColor: "white",
              borderRadius: 6,
              padding: "3px 10px",
              fontFamily: tokens.font.ui,
              fontSize: 12,
              color: "#666",
            }}
          >
            {content.title ?? ""}
          </div>
        </div>
      ) : null}
      {media}
      {content.cursorClick ? (
        <CursorPointer frame={local} from={content.cursorClick.from} to={content.cursorClick.to} />
      ) : null}
    </div>
  );
};
