import { useCurrentFrame, useVideoConfig } from "remotion";
import { ReelPackage } from "./types";
import { findWordWindow } from "./wordSync";
import { ScreenshotOverlay } from "./motion/ScreenshotOverlay";
import { FPS } from "./timing";

const DEFAULT_HOLD_AFTER_WORD_SEC = 2.4; // screenshots need longer to actually read than a small icon

// Word-synced real-screenshot/logo overlays (see motion/ScreenshotOverlay.tsx).
// Same timing contract as IconBeats: never guessed, always the real word's
// start/end from word_timings (already remapped to the cut timeline).
export const MediaBeats: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentSec = frame / fps;

  const beats = pkg.media_beats ?? [];
  const words = pkg.word_timings ?? [];
  if (beats.length === 0 || words.length === 0) return null;

  const active = beats
    .map((beat) => {
      const window = findWordWindow(words, beat.word, beat.occurrence ?? 0);
      if (!window) return null;
      const hold = beat.hold_after_sec ?? DEFAULT_HOLD_AFTER_WORD_SEC;
      return { beat, from: window.start_sec, to: window.end_sec + hold };
    })
    .find((x) => x !== null && currentSec >= x.from && currentSec < x.to);

  if (!active) return null;

  const startFrame = Math.round(active.from * FPS);
  const durationInFrames = Math.round((active.to - active.from) * FPS);

  return (
    <ScreenshotOverlay
      content={{ src: active.beat.src, chrome: active.beat.chrome, title: active.beat.title }}
      placement={{ startFrame, durationInFrames, position: active.beat.position }}
    />
  );
};
