import React from "react";
import { Img } from "remotion";
import { Scene } from "../types";
import { FONT_MONO, FONT_UI, fitBlock, fitLine } from "../typography";
import { MEASURED_ENTER_EASING, measuredEnter, pulse, typedText, typingDurationFrames } from "./animations";
import { themeOf, tint } from "./panels/panelKit";
import { interpolate } from "remotion";
import { makeChat, makeReveal, makeSteps, StudioPeople, StudioTrend } from "./Studio";

// Things one can SEE being used (2026-12-17, owner: "too little material, all the same; the Claude screen that typed what I said was
// better"). Every scene is a small working screen: it opens, something is typed, built, sent or found at the moment it is said, and it
// keeps working until it leaves. All words come from the plan; nothing here invents a number, a name or a result.
export const APP_PANELS = ["claude_window", "workflow", "chat", "file", "code_scan", "app_build", "calendar", "ad_post", "people", "trend", "reveal"] as const;
export const isApp = (panel?: string) => (APP_PANELS as readonly string[]).includes(panel ?? "");

export interface AppProps {
  s: Scene;
  /** frame of the scene, frame of the video */
  frame: number;
  now: number;
  fps: number;
  w: number;
  h: number;
  /** skin "studio" (motion/Studio.tsx) */
  studio?: boolean;
}
const DARK = { bg: "#1E1D1A", bar: "#2A2925", line: "rgba(255,255,255,0.12)", text: "#F5F2EC", dim: "rgba(245,242,236,0.62)" };
const LIGHT = { bg: "#FFFFFF", bar: "#F1F0EC", line: "rgba(29,35,51,0.13)", text: "#1D2333", dim: "rgba(29,35,51,0.6)" };
const GREEN = "#2F9E63";
const accent = () => themeOf(false).accentFill;

/** Frame of the scene at which line i appears: with its word if the plan knows it, else one after the other. */
const lineAt = (p: AppProps, i: number, first: number, step: number) =>
  p.s.line_secs?.[i] !== undefined ? Math.round(p.s.line_secs[i] * p.fps) - (p.now - p.frame) - 3 : first + i * step;

const ICONS: [RegExp, string][] = [
  [/such|find|recherch|thema|themen|idee/i, "M10.5 4a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13M15.5 15.5 21 21"],
  [/plan|post|kalender|termin|tag/i, "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5"],
  [/schreib|text|skript|prompt|wort/i, "M4 20l1-5L16 4l4 4L9 19zM13.5 6.5l4 4"],
  [/bild|design|storyboard|foto/i, "M3 5h18v14H3zM3 16l5-5 4 4 3-3 6 5M15.5 9h.01"],
  [/video|film/i, "M3 5h18v14H3zM10 9l5 3-5 3z"],
  [/mail|nachricht|chat|antwort|dm/i, "M3 5h18v14H3zM3 6l9 7 9-7"],
  [/daten|backend|speicher/i, "M4 6c0-4 16-4 16 0v12c0 4-16 4-16 0zM4 6c0 4 16 4 16 0M4 12c0 4 16 4 16 0"],
  [/prüf|analy|test|sicher|schwach/i, "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5"],
  [/geld|umsatz|euro|€|zahl|verkauf|stellig|preis|kosten|budget/i, "M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M15.5 8.5c-4-2.5-7 0-7 3.5s3 6 7 3.5M7 11h6M7 13.5h6"],
  [/code|logik|api|tool|app/i, "M8 7l-5 5 5 5M16 7l5 5-5 5M13.5 5l-3 14"],
  [/anseh|anschau|schau|sehen|blick/i, "M2 12c5-9 15-9 20 0-5 9-15 9-20 0M12 9a3 3 0 1 1 0 6 3 3 0 0 1 0-6"],
  [/bau|einricht|setup|erstell/i, "M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"],
  [/besser|wachs|steig|skalier|optimier|mehr/i, "M3 17l6-6 4 4 8-9M15 6h6v6"],
  [/firma|firmen|agentur|unternehmen|shop|laden/i, "M5 21V4h9v17M14 10h5v11M3 21h18M8 8h3M8 12h3M8 16h3"],
  [/kunde|leute|person|zielgruppe|team/i, "M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8M4 21c1-9 15-9 16 0"],
  [/stripe|zahlung|bezahl|karte/i, "M3 6h18v13H3zM3 10h18M6 15h4"],
  [/click|klick|start|button/i, "M6 3l13 8-6 1.5L10 19z"],
  [/anzeige|ads|werbung|kampagne/i, "M4 10v4h4l9 5V5l-9 5zM20 10v4"],
];
/** One picture per line, all different, or none at all: the same star on every card looked like a template. */
const iconsFor = (ts: string[]) => {
  const ds = ts.map((t) => ICONS.find(([r]) => r.test(t))?.[1]);
  return ds.every(Boolean) && new Set(ds).size === ds.length ? (ds as string[]) : null;
};
const Icon: React.FC<{ d: string; size: number; color: string }> = ({ d, size, color }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0 }}><path d={d} /></svg>
);
const Check: React.FC<{ on: number; size: number; color?: string }> = ({ on, size, color = GREEN }) => (
  <svg width={size} height={size} viewBox="0 0 40 40" style={{ flexShrink: 0, transform: `scale(${0.7 + 0.3 * on})`, opacity: on }}>
    <circle cx={20} cy={20} r={18} fill={color} /><path d="M11 21 L17.5 27 L29 14" fill="none" stroke="#fff" strokeWidth={4.5} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={30} strokeDashoffset={30 * (1 - on)} />
  </svg>
);
const Caret: React.FC<{ frame: number; color: string; typing?: boolean }> = ({ frame, color, typing }) =>
  <span style={{ display: "inline-block", width: "0.5em", height: "1em", marginLeft: 5, verticalAlign: "-0.15em", background: color, opacity: typing || Math.floor(frame / 14) % 2 === 0 ? 1 : 0 }} />;

