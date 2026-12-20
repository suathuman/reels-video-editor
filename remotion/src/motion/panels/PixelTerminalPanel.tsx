import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { FONT_MONO, fitBlock } from "../../typography";
import { PANEL_COLOR, PANEL_ROOT, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, StatusTicker, themeOf } from "./panelKit";

// P1 — dark terminal, pixel-block title. Rebuilt 2026-12-13 (docs/research/2026-12-13-panel-motion-premium.md):
//  - everything readable lives in SafePanelFrame (the old `padding: 10%` resolved against WIDTH and put the
//    82px title at y≈186-272 — under the platform header — in every shipped video)
//  - Ken Burns only on the background layer, never on text (a 5% scale pushes text out of the safe band)
//  - title colour #F08A63 (7.47:1 on dark; old #C05A34 was 3.88:1), subtitle/readout >= 32px
//  - the cycling readout shows the beat's own status_lines; no lines -> non-verbal activity, never the old
//    "analysiere Muster…" filler that appeared in every video
//  - traffic-light dots dropped (occluded + the most recognisable "AI tutorial" cliché)
// Kept: M3 6-frame line stagger, scanline sweep + cursor blink as ambient motion (M8), first-panel skip.
const LINE_STAGGER_FRAMES = 6;
const lineOpacity = (frame: number, lineIndex: number, skip?: boolean) =>
  skip ? 1 : measuredEnter(frame, lineIndex * LINE_STAGGER_FRAMES);

const SCANLINE_PERIOD_FRAMES = 70;
const CURSOR_BLINK_FRAMES = 18;

export const PixelTerminalPanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const theme = themeOf(true);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const scanlineT = (frame % SCANLINE_PERIOD_FRAMES) / SCANLINE_PERIOD_FRAMES;
  const cursorOn = Math.floor(frame / CURSOR_BLINK_FRAMES) % 2 === 0;
  const title = content.title ?? "";
  const titleSize = fitBlock(title, PANEL_SAFE_W - 240, /* room for the cursor */ content.subtitle ? 200 : 250, 168, PANEL_TYPE.titleMin, 0.62, 1.04);

  return (
    <div style={{ ...PANEL_ROOT, background: PANEL_COLOR.terminal.edge }}>
      {/* background layer: the only thing Ken Burns touches */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          transform: `scale(${scale})`,
          background: PANEL_COLOR.terminal.bg,
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: [
            "linear-gradient(180deg, rgba(255,255,255,0.04) 0%, transparent 30%)",
            "radial-gradient(90% 70% at 100% 100%, rgba(0,0,0,0.42) 0%, transparent 60%)",
          ].join(", "),
        }}
      />
      <GlowBackdrop opacity={0.4} color={lightTokens.color.accentTerracottaSoft} />
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: `${scanlineT * 100}%`,
          height: "18%",
          background: "linear-gradient(180deg, transparent, rgba(255,255,255,0.05), transparent)",
        }}
      />

      <SafePanelFrame
        gap={26}
        style={{
          boxSizing: "border-box",
          border: `2px solid ${theme.chipBorder}`,
          borderRadius: 34,
          background: "rgba(255,255,255,0.035)",
          boxShadow: "0 24px 60px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.12)",
        }}
      >
        {content.subtitle ? (
          <div
            style={{
              padding: "8px 24px",
              borderRadius: 999,
              border: `1px solid ${theme.chipBorder}`,
              backgroundColor: theme.chipBg,
              fontFamily: lightTokens.font.mono,
              fontSize: PANEL_TYPE.mono,
              letterSpacing: "0.02em",
              color: theme.text2,
              opacity: lineOpacity(frame, 0, skipEntranceStagger),
            }}
          >
            {content.subtitle}
          </div>
        ) : null}

        <div
          style={{
            // 2026-12-16: the pixel font read as "2weite Rolle: Gackend" in 7 of 30 videos
            fontFamily: FONT_MONO,
            fontWeight: 800,
            letterSpacing: "-0.03em",
            fontSize: titleSize,
            maxWidth: PANEL_SAFE_W - 240, // the width the size was fitted for, or it spreads on one line into the border
            lineHeight: 1.04,
            textAlign: "center",
            color: theme.accentText,
            textShadow: "0 0 40px rgba(240,138,99,0.35)",
            opacity: lineOpacity(frame, content.subtitle ? 1 : 0, skipEntranceStagger),
          }}
        >
          {title}
          {/* takes no room, so the title stays centred */}
          <span
            style={{
              display: "inline-block",
              marginRight: "-0.54em",
              width: "0.42em",
              height: "0.82em",
              marginLeft: "0.12em",
              verticalAlign: "-0.06em",
              backgroundColor: theme.accentText,
              opacity: cursorOn ? 0.9 : 0,
            }}
          />
        </div>

        <div style={{ opacity: lineOpacity(frame, content.subtitle ? 2 : 1, skipEntranceStagger) }}>
          <StatusTicker lines={content.statusLines} lineSecs={content.lineSecs} frame={frame} fps={fps} theme={theme} />
        </div>
      </SafePanelFrame>
    </div>
  );
};
