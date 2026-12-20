import React, { createContext, useContext } from "react";
import { useCurrentFrame } from "remotion";
import { lightTokens } from "../designTokens";
import { cyclingTypedLine, measuredEnter, pulse } from "../animations";

// Shared panel kit (2026-12-13) — implements docs/research/2026-12-13-panel-motion-premium.md §0/§1/§5.
//
// Geometry of the split-screen panel box (1080x768, SEAM_FRACTION 0.4):
//   y 0-248   platform UI (icons/header) — no critical text there; backgrounds/ambient may fill it
//             (was 288 = the widest third-party figure; 240 is the hard minimum in the same research)
//   y 720-768 under the one-line seam caption (SeamCaption v2 sits ~731-805) — quiet zone
//   x 65-960  horizontal safe band (right-side Shorts/TikTok icons)
// The report assumed a 2-line caption (bottom 690); measured one-line caption -> 720.
export const PANEL_SAFE = { top: 248, bottom: 720, left: 65, right: 960 } as const;
export const PANEL_SAFE_W = PANEL_SAFE.right - PANEL_SAFE.left; // 895
export const PANEL_SAFE_H = PANEL_SAFE.bottom - PANEL_SAFE.top; // 472

// Type floor at 1080 wide (phone ≈ 0.36x): body >= 32, titles >= 56.
export const PANEL_TYPE = { hero: 96, title: 76, titleMin: 56, name: 72, line: 46, body: 38, mono: 34, label: 34 } as const;

// Consolidated palette (report §5.2) — contrast-checked; caption yellow is reserved and never used here.
export const PANEL_COLOR = {
  light: {
    bg: `radial-gradient(120% 130% at 50% 25%, #FFFFFF 0%, ${lightTokens.color.bgCream} 70%, #ECE6D9 100%)`,
    text: "#1D2333",
    text2: "rgba(29,35,51,0.68)",
    accentFill: "#C05A34",
    accentText: "#9E3F1F", // 5.75:1 on cream
    danger: "#B5271E", // 5.59:1 on cream
    chipBg: "rgba(29,35,51,0.06)",
    chipBorder: "rgba(29,35,51,0.14)",
  },
  dark: {
    bg: "radial-gradient(120% 130% at 50% 30%, #1e1f23 0%, #16171A 55%, #0d0e10 100%)",
    text: "#F5F2EE",
    text2: "rgba(245,242,238,0.64)",
    accentFill: "#C05A34",
    accentText: "#F08A63", // 7.47:1 on dark
    danger: "#FF6B5E",
    chipBg: "rgba(255,255,255,0.07)",
    chipBorder: "rgba(255,255,255,0.18)",
  },
  terminal: { edge: "#131110", bg: "radial-gradient(120% 130% at 30% 55%, #2a2521 0%, #1E1B18 46%, #131110 100%)" },
} as const;
export type PanelTheme = { readonly [K in keyof (typeof PANEL_COLOR)["light"]]: string };
/** "#RRGGBB" + alpha -> rgba(), for tints of the current accent. */
export const tint = (hex: string, a: number) => {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
};
export const themeOf = (dark?: boolean): PanelTheme => (dark ? PANEL_COLOR.dark : PANEL_COLOR.light);

// Panel roots must be their own stacking context, or GlowBackdrop's zIndex:-1 paints BEHIND the panel's
// opaque background (PanelSequencer's transformed wrapper is the stacking context) = invisible glow.
export const PANEL_ROOT: React.CSSProperties = { position: "absolute", inset: 0, overflow: "hidden", isolation: "isolate" };

// While the HookBand covers panel 0 (first 3-4.6s) its foreground stays hidden and reveals at band
// exit — panel 0 is ambient context under the band, and its reveal is itself a visual event.
// PanelSequencer provides the GLOBAL frame at which panel 0's foreground may appear (0 = immediately).
export const ForegroundRevealContext = createContext<number>(0);