/** A window that comes up from below. */
const Window: React.FC<{ p: AppProps; dark?: boolean; title: string; src?: string; right?: React.ReactNode; children: React.ReactNode; bar?: number }> = ({ p, dark, title, src, right, children, bar = p.h > 620 ? 84 : 66 }) => {
  const c = dark ? DARK : LIGHT;
  const up = measuredEnter(p.frame, 0, p.studio ? 20 : 12);
  const way = p.studio ? { transform: `perspective(2200px) translateY(${(1 - up) * 120}px) rotateX(${(1 - up) * 16}deg) scale(${0.9 + 0.1 * up})`, filter: up < 0.995 ? `blur(${((1 - up) * 18).toFixed(1)}px)` : undefined } : { transform: `translateY(${(1 - up) * 90}px) scale(${0.95 + 0.05 * up})` };
  return (
    <div style={{ width: p.w, height: p.h, boxSizing: "border-box", borderRadius: 34, overflow: "hidden", background: c.bg, color: c.text, display: "flex", flexDirection: "column", boxShadow: "0 40px 100px rgba(0,0,0,0.5), 0 0 0 2px rgba(255,255,255,0.12)", ...way, opacity: Math.min(1, up * 1.6) }}>
      <div style={{ height: bar, flexShrink: 0, background: c.bar, borderBottom: `2px solid ${c.line}`, display: "flex", alignItems: "center", gap: 12, padding: "0 28px" }}>
        {["#FF5F57", "#FEBC2E", "#28C840"].map((x) => <div key={x} style={{ width: 18, height: 18, borderRadius: 9, background: x }} />)}
        <div style={{ width: 8 }} />
        {src ? <div style={{ width: bar * 0.58, height: bar * 0.58, borderRadius: 12, background: "#fff", display: "flex", alignItems: "center", justifyContent: "center" }}><Img src={src} style={{ width: "68%", height: "68%", objectFit: "contain" }} /></div> : null}
        <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: fitLine(title, p.w - 330, 36, 28, 0.58), letterSpacing: "-0.01em", whiteSpace: "nowrap" }}>{title}</span>
        <div style={{ flex: 1 }} />{right}
      </div>
      <div style={{ position: "relative", flex: 1, overflow: "hidden" }}>{children}</div>
    </div>
  );
};

/** Grey lines of code that keep being written: the window is at work, without a single made-up word. */
const CODE = [[0, 34, 20], [1, 22, 30, 12], [2, 40, 18], [2, 16, 26, 20], [1, 30], [0, 12], [0, 26, 34], [1, 44, 14], [2, 20, 20, 20], [1, 12], [0, 38, 10], [1, 28, 24]];
const CodeLines: React.FC<{ frame: number; w: number; h: number; row?: number; dark?: boolean; speed?: number; marks?: { row: number; on: number }[]; still?: boolean }> = ({ frame, w, h, row = 34, dark = true, speed = 0.14, marks = [], still }) => {
  const n = Math.ceil(h / row) + 2;
  const written = still ? n + 99 : Math.max(0, frame) * speed;
  const scroll = still ? 0 : Math.max(0, written - (n - 3)) * row;
  const off = Math.floor(scroll / row);
  const ink = dark ? "255,255,255" : "29,35,51";
  return (
    <div style={{ position: "relative", width: w, height: h, overflow: "hidden" }}>
      {Array.from({ length: n + 1 }, (_, k) => {
        const i = k + off;
        const on = Math.min(1, Math.max(0, written - i));
        const [ind, ...bars] = CODE[i % CODE.length];
        const m = marks.find((x) => x.row === i);
        return (
          <div key={i} style={{ position: "absolute", top: i * row - scroll, left: 0, right: 0, height: row, display: "flex", alignItems: "center", gap: 12, paddingLeft: 14 + ind * 38, background: m ? `rgba(229,83,61,${0.28 * m.on})` : undefined }}>
            {bars.map((b, j) => <div key={j} style={{ width: (b / 100) * w * 0.86 * Math.min(1, Math.max(0, on * bars.length - j)), height: row * 0.36, borderRadius: 8, background: m && m.on > 0.5 ? "#FF7A66" : j === 0 ? tint(accent(), 0.85) : `rgba(${ink},${j % 2 ? 0.34 : 0.2})` }} />)}
          </div>
        );
      })}
    </div>
  );
};

/** When the instruction is typed (frames from the start of the scene); the sound of the keys uses the same numbers. */
export const promptTiming = (text: string, fps: number) => {
  const start = 9;
  const cps = Math.max(17, text.length / 1.7); // a long instruction may not take longer than about 1.7 s
  return { start, cps, typed: start + typingDurationFrames(text, fps, cps) };
};
export const commentTiming = (word: string, fps: number) => ({ start: 22, typed: 22 + typingDurationFrames(word, fps, 9) });

