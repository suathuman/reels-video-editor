import { useCurrentFrame } from "remotion";
import { lightTokens } from "./designTokens";
import { measuredEnter, measuredExit } from "./animations";
import { themeOf } from "./panels/panelKit";
import { FONT_UI, SAFE, SAFE_WIDTH } from "../typography";

// Corrected per explicit user feedback: this used to render for the ENTIRE
// video, hard-coded to a Turkish template ("Yorumlara X yaz") regardless of
// the video's actual language. Now it's a short, timed beat (rendered inside
// a Sequence, so useCurrentFrame() below is already relative to that
// Sequence's start — see Hook.tsx for the same convention) shown briefly with
// whatever literal text the caller supplies for that video's own language.
// Motion follows ANIMATION-SYSTEM.md's M2 "Hook Bandı" spec exactly (this bar
// sits in the same top-banner role): 9-frame entrance, translateY -28px→0,
// opacity 0→1; 7-frame exit, opacity 1→0, translateY 0→-12px. Rebuilt
// 2026-07-17 from a spring()-based scale+fade that matched neither the
// measured timing nor the measured motion shape (translateY, not scale) —
// same system-wide pass as animations.ts's `panelEnter`/`fadeSlideUp`.
const CTA_EXIT_FRAMES = 7;

// `top`: SplitScreenReel passes 600 (docked above the seam caption, y=768); full-frame layouts
// (DachReel) get the default just inside the top safe zone — 600 there would sit on the face.
export const TopCTABar: React.FC<{ text: string; durationInFrames: number; top?: number; dark?: boolean }> = ({
  text,
  durationInFrames,
  top = SAFE.top + 24,
  dark,
}) => {
  const frame = useCurrentFrame();
  const oneLinePx = (SAFE_WIDTH - 110) / Math.max(1, text.length) / 0.56;
  const oneLine = oneLinePx >= 32;
  const enter = measuredEnter(frame);
  const exit = measuredExit(frame, durationInFrames, CTA_EXIT_FRAMES);
  const progress = Math.min(enter, exit);
  const translateY = frame < durationInFrames - CTA_EXIT_FRAMES ? (1 - enter) * -28 : (1 - exit) * -12;

  return (
    <div
      style={{
        position: "absolute",
        // 2026-12-13: was top 8% (under the Reels header UI). Now docked just above the split-screen
        // seam caption (seam y=768): inside the safe box, never over the face, and below the panel's
        // centred content instead of on top of it.
        top,
        left: "50%",
        transform: `translateX(-50%) translateY(${translateY}px)`,
        opacity: progress,
        width: SAFE_WIDTH - 40,
        // same surface as the cards of the video (glass skin): a cream pill looked like it came from another edit
        background: dark ? "linear-gradient(180deg, rgba(24,25,31,0.92), rgba(10,11,15,0.94))" : lightTokens.color.bgCream,
        border: dark ? "2px solid rgba(255,255,255,0.14)" : undefined,
        borderRadius: dark ? 34 : lightTokens.radius.pill,
        padding: "22px 34px",
        textAlign: "center",
        boxShadow: "0 10px 26px rgba(0,0,0,0.28)",
      }}
    >
      <span
        style={{
          fontFamily: FONT_UI,
          fontWeight: 800,
          // 2026-12-13: was 24px — unreadable on a phone (research min body 32px); one line, fitted
          // one line when it fits at >=32px; longer CTA texts wrap to two lines at 34px instead of shrinking
          fontSize: oneLine ? Math.min(46, oneLinePx) : 34,
          whiteSpace: oneLine ? "nowrap" : "normal",
          lineHeight: 1.25,
          color: dark ? "#FFFFFF" : lightTokens.color.inkNavy,
        }}
      >
        {dark ? text.split(/([„"“][^„"“”]+[“”"])/).map((x, i) => <span key={i} style={i % 2 ? { color: themeOf(true).accentText } : undefined}>{x}</span>) : text}
      </span>
    </div>
  );
};
