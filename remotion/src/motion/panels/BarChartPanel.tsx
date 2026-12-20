import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, pulse, MEASURED_ENTER_EASING } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitLine, fitSize } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, themeOf, useEntranceStart, usePanelBottom } from "./panelKit";
import { countText, parseLabeledValue } from "./dataKit";

// bar_chart (2026-12-14) — 2-4 spoken quantities compared as horizontal bars.
//   title       = optional heading ("Kosten für eine Webseite")
//   statusLines = rows "Label: value" (value WITH unit, exactly as spoken: "Agentur: 19.000 €")
// The LAST row is the punchline and gets the accent colour (planner: order rows so it ends on the point).
// Linear scale on purpose: a 19.000 vs 20 bar SHOULD look absurd — that is the message. Tiny bars keep a
// visible minimum stub. Motion: bars grow one after another (6f stagger, measured curve) while their
// value counts up; afterwards a light sweep keeps travelling along the bars and the accent bar's glow
// breathes (M8 — never static).
const ROW_STAGGER = 6;
const GROW = 18;
const SWEEP_PERIOD = 48;

export const BarChartPanel: React.FC<PanelProps> = ({ frame, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathe = pulse(frame, 56);
  const start = useEntranceStart(skipEntranceStagger);
  const settled = start === null;
  const f = settled ? 0 : frame - start;
  const bottom = usePanelBottom();
  const rows = (content.statusLines ?? []).slice(0, 4).map(parseLabeledValue);
  const titleH = content.title ? 78 : 0;
  const avail = bottom - PANEL_SAFE.top - 40 - titleH;
  const rowH = Math.max(58, Math.min(rows.length <= 2 ? 160 : 112, Math.floor(avail / Math.max(1, rows.length))));
  const big = rows.length <= 2 ? 1.35 : 1; // few rows -> bigger type, the panel should feel full
  const max = Math.max(1e-9, ...rows.map((r) => r.value ?? 0));
  const labelW = rows.length <= 2 ? 290 : 250;
  const valueW = rows.length <= 2 ? 250 : 230;
  const trackW = PANEL_SAFE_W - labelW - valueW - 20;
  const longestLabel = rows.reduce((m, r) => (r.label.length > m.length ? r.label : m), "");
  const labelSize = Math.min(PANEL_TYPE.line * big, fitSize(longestLabel.replace(/\s/g, "x"), labelW - 14, PANEL_TYPE.line * big, 26, 0.55));
  const done = 4 + rows.length * ROW_STAGGER + GROW;
  const sweepX = settled || f > done ? ((frame % SWEEP_PERIOD) / SWEEP_PERIOD) * 1.4 - 0.2 : -1;

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.3 : 0.14) + breathe * 0.08} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame gap={10}>
        {content.title ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 900,
              fontSize: fitLine(content.title, PANEL_SAFE_W, 72, 40, 0.58),
              color: theme.text,
              width: "100%",
              letterSpacing: "-0.02em",
              opacity: settled ? 1 : measuredEnter(f, 0),
            }}
          >
            {content.title}
          </div>
        ) : null}
        {rows.map((r, i) => {
          const last = i === rows.length - 1;
          const p = settled ? 1 : MEASURED_ENTER_EASING(Math.min(1, Math.max(0, (f - 4 - i * ROW_STAGGER) / GROW)));
          const frac = r.value === null ? 0 : Math.max(0.025, r.value / max);
          const color = last ? theme.accentFill : dark ? "rgba(245,242,238,0.38)" : "rgba(29,35,51,0.32)";
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", width: "100%", height: rowH, opacity: settled ? 1 : Math.min(1, p * 3) }}>
              <div
                style={{
                  width: labelW,
                  fontFamily: lightTokens.font.sans,
                  fontWeight: 800,
                  fontSize: labelSize,
                  color: last ? theme.text : theme.text2,
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                }}
              >
                {r.label}
              </div>
              <div style={{ position: "relative", width: trackW, height: Math.round(rowH * 0.56), marginRight: 20 }}>
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    borderRadius: 14,
                    background: dark ? "rgba(255,255,255,0.06)" : "rgba(29,35,51,0.06)",
                  }}
                />
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    top: 0,
                    bottom: 0,
                    width: `${frac * p * 100}%`,
                    borderRadius: 14,
                    background: color,
                    overflow: "hidden",
                    boxShadow: last ? `0 0 ${14 + breathe * 16}px ${theme.accentFill}` : undefined,
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      top: 0,
                      bottom: 0,
                      width: 90,
                      left: `${sweepX * 100}%`,
                      background: "linear-gradient(90deg, transparent, rgba(255,255,255,0.45), transparent)",
                    }}
                  />
                </div>
              </div>
              <div
                style={{
                  width: valueW,
                  fontFamily: lightTokens.font.sans,
                  fontWeight: 900,
                  fontSize: Math.min((PANEL_TYPE.line + 8) * big, fitLine(r.valueText, valueW, (PANEL_TYPE.line + 8) * big, 26, 0.6)),
                  color: last ? theme.accentText : theme.text,
                  fontVariantNumeric: "tabular-nums",
                  whiteSpace: "nowrap",
                  textAlign: "right",
                }}
              >
                {settled ? r.valueText : countText(r.valueText, p)}
              </div>
            </div>
          );
        })}
      </SafePanelFrame>
    </div>
  );
};
