import React from "react";
import { Img, interpolate } from "remotion";
import { Scene } from "../types";
import { FONT_UI, fitBlock, fitLine } from "../typography";
import { countUpFromPartial, measuredEnter, pulse, typedText } from "./animations";
import { themeOf, tint } from "./panels/panelKit";
import { formatStat, parseStat } from "./panels/StatCounterPanel";
import type { AppProps } from "./AppScenes";

// Skin "studio" (2026-12-17). Owner: "nothing artificial; the quality, the entrances and transitions of good editors are far above ours".
// What was learned from watching is technique only: one near-black stage with soft light, one accent, thin next to heavy type, glass with a
// hairline edge, everything arrives out of focus and settles, curves draw themselves, one idea per screen. Design, texts and components are
// our own. No generated pictures, and nothing here looks like data unless it was said: a curve has no axis and no values.

const heavy = 850;
const light = 340;
const accent = () => themeOf(true).accentText;
const fill = () => themeOf(true).accentFill;

/** Out of focus, a little too small and low -> sharp and in place. Long tail: it settles instead of stopping. */
export const arrive = (frame: number, delay = 0, dur = 18, dist = 46): React.CSSProperties => {
  const p = measuredEnter(frame, delay, dur);
  return { opacity: Math.min(1, p * 1.35), filter: p < 0.995 ? `blur(${((1 - p) * 20).toFixed(1)}px)` : undefined, transform: `translateY(${((1 - p) * dist).toFixed(1)}px) scale(${(0.93 + 0.07 * p).toFixed(4)})` };
};

/** The room everything stands in: near black, two large soft lights that wander very slowly. */
export const StudioStage: React.FC<{ frame: number; w?: number; h?: number }> = ({ frame, w = 1080, h = 1920 }) => {
  const a = fill();
  const x = Math.sin(frame / 70), y = Math.cos(frame / 90);
  return (
    <div style={{ position: "absolute", left: 0, top: 0, width: w, height: h, overflow: "hidden", background: "#08090B" }}>
      <div style={{ position: "absolute", inset: 0, background: `radial-gradient(${w * 0.95}px ${w * 0.75}px at ${18 + 5 * x}% ${24 + 4 * y}%, rgba(214,222,240,0.17), transparent 70%), radial-gradient(${w * 0.9}px ${w * 0.8}px at ${88 - 5 * x}% ${70 - 4 * y}%, ${tint(a, 0.26)}, transparent 70%), linear-gradient(180deg, rgba(0,0,0,0.35), transparent 22%, transparent 70%, rgba(0,0,0,0.5))` }} />
    </div>
  );
};

/** Hairline edge that catches the light at the top left, and a slow reflection. */
const Edge: React.FC<{ radius: number; on?: number }> = ({ radius, on = 0 }) => (
  <div style={{ position: "absolute", inset: 0, borderRadius: radius, padding: 2, pointerEvents: "none", background: on > 0.01 ? `linear-gradient(155deg, ${tint(accentHex(), 0.4 + 0.6 * on)}, ${tint(accentHex(), 0.25 * on + 0.1)} 45%, ${tint(accentHex(), 0.3 + 0.4 * on)})` : "linear-gradient(155deg, rgba(255,255,255,0.62), rgba(255,255,255,0.1) 38%, rgba(255,255,255,0.07) 62%, rgba(255,255,255,0.34))", WebkitMask: "linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0)", WebkitMaskComposite: "xor", maskComposite: "exclude" }} />
);
const accentHex = () => { const a = accent(); return a.startsWith("#") ? a : "#FFFFFF"; };

export const Glass: React.FC<{ radius?: number; on?: number; over?: boolean; frame?: number; style?: React.CSSProperties; children?: React.ReactNode }> = ({ radius = 44, on, over, frame = 0, style, children }) => (
  <div style={{ position: "relative", boxSizing: "border-box", borderRadius: radius, overflow: "hidden", background: over ? "linear-gradient(160deg, rgba(34,36,43,0.84), rgba(12,13,17,0.88))" : "linear-gradient(160deg, rgba(255,255,255,0.135), rgba(255,255,255,0.04) 46%, rgba(255,255,255,0.075))", backdropFilter: over ? "blur(30px) saturate(1.25)" : undefined, boxShadow: "0 44px 90px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.16)", ...style }}>
    <div style={{ position: "absolute", inset: 0, pointerEvents: "none", background: `linear-gradient(112deg, transparent ${((frame * 0.75) % 200) - 50}%, rgba(255,255,255,0.055) ${((frame * 0.75) % 200) - 30}%, transparent ${((frame * 0.75) % 200) - 10}%)` }} />
    {children}
    <Edge radius={radius} on={on} />
  </div>
);

