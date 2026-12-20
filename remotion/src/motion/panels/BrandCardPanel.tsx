import { Img } from "remotion";
import { lightTokens } from "../designTokens";
import { kenBurnsScale, pulse, measuredEnter } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, shineText, StatusTicker, themeOf } from "./panelKit";

// 2026-12-16: without a real logo there is NO tile any more — a letter in a box read as an unknown brand logo.
// P2 — brand/tool card. 2026-12-14 (owner decision): content.src = a real logo from the vendored
// CC0 Simple Icons library (/public/logos/<slug>.svg, set by plan_beats only for brands SPOKEN in the video),
// shown unmodified in brand colour on a neutral white tile; without src -> the generic initial tile. Rebuilt 2026-12-13
// (docs/research/2026-12-13-panel-motion-premium.md §1 P2):
//  - centred in the readable band (y 288-720) via SafePanelFrame instead of the full 768 box (105px too high)
//  - icon tile 128px (was 68 = favicon size), name fit-to-width 72→48px so long German names never overflow
//  - `subtitle` = what the tool DOES (from the script) at 36px; the old 18px "im Fokus/bestätigt/aktiv" tag
//    (identical in every video) is replaced by StatusTicker (status_lines, or non-verbal activity)
//  - Ken Burns on the background only; glow visible now (isolation on the root), lower on cream
// Kept: icon-before-text stagger (M3), breathing icon + ground shadow (M8 ambient motion).
const TEXT_STAGGER_FRAMES = 4;
const SUB_STAGGER_FRAMES = 8;
const TICKER_STAGGER_FRAMES = 12;
const BREATHE_PERIOD_FRAMES = 50;
const ICON = 190;

export const BrandCardPanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathePulse = pulse(frame, BREATHE_PERIOD_FRAMES);
  const name = content.brandName ?? "";
  const logo = content.src && content.src.startsWith("/public/logos/") ? content.src : undefined;
  const nameSize = fitLine(name, PANEL_SAFE_W - (logo ? ICON + 40 : 0), logo ? 128 : 150, 48, 0.6);
  const fade = (delay: number) => (skipEntranceStagger ? 1 : measuredEnter(frame, delay));

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.35 : 0.18) + breathePulse * 0.1} color={lightTokens.color.accentTerracotta} />

      <SafePanelFrame gap={26}>
        <div style={{ display: "flex", alignItems: "center", gap: 32 }}>
          {logo ? (
          <div
            style={{
              width: ICON,
              height: ICON,
              borderRadius: 44,
              background: "linear-gradient(160deg, #FFFFFF 0%, #F3F1EC 100%)",
              border: "1px solid rgba(255,255,255,0.3)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
              transform: `scale(${1 + breathePulse * 0.04})`,
              boxShadow: [
                "0 18px 36px rgba(0,0,0,0.22)",
                `0 0 ${18 + breathePulse * 14}px rgba(227,165,131,0.55)`,
                "inset 0 1px 0 rgba(255,255,255,0.4)",
              ].join(", "),
            }}
          >
            <Img src={logo} style={{ width: ICON * 0.58, height: ICON * 0.58, objectFit: "contain" }} />
          </div>
          ) : null}
          <span
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 800,
              fontSize: nameSize,
              letterSpacing: "-0.02em",
              ...shineText(frame, theme.text, theme.accentText),
              whiteSpace: "nowrap",
              opacity: fade(TEXT_STAGGER_FRAMES),
            }}
          >
            {name}
          </span>
        </div>

        {content.subtitle ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 600,
              fontSize: PANEL_TYPE.line,
              color: theme.text2,
              textAlign: "center",
              maxWidth: PANEL_SAFE_W,
              opacity: fade(SUB_STAGGER_FRAMES),
            }}
          >
            {content.subtitle}
          </div>
        ) : null}

        <div style={{ opacity: fade(TICKER_STAGGER_FRAMES) }}>
          <StatusTicker lines={content.statusLines} frame={frame} fps={fps} theme={theme} />
        </div>
      </SafePanelFrame>
    </div>
  );
};
