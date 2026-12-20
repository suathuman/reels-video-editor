import { useCurrentFrame, useVideoConfig } from "remotion";
import { themeOf } from "./motion/panels/panelKit";
import { ReelPackage, WordTiming } from "./types";
import { CAPTION_HIGHLIGHT, FONT_UI, SAFE_WIDTH, TYPE, fitSize, strokeText } from "./typography";

// v2, 2026-12-13 (docs/research/2026-12-13-edit-craft-research.md §2):
//  - Inter Black is now actually loaded (typography.ts) — v1 asked for Inter but rendered a fallback.
//  - German sentence case kept by default (nouns are capitalised; lower-casing them removes a
//    reading cue). v1 forced .toLowerCase(); available as pkg.caption_case = "lower".
//  - groups by CHARACTERS as well as words: max 3 words / ~24 chars, so a long compound word
//    ("Werbebudget", "Contentproduktion") gets its own group instead of overflowing.
//  - the word being spoken turns yellow INSTANTLY (color only, no scale/fade) — still M1's hard
//    swap: nothing moves, a group is either fully shown or not.
const MAX_WORDS_PER_GROUP = 3;
const MAX_CHARS_PER_GROUP = 24;
const PAUSE_GAP_SEC = 0.4;
const SENTENCE_END = /[.!?]$/;

interface Group {
  words: WordTiming[];
  start: number;
  end: number;
}

// Keyword emphasis (2026-12-14, docs/research/2026-12-14-*: "keyword highlight" is table stakes in every
// creator editor and SeamCaption ignored pkg.keyword_emphasis). A keyword is shown in an accent colour at
// 1.08x size for the whole time its group is on screen — static, so M1's hard-swap rule still holds
// (nothing moves). At most ONE emphasised word/phrase per group, so it stays a signal, not noise.
// Multi-word keywords ("Claude Code") are matched as consecutive words.
const KEYWORD_COLOR = "#FF9F5A";
const norm = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, "");
export const keywordWordIndexes = (words: WordTiming[], keywords: string[]): Set<number> => {
  const out = new Set<number>();
  const phrases = keywords.map((k) => k.split(/\s+/).map(norm).filter(Boolean)).filter((p) => p.length);
  words.forEach((_, i) => {
    for (const p of phrases) {
      if (p.every((tok, j) => words[i + j] && norm(words[i + j].word) === tok)) {
        p.forEach((_, j) => out.add(i + j));
      }
    }
  });
  return out;
};

const display = (w: string, lower: boolean) => {
  const t = w.replace(/[,.;:]+$/, "").replace(/^["„“]|["„“]$/g, "");
  return lower ? t.toLowerCase() : t;
};

// "nicht | gekauft": without sound the second half says the opposite (2026-12-17)
const NEGATION = /^(nicht|nie|niemals|ohne|kein\p{L}*)$/iu;

const groupWords = (words: WordTiming[], breaks: number[] = [], maxChars: (sec: number) => number = () => MAX_CHARS_PER_GROUP): Group[] => {
  const groups: Group[] = [];
  let cur: WordTiming[] = [];
  const flush = () => {
    if (!cur.length) return;
    groups.push({ words: cur, start: cur[0].start_sec, end: cur[cur.length - 1].end_sec });
    cur = [];
  };
  /** The group is full: a negation at its end goes on with the word it belongs to. */
  const flushFull = () => {
    const last = cur[cur.length - 1];
    const carry = cur.length > 1 && NEGATION.test(last.word);
    if (carry) cur = cur.slice(0, -1);
    flush();
    if (carry) cur = [last];
  };
  words.forEach((w, i) => {
    if (cur.length && breaks.some((b) => b > cur[0].start_sec + 0.02 && b <= w.start_sec + 0.02)) flush(); // the caption moves with the scene
    const len = cur.reduce((n, x) => n + display(x.word, false).length + 1, 0); // what is shown, without commas: they tore "organisch, nicht | gekauft" apart
    if (cur.length && len + display(w.word, false).length > maxChars(cur[0].start_sec)) flushFull();
    cur.push(w);
    const next = words[i + 1];
    const gap = next ? next.start_sec - w.end_sec : Infinity;
    // a comma ends the line as well: "kommt organisch | nicht gekauft", "Es ist | dass du den Prozess" (the comma itself is not shown)
    if (SENTENCE_END.test(w.word) || gap > PAUSE_GAP_SEC || (cur.length > 1 && /,$/.test(w.word))) flush();
    else if (cur.length >= MAX_WORDS_PER_GROUP) flushFull();
  });
  flush();
  // hold each group until the next one starts (when the gap is short) so captions don't blink off
  // between words — M1 exception: sentence-final groups may linger a few frames.
  for (let i = 0; i < groups.length - 1; i++) {
    const gap = groups[i + 1].start - groups[i].end;
    if (gap < 0.35) groups[i].end = groups[i + 1].start;
    else groups[i].end += 0.1;
  }
  // at a scene change the old line leaves with the old picture and the new one is there at once
  for (const b of breaks) {
    const i = groups.findIndex((g) => g.start >= b - 0.02);
    if (i < 1 || groups[i].start - b > 0.35) continue;
    const at = b - 0.01; // scene times are rounded to 4 digits: never one frame late
    groups[i - 1].end = Math.min(groups[i - 1].end, at);
    groups[i].start = Math.min(groups[i].start, at);
  }
  return groups;
};