/** The Claude window: the spoken instruction is typed, sent, and the work runs. */
const ClaudeWindow: React.FC<AppProps> = (p) => {
  const { s, frame, fps, w, h } = p;
  const small = h < 360;
  const tall = h > 620;
  const pad = small ? 26 : 34;
  const inner = w - pad * 2;
  const text = s.prompt_text ?? "";
  const { start, cps, typed } = promptTiming(text, fps);
  const sent = measuredEnter(frame, typed + 5, 10);
  const lines = (s.status_lines ?? []).slice(0, small ? 1 : 3);
  const boxH = small ? 120 : tall ? 214 : 138;
  const size = fitBlock(`> ${text}`, inner - 170, boxH - 40, tall ? 62 : 50, 34, 0.62, 1.2);
  const rowH = tall ? 82 : 62;
  return (
    <Window p={p} dark title={s.title ?? "Claude"} src={s.src} bar={small ? 60 : undefined}
      right={<div style={{ display: "flex", gap: 8 }}>{[0, 1, 2].map((i) => <div key={i} style={{ width: 13, height: 13, borderRadius: 7, background: "#E08A63", opacity: frame > typed ? 0.25 + 0.75 * pulse(frame + i * 6, 30) : 0.2 }} />)}</div>}>
      <div style={{ padding: pad, paddingTop: small ? 18 : pad, display: "flex", flexDirection: "column", gap: tall ? 24 : 14 }}>
        <div style={{ boxSizing: "border-box", width: inner, height: boxH, borderRadius: 26, padding: "0 24px 0 28px", display: "flex", alignItems: "center", gap: 20, background: "#302F2A", border: `3px solid ${sent > 0.5 ? "rgba(255,255,255,0.14)" : "#D97757"}` }}>
          <div style={{ flex: 1, fontFamily: FONT_MONO, fontWeight: 600, fontSize: size, lineHeight: 1.2 }}>
            <span style={{ color: "#E08A63" }}>&gt; </span>{typedText(text, frame - start, fps, cps)}{sent < 0.5 ? <Caret frame={frame} color="#E08A63" typing={frame < typed} /> : null}
          </div>
          <div style={{ width: 66, height: 66, borderRadius: 20, background: frame >= typed ? "#D97757" : "#45433C", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, transform: `scale(${1 - 0.16 * Math.max(0, 1 - Math.abs(frame - typed - 4) / 4)})` }}>
            <Icon d="M12 19V5M6 11l6-6 6 6" size={40} color="#fff" />
          </div>
        </div>
        {lines.map((x, i) => {
          const at = Math.max(typed + 12 + i * 9, lineAt(p, i, typed + 16, 17));
          const on = measuredEnter(frame, at);
          const done = measuredEnter(frame, at + 13);
          return (
            <div key={i} style={{ height: rowH - 14, display: "flex", alignItems: "center", gap: 20, opacity: on, transform: `translateY(${(1 - on) * 20}px)`, fontFamily: FONT_UI, fontWeight: 700, fontSize: fitLine(x, inner - 80, tall ? 48 : 40, 32, 0.56) }}>
              {done > 0.02 ? <Check on={done} size={tall ? 48 : 40} /> : <div style={{ width: tall ? 48 : 40, height: tall ? 48 : 40, boxSizing: "border-box", borderRadius: 99, border: "5px solid rgba(255,255,255,0.2)", borderTopColor: "#E08A63", transform: `rotate(${frame * 14}deg)` }} />}
              <span style={{ whiteSpace: "nowrap" }}>{x}</span>
            </div>
          );
        })}
        {!small ? <div style={{ opacity: sent * 0.9, borderTop: `2px solid ${DARK.line}`, paddingTop: 14 }}><CodeLines frame={frame - typed - 8} w={inner} h={Math.max(40, h - (tall ? 84 : 66) - pad * 2 - boxH - lines.length * (rowH + (tall ? 10 : 0)) - 40)} row={tall ? 38 : 28} speed={0.2} /></div> : null}
      </div>
    </Window>
  );
};

