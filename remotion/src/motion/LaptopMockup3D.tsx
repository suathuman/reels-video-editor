import { useCurrentFrame, useVideoConfig, spring } from "remotion";
import { tokens } from "./designTokens";
import { fadeSlideUp } from "./animations";
import { MockupPlacement } from "./types";

export interface LaptopMockupContent {
  screenLabel?: string;
  screenLines?: string[];
}

const OPEN_DURATION_FRAMES = 28;
const BASE_TILT_DEG = 55; // how far the keyboard deck reclines away from camera —
// shallow enough that the deck actually reads as a visible surface, not a sliver
const CLOSED_LID_DEG = 55; // matches base — lid lying flat/closed on top of it
const OPEN_LID_DEG = 6; // nearly upright, slight recline, facing camera

const LAPTOP_WIDTH = 310;
const BASE_DEPTH = 210;
const LID_HEIGHT = 200;
const HINGE_TOP = 130;
const GLARE_PERIOD_FRAMES = 90;
const CURSOR_BLINK_FRAMES = 16;

// A laptop that actually opens — lid rotates around a real shared hinge line
// with the base (both start at the same angle when "closed"), rather than a
// pre-opened static render. Screen content fades in once the lid is mostly up.
export const LaptopMockup3D: React.FC<{ content: LaptopMockupContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames) return null;

  const { opacity, translateY } = fadeSlideUp(local, fps, placement.durationInFrames, 30);
  const openProgress = spring({ frame: local, fps, config: { damping: 15, mass: 0.85 }, durationInFrames: OPEN_DURATION_FRAMES });
  const lidAngle = CLOSED_LID_DEG - (CLOSED_LID_DEG - OPEN_LID_DEG) * openProgress;
  const screenOpacity = Math.max(0, Math.min(1, (openProgress - 0.55) / 0.45));
  // Once fully open the screen keeps a slow glare sweep + blinking caret so
  // it never sits fully still for the remainder of the hold.
  const fullyOpen = openProgress >= 0.98;
  const glareT = fullyOpen ? (local % GLARE_PERIOD_FRAMES) / GLARE_PERIOD_FRAMES : 0;
  const cursorOn = fullyOpen && Math.floor(local / CURSOR_BLINK_FRAMES) % 2 === 0;

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        transform: `translate(-50%, calc(-50% + ${translateY}px))`,
        opacity,
        width: LAPTOP_WIDTH + 90,
        height: 340,
        perspective: 1300,
      }}
    >
      {/* Base / keyboard deck — reclines away from camera, hinge at its top edge */}
      <div
        style={{
          position: "absolute",
          top: HINGE_TOP,
          left: "50%",
          width: LAPTOP_WIDTH,
          height: BASE_DEPTH,
          transformOrigin: "50% 0%",
          transform: `translateX(-50%) rotateX(${BASE_TILT_DEG}deg)`,
          background: "linear-gradient(180deg, #2a2a30 0%, #111114 70%)",
          borderRadius: "4px 4px 14px 14px",
          border: "1px solid rgba(255,255,255,0.08)",
          boxShadow: "0 30px 50px rgba(0,0,0,0.5)",
        }}
      />

      {/* Lid / screen — same hinge line as the base's top edge */}
      <div
        style={{
          position: "absolute",
          top: HINGE_TOP,
          left: "50%",
          width: LAPTOP_WIDTH,
          height: LID_HEIGHT,
          transformOrigin: "50% 0%",
          transform: `translateX(-50%) rotateX(${lidAngle}deg)`,
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            backgroundColor: "#08080a",
            borderRadius: "10px 10px 3px 3px",
            border: "7px solid #08080a",
            boxSizing: "border-box",
            position: "relative",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundColor: tokens.color.windowBg,
              opacity: screenOpacity,
              padding: 20,
              display: "flex",
              flexDirection: "column",
              gap: 9,
            }}
          >
            {content.screenLabel ? (
              <div style={{ fontFamily: tokens.font.ui, fontWeight: 700, color: tokens.color.text, fontSize: 18 }}>
                {content.screenLabel}
              </div>
            ) : null}
            {(content.screenLines ?? []).map((line, i, arr) => (
              <div key={i} style={{ fontFamily: tokens.font.mono, fontSize: 15, color: tokens.color.textDim }}>
                {line}
                {i === arr.length - 1 && cursorOn ? (
                  <span style={{ display: "inline-block", width: 7, height: 13, backgroundColor: tokens.color.textDim, marginLeft: 5, verticalAlign: "-2px" }} />
                ) : null}
              </div>
            ))}
          </div>
          <div
            style={{
              position: "absolute",
              inset: 0,
              background: `linear-gradient(120deg, transparent ${glareT * 140 - 40}%, rgba(255,255,255,0.16) ${glareT * 140 - 20}%, transparent ${glareT * 140}%)`,
              opacity: screenOpacity,
              pointerEvents: "none",
            }}
          />
        </div>
      </div>
    </div>
  );
};
