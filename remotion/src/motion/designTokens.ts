// Shared look for the motion-graphics mockup system (docs/../video-motion-graphics-spec.md).
// Generic dev-tutorial chrome (dark window, macOS traffic-light dots, warm accent) —
// the same visual language used across countless screen-recording/code tools, not
// any single creator's proprietary design.
export const tokens = {
  color: {
    windowBg: "#1c1c1e",
    windowBgAlt: "#242426",
    border: "rgba(255,255,255,0.10)",
    text: "#f5f2ee",
    textDim: "rgba(245,242,238,0.62)",
    accent: "#d97757",
    accentDim: "rgba(217,119,87,0.35)",
    success: "#27c93f",
    trafficRed: "#ff5f56",
    trafficYellow: "#ffbd2e",
    trafficGreen: "#27c93f",
    ctaBg: "#141416",
  },
  font: {
    ui: "'SF Pro Display', -apple-system, BlinkMacSystemFont, sans-serif",
    mono: "'SF Mono', 'JetBrains Mono', Menlo, monospace",
  },
  radius: {
    window: 18,
    card: 14,
    pill: 999,
  },
} as const;

// Second, light palette (cream/navy/terracotta) for the "always-on" brand
// identity layer (top CTA band, corner badge, big word-synced moment cards).
// A different family from `tokens` above on purpose — real screenshots/
// terminals stay dark-chrome, but the hand-designed identity/graphic layer
// on top of them uses this warm-neutral system instead.
export const lightTokens = {
  color: {
    bgCream: "#F3EFE7",
    inkNavy: "#1D2333",
    inkNavyDim: "rgba(29,35,51,0.68)",
    accentTerracotta: "#C05A34",
    accentTerracottaSoft: "#E3A583",
    statGreenBg: "#DCE8D8",
    statGreenText: "#3A5A34",
    statRedBg: "#EFD9D3",
    statRedText: "#8A3A2A",
    white: "#FFFFFF",
    captionBg: "rgba(0,0,0,0.45)",
  },
  font: {
    sans: "'Inter', 'Helvetica Neue', -apple-system, sans-serif",
    serifItalic: "'Georgia', 'Times New Roman', serif",
    mono: "'JetBrains Mono', 'SF Mono', Menlo, monospace",
  },
  radius: {
    card: 20,
    pill: 999,
  },
} as const;