/** Nodes on a canvas, a light runs from one to the next: an automation at work. */
const Workflow: React.FC<AppProps> = (p) => {
  const { s, frame, w, h } = p;
  const items = (s.status_lines ?? []).slice(0, 4);
  const n = items.length;
  const tall = h > 620;
  const bar = tall ? 84 : 66;
  const H = h - bar;
  const node = tall ? { w: w * 0.62, h: Math.min(176, (H - 80) / n - 50) } : { w: (w - 70 - (n - 1) * 44) / n, h: 226 };
  const at = items.map((_, i) => Math.max(8 + i * 5, lineAt(p, i, 12, 22)));
  const pos = items.map((_, i) => tall
    ? { x: (w - node.w) / 2 + (i % 2 ? 1 : -1) * w * 0.12, y: (H - n * node.h - (n - 1) * ((H - 80 - n * node.h) / Math.max(1, n - 1))) / 2 + i * (node.h + (H - 80 - n * node.h) / Math.max(1, n - 1)) }
    : { x: 35 + i * (node.w + 44), y: (H - node.h) / 2 + (i % 2 ? 22 : -22) });
  return (
    <Window p={p} title={s.title ?? "Workflow"} src={s.src} right={<div style={{ padding: "8px 20px", borderRadius: 99, background: tint(GREEN, 0.14), color: "#1C7A49", fontFamily: FONT_UI, fontWeight: 800, fontSize: 28, display: "flex", gap: 10, alignItems: "center" }}><div style={{ width: 14, height: 14, borderRadius: 9, background: GREEN, opacity: 0.35 + 0.65 * pulse(frame, 28) }} />aktiv</div>}>
      <svg width={w} height={H} style={{ position: "absolute", inset: 0 }}>
        <defs><pattern id="dots" width="34" height="34" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="2.2" fill="rgba(29,35,51,0.16)" /></pattern></defs>
        <rect width={w} height={H} fill="url(#dots)" />
        {pos.slice(1).map((b, i) => {
          const a = pos[i];
          const [x1, y1, x2, y2] = tall ? [a.x + node.w / 2, a.y + node.h, b.x + node.w / 2, b.y] : [a.x + node.w, a.y + node.h / 2, b.x, b.y + node.h / 2];
          const c = tall ? [x1, (y1 + y2) / 2, x2, (y1 + y2) / 2] : [(x1 + x2) / 2, y1, (x1 + x2) / 2, y2];
          const draw = measuredEnter(frame, at[i + 1] - 9, 10);
          const t = ((frame + i * 12) % 34) / 34;
          const bez = (q: number, u: number, v: number, z: number) => (1 - t) ** 3 * q + 3 * (1 - t) ** 2 * t * u + 3 * (1 - t) * t * t * v + t ** 3 * z;
          return (
            <g key={i}>
              <path d={`M${x1} ${y1} C${c[0]} ${c[1]} ${c[2]} ${c[3]} ${x2} ${y2}`} fill="none" stroke={accent()} strokeWidth={7} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} opacity={draw} />
              {frame > at[i + 1] + 4 ? <circle cx={bez(x1, c[0], c[2], x2)} cy={bez(y1, c[1], c[3], y2)} r={13} fill="#fff" stroke={accent()} strokeWidth={6} /> : null}
            </g>
          );
        })}
      </svg>
      {items.map((x, i) => {
        const icons = iconsFor(items);
        const on = measuredEnter(frame, 3 + i * 3); // the plan stands there from the start, each step lights up with its word
        const lit = measuredEnter(frame, at[i] + 4);
        const beat = pulse(frame - i * 12, 34) * lit;
        return (
          <div key={i} style={{ position: "absolute", left: pos[i].x, top: pos[i].y, width: node.w, height: node.h, boxSizing: "border-box", borderRadius: 30, background: "#fff", border: `4px solid ${lit > 0.5 ? accent() : "rgba(29,35,51,0.18)"}`, boxShadow: `0 14px 34px rgba(29,35,51,0.16), 0 0 0 ${10 * beat}px ${tint(accent(), 0.16)}`, display: "flex", flexDirection: tall ? "row" : "column", alignItems: "center", justifyContent: tall ? "flex-start" : "center", gap: tall ? 26 : 16, padding: tall ? "0 30px" : "0 12px", opacity: on * (0.5 + 0.5 * lit), transform: `scale(${0.82 + 0.18 * on})` }}>
            <div style={{ width: 92, height: 92, borderRadius: 26, background: tint(accent(), 0.13), display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>{icons ? <Icon d={icons[i]} size={56} color={accent()} /> : <span style={{ fontFamily: FONT_UI, fontWeight: 850, fontSize: 52, color: accent() }}>{i + 1}</span>}</div>
            <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: fitLine(x, tall ? node.w - 190 : node.w - 26, 50, 30, 0.6), color: LIGHT.text, whiteSpace: "nowrap" }}>{x}</span>
            <div style={{ position: "absolute", right: -14, top: -14 }}><Check on={lit} size={50} /></div>
          </div>
        );
      })}
    </Window>
  );
};

/** A conversation: lines starting with ">" are sent, the others arrive. */
const Chat: React.FC<AppProps> = (p) => {
  const { s, frame, w, h } = p;
  const lines = (s.status_lines ?? []).slice(0, h > 620 ? 4 : 2);
  const tall = h > 620;
  const size = tall ? 60 : 42;
  const wide = tall ? 0.78 : 0.68;
  return (
    <Window p={p} title={s.title ?? "Nachricht"} right={<Icon d={ICONS[5][1]} size={44} color={accent()} />}>
      <div style={{ position: "absolute", inset: 0, background: "#F6F4EF", padding: tall ? 38 : 26, display: "flex", flexDirection: "column", justifyContent: tall ? "center" : "flex-start", gap: tall ? 30 : 16 }}>
        {lines.map((raw, i) => {
          const mine = raw.startsWith(">");
          const x = raw.replace(/^>\s*/, "");
          const at = lineAt(p, i, 10, 26);
          const on = measuredEnter(frame, at);
          const writing = mine ? 0 : Math.max(0, 1 - measuredEnter(frame, at + 11, 4));
          const cut = mine ? typedText(x, frame - at, 30, 34) : x;
          const px = fitBlock(x, w * wide - 60, size * (tall ? 3.8 : 2.7), size, 34, 0.56, 1.2);
          return (
            <div key={i} style={{ alignSelf: mine ? "flex-end" : "flex-start", display: "flex", alignItems: "flex-end", gap: 16, opacity: on, transform: `translateY(${(1 - on) * 34}px) scale(${0.94 + 0.06 * on})`, transformOrigin: mine ? "100% 100%" : "0% 100%" }}>
              {!mine ? <div style={{ width: 68, height: 68, borderRadius: 40, background: "#D8D3C8", display: "flex", alignItems: "center", justifyContent: "center" }}><Icon d="M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8M4.5 21c1-9 14-9 15 0" size={42} color="#6B675E" /></div> : null}
              <div style={{ position: "relative", maxWidth: w * wide, padding: "22px 30px", borderRadius: 34, borderBottomRightRadius: mine ? 8 : 34, borderBottomLeftRadius: mine ? 34 : 8, background: mine ? accent() : "#fff", color: mine ? "#fff" : LIGHT.text, boxShadow: "0 10px 26px rgba(29,35,51,0.12)", fontFamily: FONT_UI, fontWeight: 700, fontSize: px, lineHeight: 1.2 }}>
                <span style={{ visibility: "hidden" }}>{x}</span>
                <span style={{ position: "absolute", left: 30, right: 30, top: 22, opacity: 1 - writing }}>{cut}</span>
                {writing > 0 ? <span style={{ position: "absolute", left: 30, top: "50%", display: "flex", gap: 10, opacity: writing }}>{[0, 1, 2].map((k) => <span key={k} style={{ width: 15, height: 15, borderRadius: 9, background: "#9A958A", transform: `translateY(${-9 * pulse(frame + k * 5, 16)}px)` }} />)}</span> : null}
              </div>
            </div>
          );
        })}
        {lines.length && lines[lines.length - 1].startsWith(">") ? (() => { // nobody has answered: the other side is being waited for
          const t = frame - lineAt(p, lines.length - 1, 10, 26) - Math.round(lines[lines.length - 1].length * 0.9) - 6;
          return <div style={{ alignSelf: "flex-start", display: "flex", gap: 14, padding: "26px 34px", borderRadius: 34, background: "#fff", boxShadow: "0 10px 26px rgba(29,35,51,0.12)", opacity: measuredEnter(t, 0) }}>{[0, 1, 2].map((k) => <span key={k} style={{ width: 22, height: 22, borderRadius: 12, background: "#9A958A", transform: `translateY(${-13 * pulse(frame + k * 6, 22)}px)` }} />)}</div>;
        })() : null}
        <div style={{ position: "absolute", left: 30, right: 30, bottom: 26, height: 78, borderRadius: 40, background: "#fff", border: `2px solid ${LIGHT.line}`, display: tall ? "flex" : "none", alignItems: "center", justifyContent: "space-between", padding: "0 12px 0 32px" }}>
          <Caret frame={frame} color={accent()} /><div style={{ width: 56, height: 56, borderRadius: 30, background: accent(), display: "flex", alignItems: "center", justifyContent: "center" }}><Icon d="M12 19V5M6 11l6-6 6 6" size={34} color="#fff" /></div>
        </div>
      </div>
    </Window>
  );
};