const LIGHT_WORD = /^(der|die|das|den|dem|des|ein|eine|einen|einem|einer|und|oder|ist|sind|war|im|in|am|an|auf|mit|für|ohne|von|vom|zu|zum|zur|pro|vor|nach|nicht|kein|keine|keinen|du|dein|deine|deinen|ich|mein|meine|es|so|erst|dann|nur|mehr)$/i;
/** Which words of a line carry it: the ones with a number, else the last word that is not a small one. */
export const weigh = (text: string): boolean[] => {
  const ws = text.split(" ");
  if (ws.length === 1) return [true];
  if (ws.some((x) => /\d/.test(x))) return ws.map((x) => /[\d€%]/.test(x));
  let k = ws.length - 1;
  while (k > 0 && LIGHT_WORD.test(ws[k])) k--;
  return ws.map((_, i) => i === k);
};

/** One line, thin words next to heavy ones, each word arriving a moment after the one before. */
export const Line: React.FC<{ text: string; size: number; frame: number; delay?: number; step?: number; color?: string; glow?: number; all?: "heavy" | "light"; wrap?: boolean; align?: "center" | "left" }> = ({ text, size, frame, delay = 0, step = 3, color = "#FFFFFF", glow = 0, all, wrap, align = "center" }) => {
  const on = weigh(text);
  return (
    <div style={{ fontFamily: FONT_UI, fontSize: size, lineHeight: 1.08, letterSpacing: "-0.045em", whiteSpace: wrap ? "normal" : "nowrap", textAlign: align, textWrap: "balance", color, textShadow: glow ? `0 0 ${size * 0.5 * glow}px rgba(255,255,255,${0.42 * glow}), 0 0 ${size * 0.14}px rgba(255,255,255,${0.22 * glow})` : undefined, paddingBottom: "0.12em" }}>
      {text.split(" ").map((x, i) => (
        <React.Fragment key={i}>{i ? " " : ""}<span style={{ display: "inline-block", fontWeight: all ? (all === "heavy" ? heavy : light) : on[i] ? heavy : light, opacity: all || on[i] ? 1 : 0.88, ...arrive(frame, delay + i * step, 16, size * 0.35) }}>{x}</span></React.Fragment>
      ))}
    </div>
  );
};

/** Metal line icon: light from above, a soft shine around it. */
export const MetalIcon: React.FC<{ d: string; size: number; id: string; on?: number }> = ({ d, size, id, on = 1 }) => (
  <svg width={size} height={size} viewBox="-2 -2 28 28" fill="none" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0, overflow: "visible", filter: `drop-shadow(0 0 ${size * 0.12}px rgba(255,255,255,${0.35 * on})) drop-shadow(0 ${size * 0.05}px ${size * 0.06}px rgba(0,0,0,0.6))` }}>
    <defs><linearGradient id={`m-${id}`} x1="0" y1="0" x2="0.7" y2="1"><stop offset="0" stopColor="#FFFFFF" /><stop offset="0.42" stopColor="#AEB4C0" /><stop offset="0.58" stopColor="#F4F6FA" /><stop offset="1" stopColor="#7F8694" /></linearGradient></defs>
    <path d={d} stroke="rgba(0,0,0,0.45)" strokeWidth={3.1} transform="translate(0 0.5)" /><path d={d} stroke={`url(#m-${id})`} strokeWidth={2.3} />
  </svg>
);

