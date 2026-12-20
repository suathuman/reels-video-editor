import { useCurrentFrame, useVideoConfig, spring } from "remotion";
import { tokens } from "./designTokens";
import { fadeSlideUp, staggerFrame, scaleIn } from "./animations";
import { MockupPlacement, positionStyle } from "./types";

export interface PhoneMockupContent {
  liveLabel?: string;
  statusLines: string[];
  tilt?: boolean;
}

const TILT_SETTLE_FRAMES = 22;
const IDLE_SWAY_PERIOD_SEC = 3.2;
const IDLE_SWAY_DEG = 1.6;

// Tip 1 (spec section 2): a realistic phone frame slides in from the side with
// a dark chat/terminal-style screen inside; new status lines fade in on their
// own as they "arrive", independent of the phone's own entrance. `tilt` animates
// from flat to a 3D perspective lean on entrance (a real product-shot phone
// settling into place, not a static pre-tilted image), then keeps a small
// continuous idle sway so it never goes fully still, plus a glass reflection
// streak across the screen for a believable device-photo feel.
export const PhoneMockup: React.FC<{ content: PhoneMockupContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, translateY } = fadeSlideUp(local, fps, placement.durationInFrames, 60);
  const posStyle = positionStyle(placement.position ?? "right");
  const slideFrom = (placement.position ?? "right") === "left" ? -1 : 1;

  const tiltSettle = spring({ frame: local, fps, config: { damping: 13, mass: 0.7 }, durationInFrames: TILT_SETTLE_FRAMES });
  const idleSway = Math.sin((local / fps / IDLE_SWAY_PERIOD_SEC) * Math.PI * 2) * IDLE_SWAY_DEG;
  const tiltY = content.tilt ? -14 * tiltSettle + idleSway : 0;
  const tiltX = content.tilt ? 6 * tiltSettle + idleSway * 0.4 : 0;
  const tiltTransform = content.tilt ? `perspective(900px) rotateY(${tiltY}deg) rotateX(${tiltX}deg)` : "none";

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        ...posStyle,
        transform: `translateY(calc(-50% + ${translateY}px)) translateX(${(1 - opacity) * slideFrom * 40}px)`,
        opacity,
        width: 300,
        transformStyle: "preserve-3d",
      }}
    >
      <div style={{ transform: tiltTransform, transformStyle: "preserve-3d" }}>
      <div
        style={{
          position: "relative",
          borderRadius: 40,
          border: `8px solid #08080a`,
          backgroundColor: "#08080a",
          boxShadow: "0 24px 48px rgba(0,0,0,0.5)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            backgroundColor: tokens.color.windowBg,
            minHeight: 480,
            padding: "22px 18px",
            display: "flex",
            flexDirection: "column",
            gap: 14,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            <div
              style={{
                width: 9,
                height: 9,
                borderRadius: "50%",
                backgroundColor: tokens.color.success,
                boxShadow: `0 0 8px ${tokens.color.success}`,
              }}
            />
            <span
              style={{
                fontFamily: tokens.font.ui,
                fontSize: 15,
                fontWeight: 700,
                color: tokens.color.text,
              }}
            >
              {content.liveLabel ?? "live"}
            </span>
          </div>

          {content.statusLines.map((line, i) => {
            const lineDelay = staggerFrame(i, 10);
            const { opacity: lineOpacity, translateY: lineY } = scaleIn(local - lineDelay, fps, placement.durationInFrames);
            return (
              <div
                key={i}
                style={{
                  opacity: local >= lineDelay ? lineOpacity : 0,
                  transform: `translateY(${lineY}px)`,
                  fontFamily: tokens.font.mono,
                  fontSize: 14,
                  lineHeight: 1.5,
                  color: tokens.color.textDim,
                  backgroundColor: "rgba(255,255,255,0.04)",
                  border: `1px solid ${tokens.color.border}`,
                  borderRadius: 10,
                  padding: "8px 12px",
                }}
              >
                {line}
              </div>
            );
          })}
        </div>
        <div
          style={{
            position: "absolute",
            inset: 0,
            background: "linear-gradient(115deg, rgba(255,255,255,0.16) 0%, transparent 32%, transparent 100%)",
            pointerEvents: "none",
          }}
        />
      </div>
      </div>
    </div>
  );
};
