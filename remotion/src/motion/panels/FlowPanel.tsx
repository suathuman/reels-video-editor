import React from "react";
import { useCurrentFrame } from "remotion";
import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, pulse } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE_W, SafePanelFrame, themeOf, tint, useCtaProgress, useEntranceStart } from "./panelKit";

// flow (2026-12-16) — 2-4 stations in a fixed order: A -> B -> C. For a sequence or a hand-over, where a checklist would
// only list things. Content: title (optional), statusLines = station names (short), lineSecs = when each one is said.
// Motion: a station fills with the accent when it is said (or one after the other), the connector draws towards the next
// one, then a light keeps travelling along the finished line (never static).
const STEP = 16;
const GAP = 46;

export const FlowPanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const now = useCurrentFrame();
  const cta = useCtaProgress();
  const items = (content.statusLines ?? []).slice(0, 4);
  const n = Math.max(1, items.length);
  const start = useEntranceStart(skipEntranceStagger);
  const on = (i: number): number => {
    if (content.lineSecs?.length === items.length) return measuredEnter(now - Math.round(content.lineSecs[i] * fps), 0, 10);
    return start === null ? 1 : measuredEnter(frame - start, 8 + i * STEP, 10);
  };
  const w = (PANEL_SAFE_W - GAP * (n - 1)) / n;
  const longest = items.reduce((m, s) => (s.length > m.length ? s : m), "");
  const size = fitLine(longest, w - 28, 52, 26, 0.6);
  const h = 230 - 60 * cta;
  const travel = ((frame % 75) / 75) * (PANEL_SAFE_W + 120) - 120;

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${kenBurnsScale(frame, durationInFrames, zoomDirection)})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.32 : 0.16) + pulse(frame, 60) * 0.08} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame gap={34}>
        {content.title ? (
          <div style={{ fontFamily: lightTokens.font.sans, fontWeight: 900, fontSize: fitLine(content.title, PANEL_SAFE_W - 20, 72, 44, 0.58), color: theme.text, letterSpacing: "-0.02em", whiteSpace: "nowrap" }}>
            {content.title}
          </div>
        ) : null}
        <div style={{ position: "relative", width: PANEL_SAFE_W, height: h, display: "flex", gap: GAP }}>
          {items.map((it, i) => {
            const p = on(i);
            const centre = i * (w + GAP) + w / 2;
            const pass = Math.max(0, 1 - Math.abs(travel + 60 - centre) / (w * 0.75)); // the light reaches this station
            return (
              <div key={it + i} style={{ position: "relative", width: w, height: h, transform: `translateY(${-8 * pass * p}px)` }}>
                <div style={{ position: "absolute", inset: 0, borderRadius: 24, background: theme.chipBg, border: `2px solid ${theme.chipBorder}` }} />
                <div style={{ position: "absolute", inset: 0, borderRadius: 24, background: theme.accentFill, opacity: p, boxShadow: `0 ${14 + 8 * pass}px ${34 + 20 * pass}px ${tint(theme.accentFill, 0.35 + 0.35 * pass)}`, filter: `brightness(${1 + 0.18 * pass})` }} />
                <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 10, color: p > 0.5 ? "#FFFFFF" : theme.text2, fontFamily: lightTokens.font.sans }}>
                  <div style={{ fontWeight: 900, fontSize: 64 - 14 * cta, lineHeight: 1 }}>{i + 1}</div>
                  <div style={{ fontWeight: 800, fontSize: size, whiteSpace: "nowrap" }}>{it}</div>
                </div>
                {i < n - 1 ? (
                  <svg width={GAP} height={40} viewBox="0 0 46 40" style={{ position: "absolute", left: w, top: h / 2 - 20 }}>
                    <path d="M8 20 H36 M26 9 L37 20 L26 31" fill="none" stroke={theme.accentText} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" opacity={0.25 + 0.75 * on(i + 1)} />
                  </svg>
                ) : null}
              </div>
            );
          })}
          <div style={{ position: "absolute", left: 0, right: 0, bottom: -18, height: 5, borderRadius: 3, background: theme.chipBorder, overflow: "hidden", opacity: 1 - cta }}>
            <div style={{ position: "absolute", left: travel, width: 120, height: 5, borderRadius: 3, background: theme.accentText }} />
          </div>
        </div>
      </SafePanelFrame>
    </div>
  );
};
