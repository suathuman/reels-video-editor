import { useCurrentFrame, useVideoConfig } from "remotion";
import { ReelPackage, WordTiming } from "./types";
import { CAPTION_STYLE_PRESETS, DEFAULT_CAPTION_STYLE } from "./captionStyles";

const MAX_WORDS_PER_CHUNK = 5;
const PAUSE_GAP_SEC = 0.5;
const CHUNK_END_PADDING_SEC = 0.15;

const chunkWords = (words: WordTiming[]): WordTiming[][] => {
  const chunks: WordTiming[][] = [];
  let current: WordTiming[] = [];

  words.forEach((word, i) => {
    const prev = words[i - 1];
    const gapTooLarge = prev && word.start_sec - prev.end_sec > PAUSE_GAP_SEC;
    if (current.length >= MAX_WORDS_PER_CHUNK || gapTooLarge) {
      if (current.length > 0) chunks.push(current);
      current = [];
    }
    current.push(word);
  });
  if (current.length > 0) chunks.push(current);
  return chunks;
};

const isKeyword = (word: string, keywords: string[]): boolean =>
  keywords.some((k) => k.toLowerCase() === word.toLowerCase().replace(/[.,!?]/g, ""));

export const WordCaptions: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  const words = pkg.word_timings ?? [];
  if (words.length === 0) {
    return null;
  }

  const chunks = chunkWords(words);
  const activeChunk = chunks.find(
    (chunk) =>
      currentSec >= chunk[0].start_sec &&
      currentSec < chunk[chunk.length - 1].end_sec + CHUNK_END_PADDING_SEC
  );

  if (!activeChunk) {
    return null;
  }

  const preset = CAPTION_STYLE_PRESETS[pkg.caption_style ?? DEFAULT_CAPTION_STYLE];
  const keywords = pkg.keyword_emphasis ?? [];

  return (
    <div
      style={{
        position: "absolute",
        ...(preset.position === "bottom" ? { bottom: "18%" } : { top: "46%" }),
        left: 60,
        right: 60,
        textAlign: "center",
        fontFamily: preset.fontFamily,
        fontWeight: preset.fontWeight,
        fontSize: preset.fontSize,
        backgroundColor: preset.backgroundColor,
        borderRadius: preset.backgroundColor ? 12 : undefined,
        padding: preset.backgroundColor ? "8px 16px" : undefined,
        display: "inline-block",
        width: "100%",
      }}
    >
      {activeChunk.map((word, i) => {
        const isActive = currentSec >= word.start_sec && currentSec < word.end_sec;
        const emphasize = isActive && isKeyword(word.word, keywords);
        return (
          <span
            key={i}
            style={{
              color: isActive ? preset.activeColor : preset.inactiveColor,
              backgroundColor: isActive ? preset.activeBackgroundColor : undefined,
              borderRadius: isActive && preset.activeBackgroundColor ? 6 : undefined,
              padding: isActive && preset.activeBackgroundColor ? "2px 8px" : undefined,
              textShadow: isActive && preset.activeGlow ? preset.activeGlow : preset.textShadow,
              fontSize: emphasize ? "1.15em" : undefined,
              marginRight: 12,
              display: "inline-block",
            }}
          >
            {word.word}
          </span>
        );
      })}
    </div>
  );
};