// Global frame at which the split-screen CTA bar (TopCTABar, top 600) appears; from then on the readable
// band ends above it (CTA_BAND_BOTTOM) so panel text slides up instead of being covered. null = no CTA.
export const CtaFromContext = createContext<number | null>(null);
export const CTA_BAND_BOTTOM = 562; // 38 px of air: at 584 cards touched the bar
/** 0 before the CTA bar, eases to 1 over 9 frames when it appears. */
export const useCtaProgress = (): number => {
  const ctaFrom = useContext(CtaFromContext);
  const globalFrame = useCurrentFrame();
  return ctaFrom === null ? 0 : measuredEnter(globalFrame, ctaFrom);
};
export const usePanelBottom = (): number => PANEL_SAFE.bottom + (CTA_BAND_BOTTOM - PANEL_SAFE.bottom) * useCtaProgress();

// Slow line-work behind every panel's content (2026-12-16): gives the strip under the app header depth and keeps the
// whole area moving. Thin, textless, in the accent colour, so it works on both themes.
const PanelAmbience: React.FC = () => {
  const frame = useCurrentFrame();
  const stroke = lightTokens.color.accentTerracotta;
  return (
    <svg viewBox="0 0 1080 768" style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}>
      <g transform={`rotate(${frame * 0.22} 930 90)`} fill="none" stroke={stroke} strokeLinecap="round">
        {[110, 190, 280, 380].map((r, i) => (
          <circle key={r} cx={930} cy={90} r={r} strokeWidth={i % 2 ? 3 : 8} strokeDasharray={`${r * (1.1 + i * 0.35)} ${r * 0.7}`} opacity={0.3 - i * 0.055} />
        ))}
      </g>
      <g fill={stroke}>
        {Array.from({ length: 18 }, (_, i) => {
          const x = 70 + (i % 6) * 62;
          const y = 60 + Math.floor(i / 6) * 58;
          return <circle key={i} cx={x} cy={y} r={5} opacity={0.1 + 0.28 * pulse(frame + i * 7, 70)} />;
        })}
      </g>
    </svg>
  );
};

export const SafePanelFrame: React.FC<{
  children: React.ReactNode;
  align?: "center" | "top";
  gap?: number;
  style?: React.CSSProperties;
  ambience?: boolean;
}> = ({ children, align = "center", gap = 22, style, ambience = true }) => {
  const revealAt = useContext(ForegroundRevealContext);
  const globalFrame = useCurrentFrame();
  const opacity = revealAt > 0 ? measuredEnter(globalFrame, revealAt) : 1;
  const bottom = usePanelBottom();
  return (
    <>
    {ambience ? <PanelAmbience /> : null}
    <div
      style={{
        position: "absolute",
        left: PANEL_SAFE.left,
        top: PANEL_SAFE.top,
        width: PANEL_SAFE_W,
        height: bottom - PANEL_SAFE.top,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: align === "center" ? "center" : "flex-start",
        gap,
        opacity,
        ...style,
      }}
    >
      {children}
    </div>
    </>
  );
};

// "Always active" readout. With content-specific lines (panel_beats[].status_lines) it types/cycles them
// at a readable 22 cps; without lines it shows NON-VERBAL activity (three pulsing dots + a sweeping
// progress hairline) instead of the old hard-coded filler words that were identical in every video.
export const StatusTicker: React.FC<{
  lines?: string[];
  frame: number;
  fps: number;
  theme: PanelTheme;
  color?: string;
  mono?: boolean;
  width?: number;
  /** second at which each line is spoken (video timeline): the line then appears with its word instead of on a fixed cycle */
  lineSecs?: number[];
}> = ({ lines, frame, fps, theme, color, mono = true, width = 420, lineSecs }) => {
  const now = useCurrentFrame();
  const spoken = lines && lineSecs?.length === lines.length ? lineSecs.map((s) => Math.round(s * fps)) : undefined;
  const c = color ?? theme.accentText;
  const cta = useCtaProgress();
  if (cta >= 0.999) return null;
  return <div style={{ opacity: 1 - cta }}><TickerBody lines={lines} frame={frame} fps={fps} theme={theme} c={c} mono={mono} width={width} now={now} spoken={spoken} /></div>;
};