/** layout full: ONE number or ONE word, nothing else. */
export const StudioWord: React.FC<{ s: Scene; frame: number; fps: number; frames: number; top: number; h: number }> = ({ s, frame, fps, frames, top, h }) => {
  const text = s.title ?? "";
  const stat = s.panel === "stat_counter" ? parseStat(text) : null;
  const size = stat ? fitLine(text, 900, 300, 110, 0.6) : fitLine(text, 900, 250, 100, 0.66);
  const shown = stat ? formatStat(stat, countUpFromPartial(stat.value, frame, fps, 0.9)) : text;
  const p = measuredEnter(frame, 2, 22);
  return (
    <div style={{ position: "absolute", left: 75, width: 930, top, height: h, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 14, transform: `scale(${1 + 0.035 * Math.min(1, frame / Math.max(1, frames))})` }}>
      {s.subtitle && stat ? <Line text={s.subtitle} size={fitLine(s.subtitle, 820, 74, 44, 0.52)} frame={frame} all="light" color="rgba(255,255,255,0.9)" /> : null}
      <div style={{ position: "relative", fontFamily: FONT_UI, fontWeight: heavy, fontSize: size, lineHeight: 1.06, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums", letterSpacing: `${(0.06 - 0.115 * p).toFixed(4)}em`, opacity: Math.min(1, p * 1.5), filter: p < 0.995 ? `blur(${((1 - p) * 30).toFixed(1)}px)` : undefined, transform: `scale(${(1.22 - 0.22 * p).toFixed(4)})` }}>
        <span style={{ position: "absolute", inset: 0, color: "#fff", filter: `blur(${size * 0.16}px)`, opacity: 0.34 + 0.12 * pulse(frame, 70) }}>{shown}</span>
        <span style={{ position: "relative", display: "inline-block", paddingBottom: "0.14em", marginBottom: "-0.14em", background: `linear-gradient(180deg, #FFFFFF 22%, #C9CED8 78%)`, WebkitBackgroundClip: "text", WebkitTextFillColor: "transparent" }}>{shown}</span>
      </div>
      {s.subtitle && !stat ? <Line text={s.subtitle} size={fitLine(s.subtitle, 820, 66, 42, 0.52)} frame={frame} delay={8} all="light" color="rgba(255,255,255,0.82)" /> : null}
    </div>
  );
};

/** What goes up or down when it is said: a line of light that draws itself. Schematic on purpose: no axis, no numbers. */
export const StudioTrend: React.FC<AppProps> = ({ s, frame, w, h }) => {
  const tall = h > 620;
  const down = s.direction === "down";
  const title = s.title ?? "";
  const pills = (s.status_lines ?? []).slice(0, 3);
  const headPx = fitLine(title, w - 40, tall ? 118 : 74, 48, 0.54);
  const headH = headPx * 1.35 + (tall ? 34 : 14);
  const cardH = tall ? Math.min(620, h - headH - (pills.length ? 130 : 0)) : h - headH;
  const W = w - 4, pad = tall ? 64 : 44;
  const x = (t: number) => pad + t * (W - 2 * pad - 30);
  const ease = (t: number) => t * t * (3 - 2 * t);
  const v = (t: number) => (down ? 1 - ease(Math.max(0, (t - 0.22) / 0.78)) : Math.pow(t, 2.1)) + 0.035 * Math.sin(t * 15) * (1 - t);
  const y = (t: number) => pad + (1 - v(t)) * (cardH - 2 * pad);
  const p = interpolate(frame, [7, 40], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: (t) => 1 - Math.pow(1 - t, 2.4) });
  const N = 90;
  const pts = Array.from({ length: Math.max(2, Math.ceil(p * N) + 1) }, (_, i) => Math.min(p, i / N));
  const path = pts.map((t, i) => `${i ? "L" : "M"}${x(t).toFixed(1)} ${y(t).toFixed(1)}`).join("");
  const a = accent();
  const ring = (frame % 42) / 42;
  return (
    <div style={{ width: w, height: h, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
      <div style={{ height: headH }}><Line text={title} size={headPx} frame={frame} glow={0.5} /></div>
      <div style={{ ...arrive(frame, 3, 20, 70), width: w }}>
        <Glass frame={frame} style={{ height: cardH }}>
          <svg width={W} height={cardH} style={{ position: "absolute", inset: 0 }}>
            <defs>
              <linearGradient id="tr-a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={a} stopOpacity={0.34} /><stop offset="1" stopColor={a} stopOpacity={0} /></linearGradient>
              <linearGradient id="tr-l" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#fff" stopOpacity={0.35} /><stop offset="0.6" stopColor={a} /><stop offset="1" stopColor="#fff" /></linearGradient>
              <linearGradient id="tr-m" x1="0" y1="0" x2="1" y2="0"><stop offset="0.05" stopColor="#000" /><stop offset="0.45" stopColor="#fff" /></linearGradient><mask id="tr-k" maskUnits="userSpaceOnUse" x={0} y={0} width={W} height={cardH}><rect width={W} height={cardH} fill="url(#tr-m)" /></mask>
              <filter id="tr-g" x="-20%" y="-40%" width="140%" height="180%"><feGaussianBlur stdDeviation="16" /></filter>
            </defs>
            {[0.2, 0.4, 0.6, 0.8].map((g) => <line key={g} x1={pad} x2={W - pad} y1={cardH * g} y2={cardH * g} stroke="rgba(255,255,255,0.075)" strokeWidth={2} />)}
            <path d={`${path}L${x(p)} ${cardH - 2}L${x(0)} ${cardH - 2}Z`} fill="url(#tr-a)" mask="url(#tr-k)" />
            <path d={path} fill="none" stroke={a} strokeWidth={22} strokeLinecap="round" strokeLinejoin="round" opacity={0.6 + 0.25 * pulse(frame, 60)} filter="url(#tr-g)" />
            <path d={path} fill="none" stroke="url(#tr-l)" strokeWidth={tall ? 11 : 9} strokeLinecap="round" strokeLinejoin="round" />
            {p >= 1 ? <circle cx={x(1)} cy={y(1)} r={18 + 46 * ring} fill="none" stroke="#fff" strokeWidth={3} opacity={0.5 * (1 - ring)} /> : null}
            <circle cx={x(p)} cy={y(p)} r={34} fill={a} opacity={0.55} filter="url(#tr-g)" /><circle cx={x(p)} cy={y(p)} r={tall ? 17 : 14} fill="#fff" />
          </svg>
        </Glass>
      </div>
      {pills.length && tall ? <div style={{ display: "flex", gap: 18, marginTop: 36, justifyContent: "center" }}>{pills.map((t, i) => <div key={i} style={arrive(frame, (s.line_secs ? 0 : 24) + i * 8, 14)}><Glass radius={40} frame={frame + i * 30} style={{ padding: "18px 32px", fontFamily: FONT_UI, fontWeight: 560, letterSpacing: "-0.03em", color: "#fff", fontSize: Math.min(40, (w / pills.length - 90) / (Math.max(...pills.map((q) => q.length)) * 0.52)), whiteSpace: "nowrap" }}>{t}</Glass></div>)}</div> : null}
    </div>
  );
};

/** Points that are known to exist but stay out of focus until each one is said: the viewer waits for the last one. */
export const makeReveal = (iconsFor: (t: string[]) => string[] | null, lineAt: (p: AppProps, i: number, first: number, step: number) => number): React.FC<AppProps> => (p) => {
  const { s, frame, w, h } = p;
  const items = (s.status_lines ?? []).slice(0, 4);
  const n = items.length;
  const icons = iconsFor(items);
  const tall = h > 620;
  const title = s.title ?? "";
  const headPx = title ? fitLine(title, w - 40, tall ? 104 : 60, 42, 0.54) : 0;
  const headH = title ? headPx * 1.3 + (tall ? 40 : 14) : 0;
  const gap = tall ? 26 : 18;
  const rh = tall ? Math.min(206, (h - headH - gap * (n - 1)) / n) : h - headH;
  const rw = tall ? w : (w - gap * (n - 1)) / n;
  const longest = items.reduce((a, b) => (b.length > a.length ? b : a), "");
  const px = tall ? fitLine(longest, w - rh - 90, 66, 38, 0.56) : fitBlock(longest, rw - 30, rh * 0.36, 44, 28, 0.58, 1.05);
  const at = items.map((_, i) => lineAt(p, i, 14, 22));
  const cur = at.filter((a) => frame >= a).length - 1;
  return (
    <div style={{ width: w, height: h, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
      {title ? <div style={{ height: headH }}><Line text={title} size={headPx} frame={frame} glow={0.45} /></div> : null}
      <div style={{ display: "flex", flexDirection: tall ? "column" : "row", gap }}>
        {items.map((x, i) => {
          const on = measuredEnter(frame, at[i], 13);
          const now = i === cur ? on : 0;
          const icon = tall ? rh * 0.5 : Math.min(rw, rh) * 0.4;
          return (
            <div key={i} style={arrive(frame, 2 + i * 4, 18, 60)}>
              <Glass over={!tall && s.layout === "card"} radius={tall ? 46 : 34} on={now} frame={frame + i * 24} style={{ width: rw, height: rh, display: "flex", flexDirection: tall ? "row" : "column", alignItems: "center", justifyContent: tall ? "flex-start" : "center", gap: tall ? 34 : 12, padding: tall ? `0 ${rh * (icons ? 0.24 : 0.36)}px` : 0, transform: `scale(${1 + 0.022 * Math.sin(Math.PI * on)})` }}>
                {icons ? <div style={{ position: "relative", width: icon, height: icon, flexShrink: 0 }}>
                  <div style={{ position: "absolute", inset: 0, filter: on < 0.99 ? `blur(${14 * (1 - on)}px)` : undefined, opacity: 0.25 + 0.75 * on }}><MetalIcon d={icons[i]} size={icon} id={`r${i}`} on={on} /></div>
                </div> : null}
                <div style={{ position: "relative", fontFamily: FONT_UI, fontSize: px, letterSpacing: "-0.04em", lineHeight: 1.05, color: "#fff", textAlign: tall ? "left" : "center", whiteSpace: tall ? "nowrap" : "normal", maxWidth: tall ? undefined : rw - 24 }}>
                  <div style={{ fontWeight: 300 + Math.round(480 * on), opacity: on * (i === cur ? 1 : 0.74), filter: on < 0.99 ? `blur(${16 * (1 - on)}px)` : undefined }}>{x}</div>
                  {on < 1 ? <div style={{ position: "absolute", left: 0, right: 0, top: "18%", bottom: "18%", borderRadius: 99, opacity: (1 - on) * (0.7 + 0.3 * pulse(frame + i * 9, 40)), background: "linear-gradient(90deg, rgba(255,255,255,0.3), rgba(255,255,255,0.1))", filter: "blur(9px)" }} /> : null}
                </div>
              </Glass>
            </div>
          );
        })}
      </div>
    </div>
  );
};

const PERSON = "M12 4a4 4 0 1 1 0 8 4 4 0 0 1 0-8M4.5 21c1-9 14-9 15 0";
/** Messages as cards that come forward one after the other; the older ones step back into the dark. */
export const makeChat = (lineAt: (p: AppProps, i: number, first: number, step: number) => number): React.FC<AppProps> => (p) => {
  const { s, frame, w, h } = p;
  const tall = h > 620;
  const lines = (s.status_lines ?? []).slice(0, tall ? 4 : 2);
  const at = lines.map((_, i) => lineAt(p, i, 4, 26));
  const cw = tall ? w * 0.94 : w * 0.9;
  const px = fitBlock(lines.reduce((a, b) => (b.length > a.length ? b : a), ""), cw - 200, tall ? 170 : 110, tall ? 58 : 46, 34, 0.54, 1.16);
  const ch = px * 1.16 * 2 + (tall ? 130 : 96);
  const front = at.filter((a) => frame >= a).length - 1;
  const last = lines[lines.length - 1] ?? "";
  const waiting = frame - at[at.length - 1] - Math.round(last.length * 0.9) - 10;
  const title = s.title ?? "";
  return (
    <div style={{ position: "relative", width: w, height: h }}>
      {title && tall ? <div style={{ position: "absolute", left: 0, right: 0, top: h * 0.08 }}><Line text={title} size={fitLine(title, w - 60, 100, 46, 0.54)} frame={frame} glow={0.4} /></div> : null}
      {lines.map((raw, i) => {
        if (frame < at[i]) return null;
        const mine = raw.startsWith(">");
        const x = raw.replace(/^>\s*/, "");
        const back = lines.reduce((k, _, j) => (j > i ? k + measuredEnter(frame, at[j], 16) : k), 0);
        const base = (tall ? h * 0.54 : h * 0.5) - ch / 2 + (tall ? 0 : -14);
        return (
          <div key={i} style={{ position: "absolute", left: (w - cw) / 2, top: base, width: cw, zIndex: i, transform: `translateY(${-back * ch * (tall ? 0.62 : 0.34)}px) scale(${1 - 0.085 * back})`, transformOrigin: "50% 0%", filter: back > 0.02 ? `blur(${5 * Math.min(1, back)}px) brightness(${1 - 0.45 * Math.min(1, back)})` : undefined }}>
            <div style={arrive(frame, at[i], 18, 110)}>
              <div style={{ position: "relative", boxSizing: "border-box", minHeight: ch, borderRadius: 42, background: "linear-gradient(170deg, #FFFFFF, #E9ECF2)", boxShadow: "0 40px 90px rgba(0,0,0,0.55), 0 0 60px rgba(255,255,255,0.09)", padding: tall ? "30px 38px" : "22px 32px", display: "flex", gap: 26, alignItems: "flex-start", color: "#14161C", fontFamily: FONT_UI }}>
                <div style={{ width: 88, height: 88, borderRadius: 50, flexShrink: 0, background: mine ? `linear-gradient(150deg, ${accent()}, ${fill()})` : "linear-gradient(150deg, #C9CED9, #9AA1AF)", display: "flex", alignItems: "center", justifyContent: "center" }}><svg width={54} height={54} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth={2} strokeLinecap="round"><path d={PERSON} /></svg></div>
                <div style={{ flex: 1 }}>
                  <div style={{ fontWeight: 500, fontSize: 32, letterSpacing: "-0.02em", color: "rgba(20,22,28,0.56)", marginBottom: 4 }}>{mine ? "Du" : "Antwort"}</div>
                  <div style={{ position: "relative", fontWeight: 650, fontSize: px, lineHeight: 1.16, letterSpacing: "-0.03em" }}><span style={{ visibility: "hidden" }}>{x}</span><span style={{ position: "absolute", inset: 0 }}>{mine ? typedText(x, frame - at[i] - 5, 30, 34) : x}</span></div>
                </div>
              </div>
            </div>
          </div>
        );
      })}
      {last.startsWith(">") && front === lines.length - 1 && waiting > 0 ? (
        <div style={{ position: "absolute", left: (w - cw) / 2, top: (tall ? h * 0.54 : h * 0.5) + ch / 2 + (tall ? 34 : 4), ...arrive(waiting, 0, 14, 30) }}>
          <Glass over radius={40} frame={frame} style={{ display: "flex", alignItems: "center", gap: 14, padding: "24px 34px" }}>{[0, 1, 2].map((k) => <span key={k} style={{ width: 18, height: 18, borderRadius: 10, background: "#fff", opacity: 0.35 + 0.65 * pulse(frame + k * 8, 32) }} />)}</Glass>
        </div>
      ) : null}
    </div>
  );
};

/** Steps that hand something on: metal icons on glass, a light runs along the line between them. */
export const makeSteps = (iconsFor: (t: string[]) => string[] | null, lineAt: (p: AppProps, i: number, first: number, step: number) => number): React.FC<AppProps> => (p) => {
  const { s, frame, w, h } = p;
  const items = (s.status_lines ?? []).slice(0, 4);
  const n = items.length;
  const icons = iconsFor(items);
  const tall = h > 620;
  const at = items.map((_, i) => lineAt(p, i, 10, 20));
  const top = s.src || (s.title && tall) ? (tall ? 150 : 96) : 0;
  const gap = tall ? 74 : 58;
  const bw = tall ? w * 0.86 : (w - gap * (n - 1)) / n;
  const bh = tall ? Math.min(190, (h - top - gap * (n - 1)) / n) : Math.min(250, h - top - 20);
  const longest = items.reduce((a, b) => (b.length > a.length ? b : a), "");
  const px = tall ? fitLine(longest, bw - bh - 70, 62, 36, 0.56) : fitBlock(longest, bw - 28, 92, 42, 28, 0.56, 1.05);
  const y0 = top + (h - top - (tall ? n * bh + (n - 1) * gap : bh)) / 2;
  const pos = items.map((_, i) => (tall ? { x: (w - bw) / 2, y: y0 + i * (bh + gap) } : { x: i * (bw + gap), y: y0 }));
  const a = accent();
  return (
    <div style={{ position: "relative", width: w, height: h }}>
      {top ? <div style={{ position: "absolute", left: 0, right: 0, top: Math.max(0, y0 - top), height: top, display: "flex", justifyContent: "center", alignItems: "center", gap: 22, ...arrive(frame, 0, 16) }}>
        {s.src ? <div style={{ width: top * 0.62, height: top * 0.62, borderRadius: top * 0.16, background: "#fff", display: "flex", alignItems: "center", justifyContent: "center" }}><Img src={s.src} style={{ width: "66%", height: "66%", objectFit: "contain" }} /></div> : null}
        {s.title ? <span style={{ fontFamily: FONT_UI, fontWeight: heavy, letterSpacing: "-0.04em", color: "#fff", fontSize: tall ? 74 : 48 }}>{s.title}</span> : null}
      </div> : null}
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        <defs><filter id="st-g" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="9" /></filter></defs>
        {pos.slice(1).map((b, i) => {
          const q = pos[i];
          const [x1, y1, x2, y2] = tall ? [w / 2, q.y + bh, w / 2, b.y] : [q.x + bw, q.y + bh / 2, b.x, b.y + bh / 2];
          const d = measuredEnter(frame, at[i + 1] - 8, 11);
          const t = ((frame + i * 14) % 36) / 36;
          const [cx, cy] = [x1 + (x2 - x1) * t, y1 + (y2 - y1) * t];
          return <g key={i}><line x1={x1} y1={y1} x2={x2} y2={y2} stroke="rgba(255,255,255,0.16)" strokeWidth={4} /><line x1={x1} y1={y1} x2={x1 + (x2 - x1) * d} y2={y1 + (y2 - y1) * d} stroke={a} strokeWidth={5} strokeLinecap="round" />{frame > at[i + 1] + 3 ? <><circle cx={cx} cy={cy} r={17} fill={a} filter="url(#st-g)" /><circle cx={cx} cy={cy} r={7} fill="#fff" /></> : null}</g>;
        })}
      </svg>
      {items.map((x, i) => {
        const lit = measuredEnter(frame, at[i], 13);
        const icon = tall ? bh * 0.5 : Math.min(bw * 0.42, bh * 0.4);
        return (
          <div key={i} style={{ position: "absolute", left: pos[i].x, top: pos[i].y, ...arrive(frame, 2 + i * 4, 18, 60) }}>
            <Glass radius={tall ? 44 : 36} on={lit} frame={frame + i * 26} style={{ width: bw, height: bh, display: "flex", flexDirection: tall ? "row" : "column", alignItems: "center", justifyContent: tall ? "flex-start" : "center", gap: tall ? 34 : 18, padding: tall ? `0 ${bh * 0.26}px` : 0, filter: `brightness(${0.62 + 0.38 * lit})` }}>
              {icons ? <MetalIcon d={icons[i]} size={icon} id={`s${i}`} on={lit} /> : <span style={{ width: tall ? icon : undefined, textAlign: "center", fontFamily: FONT_UI, fontWeight: 250, fontSize: icon * 1.05, lineHeight: 1, letterSpacing: "-0.05em", color: "#fff", opacity: 0.45 + 0.55 * lit }}>{i + 1}</span>}
              <span style={{ fontFamily: FONT_UI, fontWeight: 380 + Math.round(360 * lit), fontSize: px, letterSpacing: "-0.04em", lineHeight: 1.05, color: "#fff", textAlign: "center", whiteSpace: tall ? "nowrap" : "normal", maxWidth: tall ? undefined : bw - 24 }}>{x}</span>
            </Glass>
          </div>
        );
      })}
    </div>
  );
};

/** As many people as were said: small glass portraits that light up one after the other. */
export const StudioPeople: React.FC<AppProps> = ({ s, frame, w, h }) => {
  const n = Math.max(2, Math.min(40, parseInt((s.title ?? "").replace(/\D/g, ""), 10) || 12));
  const tall = h > 620;
  const head = tall ? 290 : 150;
  const fit = (c: number) => Math.min((w - 10) / c, (h - head) / Math.ceil(n / c), 260);
  const cols = Array.from({ length: n }, (_, i) => i + 1).reduce((a, b) => (fit(b) > fit(a) + 0.5 ? b : a), 1);
  const cell = fit(cols);
  return (
    <div style={{ width: w, height: h, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
      <div style={{ height: head }}>
        {s.title ? <Line text={s.title} size={fitLine(s.title, w - 40, tall ? 160 : 90, 60, 0.56)} frame={frame} glow={0.7} /> : null}
        {s.subtitle ? <Line text={s.subtitle} size={tall ? 56 : 40} frame={frame} delay={6} all="light" color="rgba(255,255,255,0.78)" /> : null}
      </div>
      <div style={{ width: cell * cols + 2, display: "flex", flexWrap: "wrap", justifyContent: "center" }}>
        {Array.from({ length: n }, (_, i) => {
          const lit = measuredEnter(frame, 10 + i * Math.max(1.1, 40 / n), 12);
          const r = cell * 0.82;
          return (
            <div key={i} style={{ width: cell, height: cell, display: "flex", alignItems: "center", justifyContent: "center", ...arrive(frame, 1 + (i % cols) * 1.5 + Math.floor(i / cols) * 2, 16, 30) }}>
              <Glass radius={r * 0.32} on={lit * (0.55 + 0.45 * pulse(frame + i * 13, 60))} frame={frame + i * 17} style={{ width: r, height: r, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: `0 0 ${cell * 0.28 * lit}px ${tint(fill(), 0.42 * lit)}` }}>
                <div style={{ opacity: 0.28 + 0.72 * lit, lineHeight: 0 }}><MetalIcon d={PERSON} size={r * 0.6} id={`p${i}`} on={lit * 0.6} /></div>
              </Glass>
            </div>
          );
        })}
      </div>
    </div>
  );
};

/** layout card: a small pane of glass on the chest or above the head. Thin says what it is, heavy says it. */
export const StudioCompact: React.FC<{ s: Scene; frame: number; now: number; fps: number; w: number; h: number }> = ({ s, frame, now, fps, w, h }) => {
  const pane = (kids: React.ReactNode, st: React.CSSProperties = {}) => <div style={arrive(frame, 1, 17, s.slot === "top" ? -46 : 52)}><Glass over frame={frame} radius={42} style={{ padding: "26px 44px", maxWidth: w, ...st }}>{kids}</Glass></div>;
  const sub = (t: string, d = 6, px = 46) => <Line text={t} size={fitLine(t, w - 100, px, 34, 0.52)} frame={frame} delay={d} all="light" color="rgba(255,255,255,0.86)" />;
  if (s.panel === "brand_card") {
    const icon = Math.min(150, h * 0.58);
    const name = s.brand_name ?? "";
    return pane(
      <div style={{ display: "flex", alignItems: "center", gap: 34 }}>
        {s.src ? <div style={{ width: icon, height: icon, borderRadius: icon * 0.25, flexShrink: 0, background: "linear-gradient(170deg, #FFFFFF, #E6E9F0)", boxShadow: "0 0 50px rgba(255,255,255,0.2)", display: "flex", alignItems: "center", justifyContent: "center", transform: `perspective(700px) rotateY(${(1 - measuredEnter(frame, 3, 24)) * -46}deg)` }}><Img src={s.src} style={{ width: "62%", height: "62%", objectFit: "contain" }} /></div> : null}
        <div>
          <Line text={name} size={fitLine(name, w - icon - 130, 112, 48, 0.58)} frame={frame} delay={5} all="heavy" align="left" />
          {s.subtitle ? <Line text={s.subtitle} size={fitLine(s.subtitle, w - icon - 130, 44, 32, 0.52)} frame={frame} delay={9} all="light" align="left" color="rgba(255,255,255,0.84)" /> : null}
        </div>
      </div>);
  }
  if (s.panel === "strike_card") {
    const old = s.brand_name ?? "", neu = s.subtitle ?? "";
    const at = s.line_secs ? Math.round(s.line_secs[0] * fps) - (now - frame) - 3 : 22;
    const on = measuredEnter(frame, at, 16);
    const line = measuredEnter(frame, 10, 12);
    const px = Math.min(fitLine(neu, w - 110, 96, 44, 0.57), h * 0.4);
    return pane(
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: w - 92 }}>
        <div style={{ position: "relative", opacity: 1 - 0.42 * on, transform: `translateY(${(1 - on) * px * 0.55}px) scale(${1.2 - 0.2 * on})` }}>
          <Line text={old} size={Math.min(fitLine(old, (w - 110) / 1.2, 62, 34, 0.52), h * 0.26)} frame={frame} all="light" />
          <div style={{ position: "absolute", left: -8, right: -8, top: "48%", height: 5, borderRadius: 4, background: "#FF6A55", boxShadow: "0 0 18px rgba(255,106,85,0.75)", transform: `scaleX(${line})`, transformOrigin: "0 50%" }} />
        </div>
        <Line text={neu} size={px} frame={frame} delay={at} all="heavy" glow={0.6} />
      </div>);
  }
  if (s.panel === "checklist") {
    const items = (s.status_lines ?? []).slice(0, 3);
    const longest = items.reduce((a, b) => (b.length > a.length ? b : a), "");
    const px = Math.min(fitLine(longest, w - 190, 58, 34, 0.55), (h - 60) / items.length / 1.5);
    return pane(<div style={{ display: "flex", flexDirection: "column", gap: px * 0.34 }}>{items.map((x, i) => {
      const at = s.line_secs ? Math.round(s.line_secs[i] * fps) - (now - frame) - 2 : 10 + i * 14;
      const on = measuredEnter(frame, at, 13);
      return <div key={i} style={{ display: "flex", alignItems: "center", gap: 22 }}><svg width={px} height={px} viewBox="0 0 40 40" style={{ flexShrink: 0, overflow: "visible", filter: on > 0.5 ? `drop-shadow(0 0 10px ${tint(fill(), 0.8)})` : undefined }}><circle cx={20} cy={20} r={17} fill={tint(fill(), on)} stroke={on > 0.5 ? accent() : "rgba(255,255,255,0.35)"} strokeWidth={2.5} /><path d="M12 21 L18 27 L29 14" fill="none" stroke="#fff" strokeWidth={4} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={30} strokeDashoffset={30 * (1 - on)} /></svg><span style={{ fontFamily: FONT_UI, letterSpacing: "-0.04em", fontSize: px, fontWeight: 360 + Math.round(400 * on), opacity: 0.5 + 0.5 * on, color: "#fff", whiteSpace: "nowrap" }}>{x}</span></div>;
    })}</div>);
  }
  const title = s.title ?? "";
  const stat = s.panel === "stat_counter" ? parseStat(title) : null;
  const size = Math.min(fitLine(title, w - 110, stat ? 150 : 104, 46, 0.57), (h - 60) * (s.subtitle ? 0.56 : 0.8));
  return pane(
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", fontVariantNumeric: "tabular-nums" }}>
      {s.subtitle && stat ? sub(s.subtitle, 0, 42) : null}
      <Line text={stat ? formatStat(stat, countUpFromPartial(stat.value, frame, fps, 0.8)) : title} size={size} frame={frame} delay={3} glow={0.55} all={stat ? "heavy" : undefined} />
      {s.subtitle && !stat ? sub(s.subtitle, 9) : null}
    </div>);
};
