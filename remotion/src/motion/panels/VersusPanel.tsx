import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, pulse } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitBlock, fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, shineText, themeOf, tint, useCtaProgress, useEntranceStart, usePanelBottom } from "./panelKit";
import { splitLabel, splitPair } from "./dataKit";

// versus (2026-12-14) — a 2-column comparison table, the old way vs. the new way, A vs. B.
//   subtitle    = column heads "Left / Right" ("Agentur / Claude Code")
//   statusLines = 1-3 rows "Criterion: left / right" ("Preis: 19.000 € / 20 €")
//   title       = optional heading
// The RIGHT column is the one the video argues for (planner rule) -> accent column with a soft card.
// Motion: heads, then rows 7f apart; a light runs down the right column and a
// highlight keeps cycling through the rows (M8). The left value is NOT struck any more
// (2026-12-16): it is often just as true ("ein paar hundert €" / "fünfstellig"), and a red line said it was wrong.
const ROW_STAGGER = 7;
const CYCLE = 40;

export const VersusPanel: React.FC<PanelProps> = ({ frame, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathe = pulse(frame, 60);
  const start = useEntranceStart(skipEntranceStagger);
  const settled = start === null;
  const f = settled ? 0 : frame - start;
  const bottom = usePanelBottom();
  const [headL, headR] = splitPair(content.subtitle ?? "");
  const rows = (content.statusLines ?? []).slice(0, 3).map((l) => {
    const { label, rest } = splitLabel(l);
    const [a, b] = splitPair(rest);
    return { label, a, b };
  });
  const cta = useCtaProgress();
  const squeeze = rows.length > 2 ? 1 - cta : 1; // three rows and the CTA bar: the title makes room
  const titleH = content.title ? 108 * squeeze : 0;
  const rowH = Math.max(64, Math.min(124, Math.floor((bottom - PANEL_SAFE.top - 40 - titleH - 70) / Math.max(1, rows.length))));
  const labelW = 230;
  const colW = (PANEL_SAFE_W - labelW) / 2;
  const cellSize = (s: string) => fitLine(s, colW - 60, PANEL_TYPE.line + 10, 28, 0.6);
  const appear = (d: number) => (settled ? 1 : measuredEnter(f, d));
  const allIn = 6 + rows.length * ROW_STAGGER + 12;
  const active = (settled || f > allIn) && rows.length > 1 ? Math.floor(frame / CYCLE) % rows.length : -1;

  const base = dark ? 0.16 : 0.1;
  const sweep = ((frame % 60) / 60) * 170 - 35; // light runs down the column the video argues for

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.3 : 0.14) + breathe * 0.08} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame gap={0}>
        {content.title ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 900,
              fontSize: fitLine(content.title, PANEL_SAFE_W, 64, 40, 0.58),
              color: theme.text,
              height: titleH,
              width: "100%",
              opacity: appear(0) * squeeze,
              overflow: "hidden",
              flexShrink: 0,
            }}
          >
            {content.title}
          </div>
        ) : null}
        {rows.length === 1 ? (
          // one pair: two big tiles. A table with a single row was tiny type in an empty panel (2026-12-16)
          <div style={{ display: "flex", gap: 24, width: "100%" }}>
            {[rows[0].a, rows[0].b].map((v, i) => {
              const tileW = (PANEL_SAFE_W - 24) / 2;
              const tileH = Math.min(330, bottom - PANEL_SAFE.top - titleH - 30);
              const on = appear(i * 8);
              return (
                <div key={i} style={{ boxSizing: "border-box", width: tileW, height: tileH, padding: "0 26px", borderRadius: 30, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: tileH * 0.06, textAlign: "center", opacity: on, transform: `translateY(${(1 - on) * 22}px)`, fontFamily: lightTokens.font.sans,
                  background: i ? `linear-gradient(170deg, ${tint(theme.accentFill, base)} ${sweep - 28}%, ${tint(theme.accentFill, base + 0.18)} ${sweep}%, ${tint(theme.accentFill, base)} ${sweep + 28}%)` : theme.chipBg,
                  border: `3px solid ${i ? theme.accentFill : theme.chipBorder}`, boxShadow: i ? `0 0 ${12 + breathe * 14}px ${tint(theme.accentFill, 0.35)}` : undefined }}>
                  <div style={{ fontWeight: 800, fontSize: fitLine(i ? headR : headL, tileW - 60, 44, 32, 0.62), whiteSpace: "nowrap", color: i ? theme.accentText : theme.text2 }}>{i ? headR : headL}</div>
                  <div style={{ fontWeight: 900, fontSize: fitBlock(v, tileW - 56, tileH * 0.52, 96, 40, 0.6, 1.05), lineHeight: 1.05, letterSpacing: "-0.02em", color: theme.text }}>{v}</div>
                </div>
              );
            })}
          </div>
        ) : (
        <div style={{ position: "relative", width: "100%" }}>
          {/* accent column card behind the right column */}
          <div
            style={{
              position: "absolute",
              left: labelW + colW,
              top: -6,
              width: colW,
              bottom: -6,
              borderRadius: 22,
              background: `linear-gradient(170deg, ${tint(theme.accentFill, base)} ${sweep - 28}%, ${tint(theme.accentFill, base + 0.18)} ${sweep}%, ${tint(theme.accentFill, base)} ${sweep + 28}%)`,
              border: `2px solid ${theme.accentFill}`,
              boxShadow: `0 0 ${12 + breathe * 14}px ${tint(theme.accentFill, 0.35)}`,
              opacity: appear(2),
            }}
          />
          <div style={{ display: "flex", height: 70, alignItems: "center", opacity: appear(0) }}>
            <div style={{ width: labelW }} />
            {[headL, headR].map((h, i) => (
              <div
                key={i}
                style={{
                  width: colW,
                  textAlign: "center",
                  fontFamily: lightTokens.font.sans,
                  fontWeight: 900,
                  fontSize: fitLine(h, colW - 30, PANEL_TYPE.line + 2, 24, 0.76),
                  whiteSpace: "nowrap",
                  color: i === 1 ? theme.accentText : theme.text2,
                  textTransform: "uppercase",
                  letterSpacing: "0.04em",
                }}
              >
                {h}
              </div>
            ))}
          </div>
          {rows.map((r, i) => {
            const d = 6 + i * ROW_STAGGER;
            const hl = active === i;
            return (
              <div
                key={i}
                style={{
                  display: "flex",
                  alignItems: "center",
                  height: rowH,
                  opacity: appear(d),
                  transform: `translateY(${(1 - appear(d)) * 16}px)`,
                  borderTop: `1px solid ${theme.chipBorder}`,
                  background: hl ? (dark ? "rgba(255,255,255,0.05)" : "rgba(29,35,51,0.04)") : "transparent",
                }}
              >
                <div
                  style={{
                    width: labelW,
                    fontFamily: lightTokens.font.sans,
                    fontWeight: 800,
                    fontSize: fitLine(r.label, labelW - 12, PANEL_TYPE.body, 26, 0.57),
                    color: theme.text2,
                  }}
                >
                  {r.label}
                </div>
                <div style={{ width: colW, textAlign: "center", position: "relative" }}>
                  <span
                    style={{
                      position: "relative",
                      fontFamily: lightTokens.font.sans,
                      fontWeight: 700,
                      fontSize: cellSize(r.a),
                      color: theme.text2,
                    }}
                  >
                    {r.a}
                  </span>
                </div>
                <div
                  style={{
                    width: colW,
                    textAlign: "center",
                    fontFamily: lightTokens.font.sans,
                    fontWeight: 900,
                    wordSpacing: "0.1em",
                    fontSize: cellSize(r.b),
                    ...(hl || rows.length === 1 ? shineText(frame, theme.text, theme.accentText, CYCLE) : { color: theme.text }),
                    transform: `scale(${hl ? 1.06 : 1})`,
                  }}
                >
                  {r.b}
                </div>
              </div>
            );
          })}
        </div>
        )}
      </SafePanelFrame>
    </div>
  );
};