const TickerBody: React.FC<{ lines?: string[]; frame: number; fps: number; theme: PanelTheme; c: string; mono: boolean; width: number; now: number; spoken?: number[] }> = ({
  lines,
  frame,
  fps,
  theme,
  c,
  mono,
  width,
  now,
  spoken,
}) => {
  if (lines && lines.length > 0) {
    const k = spoken ? Math.max(0, spoken.filter((f) => now >= f - 4).length - 1) : 0;
    return (
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 14,
          padding: "8px 22px",
          borderRadius: 999,
          backgroundColor: theme.chipBg,
          border: `1px solid ${theme.chipBorder}`,
          fontFamily: mono ? lightTokens.font.mono : lightTokens.font.sans,
          fontWeight: mono ? 500 : 600,
          fontSize: PANEL_TYPE.label,
          color: theme.text2,
          minHeight: 56,
          maxWidth: PANEL_SAFE_W,
          whiteSpace: "nowrap",
        }}
      >
        <span style={{ width: 10, height: 10, borderRadius: "50%", backgroundColor: c, opacity: 0.6 + pulse(frame, 30) * 0.4, flexShrink: 0 }} />
        {spoken
          ? lines[k].slice(0, Math.max(1, Math.ceil(((now - spoken[k] + 5) / fps) * 34)))
          : cyclingTypedLine(lines, frame, fps, { charsPerSecond: 22, holdFrames: 54 })}
      </div>
    );
  }
  const sweep = (frame % 60) / 60;
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14 }}>
      <div style={{ display: "flex", gap: 12 }}>
        {[0, 1, 2].map((i) => (
          <span
            key={i}
            style={{ width: 12, height: 12, borderRadius: "50%", backgroundColor: c, opacity: 0.25 + 0.75 * pulse(frame + i * 6, 36) }}
          />
        ))}
      </div>
      <div style={{ position: "relative", width, height: 3, borderRadius: 3, backgroundColor: theme.chipBorder, overflow: "hidden" }}>
        <div style={{ position: "absolute", top: 0, bottom: 0, width: "30%", left: `${sweep * 130 - 30}%`, backgroundColor: c, opacity: 0.85, borderRadius: 3 }} />
      </div>
    </div>
  );
};

/** Text with a light running across it, for the ONE line of a panel that carries the message (2026-12-16, M8: measured by
 *  pipeline/verify_panel_motion.py). Spread into the text element's style instead of `color`. */
export const shineText = (frame: number, base: string, light: string, period = 54): React.CSSProperties => {
  const x = ((frame % period) / period) * 170 - 35;
  return {
    color: "transparent",
    backgroundImage: `linear-gradient(105deg, ${base} ${x - 18}%, ${light} ${x}%, ${base} ${x + 18}%)`,
    WebkitBackgroundClip: "text",
    backgroundClip: "text",
  };
};

/** Entrance timing for a panel's OWN animation (count-up, ticks). The first panel normally renders
 *  settled (skipEntranceStagger, first frame = cover) — but when a HookBand covers it, its animation
 *  would play unseen under the band. Then: animate from the band's exit (reveal frame) instead.
 *  Returns the local frame the entrance starts at, or null = render settled. (2026-12-14) */
export const useEntranceStart = (skipEntranceStagger?: boolean): number | null => {
  const reveal = useContext(ForegroundRevealContext);
  if (!skipEntranceStagger) return 0;
  // the animation starts under the leaving band: panel 0 is often on screen for barely a second after it
  return reveal > 0 ? Math.max(0, reveal - 12) : null;
};