export const SeamCaption: React.FC<{ pkg: ReelPackage; seamFraction: number; hideBeforeSec?: number; topAt?: (sec: number) => number; boxAt?: (sec: number) => { l: number; r: number } | null; skip?: (words: string[], sec: number) => boolean; onPicture?: (sec: number) => boolean; breaks?: number[] }> = ({
  pkg,
  seamFraction,
  hideBeforeSec = 0,
  topAt,
  boxAt,
  skip,
  onPicture,
  breaks,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const words = pkg.word_timings ?? [];
  if (!words.length) return null;

  const lower = pkg.caption_case === "lower";
  const groups = groupWords(words, breaks, (sec) => (boxAt?.(sec + 0.02) ? 15 : MAX_CHARS_PER_GROUP));
  if (t < hideBeforeSec) return null; // hook band is showing the very same words
  const active = groups.find((g) => t >= g.start && t < g.end);
  if (!active || skip?.(active.words.map((w) => w.word), active.start + 0.03)) return null;
  const kwAll = keywordWordIndexes(words, pkg.keyword_emphasis ?? []);
  const base = words.indexOf(active.words[0]);
  // first keyword run inside this group only (one emphasis per group)
  const kwLocal = new Set<number>();
  for (let i = 0; i < active.words.length; i++) {
    if (kwAll.has(base + i)) {
      for (let j = i; j < active.words.length && kwAll.has(base + j); j++) kwLocal.add(j);
      break;
    }
  }
  // emphasised words render at 1.08em — fit against the widened string so the line never overflows
  const kwChars = active.words.reduce((n, w, i) => n + (kwLocal.has(i) ? display(w.word, lower).length : 0), 0);
  const text = active.words.map((w) => display(w.word, lower)).join(" ") + "x".repeat(Math.ceil(kwChars * 0.08));
  // ONE line, always: a 2nd line would reach ~80px below the seam into the head margin (~100px
  // measured). Fit the whole group (max 24 chars -> >= 62px on all 503 groups of the 10 real jobs).
  // a caption that belongs to the speaker's window stays inside it
  const box = boxAt?.(active.start + 0.03);
  const size = box ? Math.max(40, Math.min(TYPE.caption, (box.r - box.l - 64) / Math.max(1, text.length * 0.6))) : Math.max(TYPE.captionMin, Math.min(fitSize(text, SAFE_WIDTH, TYPE.caption, TYPE.captionMin),
                                                  (1080 - 180) / Math.max(1, text.length * 0.6)));

  // one colour per video, the one of its graphics; two colours at once in every line looked like a template (owner 2026-12-16)
  const mode = pkg.stage?.captions;
  const studio = pkg.stage?.skin === "studio"; // thin and heavy, no outline, a soft shadow (the picture is darkened below it)
  const accent = onPicture?.(active.start + 0.03) ? CAPTION_HIGHLIGHT : themeOf(true).accentText;
  const colorOf = (i: number, speaking: boolean) =>
    mode === "quiet" ? "#FFFFFF" : mode === "key" ? (kwLocal.has(i) ? accent : "#FFFFFF") : speaking ? accent : "#FFFFFF";

  // generated pictures are often orange themselves: there the keyword takes the yellow
  const keywordColor = onPicture?.(active.start + 0.03) ? CAPTION_HIGHLIGHT : KEYWORD_COLOR;

  return (
    <div
      style={{
        position: "absolute",
        top: topAt ? topAt(active.start + 0.03) : `${seamFraction * 100}%`,
        left: box ? box.l : 0,
        right: box ? 1080 - box.r : 0,
        transform: "translateY(-50%)",
        textAlign: "center",
        padding: box ? 0 : "0 90px",
      }}
    >
      <span
        style={{
          fontFamily: FONT_UI,
          fontWeight: studio ? (kwLocal.size ? 420 : 560) : mode === "quiet" ? 800 : 900,
          fontSize: studio ? size * 0.97 : mode === "quiet" ? size * 0.9 : size,
          lineHeight: 1.08,
          letterSpacing: studio ? "-0.04em" : "-0.01em",
          wordSpacing: studio ? "0.02em" : "0.09em", // the outlines of neighbouring words touched ("dirdie")
          whiteSpace: "nowrap",
          color: "#FFFFFF",
          ...(studio ? { textShadow: "0 0 34px rgba(255,255,255,0.28), 0 2px 10px rgba(0,0,0,0.85), 0 0 46px rgba(0,0,0,0.75)" } : mode === "quiet" ? { ...strokeText(3, "rgba(0,0,0,0.55)"), textShadow: "0 3px 18px rgba(0,0,0,0.75), 0 1px 4px rgba(0,0,0,0.6)" } : strokeText(7)),
        }}
      >
        {active.words.map((w, i) => {
          const speaking = t >= w.start_sec - 0.03 && t < (active.words[i + 1]?.start_sec ?? active.end);
          return (
            <span
              key={i}
              style={{
                color: studio ? "#FFFFFF" : mode ? colorOf(i, speaking) : kwLocal.has(i) ? keywordColor : speaking ? CAPTION_HIGHLIGHT : "#FFFFFF",
                fontWeight: studio && kwLocal.has(i) ? 850 : undefined,
                fontSize: kwLocal.has(i) && mode !== "quiet" ? "1.08em" : undefined,
              }}
            >
              {display(w.word, lower)}
              {i < active.words.length - 1 ? " " : ""}
            </span>
          );
        })}
      </span>
    </div>
  );
};
