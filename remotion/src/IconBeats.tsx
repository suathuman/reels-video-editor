import { useCurrentFrame, useVideoConfig } from "remotion";
import { ReelPackage } from "./types";
import { Icon } from "./icons";
import { FPS } from "./timing";
import { findWordWindow } from "./wordSync";
import { lightTokens } from "./motion/designTokens";
import { measuredEnter, measuredExit } from "./motion/animations";

// Corrected per the user's explicit complaint: a small corner icon (176px box)
// read as "no animation at all". Per the design-system spec, a word-synced
// moment must be at least ~55% of canvas width, centered (not a corner), and
// held 2-3s — big enough to actually register, not a detail.
const HOLD_AFTER_WORD_SEC = 2.2;
const CARD_WIDTH_FRACTION = 0.62;
const ICON_SIZE = 56;

export const IconBeats: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const currentSec = frame / fps;

  const beats = pkg.icon_beats ?? [];
  const words = pkg.word_timings ?? [];
  if (beats.length === 0 || words.length === 0) {
    return null;
  }

  const resolved = beats
    .map((beat, i) => {
      const window = findWordWindow(words, beat.word, beat.occurrence ?? 0);
      if (!window) return null;
      return { beat, index: i, from: window.start_sec, to: window.end_sec + HOLD_AFTER_WORD_SEC };
    })
    .filter((x): x is { beat: (typeof beats)[number]; index: number; from: number; to: number } => x !== null);

  const active = resolved.find((x) => currentSec >= x.from && currentSec < x.to);
  if (!active) {
    return null;
  }

  const localFrame = Math.round((currentSec - active.from) * FPS);
  const windowFrames = Math.round((active.to - active.from) * FPS);
  // Measured M3 curve, not spring() — see animations.ts's comment on
  // `panelEnter`/`fadeSlideUp` for why (2026-07-17 system-wide pass).
  const enter = measuredEnter(localFrame);
  const exit = measuredExit(localFrame, windowFrames);
  const progress = Math.min(enter, exit);

  const cardWidth = width * CARD_WIDTH_FRACTION;

  return (
    <div
      style={{
        position: "absolute",
        top: "30%",
        left: "50%",
        width: cardWidth,
        transform: `translate(-50%, -50%) scale(${0.9 + progress * 0.1}) translateY(${(1 - progress) * 24}px)`,
        opacity: progress,
        backgroundColor: lightTokens.color.bgCream,
        borderRadius: lightTokens.radius.card,
        border: `1px solid rgba(29,35,51,0.12)`,
        boxShadow: "0 24px 48px rgba(0,0,0,0.4)",
        padding: "28px 32px",
        display: "flex",
        alignItems: "center",
        gap: 20,
      }}
    >
      <div
        style={{
          width: 72,
          height: 72,
          flexShrink: 0,
          borderRadius: 18,
          backgroundColor: lightTokens.color.accentTerracottaSoft,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <Icon name={active.beat.icon} size={ICON_SIZE} color={lightTokens.color.inkNavy} />
      </div>
      <div
        style={{
          fontFamily: lightTokens.font.serifItalic,
          fontStyle: "italic",
          fontWeight: 700,
          fontSize: 44,
          lineHeight: 1.1,
          color: lightTokens.color.accentTerracotta,
        }}
      >
        {active.beat.word.replace(/[.,!?"„“]/g, "")}
      </div>
    </div>
  );
};
