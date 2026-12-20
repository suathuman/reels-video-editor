import { lightTokens } from "./designTokens";
import { PANEL_COLOR } from "./panels/panelKit";

// Colour looks per topic (formats/topics.json -> package.look, 2026-12-16). Only the accent family and the panel
// backgrounds change; type, layout, caption yellow and the red for "wrong" stay, so every video remains one system.
// Contrast (WCAG) of every accentText/fill is checked by tests/test_pipeline.py::Looks — it reads this table.
type Look = { fill: string; soft: string; textOnLight: string; textOnDark: string; light: [string, string]; dark: [string, string, string] };
export const LOOKS: Record<string, Look> = {
  terracotta: { fill: "#C05A34", soft: "#E3A583", textOnLight: "#9E3F1F", textOnDark: "#F08A63", light: ["#F3EFE7", "#ECE6D9"], dark: ["#1e1f23", "#16171A", "#0d0e10"] },
  emerald: { fill: "#1F8A5B", soft: "#8CCBAE", textOnLight: "#12623F", textOnDark: "#5FD3A0", light: ["#EDF4EF", "#DCE9E0"], dark: ["#18241f", "#111a16", "#0a100d"] },
  cobalt: { fill: "#2B62D9", soft: "#9DB8F2", textOnLight: "#1E49A8", textOnDark: "#86AEFF", light: ["#EDF1FA", "#DBE4F5"], dark: ["#1a2136", "#121829", "#0a0e19"] },
  teal: { fill: "#12838F", soft: "#8CCDD3", textOnLight: "#0B5C65", textOnDark: "#5CCEDA", light: ["#EAF4F5", "#D7E8EA"], dark: ["#16262a", "#0f1b1e", "#091012"] },
  plum: { fill: "#8E3F8F", soft: "#D3A4D3", textOnLight: "#6F2C70", textOnDark: "#E09BE1", light: ["#F6EFF5", "#EADDE9"], dark: ["#271c2b", "#1a131d", "#100b12"] },
  indigo: { fill: "#5A4FCF", soft: "#B4AEEF", textOnLight: "#4238A6", textOnDark: "#ABA3FF", light: ["#F0EFFA", "#E0DEF4"], dark: ["#201f38", "#161528", "#0d0c18"] },
};

/** Recolours the shared tables in place. A render process draws exactly one package, so this runs once per page with one
 *  value; without `look` (every package made before 2026-12-16) nothing is touched. */
export const applyLook = (name?: string) => {
  const l = name ? LOOKS[name] : undefined;
  if (!l) return;
  const c = lightTokens.color as Record<string, string>;
  c.accentTerracotta = l.fill;
  c.accentTerracottaSoft = l.soft;
  c.bgCream = l.light[0];
  Object.assign(PANEL_COLOR.light, {
    bg: `radial-gradient(120% 130% at 50% 25%, #FFFFFF 0%, ${l.light[0]} 70%, ${l.light[1]} 100%)`,
    accentFill: l.fill,
    accentText: l.textOnLight,
  });
  Object.assign(PANEL_COLOR.dark, {
    bg: `radial-gradient(120% 130% at 50% 30%, ${l.dark[0]} 0%, ${l.dark[1]} 55%, ${l.dark[2]} 100%)`,
    accentFill: l.fill,
    accentText: l.textOnDark,
  });
  Object.assign(PANEL_COLOR.terminal, {
    edge: l.dark[2],
    bg: `radial-gradient(120% 130% at 30% 55%, ${l.dark[0]} 0%, ${l.dark[1]} 46%, ${l.dark[2]} 100%)`,
  });
};

/** Skin "studio": panels that have no version of their own get its near-black surface and white glass chips. */
export const applySkin = (skin?: string) => {
  if (skin !== "studio") return;
  Object.assign(PANEL_COLOR.dark, {
    bg: "radial-gradient(90% 110% at 22% 18%, #1B1D23 0%, #0D0E11 52%, #08090B 100%)",
    text: "#FFFFFF",
    text2: "rgba(255,255,255,0.7)",
    chipBg: "rgba(255,255,255,0.08)",
    chipBorder: "rgba(255,255,255,0.22)",
  });
};
