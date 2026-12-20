import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { measuredExit } from "./motion/animations";
import { weigh } from "./motion/Studio";
import { themeOf } from "./motion/panels/panelKit";
import { Rect } from "./types";
import { CAPTION_HIGHLIGHT, FONT_HOOK, FONT_UI, SAFE, SAFE_WIDTH, hookLines, strokeText } from "./typography";

// Split-screen hook band — ANIMATION-SYSTEM.md M2 + HOOK-SYSTEM.md first-frame-as-cover rule.
// Added 2026-12-13: SplitScreenReel (the default layout) had no hook band at all.
//  - FULLY visible at frame 0 (the first frame is the cover/thumbnail on the feed — no fade-in from
//    nothing; this deliberately overrides M2's 9-frame entrance, HOOK-SYSTEM wins for frame 0).
//  - holds max(3.0s, words / 4 per sec), capped 4.6s (M2 hold band), then M2 exit: 7 frames,
//    opacity 1->0 + translateY 0->-12px.
//  - Anton (condensed, very legible), sits inside the critical safe box over the TOP panel, never
//    over the face. Numbers / €-amounts get the highlight colour (specific-number hooks).
const EXIT_FRAMES = 7;
/** where the last line ends against the measured head (px); negative because the hair stands ~45 px higher than the measured box.
 *  Only the feet of the letters may be covered: at 4 "ohne" still read as "obne" (2026-12-17) */
const DEPTH = -32;

export const hookBandDurationFrames = (text: string, fps: number) => {
  const words = text.trim().split(/\s+/).length;
  return Math.round(Math.min(4.6, Math.max(3.0, words / 4)) * fps) + EXIT_FRAMES;
};

export const HookBand: React.FC<{ text: string; seamFraction: number; place?: Rect; endFrame?: number; behind?: boolean; studio?: boolean }> = ({ text, seamFraction, place: given, endFrame, behind, studio: wanted }) => {
  const studio = wanted && !!given; // thin and heavy sans instead of the outlined Anton
  const frame = useCurrentFrame();
  // behind the head: the type may be bigger, its last line disappears behind the hair
  const place = given && behind ? { ...given, y: given.y - 42, h: given.h + 56 + DEPTH } : given;
  const { fps } = useVideoConfig();
  const dur = Math.min(hookBandDurationFrames(text, fps), endFrame ?? Infinity);
  if (frame >= dur) return null;
  const exit = measuredExit(frame, dur, EXIT_FRAMES);
  const y = frame < dur - EXIT_FRAMES ? 0 : (1 - exit) * -12;

  // the cover holds still for no frame: a slow push and a light running over the band (2026-12-16)
  const push = 1 + 0.035 * Math.min(1, frame / dur);
  const sheen = ((frame % 66) / 66) * 190 - 45;

  const panelBottom = 1920 * seamFraction;
  const low = !!place && place.y > 960; // under the running caption: keep clear of it, sit at the bottom of the place
  // over the speaker the text stands free: no box, just big outlined type
  const { lines, size } = place ? hookLines(text, behind ? 950 : SAFE_WIDTH, place.h - (low ? 50 : behind ? 0 : 10), behind ? 190 : 140, 56, studio ? 0.55 : 0.47) : hookLines(text, SAFE_WIDTH - 80, 300, 126, 56);
  const centerY = !place ? (SAFE.top + panelBottom) / 2 /* middle of the visible part of the top panel */ : low ? place.y + place.h - (lines.length * size * 1.02) / 2 : place.y + place.h / 2;

  const heavyWords = weigh(lines.join(" "));

  return (
    <div
      style={{
        position: "absolute",
        left: behind ? (1080 - 980) / 2 : SAFE.left,
        width: behind ? 980 : SAFE_WIDTH,
        top: centerY,
        transform: `translateY(calc(-50% + ${y}px)) scale(${push})`,
        opacity: exit,
        display: "flex",
        justifyContent: "center",
      }}
    >
      <div
        style={{
          background: place ? undefined : `linear-gradient(105deg, transparent ${sheen - 22}%, rgba(255,255,255,0.16) ${sheen}%, transparent ${sheen + 22}%), rgba(14, 20, 38, 0.92)`,
          backdropFilter: place ? undefined : "blur(10px)", // panel content behind must not ghost through the cover frame
          borderRadius: 28,
          padding: place ? 0 : "26px 40px 30px",
          boxShadow: place ? undefined : "0 18px 50px rgba(0,0,0,0.35)",
          textAlign: "center",
          maxWidth: behind ? 980 : SAFE_WIDTH,
        }}
      >
        <div
          style={{
            fontFamily: studio ? FONT_UI : FONT_HOOK,
            fontSize: size,
            lineHeight: 1.02,
            letterSpacing: studio ? "-0.05em" : "0.005em",
            color: "#FFFFFF",
            textTransform: "none",
            ...(studio ? { textShadow: `0 0 ${size * 0.42}px rgba(255,255,255,0.34), 0 6px 30px rgba(0,0,0,0.6)` } : place ? strokeText(8) : { ...strokeText(0, "transparent"), textShadow: "none" }),
          }}
        >
          {lines.map((line, l) => (
            <div key={l} style={{ whiteSpace: "nowrap" }}>
              {line.split(" ").map((w, i) => (
                <React.Fragment key={i}>
                  {i ? " " : ""}
                  <span style={studio ? { fontWeight: heavyWords[lines.slice(0, l).reduce((k, x) => k + x.split(" ").length, 0) + i] ? 850 : 360 } : { color: /\d|€|%/.test(w) ? (place ? themeOf(true).accentText : CAPTION_HIGHLIGHT) : "#FFFFFF" }}>{w}</span>
                </React.Fragment>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
