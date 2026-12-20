import { CaptionStyleName } from "./types";

export interface CaptionStylePreset {
  fontFamily: string;
  fontWeight: number;
  fontSize: number;
  inactiveColor: string;
  activeColor: string;
  backgroundColor?: string;
  activeBackgroundColor?: string;
  activeGlow?: string;
  textShadow: string;
  position: "bottom" | "center-low";
}

export const CAPTION_STYLE_PRESETS: Record<CaptionStyleName, CaptionStylePreset> = {
  "bold-pop": {
    fontFamily: "sans-serif",
    fontWeight: 800,
    fontSize: 46,
    inactiveColor: "white",
    activeColor: "#ffcf3f",
    textShadow: "0 2px 10px rgba(0,0,0,0.7)",
    position: "bottom",
  },
  "boxed-karaoke": {
    fontFamily: "sans-serif",
    fontWeight: 700,
    fontSize: 40,
    inactiveColor: "white",
    activeColor: "#111111",
    activeBackgroundColor: "#ffcf3f",
    textShadow: "0 2px 8px rgba(0,0,0,0.6)",
    position: "bottom",
  },
  "outline-classic": {
    fontFamily: "sans-serif",
    fontWeight: 700,
    fontSize: 44,
    inactiveColor: "white",
    activeColor: "white",
    textShadow: "-2px 0 #000, 2px 0 #000, 0 -2px #000, 0 2px #000, 0 4px 6px rgba(0,0,0,0.5)",
    position: "bottom",
  },
  "neon-glow": {
    fontFamily: "sans-serif",
    fontWeight: 700,
    fontSize: 42,
    inactiveColor: "rgba(255,255,255,0.75)",
    activeColor: "#5ff0ff",
    activeGlow: "0 0 12px #5ff0ff, 0 0 24px rgba(95,240,255,0.6)",
    textShadow: "0 2px 8px rgba(0,0,0,0.7)",
    backgroundColor: "rgba(10,10,15,0.4)",
    position: "bottom",
  },
  "minimal-gray": {
    fontFamily: "sans-serif",
    fontWeight: 600,
    fontSize: 40,
    inactiveColor: "rgba(255,255,255,0.55)",
    activeColor: "white",
    textShadow: "0 1px 4px rgba(0,0,0,0.5)",
    position: "center-low",
  },
};

export const DEFAULT_CAPTION_STYLE: CaptionStyleName = "bold-pop";
