import React, { useEffect, useState } from "react";
import { staticFile, useDelayRender } from "remotion";

// Global typography + platform safe zones — single source of truth for every text element.
// Added 2026-12-13 after a research pass (docs/research/2026-12-13-edit-craft-research.md) found
// that Inter was REQUESTED everywhere but never loaded (captions silently fell back to a system
// font) and several overlays sat under Instagram/TikTok's own UI.
//
// Fonts (all SIL OFL 1.1, from github.com/google/fonts, licenses beside them in public/fonts/):
//   Inter (variable 100-900)  — captions, panel text, CTA
//   Anton                     — hook band / hero headline (condensed, very legible at size)
//   JetBrains Mono (variable) — terminal / code panels
// Loaded with plain @font-face (NOT @remotion/fonts' loadFont — it NetworkError'd in this render
// pipeline before, see panels/fonts.ts).

export const FONT_UI = "'InterV', 'Inter', -apple-system, sans-serif";
export const FONT_HOOK = "'AntonV', 'Anton', 'InterV', sans-serif";
export const FONT_MONO = "'JetBrainsMonoV', 'JetBrains Mono', ui-monospace, monospace";

// Fonts: loaded with the FontFace API, render held by <FontGate> (useDelayRender) until all are in
// document.fonts. History (2026-12-13):
//  - a plain @font-face is not enough: Chrome fetches a face only when text first paints, so a late panel
//    could be screenshotted before its font arrived;
//  - a MODULE-LEVEL delayRender() (first attempt) was never cleared by Remotion even though every face
//    loaded and continueRender() ran — renders silently proceeded and then died with "delayRender ...
//    not cleared after 28000ms" once a render took > 28s. Remotion docs recommend the scoped
//    useDelayRender() hook inside a component, which is what FontGate does.
//  - failing loudly on a bad file is what exposed the byte-corrupted PixelifySans (see FACES).
const FACES: Array<[family: string, file: string, weight: string]> = [
  ["InterV", "fonts/Inter-Variable.ttf", "100 900"],
  ["Inter", "fonts/Inter-Variable.ttf", "100 900"], // name lightTokens.font.sans already requests
  ["AntonV", "fonts/Anton-Regular.ttf", "400"],
  ["JetBrainsMonoV", "fonts/JetBrainsMono-Variable.ttf", "100 800"],
  ["JetBrains Mono", "fonts/JetBrainsMono-Variable.ttf", "100 800"], // lightTokens/tokens mono name
  // PIXEL_FONT_FAMILY (panels/fonts.ts). NOT PixelifySans-Medium.ttf: that copy (from the canvas-design
  // skill) is byte-corrupted (UTF-8 replacement chars, "ef bf bd", inside the binary) — Chrome rejects it
  // with "NetworkError", so the pixel title had ALWAYS rendered as a serif fallback. Fresh OFL copy from
  // github.com/google/fonts ofl/pixelifysans, verified with fontTools 2026-12-13.
  ["PixelifySans", "fonts/PixelifySans-Variable.ttf", "400 700"],
];

declare global {
  interface Window {
    __veFontsReady?: Promise<void>;
  }
}

export const fontsReady = (): Promise<void> => {
  if (typeof window === "undefined" || typeof FontFace === "undefined") return Promise.resolve();
  if (!window.__veFontsReady) {
    window.__veFontsReady = Promise.all(
      FACES.map(([family, file, weight]) =>
        new FontFace(family, `url('${staticFile(file)}') format('truetype')`, { weight, display: "block" }).load().then(
          (f) => {
            document.fonts.add(f);
          },
          (e) => {
            throw new Error(`Font ${family} (${file}) failed to load: ${e} — corrupt or missing file?`);
          }
        )
      )
    ).then(() => undefined);
  }
  return window.__veFontsReady;
};
fontsReady(); // start fetching as early as possible

/** Wrap every composition's root: holds the render until all project fonts are loaded; a bad font
 *  cancels the render with a clear message instead of shipping a fallback face. */
export const FontGate: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { delayRender, continueRender, cancelRender } = useDelayRender();
  const [handle] = useState(() => delayRender("Loading project fonts (FontGate)"));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    fontsReady()
      .then(() => {
        setReady(true);
        continueRender(handle);
      })
      .catch((err) => cancelRender(err));
  }, [continueRender, cancelRender, handle]);
  return ready ? React.createElement(React.Fragment, null, children) : null;
};

/** HOC for <Composition component={withFonts(X)}> — define the wrapped component once at module level. */
export function withFonts<P extends object>(C: React.ComponentType<P>): React.FC<P> {
  const Wrapped: React.FC<P> = (props) => React.createElement(FontGate, null, React.createElement(C, props));
  Wrapped.displayName = `withFonts(${C.displayName ?? C.name ?? "Component"})`;
  return Wrapped;
}

