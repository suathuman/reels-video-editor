import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, hashNoise } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { PANEL_ROOT, PANEL_SAFE, PANEL_TYPE, StatusTicker, themeOf } from "./panelKit";
import { useContext } from "react";
import { useCurrentFrame } from "remotion";
import { ForegroundRevealContext, useCtaProgress, usePanelBottom } from "./panelKit";

// P6 — 3D object. Reworked 2026-12-13 (docs/research/2026-12-13-panel-motion-premium.md §1 P6):
//  - status readout + label moved INTO the readable band (old status line sat at y≈77 under the platform UI,
//    the label at y≈660-706 ran into the seam caption); both >= 32px (were 18/20px)
//  - turntable oscillation ±28° + non-periodic hashNoise sway instead of an endless 360° screensaver spin
//  - faces are shaded from their angle to a fixed key light, so the lit side stays lit as it turns (static
//    face colours while rotating were the main reason the cube read as fake)
//  - StatusTicker shows status_lines or non-verbal activity (old "wird geladen… / rendert… / bereit ✓")
// The research recommends retiring this as a default panel — prefer a content-specific panel type.
const LABEL_STAGGER_FRAMES = 5;
const TURN_PERIOD_SEC = 5.5;
const BOB_PERIOD_SEC = 2.6;
const BOB_AMPLITUDE_PX = 8;
const BOX_W = 150;
const BOX_H = 176;
const BOX_D = 112;
const KEY_LIGHT_DEG = -35;

const shade = (faceAngleDeg: number) => 0.55 + 0.45 * Math.max(0, Math.cos(((faceAngleDeg - KEY_LIGHT_DEG) * Math.PI) / 180));

export const ObjectShowcasePanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const theme = themeOf(true);
  const revealAt = useContext(ForegroundRevealContext);
  const globalFrame = useCurrentFrame();
  const fg = revealAt > 0 ? measuredEnter(globalFrame, revealAt) : 1;
  const bandBottom = usePanelBottom();
  const cta = useCtaProgress(); // CTA bar up: cube shrinks + rises, label hands over to the bar
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const t = frame / fps;
  const yaw = Math.sin((t / TURN_PERIOD_SEC) * Math.PI * 2) * 28 + hashNoise(frame, 7, 0.02) * 2;
  const bob = Math.sin((t / BOB_PERIOD_SEC) * Math.PI * 2);
  const fade = (d: number) => (skipEntranceStagger ? 1 : measuredEnter(frame, d)) * fg;

  const faces = [
    { tf: `translateZ(${BOX_D / 2}px)`, base: "#e8916b", w: BOX_W, h: BOX_H, ang: 0 },
    { tf: `rotateY(180deg) translateZ(${BOX_D / 2}px)`, base: "#e8916b", w: BOX_W, h: BOX_H, ang: 180 },
    { tf: `rotateY(90deg) translateZ(${BOX_W / 2}px)`, base: "#d97a52", w: BOX_D, h: BOX_H, ang: 90 },
    { tf: `rotateY(-90deg) translateZ(${BOX_W / 2}px)`, base: "#d97a52", w: BOX_D, h: BOX_H, ang: -90 },
    { tf: `rotateX(90deg) translateZ(${BOX_H / 2}px)`, base: "#f6c3a3", w: BOX_W, h: BOX_D, ang: null },
    { tf: `rotateX(-90deg) translateZ(${BOX_H / 2}px)`, base: "#4a2418", w: BOX_W, h: BOX_D, ang: null },
  ];
  // object centre in the readable band: between the ticker (top) and the label (bottom)
  const objCenterY = PANEL_SAFE.top + 216 - 70 * cta;
  const objScale = 1 - 0.22 * cta;

  return (
    <div style={{ ...PANEL_ROOT, perspective: 1600 }}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: "radial-gradient(90% 80% at 50% 62%, #1d1d1f 0%, #0B0B0C 58%, #000 100%)" }} />
      <GlowBackdrop opacity={0.35} color={lightTokens.color.accentTerracottaSoft} />

      <div style={{ position: "absolute", top: PANEL_SAFE.top + 12, left: 0, right: 0, display: "flex", justifyContent: "center", opacity: fade(LABEL_STAGGER_FRAMES) }}>
        <StatusTicker lines={content.statusLines} frame={frame} fps={fps} theme={theme} />
      </div>

      <div
        style={{
          position: "absolute",
          left: "50%",
          top: objCenterY + (BOX_H / 2) * objScale + 26,
          width: 200,
          height: 28,
          marginLeft: -100,
          borderRadius: "50%",
          backgroundColor: "black",
          opacity: (0.5 - bob * 0.15) * fg,
          filter: "blur(12px)",
          transform: `scale(${1 - bob * 0.1})`,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: "50%",
          top: objCenterY - BOX_H / 2,
          marginLeft: -BOX_W / 2,
          width: BOX_W,
          height: BOX_H,
          opacity: fg,
          transformStyle: "preserve-3d",
          transform: `translateY(${bob * BOB_AMPLITUDE_PX}px) scale(${objScale}) rotateX(-14deg) rotateY(${yaw}deg)`,
        }}
      >
        {faces.map((face, i) => (
          <div
            key={i}
            style={{
              position: "absolute",
              width: face.w,
              height: face.h,
              left: (BOX_W - face.w) / 2,
              top: (BOX_H - face.h) / 2,
              background: face.base,
              filter: `brightness(${face.ang === null ? (face.base === "#4a2418" ? 0.6 : 1.05) : shade(face.ang + yaw)})`,
              border: "1px solid rgba(0,0,0,0.22)",
              transform: face.tf,
            }}
          />
        ))}
      </div>

      {content.objectLabel ? (
        <div
          style={{
            position: "absolute",
            top: bandBottom - 76,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
            opacity: fade(LABEL_STAGGER_FRAMES + 4) * (1 - cta),
          }}
        >
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 700,
              fontSize: PANEL_TYPE.label + 4,
              color: theme.text,
              padding: "8px 26px",
              borderRadius: 999,
              backgroundColor: theme.chipBg,
              border: `1px solid ${theme.chipBorder}`,
            }}
          >
            {content.objectLabel}
          </div>
        </div>
      ) : null}
    </div>
  );
};
