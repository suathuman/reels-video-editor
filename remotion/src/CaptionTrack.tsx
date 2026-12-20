import { useCurrentFrame } from "remotion";
import { ReelPackage } from "./types";

interface CaptionWindow {
  text: string;
  from: number;
  to: number;
}

const GERMAN_ABBREVIATIONS = [
  "bzw.",
  "usw.",
  "etc.",
  "ca.",
  "d.h.",
  "u.a.",
  "u.v.m.",
  "z.b.",
  "z.t.",
  "u.u.",
  "dr.",
  "prof.",
  "nr.",
  "str.",
];

const endsWithAbbreviation = (text: string): boolean => {
  const lower = text.toLowerCase();
  return GERMAN_ABBREVIATIONS.some((abbr) => lower.endsWith(abbr));
};

const splitIntoSentences = (script: string): string[] => {
  const naive = script
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  const merged: string[] = [];
  for (const piece of naive) {
    const prev = merged[merged.length - 1];
    if (prev && endsWithAbbreviation(prev)) {
      merged[merged.length - 1] = `${prev} ${piece}`;
    } else {
      merged.push(piece);
    }
  }
  return merged;
};

const buildCaptionWindows = (script: string, totalFrames: number): CaptionWindow[] => {
  const sentences = splitIntoSentences(script);
  const weights = sentences.map((s) => s.length);
  const totalWeight = weights.reduce((a, b) => a + b, 0) || 1;

  let cumulative = 0;
  return sentences.map((text, i) => {
    const from = Math.round((cumulative / totalWeight) * totalFrames);
    cumulative += weights[i];
    const to = Math.round((cumulative / totalWeight) * totalFrames);
    return { text, from, to };
  });
};

const renderWithEmphasis = (text: string, keywords: string[]) => {
  for (const keyword of keywords) {
    const index = text.toLowerCase().indexOf(keyword.toLowerCase());
    if (index === -1) continue;
    const before = text.slice(0, index);
    const match = text.slice(index, index + keyword.length);
    const after = text.slice(index + keyword.length);
    return (
      <>
        {before}
        <span style={{ color: "#ffcf3f", fontSize: "1.15em" }}>{match}</span>
        {after}
      </>
    );
  }
  return text;
};

export const CaptionTrack: React.FC<{ pkg: ReelPackage; totalFrames: number }> = ({
  pkg,
  totalFrames,
}) => {
  const frame = useCurrentFrame();
  const windows = buildCaptionWindows(pkg.full_script, totalFrames);
  const active = windows.find((w) => frame >= w.from && frame < w.to);

  if (!active) {
    return null;
  }

  // M1 rule, literally: "HARD SWAP — eski grup anında kaybolur, yeni grup
  // anında belirir. Fade YOK, slide YOK, scale-pop YOK." No transition at
  // all — fixed 2026-07-17 (was a spring() fade+slide, even at damping=200
  // it wasn't a true 1-frame swap). Matches SeamCaption.tsx, the split-screen
  // caption path, which already did this correctly.
  return (
    <div
      style={{
        position: "absolute",
        bottom: "18%",
        left: 60,
        right: 60,
        textAlign: "center",
        fontFamily: "sans-serif",
        fontWeight: 700,
        fontSize: 44,
        color: "white",
        textShadow: "0 2px 10px rgba(0,0,0,0.7)",
      }}
    >
      {renderWithEmphasis(active.text, pkg.keyword_emphasis ?? [])}
    </div>
  );
};
