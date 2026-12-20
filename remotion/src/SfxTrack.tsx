import React from "react";
import { Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import { emphasisZoomWindows } from "./EmphasisZoom";
import { ReelPackage } from "./types";
import { findWordWindow } from "./wordSync";
import { commentTiming, promptTiming } from "./motion/AppScenes";

// Event-bound sound effects (2026-12-14, docs/research/2026-12-14-submagic-teardown.md build item 1).
// OPT-IN: plays only when pkg.sfx === true (creator profile "sfx": true / plan.json "sfx": true).
// Sounds are synthesised by pipeline/make_sfx.py (no sample library). Market practice (OpusClip) is to
// "skip some to avoid clutter", so:
//  - whoosh on every panel switch except the first panel (it swells INTO the switch: starts 8 frames early)
//  - pop on each emphasis-zoom start
//  - at most one sound per MIN_GAP_SEC; on a collision the whoosh wins
//  - quiet: whoosh ~-20 dB, pop ~-23 dB under the -14 LUFS voice (volume is linear gain on a -1 dBFS file)
const MIN_GAP_SEC = 2.5;
const VOL = { whoosh: 0.1, pop: 0.07, thump: 0.3 };
const LEAD = { whoosh: 8, pop: 1, thump: 0 };

interface Ev {
  sec: number;
  kind: keyof typeof VOL;
}

export const sfxEvents = (pkg: ReelPackage): Ev[] => {
  if (pkg.sfx !== true) return [];
  const words = pkg.word_timings ?? [];
  const switches: Ev[] = (pkg.panel_beats ?? [])
    .map((b) => findWordWindow(words, b.word, b.occurrence ?? 0)?.start_sec)
    .filter((t): t is number => t !== undefined)
    .sort((a, b) => a - b)
    .slice(1)
    .map((sec) => ({ sec, kind: "whoosh" as const }));
  for (const s of (pkg.scenes ?? []).slice(1)) if (s.layout !== "solo") switches.push({ sec: s.start, kind: s.panel === "text_mask" || (s.layout === "full" && s.panel === "stat_counter") ? "thump" : "whoosh" });
  const pops = emphasisZoomWindows(pkg).map((w) => ({ sec: w.start, kind: "pop" as const }));
  const all = [...switches, ...pops].sort((a, b) => a.sec - b.sec || (a.kind !== "pop" ? -1 : 1));
  const out: Ev[] = [];
  for (const e of all) {
    const prev = out[out.length - 1];
    if (prev && e.sec - prev.sec < MIN_GAP_SEC) {
      if (e.kind !== "pop" && prev.kind === "pop") out[out.length - 1] = e;
      continue;
    }
    out.push(e);
  }
  return out;
};

// Mixed edits (2026-12-17): a whoosh on every change is the mark of an amateur. A sound only for something that is SEEN to make one, at most
// four moments per video: the instruction being typed, the one huge word, the comment being typed and sent.
type Cue = { at: number; file: "keys" | "send" | "impact"; frames: number; volume: number };
export const mixedCues = (pkg: ReelPackage, fps: number, total: number): Cue[] => {
  if (pkg.sfx !== true) return [];
  const out: Cue[] = [];
  const claude = pkg.scenes?.find((s) => s.panel === "claude_window" && s.prompt_text);
  if (claude) {
    const t = promptTiming(claude.prompt_text!, fps);
    const at = Math.round(claude.start * fps);
    out.push({ at: at + t.start, file: "keys", frames: t.typed - t.start, volume: 0.13 }, { at: at + t.typed + 4, file: "send", frames: 8, volume: 0.1 });
  }
  const big = pkg.scenes?.find((s) => s.layout === "full" && s.panel === "text_mask");
  if (big) out.push({ at: Math.round(big.start * fps), file: "impact", frames: 22, volume: 0.28 });
  const word = pkg.cta_text?.match(/[„"“]([^„"“”]+)[“”"]/)?.[1];
  const cta = pkg.stage?.cta_start;
  if (word && cta !== null && cta !== undefined) {
    const t = commentTiming(word, fps);
    const at = Math.min(Math.round(cta * fps), total - fps);
    out.push({ at: at + t.start, file: "keys", frames: t.typed - t.start, volume: 0.13 }, { at: at + t.typed + 5, file: "send", frames: 8, volume: 0.1 });
  }
  return out.filter((c) => c.at + c.frames < total);
};

export const MixedSfx: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const { fps, durationInFrames } = useVideoConfig();
  return (
    <>
      {mixedCues(pkg, fps, durationInFrames).map((c, i) => (
        <Sequence key={i} from={c.at} durationInFrames={c.frames}>
          <Audio src={staticFile(`sfx/${c.file}.wav`)} volume={c.volume} />
        </Sequence>
      ))}
    </>
  );
};

export const SfxTrack: React.FC<{ pkg: ReelPackage }> = ({ pkg }) => {
  const { fps } = useVideoConfig();
  const events = React.useMemo(() => sfxEvents(pkg), [pkg]);
  return (
    <>
      {events.map((e, i) => (
        <Sequence key={i} from={Math.max(0, Math.round(e.sec * fps) - LEAD[e.kind])} durationInFrames={Math.round(fps * 0.6)}>
          <Audio src={staticFile(`sfx/${e.kind}.wav`)} volume={VOL[e.kind]} />
        </Sequence>
      ))}
    </>
  );
};