// ---------------------------------------------------------------------------------------------
// Safe zones (1080x1920). No platform publishes organic-post margins; these are the conservative
// union of Meta's Reels ads guidance (14% top / 35% bottom / 6% sides) and TikTok/Shorts UI
// (right-side action rail). Keep CRITICAL text (captions, hook, CTA, numbers) inside SAFE.
export const CANVAS = { w: 1080, h: 1920 };
export const SAFE = {
  top: 288, //    status bar + account/"Reels" header
  bottom: 1248, // caption/username/audio strip starts below this (bottom 672px)
  left: 65,
  right: 960, //  right action rail (like/comment/share) — 120px reserved
};
export const SAFE_WIDTH = SAFE.right - SAFE.left;

// Type scale at 1080 wide (px). Anything smaller than BODY_MIN is unreadable on a phone.
export const TYPE = {
  caption: 68,
  captionMin: 56,
  hook: 104,
  hookMin: 76,
  title: 56,
  bodyMin: 32,
  hero: 96,
};

export const CAPTION_HIGHLIGHT = "#FFD84D"; // active spoken word — color change only (M1 hard swap)

// Outer stroke that stays readable over any footage: paint-order puts the stroke behind the fill.
export const strokeText = (px = 7, color = "rgba(0,0,0,0.92)"): React.CSSProperties => ({
  WebkitTextStroke: `${px * 2}px ${color}`,
  paintOrder: "stroke fill",
  textShadow: "0 4px 18px rgba(0,0,0,0.55)",
});

// Rough Inter-Black advance width, used to pre-fit text without DOM measurement (deterministic
// across render workers). ~0.6em per char for Inter 900, ~0.47em for Anton.
export const estimateWidth = (text: string, px: number, perChar = 0.6) => text.length * px * perChar;
export const fitSize = (text: string, maxWidth: number, px: number, minPx: number, perChar = 0.6) => {
  const longest = text.split(/\s+/).reduce((m, w) => Math.max(m, w.length), 0);
  // the longest single word must fit on one line (German compounds) — shrink before ever breaking it
  const byWord = maxWidth / Math.max(1, longest * perChar);
  return Math.max(minPx, Math.min(px, byWord));
};

// fitSize only guarantees that the longest WORD fits. Text drawn with whiteSpace: nowrap needs the whole string
// ("3 Wochen" ran out of its card, 2026-12-16).
export const fitLine = (text: string, maxWidth: number, px: number, minPx: number, perChar = 0.6) =>
  Math.max(minPx, Math.min(px, maxWidth / Math.max(1, text.length * perChar)));

// Largest size at which the wrapped text fills a box without leaving it: short titles get big instead of
// floating in an empty panel.
export const fitBlock = (text: string, w: number, h: number, px: number, minPx: number, perChar = 0.6, lineHeight = 1.1) => {
  const words = text.split(/\s+/).filter(Boolean);
  for (let size = px; size > minPx; size -= 2) {
    const perLine = Math.floor(w / (size * perChar));
    let lines = 1;
    let used = 0;
    let fits = true;
    for (const word of words) {
      if (word.length > perLine) fits = false;
      if (used && used + 1 + word.length > perLine) {
        lines += 1;
        used = word.length;
      } else used += (used ? 1 : 0) + word.length;
    }
    if (fits && lines * size * lineHeight <= h) return size;
  }
  return minPx;
};

// Line breaks for the big hook text (2026-12-16). The browser fills line 1 and leaves the rest over ("1 Datei statt 10 /
// Tools"). Here: every split into 1-3 lines is tried, a break after a comma is good, one that tears "10 | Tools" or
// "für | dich" apart is bad, and the split that allows the biggest type wins.
const WEAK_END = /^(der|die|das|den|dem|ein|eine|einen|einem|einer|kein|keine|keinen|dein|deine|deinen|mein|meine|im|in|am|an|auf|mit|für|ohne|von|vom|zu|zum|zur|und|oder|nur|nicht|the|a|an|of|to|for|with|and|or|no)$/i;
export const hookLines = (text: string, w: number, h: number, px: number, minPx: number, perChar = 0.47, lineHeight = 1.02): { lines: string[]; size: number } => {
  const words = text.trim().split(/[ \t\n\r]+/); // not U+00A0: "19.000 €" stays together
  const breakCost = (end: string) => (/[,:;.!?–]$/.test(end) ? -2 : /\d/.test(end) || WEAK_END.test(end) ? 5 : 0);
  let best = { lines: [words.join(" ")], size: 0, score: -Infinity };
  const visit = (from: number, lines: string[], cost: number) => {
    const rest = words.slice(from).join(" ");
    const all = [...lines, rest];
    const longest = Math.max(...all.map((l) => l.length));
    const fit = Math.min(px, h / (all.length * lineHeight), w / (longest * perChar));
    const uneven = longest - Math.min(...all.map((l) => l.length));
    const score = fit - 3 * cost - 0.8 * uneven - 22 * all.length;
    if (score > best.score) best = { lines: all, size: Math.max(minPx, fit), score };
    if (all.length < 3) for (let i = from + 1; i < words.length; i++) visit(i, [...lines, words.slice(from, i).join(" ")], cost + breakCost(words[i - 1]));
  };
  visit(0, [], 0);
  return { lines: best.lines, size: best.size };
};
