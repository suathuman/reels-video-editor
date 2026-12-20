import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, pulse, MEASURED_ENTER_EASING } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitSize } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, themeOf, useEntranceStart, usePanelBottom } from "./panelKit";
import { countText } from "./dataKit";
import { parseStat } from "./StatCounterPanel";

// percent_ring (2026-12-14) — ONE spoken share/rate as a ring that fills ("87 %", "3 von 4" -> say 75 %).
//   title    = the percentage exactly as spoken, with % ("87 %")
//   subtitle = what it is ("der Leute scrollen weiter")
// Values outside 0-100 are clamped for the ring (the text still shows the spoken value).
// Motion: ring draws to its value while the number counts up (measured curve, 24f); then a bright glint
// keeps orbiting the filled arc and the glow breathes (M8).
const DRAW = 24;

export const PercentRingPanel: React.FC<PanelProps> = ({ frame, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? true;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathe = pulse(frame, 54);
  const start = useEntranceStart(skipEntranceStagger);
  const settled = start === null;
  const f = settled ? 0 : frame - start;
  const bottom = usePanelBottom();
  const text = content.title ?? "";
  const val = Math.max(0, Math.min(100, parseStat(text)?.value ?? 0));
  const t = settled ? 1 : MEASURED_ENTER_EASING(Math.min(1, Math.max(0, f / DRAW)));
  const ringD = Math.max(180, Math.min(330, bottom - PANEL_SAFE.top - 40));
  const stroke = Math.round(ringD * 0.09);
  const r = (ringD - stroke) / 2;
  const circ = 2 * Math.PI * r;
  const filled = (val / 100) * t;
  const glintAngle = filled * 360 * ((frame % 90) / 90);
  const sub = content.subtitle ?? "";

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.38 : 0.18) + breathe * 0.1} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame>
        <div style={{ display: "flex", alignItems: "center", gap: 44, width: PANEL_SAFE_W, justifyContent: "center" }}>
          <div style={{ position: "relative", width: ringD, height: ringD, flexShrink: 0 }}>
            <svg width={ringD} height={ringD} style={{ transform: "rotate(-90deg)" }}>
              <circle cx={ringD / 2} cy={ringD / 2} r={r} fill="none" stroke={theme.chipBg} strokeWidth={stroke} />
              <circle
                cx={ringD / 2}
                cy={ringD / 2}
                r={r}
                fill="none"
                stroke={theme.accentFill}
                strokeWidth={stroke}
                strokeLinecap="round"
                strokeDasharray={circ}
                strokeDashoffset={circ * (1 - filled)}
                style={{ filter: `drop-shadow(0 0 ${8 + breathe * 10}px ${theme.accentFill})` }}
              />
              {filled > 0.02 ? (
                <circle
                  cx={ringD / 2 + r * Math.cos((glintAngle * Math.PI) / 180)}
                  cy={ringD / 2 + r * Math.sin((glintAngle * Math.PI) / 180)}
                  r={stroke * 0.32}
                  fill="rgba(255,255,255,0.85)"
                />
              ) : null}
            </svg>
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontFamily: lightTokens.font.sans,
                fontWeight: 900,
                fontSize: fitSize(text.replace(/\s/g, "x"), ringD - stroke * 2 - 56, ringD * 0.25, 36, 0.62),
                color: theme.text,
                fontVariantNumeric: "tabular-nums",
                whiteSpace: "nowrap",
              }}
            >
              {settled ? text : countText(text, t)}
            </div>
          </div>
          {sub ? (
            <div
              style={{
                maxWidth: PANEL_SAFE_W - ringD - 44,
                fontFamily: lightTokens.font.sans,
                fontWeight: 800,
                fontSize: Math.min(PANEL_TYPE.title - 16, fitSize(sub, PANEL_SAFE_W - ringD - 44, PANEL_TYPE.title - 16, PANEL_TYPE.body, 0.55)),
                lineHeight: 1.15,
                color: theme.text,
                opacity: settled ? 1 : measuredEnter(f, 10),
              }}
            >
              {sub}
            </div>
          ) : null}
        </div>
      </SafePanelFrame>
    </div>
  );
};