/** A file that is being written, line by line as it is spoken. */
const FileEditor: React.FC<AppProps> = (p) => {
  const { s, frame, fps, w, h } = p;
  const lines = (s.status_lines ?? []).slice(0, 4);
  const tall = h > 620;
  const H = h - (tall ? 84 : 66);
  const row = Math.min(tall ? 132 : 92, (H - 40) / lines.length);
  const at = lines.map((_, i) => lineAt(p, i, 10, 24));
  const cur = at.filter((a) => frame >= a).length - 1;
  return (
    <Window p={p} dark title={s.title ?? "Datei"} right={<Icon d="M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7" size={42} color="#E08A63" />}>
      <div style={{ padding: "20px 0" }}>
        {lines.map((x, i) => (
          <div key={i} style={{ height: row, display: "flex", alignItems: "center", gap: 28, padding: "0 34px", background: i === cur ? "rgba(217,119,87,0.16)" : undefined }}>
            <span style={{ width: 44, textAlign: "right", fontFamily: FONT_MONO, fontSize: 34, color: "rgba(245,242,236,0.34)" }}>{i + 1}</span>
            <span style={{ fontFamily: FONT_MONO, fontWeight: 600, whiteSpace: "nowrap", fontSize: fitLine(x, w - 190, tall ? 58 : 48, 32, 0.62), color: DARK.text }}>
              {typedText(x, frame - at[i], fps, 30)}{i === cur || (cur < 0 && i === 0) ? <Caret frame={frame} color="#E08A63" typing={frame < at[i] + x.length} /> : null}
            </span>
          </div>
        ))}
        {tall ? <div style={{ padding: "20px 34px 0 106px", opacity: 0.55 }}><CodeLines frame={frame - 6} w={w - 150} h={Math.max(0, H - 60 - lines.length * row)} row={40} speed={0.1} /></div> : null}
      </div>
    </Window>
  );
};

/** Code under a moving light; what is found gets a red line and its name. */
const CodeScan: React.FC<AppProps> = (p) => {
  const { s, frame, w, h } = p;
  const found = (s.status_lines ?? []).slice(0, 3);
  const tall = h > 620;
  const H = h - (tall ? 84 : 66);
  const row = tall ? 46 : 36;
  const at = found.map((_, i) => lineAt(p, i, 22, 24));
  const rows = found.map((_, i) => Math.round(((i + 0.5) * (H / row)) / found.length));
  const y = interpolate((frame % 80) / 80, [0, 0.5, 1], [0, H, 0], { easing: (t) => t });
  return (
    <Window p={p} dark title={s.title ?? "Analyse"} right={<Icon d={ICONS[7][1]} size={48} color="#E08A63" />}>
      <CodeLines frame={frame} w={w} h={H} row={row} still marks={rows.map((r, i) => ({ row: r, on: measuredEnter(frame, at[i]) }))} />
      <div style={{ position: "absolute", left: 0, right: 0, top: y - 90, height: 180, background: `linear-gradient(180deg, transparent, ${tint("#E08A63", 0.2)} 48%, #F0A07C 50%, ${tint("#E08A63", 0.2)} 52%, transparent)` }} />
      {found.map((x, i) => {
        const on = measuredEnter(frame, at[i]);
        return (
          <div key={i} style={{ position: "absolute", right: 30, top: Math.min(H - 94, Math.max(8, rows[i] * row + row / 2 - 42)), height: 84, padding: "0 30px 0 22px", borderRadius: 24, background: "#fff", color: LIGHT.text, display: "flex", alignItems: "center", gap: 18, boxShadow: "0 16px 40px rgba(0,0,0,0.5)", opacity: on, transform: `translateX(${(1 - on) * 80}px)`, fontFamily: FONT_UI, fontWeight: 800, fontSize: fitLine(x, w * 0.72, 44, 32, 0.58), whiteSpace: "nowrap" }}>
            <div style={{ width: 46, height: 46, borderRadius: 30, background: "#E5533D", color: "#fff", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 900, fontSize: 34, transform: `scale(${1 + 0.1 * pulse(frame + i * 9, 30)})` }}>!</div>{x}
          </div>
        );
      })}
    </Window>
  );
};

