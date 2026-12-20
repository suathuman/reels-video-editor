import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, popIn, pulse } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitBlock, fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, themeOf, tint, useCtaProgress, useEntranceStart } from "./panelKit";
import { splitLabel } from "./dataKit";

// before_after (2026-12-14) — a change from one state to another ("3 Wochen" -> "1 Nachmittag",
// "19.000 €" -> "20 €", "8 Tools" -> "1 Tool"). Any topic.
//   statusLines = exactly 2 lines "Label: value" — [0] before, [1] after ("Vorher: 3 Wochen", "Jetzt: 1 Nachmittag")
//   title       = optional heading
// Motion: BEFORE card lands, gets struck through; the arrow draws; the AFTER card pops in with a small
// non-spring overshoot (POP_EASING). Afterwards dashes keep flowing along the arrow and the AFTER card's
// glow breathes (M8).
const BEFORE_W = 375;
const AFTER_W = 425; // the result is the message -> bigger card

export const BeforeAfterPanel: React.FC<PanelProps> = ({ frame, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathe = pulse(frame, 50);
  const roomy = 1 - useCtaProgress(); // cards get flatter when the CTA bar takes the bottom of the band
  const start = useEntranceStart(skipEntranceStagger);
  const settled = start === null;
  const f = settled ? 0 : frame - start;
  const lines = content.statusLines ?? [];
  const before = splitLabel(lines[0] ?? "");
  const after = splitLabel(lines[1] ?? "");
  const appear = (d: number) => (settled ? 1 : measuredEnter(f, d));
  const strike = settled ? 1 : measuredEnter(f, 8, 8);
  const arrow = settled ? 1 : measuredEnter(f, 12, 10);
  const pop = settled ? 1 : popIn(f, 18, 12);
  const dashShift = -(frame * 2) % 28;
  const arrowW = PANEL_SAFE_W - BEFORE_W - AFTER_W - 20;
  // two lines allowed: "stundenlange Arbeit" on one line was 30 px, unreadable under its strike
  const valSize = (s: string, w: number) => fitBlock(s, w - 48, 150 - 40 * (1 - roomy), 96, 36, 0.62, 1.06);

  const card = (lab: string, val: string, isAfter: boolean) => (
    <div
      style={{
        width: isAfter ? AFTER_W : BEFORE_W,
        padding: isAfter ? `${20 + 36 * roomy}px 20px ${24 + 38 * roomy}px` : `${14 + 26 * roomy}px 20px ${18 + 28 * roomy}px`,
        boxSizing: "border-box",
        borderRadius: 26,
        background: isAfter ? theme.accentFill : theme.chipBg,
        border: `2px solid ${isAfter ? theme.accentFill : theme.chipBorder}`,
        boxShadow: isAfter ? `0 16px ${30 + breathe * 20}px ${tint(theme.accentFill, 0.35 + breathe * 0.15)}` : "none",
        textAlign: "center",
        position: "relative",
        overflow: "hidden",
      }}
    >
      {/* a light keeps crossing the result: without a title the panel stood still for 1.7 s (M8, 2026-12-17) */}
      {isAfter ? <div style={{ position: "absolute", top: -20, bottom: -20, width: 110, left: -160 + ((frame % 46) / 46) * (AFTER_W + 240), background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent)", transform: "skewX(-18deg)" }} /> : null}
      <div
        style={{
          fontFamily: lightTokens.font.sans,
          fontWeight: 800,
          fontSize: PANEL_TYPE.label - 4,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
          color: isAfter ? "rgba(255,255,255,0.85)" : theme.text2,
          marginBottom: 6,
        }}
      >
        {lab}
      </div>
      <div style={{ position: "relative", display: "inline-block" }}>
        {!isAfter ? (
          <span
            style={{
              position: "absolute",
              left: -6,
              top: "52%",
              height: 8,
              width: `calc(${strike * 100}% + 12px)`,
              background: theme.danger,
              opacity: 0.75,
              borderRadius: 4,
              transform: "rotate(-5deg)",
            }}
          />
        ) : null}
        {/* drawn after the strike, so the letters stay whole */}
        <span
          style={{
            display: "block",
            position: "relative",
            fontFamily: lightTokens.font.sans,
            fontWeight: 900,
            fontSize: valSize(val, isAfter ? AFTER_W : BEFORE_W),
            lineHeight: 1.06,
            wordSpacing: "0.1em",
            color: isAfter ? "#FFFFFF" : theme.text,
            opacity: isAfter ? 1 : 0.78,
          }}
        >
          {val}
        </span>
      </div>
    </div>
  );

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.32 : 0.15) + breathe * 0.08} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame gap={30}>
        {content.title ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 900,
              fontSize: fitLine(content.title, PANEL_SAFE_W, 72, 40, 0.58),
              color: theme.text,
              opacity: appear(0),
            }}
          >
            {content.title}
          </div>
        ) : null}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", width: PANEL_SAFE_W }}>
          <div style={{ opacity: appear(0), transform: `translateX(${(1 - appear(0)) * -24}px)` }}>
            {card(before.label, before.rest, false)}
          </div>
          <svg width={arrowW} height={60} viewBox={`0 0 ${arrowW} 60`}>
            <line
              x1={8}
              y1={30}
              x2={8 + (arrowW - 30) * arrow}
              y2={30}
              stroke={theme.accentFill}
              strokeWidth={8}
              strokeLinecap="round"
              strokeDasharray="16 12"
              strokeDashoffset={dashShift}
            />
            {arrow > 0.9 ? (
              <path d={`M${arrowW - 30} 14 L${arrowW - 6} 30 L${arrowW - 30} 46`} fill="none" stroke={theme.accentFill} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
            ) : null}
          </svg>
          <div style={{ opacity: Math.min(1, pop * 2), transform: `scale(${0.7 + 0.3 * pop})` }}>{card(after.label, after.rest, true)}</div>
        </div>
      </SafePanelFrame>
    </div>
  );
};
