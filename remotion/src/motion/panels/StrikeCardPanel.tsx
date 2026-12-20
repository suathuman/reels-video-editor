import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, shineText, StatusTicker, themeOf } from "./panelKit";

// 2026-12-16: letter tile removed (looked like a placeholder logo); the struck word itself is the picture.
// P3 — "this is crossed out" card. Rebuilt 2026-12-13 (docs/research/2026-12-13-panel-motion-premium.md §1 P3,
// §2.5 warning/mistake recipe):
//  - strike geometry is sized to the NAME (−4%→104% of its estimated width, rising −6°), stroke 0.11×font —
//    the old fixed-viewBox line overshot short names and under-covered long ones
//  - the struck name dims to 45% after the line lands (it should feel dead) instead of a neon glow pulse
//  - strike colour #B5271E on cream (5.59:1) / #FF6B5E on dark; unique gradient ids via useId()
//  - `subtitle` = the correction, entering after the strike; StatusTicker replaces the hard-coded
//    "veraltet/ersetzt/nicht mehr nötig" tag
// Kept: two-beat reveal (card arrives, THEN the line draws after 9 frames), first-panel skip.
const STRIKE_DRAW_FRAMES = 8;
const STRIKE_START_DELAY_FRAMES = 9;
const TEXT_STAGGER_FRAMES = 4;

export const StrikeCardPanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const name = content.brandName ?? "";
  const nameSize = fitLine(name, PANEL_SAFE_W - 60, 150, 52, 0.6);
  const strikeStart = skipEntranceStagger ? 0 : STRIKE_START_DELAY_FRAMES;
  const draw = skipEntranceStagger ? 1 : Math.min(1, Math.max(0, (frame - strikeStart) / STRIKE_DRAW_FRAMES));
  const landed = strikeStart + STRIKE_DRAW_FRAMES;
  const dim = skipEntranceStagger ? 0.62 : 1 - 0.38 * measuredEnter(frame, landed + 4, 6);
  const glint = ((frame % 54) / 54) * 170 - 35; // a light runs along the line, the struck word stays dead
  const after = (extra: number) => (skipEntranceStagger ? 1 : measuredEnter(frame, landed + extra));


  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={dark ? 0.3 : 0.12} color={theme.danger} />

      <SafePanelFrame gap={28}>
        <div style={{ display: "flex", alignItems: "center", gap: 32 }}>
          <div style={{ position: "relative" }}>
            <span
              style={{
                fontFamily: lightTokens.font.sans,
                fontWeight: 800,
                fontSize: nameSize,
                letterSpacing: "-0.02em",
                color: theme.text,
                whiteSpace: "nowrap",
                opacity: (skipEntranceStagger ? 1 : measuredEnter(frame, TEXT_STAGGER_FRAMES)) * dim,
              }}
            >
              {name}
            </span>
            {/* sized by the rendered word itself, not by an estimate */}
            <div
              style={{
                position: "absolute",
                left: "-4%",
                width: "108%",
                top: "51%",
                height: Math.max(6, nameSize * 0.075),
                borderRadius: 999,
                background: `linear-gradient(90deg, ${theme.danger} ${glint - 14}%, ${dark ? "#FFC9C2" : "#F0685C"} ${glint}%, ${theme.danger} ${glint + 14}%)`,
                transform: "rotate(-6deg)",
                clipPath: `inset(0 ${(1 - draw) * 100}% 0 0 round 999px)`,
              }}
            />
          </div>
        </div>

        {content.subtitle ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 700,
              fontSize: PANEL_TYPE.line,
              color: theme.text,
              textAlign: "center",
              maxWidth: PANEL_SAFE_W,
              opacity: after(4),
              transform: `translateY(${(1 - after(4)) * 24}px)`,
            }}
          >
            <span style={{ color: theme.accentText }}>→ </span>
            <span style={shineText(Math.max(0, frame - landed), theme.text, theme.accentText)}>{content.subtitle}</span>
          </div>
        ) : null}

        <div style={{ opacity: after(10) }}>
          <StatusTicker lines={content.statusLines} frame={Math.max(0, frame - landed)} fps={fps} theme={theme} color={theme.danger} />
        </div>
      </SafePanelFrame>
    </div>
  );
};