/** An app or website that is put together part by part, then used. */
const AppBuild: React.FC<AppProps> = (p) => {
  const { s, frame, w, h } = p;
  const tall = h > 620;
  const a = accent();
  const pw = tall ? Math.min(w * 0.62, h * 0.5) : w;
  const H = tall ? h : h - 66;
  const in_ = (i: number): React.CSSProperties => { const on = measuredEnter(frame, 8 + i * 7, 11); return { opacity: on, transform: `translateY(${(1 - on) * (i % 2 ? 70 : -50)}px) scale(${0.86 + 0.14 * on})` }; };
  const block = (st: React.CSSProperties, i: number, kids?: React.ReactNode) => <div key={i} style={{ borderRadius: 26, ...st, ...in_(i) }}>{kids}</div>;
  const tap = (frame % 54) / 54;
  const active = Math.floor(frame / 54) % 3;
  const title = s.title ?? "Deine App";
  const photo = `linear-gradient(135deg, ${a}, ${tint(a, 0.55)} 55%, #F2D7B8)`;
  const body = (
    <div style={{ position: "absolute", inset: 0, background: "#FBF8F3", padding: tall ? "66px 30px 26px" : 26, boxSizing: "border-box", display: "flex", flexDirection: tall ? "column" : "row", gap: 22 }}>
      {block({ flex: tall ? "0 0 34%" : "0 0 46%", background: photo, position: "relative", overflow: "hidden" }, 0, <>
        <div style={{ position: "absolute", width: pw * 0.4, height: pw * 0.4, borderRadius: "50%", background: "rgba(255,255,255,0.25)", right: -40 + 20 * pulse(frame, 120), top: -50 }} />
        <div style={{ position: "absolute", left: 28, right: 28, bottom: 24, fontFamily: FONT_UI, fontWeight: 900, color: "#fff", lineHeight: 1.05, letterSpacing: "-0.02em", fontSize: fitBlock(title, (tall ? pw - 60 : w * 0.46) - 60, 170, 62, 36, 0.58, 1.05) }}>{title}</div></>)}
      <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 18 }}>
        <div style={{ display: "flex", gap: 16, height: tall ? 110 : 84 }}>{[0, 1, 2].map((i) => block({ flex: 1, background: i === active ? a : "#fff", boxShadow: "0 8px 22px rgba(29,35,51,0.1)", display: "flex", alignItems: "center", justifyContent: "center" }, i + 1, <Icon d={ICONS[[3, 1, 5][i]][1]} size={48} color={i === active ? "#fff" : a} />))}</div>
        {[0, 1].map((i) => block({ flex: 1, background: "#fff", boxShadow: "0 8px 22px rgba(29,35,51,0.1)", display: "flex", alignItems: "center", gap: 20, padding: "0 22px" }, i + 4, <>
          <div style={{ width: 68, height: 68, borderRadius: 20, background: i ? tint(a, 0.22) : photo }} />
          <div style={{ flex: 1 }}><div style={{ height: 18, width: `${i ? 54 : 72}%`, borderRadius: 9, background: "rgba(29,35,51,0.55)" }} /><div style={{ height: 14, width: `${i ? 78 : 50}%`, borderRadius: 9, marginTop: 14, background: "rgba(29,35,51,0.18)" }} /></div></>))}
        {block({ height: tall ? 96 : 72, background: a, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 0 0 ${14 * (1 - tap) * (tap > 0.05 ? 1 : 0)}px ${tint(a, 0.2)}` }, 6, <Icon d="M5 12h14M13 6l6 6-6 6" size={50} color="#fff" />)}
      </div>
      {frame > 58 ? <svg width={70} height={70} viewBox="0 0 24 24" style={{ position: "absolute", left: (tall ? pw * 0.62 : w * 0.74) + 40 * (1 - measuredEnter(frame, 58, 14)), bottom: (tall ? 34 : 4) - 60 * (1 - measuredEnter(frame, 58, 14)), transform: `scale(${1 - 0.14 * Math.max(0, 1 - tap * 8)})` }}><path d="M5 2l14 11-6.5 1L9 21z" fill="#1D2333" stroke="#fff" strokeWidth={1.6} /></svg> : null}
    </div>
  );
  if (!tall) return <Window p={p} title={title}>{body}</Window>;
  const up = measuredEnter(frame, 0, 12);
  return (
    <div style={{ width: w, height: h, display: "flex", justifyContent: "center" }}>
      <div style={{ position: "relative", width: pw, height: H, boxSizing: "border-box", borderRadius: 70, border: "14px solid #17181B", overflow: "hidden", boxShadow: "0 40px 110px rgba(0,0,0,0.55), 0 0 0 3px rgba(255,255,255,0.2)", transform: `perspective(2000px) translateY(${(1 - up) * 140}px) rotateY(${-5 + 5 * Math.sin(frame / 34)}deg)`, opacity: up }}>
        {body}<div style={{ position: "absolute", left: "50%", top: 14, width: 150, height: 34, marginLeft: -75, borderRadius: 20, background: "#17181B" }} />
      </div>
    </div>
  );
};

/** Every day gets its post. */
const Calendar: React.FC<AppProps> = (p) => {
  const { s, frame, w, h } = p;
  const tall = h > 620;
  const weeks = tall ? 5 : 2;
  const H = h - (tall ? 84 : 66);
  const gap = 12;
  const cw = (w - 56 - gap * 6) / 7;
  const ch = (H - 88 - gap * weeks) / weeks;
  const a = accent();
  const per = 30 / (weeks * 7); // all in within a second
  return (
    <Window p={p} title={s.title ?? "Kalender"} right={<Icon d={ICONS[1][1]} size={46} color={a} />}>
      <div style={{ padding: "18px 28px" }}>
        <div style={{ display: "flex", gap, height: 44 }}>{["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"].map((d) => <div key={d} style={{ width: cw, textAlign: "center", fontFamily: FONT_UI, fontWeight: 800, fontSize: 32, color: LIGHT.dim }}>{d}</div>)}</div>
        <div style={{ display: "flex", flexWrap: "wrap", gap }}>
          {Array.from({ length: weeks * 7 }, (_, i) => {
            const on = measuredEnter(frame, 9 + i * per, 9);
            const lit = Math.floor(frame / 5) % (weeks * 7 + 8) === i;
            return (
              <div key={i} style={{ position: "relative", width: cw, height: ch, borderRadius: 20, background: "#F1EEE7", overflow: "hidden" }}>
                <div style={{ position: "absolute", inset: 6, borderRadius: 16, background: i % 3 === 0 ? a : i % 3 === 1 ? tint(a, 0.6) : "#2B3148", opacity: on, transform: `translateY(${(1 - on) * -60}px) scale(${lit ? 1.06 : 1})`, display: "flex", alignItems: "center", justifyContent: "center" }}><Icon d={ICONS[[4, 3, 2][i % 3]][1]} size={Math.min(cw, ch) * 0.46} color="#fff" /></div>
              </div>
            );
          })}
        </div>
      </div>
    </Window>
  );
};

/** A sponsored post whose text is the sentence that is talked about. */
const AdPost: React.FC<AppProps> = (p) => {
  const { s, frame, fps, w, h } = p;
  const tall = h > 620;
  const cw = tall ? w * 0.84 : w;
  const text = (s.status_lines ?? []).join(" ");
  const a = accent();
  const up = measuredEnter(frame, 0, 12);
  const tw = tall ? cw - 60 : cw * 0.54 - 50;
  const size = fitBlock(text, tw, tall ? 190 : 210, 54, 34, 0.56, 1.18);
  const tap = (frame % 48) / 48;
  const head = (
    <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
      {s.src ? <Img src={s.src} style={{ width: 70, height: 70, objectFit: "contain" }} /> : <div style={{ width: 70, height: 70, borderRadius: 40, background: a }} />}
      <div style={{ fontFamily: FONT_UI, color: LIGHT.text }}><div style={{ fontWeight: 900, fontSize: fitLine(s.title ?? "Deine Anzeige", tw - 90, 42, 30, 0.58) }}>{s.title ?? "Deine Anzeige"}</div><div style={{ fontWeight: 600, fontSize: 30, color: LIGHT.dim }}>Gesponsert</div></div>
    </div>
  );
  const pic = <div style={{ position: "relative", flex: 1, borderRadius: 26, overflow: "hidden", background: `linear-gradient(140deg, #2B3148, ${a} 60%, #F2D7B8)` }}>
    {[0, 1, 2].map((i) => <div key={i} style={{ position: "absolute", borderRadius: "50%", width: 260 + i * 130, height: 260 + i * 130, left: `${20 + i * 18 + 6 * Math.sin(frame / 30 + i)}%`, top: `${10 + i * 12 + 5 * Math.cos(frame / 26 + i)}%`, background: "rgba(255,255,255,0.12)" }} />)}
    <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center" }}><div style={{ width: 130, height: 130, borderRadius: 80, background: "rgba(255,255,255,0.92)", display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${1 + 0.07 * pulse(frame, 36)})` }}><Icon d="M8 5l11 7-11 7z" size={72} color={a} /></div></div>
  </div>;
  const copy = <div style={{ width: tw, minHeight: size * 2.3, fontFamily: FONT_UI, fontWeight: 700, fontSize: size, lineHeight: 1.18, color: LIGHT.text }}>{typedText(text, frame - 10, fps, 30)}<Caret frame={frame} color={a} typing={frame < 10 + text.length} /></div>;
  const button = <div style={{ height: tall ? 92 : 76, borderRadius: 24, background: a, color: "#fff", display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_UI, fontWeight: 800, fontSize: 40, boxShadow: `0 0 0 ${16 * (1 - tap)}px ${tint(a, 0.2 * (1 - tap))}` }}>Mehr dazu</div>;
  return (
    <div style={{ width: w, height: h, display: "flex", justifyContent: "center", opacity: up, transform: `translateY(${(1 - up) * 90}px)` }}>
      <div style={{ boxSizing: "border-box", width: cw, height: h, borderRadius: 40, background: "#fff", padding: 30, boxShadow: "0 40px 100px rgba(0,0,0,0.5)", display: "flex", flexDirection: tall ? "column" : "row", gap: 24 }}>
        {tall ? <>{head}{copy}{pic}{button}</> : <><div style={{ width: tw, display: "flex", flexDirection: "column", justifyContent: "space-between" }}>{head}{copy}{button}</div>{pic}</>}
      </div>
    </div>
  );
};

/** As many people as were said; they are reached one after the other. */
const People: React.FC<AppProps> = (p) => {
  const { s, frame, w, h } = p;
  const n = Math.max(2, Math.min(40, parseInt((s.title ?? "").replace(/\D/g, ""), 10) || 12));
  const tall = h > 620;
  const head = tall ? 190 : 128;
  // as many columns as give the biggest people
  const fit = (c: number) => Math.min((w - 40) / c, (h - head) / Math.ceil(n / c), 260);
  const cols = Array.from({ length: n }, (_, i) => i + 1).reduce((a, b) => (fit(b) > fit(a) + 0.5 ? b : a), 1);
  const cell = fit(cols);
  const a = accent();
  const t = themeOf(true);
  const lit = (i: number) => measuredEnter(frame, 14 + i * Math.max(1.2, 44 / n), 8);
  return (
    <div style={{ width: w, height: h, display: "flex", flexDirection: "column", alignItems: "center", opacity: measuredEnter(frame, 0) }}>
      <div style={{ height: head, textAlign: "center", fontFamily: FONT_UI, color: "#fff" }}>
        <div style={{ fontWeight: 900, letterSpacing: "-0.03em", lineHeight: 1, fontSize: tall ? 112 : 72 }}>{s.title}</div>
        {s.subtitle ? <div style={{ fontWeight: 700, fontSize: tall ? 48 : 36, marginTop: 8, color: t.text2 }}>{s.subtitle}</div> : null}
      </div>
      <div style={{ width: cell * cols, display: "flex", flexWrap: "wrap", justifyContent: "center" }}>
        {Array.from({ length: n }, (_, i) => {
          const on = lit(i);
          const hop = pulse(frame + i * 11, 46);
          return (
            <div key={i} style={{ position: "relative", width: cell, height: cell, display: "flex", alignItems: "center", justifyContent: "center" }}>
              <div style={{ width: cell * 0.76, height: cell * 0.76, borderRadius: "50%", background: on > 0.5 ? a : "rgba(255,255,255,0.14)", display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${0.85 + 0.15 * on + 0.03 * hop * on})` }}><Icon d="M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8M4.5 21c1-9 14-9 15 0" size={cell * 0.48} color={on > 0.5 ? "#fff" : "rgba(255,255,255,0.5)"} /></div>
              <div style={{ position: "absolute", right: cell * 0.03, top: cell * 0.03, opacity: on, transform: `scale(${on})`, width: cell * 0.34, height: cell * 0.34, borderRadius: "40% 40% 40% 8%", background: "#fff", display: "flex", alignItems: "center", justifyContent: "center" }}><Icon d={ICONS[5][1]} size={cell * 0.2} color={a} /></div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

const SCENES: Record<(typeof APP_PANELS)[number], React.FC<AppProps>> = { claude_window: ClaudeWindow, workflow: Workflow, chat: Chat, file: FileEditor, code_scan: CodeScan, app_build: AppBuild, calendar: Calendar, ad_post: AdPost, people: People, trend: StudioTrend, reveal: makeReveal(iconsFor, lineAt) };
/** What the skin "studio" draws in its own way; the rest are the same windows on its stage. */
const STUDIO: Partial<typeof SCENES> = { chat: makeChat(lineAt), workflow: makeSteps(iconsFor, lineAt), people: StudioPeople };
export const StudioSteps = makeSteps(iconsFor, lineAt);
export const AppScene: React.FC<AppProps> = (p) => {
  const C = (p.studio && STUDIO[p.s.panel as keyof typeof SCENES]) || SCENES[p.s.panel as keyof typeof SCENES];
  return <C {...p} />;
};

/** The comment is really typed and sent while the speaker asks for it. */
export const CommentField: React.FC<{ word: string; frame: number; fps: number }> = ({ word, frame, fps }) => {
  const up = interpolate(frame, [6, 16], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: MEASURED_ENTER_EASING });
  const { typed } = commentTiming(word, fps);
  const sent = measuredEnter(frame, typed + 6);
  return (
    <div style={{ width: 640, height: 96, boxSizing: "border-box", borderRadius: 48, background: "#fff", display: "flex", alignItems: "center", gap: 20, padding: "0 14px 0 18px", boxShadow: "0 18px 44px rgba(0,0,0,0.4)", opacity: up, transform: `translateY(${(1 - up) * 40}px)` }}>
      <div style={{ width: 62, height: 62, borderRadius: 40, background: "#D8D3C8", display: "flex", alignItems: "center", justifyContent: "center" }}><Icon d="M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8M4.5 21c1-9 14-9 15 0" size={38} color="#6B675E" /></div>
      <span style={{ flex: 1, fontFamily: FONT_UI, fontWeight: 800, fontSize: 44, color: LIGHT.text, whiteSpace: "nowrap" }}>{typedText(word, frame - 22, fps, 9)}{sent < 0.5 ? <Caret frame={frame} color={accent()} typing={frame < typed} /> : null}</span>
      {sent > 0.02 ? <Check on={sent} size={64} /> : <div style={{ width: 68, height: 68, borderRadius: 40, background: accent(), display: "flex", alignItems: "center", justifyContent: "center" }}><Icon d="M12 19V5M6 11l6-6 6 6" size={40} color="#fff" /></div>}
    </div>
  );
};
