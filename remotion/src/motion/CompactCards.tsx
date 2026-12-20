import React from "react";
import { Img, OffthreadVideo } from "remotion";
import { Rect, Scene } from "../types";
import { FONT_HOOK, FONT_MONO, FONT_UI, fitBlock, fitLine, strokeText } from "../typography";
import { AppScene, isApp } from "./AppScenes";
import { countUpFromPartial, measuredEnter, typedText } from "./animations";
import { PanelTheme, shineText, themeOf } from "./panels/panelKit";
import { formatStat, parseStat } from "./panels/StatCounterPanel";
import { StudioCompact, StudioWord } from "./Studio";

// Small graphics beside the speaker and inserts over the whole screen (2026-12-16, mixed edits, pipeline/scenes.py).
// Every size is derived from the rectangle the pipeline measured as free, never the other way round.
export const isVideo = (src?: string) => /\.(mp4|mov|webm)$/i.test(src ?? "");

/** The real website of a spoken tool (pipeline/brand_sites.py). */
export const isSite = (src?: string) => !!src?.startsWith("/public/sites/");

/** A browser window that comes up from below and scrolls on while the speaker, dark behind it, keeps talking. */
const SiteWindow: React.FC<{ src: string; title: string; frame: number; p: number; h: number }> = ({ src, title, frame, p, h }) => {
  const up = measuredEnter(frame, 1, 14);
  const bar = 74;
  return (
    <div style={{ width: 800, height: h, borderRadius: 38, overflow: "hidden", boxShadow: "0 50px 120px rgba(0,0,0,0.6), 0 0 0 2px rgba(255,255,255,0.14)", transform: `perspective(2200px) translateY(${(1 - up) * 260}px) rotateX(${(1 - up) * 14 + 2.5 * (1 - p)}deg) scale(${0.94 + 0.06 * up})` }}>
      <div style={{ height: bar, background: "#ECEDEF", display: "flex", alignItems: "center", gap: 13, padding: "0 30px" }}>
        {["#FF5F57", "#FEBC2E", "#28C840"].map((c) => <div key={c} style={{ width: 20, height: 20, borderRadius: 10, background: c }} />)}
        <div style={{ flex: 1, height: 50, marginLeft: 16, borderRadius: 25, background: "#fff", display: "flex", alignItems: "center", gap: 14, padding: "0 20px" }}>
          <Img src={src.replace("/sites/", "/logos/").replace(/\.png$/, ".svg")} style={{ height: 30, width: 30, objectFit: "contain" }} />
          <span style={{ fontFamily: FONT_UI, fontWeight: 700, fontSize: 30, color: "#26272B", letterSpacing: "-0.01em" }}>{title}</span>
        </div>
      </div>
      <div style={{ position: "relative", height: h - bar, overflow: "hidden" }}>
        <Img src={src} style={{ width: 800, display: "block", transform: `translateY(${-Math.max(0, p - 0.45) * 300}px)` }} />
      </div>
    </div>
  );
};

const CountUp: React.FC<{ text: string; frame: number; fps: number }> = ({ text, frame, fps }) => {
  const p = parseStat(text);
  return <>{p ? formatStat(p, countUpFromPartial(p.value, frame, fps)) : text}</>;
};

const Media: React.FC<{ src: string; style: React.CSSProperties }> = ({ src, style }) =>
  isVideo(src) ? <OffthreadVideo src={src} muted style={style} /> : <Img src={src} style={style} />;

const Tick: React.FC<{ on: number; theme: PanelTheme; size: number }> = ({ on, theme, size }) => (
  <svg width={size} height={size} viewBox="0 0 40 40" style={{ flexShrink: 0 }}>
    <circle cx={20} cy={20} r={17} fill={on > 0 ? theme.accentFill : "none"} stroke={on > 0 ? theme.accentFill : theme.chipBorder} strokeWidth={3} />
    <path d="M12 21 L18 27 L29 14" fill="none" stroke="#fff" strokeWidth={4.5} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={30} strokeDashoffset={30 * (1 - on)} />
  </svg>
);

/** The content alone, fitted into w x h. `now` = frame of the video, `frame` = frame of the scene. */
const CompactBody: React.FC<{ s: Scene; frame: number; now: number; fps: number; w: number; h: number; theme: PanelTheme; left?: boolean; bare?: boolean }> = ({ s, frame, now, fps, w, h, theme, left, bare }) => {
  const ink: React.CSSProperties = bare ? strokeText(6) : {};
  const sub: React.CSSProperties = { fontFamily: FONT_UI, fontWeight: 600, color: theme.text, lineHeight: 1.22, opacity: 0.86 * measuredEnter(frame, 8), ...ink };
  const align = left ? "flex-start" : "center";
  const column: React.CSSProperties = { display: "flex", flexDirection: "column", alignItems: align, textAlign: left ? "left" : "center", gap: 12, width: w };
  const subText = s.subtitle ? <div style={{ ...sub, fontSize: fitBlock(s.subtitle, w, left ? 230 : 50, left ? 54 : 42, 32, 0.56, 1.22), textWrap: "balance" }}>{s.subtitle.replace(/-/g, "-\u2060") /* no line break inside "Skill-Datei" */}</div> : null;

  if (s.panel === "checklist") {
    const items = s.status_lines ?? [];
    const longest = items.reduce((a, b) => (b.length > a.length ? b : a), "");
    const head = s.title ? 58 : 0;
    if (left) {
      // beside the speaker every point is a tile, so the tall column is used and not a little list in a white void
      const tile = Math.min(280, (h - 110) / items.length - 26);
      const px = Math.min(tile * 0.3, fitLine(longest, w - 64, 60, 32, 0.6));
      return (
        <div style={{ ...column, gap: 26 }}>
          {s.title ? <div style={{ ...sub, fontWeight: 800, fontSize: fitLine(s.title, w, 54, 34, 0.6), color: theme.accentText, marginBottom: 8 }}>{s.title}</div> : null}
          {items.map((x, i) => {
            const at = s.line_secs ? Math.round(s.line_secs[i] * fps) : Math.round(s.start * fps) + 8 + i * 14;
            const on = measuredEnter(now, at);
            return (
              <div key={i} style={{ boxSizing: "border-box", width: w, height: tile, padding: "0 32px", borderRadius: 30, display: "flex", flexDirection: "column", justifyContent: "center", gap: tile * 0.1, background: theme.chipBg, border: `3px solid ${on > 0.5 ? theme.accentFill : theme.chipBorder}`, opacity: 0.72 + 0.28 * on, transform: `scale(${0.97 + 0.03 * on})` }}>
                <Tick on={on} theme={theme} size={Math.min(64, tile * 0.32)} />
                <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: px, color: theme.text, whiteSpace: "nowrap", letterSpacing: "-0.02em" }}>{x}</span>
              </div>
            );
          })}
        </div>
      );
    }
    const size = Math.min(fitLine(longest, w - 70, 54, 32, 0.58), (h - head) / items.length / 1.35);
    return (
      <div style={{ ...column, alignItems: "flex-start", textAlign: "left", width: left ? w : undefined, gap: left ? 34 : size * 0.3 }}>
        {s.title ? <div style={{ ...sub, fontWeight: 800, fontSize: fitLine(s.title, w, 40, 32, 0.6), color: theme.accentText }}>{s.title}</div> : null}
        {items.map((x, i) => {
          const at = s.line_secs ? Math.round(s.line_secs[i] * fps) : Math.round(s.start * fps) + 8 + i * 14;
          const on = measuredEnter(now, at);
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 18, opacity: 0.4 + 0.6 * on }}>
              <Tick on={on} theme={theme} size={size * 0.95} />
              <span style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: size, color: theme.text, whiteSpace: "nowrap", letterSpacing: "-0.01em", ...ink }}>{x}</span>
            </div>
          );
        })}
      </div>
    );
  }
  if (s.panel === "ui_screenshot" && s.src) {
    return <Media src={s.src} style={{ width: w, height: h, objectFit: "cover", objectPosition: s.tall ? "50% 30%" : "50% 50%", transform: `scale(${1 + 0.0006 * frame})` }} />;
  }
  if (s.panel === "brand_card") {
    const name = s.brand_name ?? "";
    const icon = s.src ? (left ? Math.min(w * 0.8, 260) : Math.min(150, h * 0.62)) : 0; // the column beside the speaker is tall: the logo carries it
    const size = fitLine(name, left ? w : w - icon - 34, 110, 40, 0.6);
    return (
      <div style={column}>
        <div style={{ display: "flex", flexDirection: left ? "column" : "row", alignItems: left ? "flex-start" : "center", gap: 30 }}>
          {s.src ? (
            <div style={{ width: icon, height: icon, borderRadius: icon * 0.23, background: "#fff", display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 10px 24px rgba(0,0,0,0.18)" }}>
              <Img src={s.src} style={{ width: "60%", height: "60%", objectFit: "contain" }} />
            </div>
          ) : null}
          <div style={{ fontFamily: FONT_UI, fontWeight: 800, fontSize: size, letterSpacing: "-0.02em", whiteSpace: "nowrap", color: theme.text, ...ink }}>{name}</div>
        </div>
        {subText}
      </div>
    );
  }
  if (s.panel === "strike_card") {
    // "not this, but that" needs two lines, not 40 % of the screen: the old one is struck out, then the new one arrives
    const old = s.brand_name ?? "";
    const big: React.CSSProperties = { fontFamily: bare ? FONT_HOOK : FONT_UI, fontWeight: bare ? 400 : 900, letterSpacing: bare ? 0 : "-0.02em", lineHeight: 1.1, whiteSpace: "nowrap", color: theme.text, ...ink };
    const now2 = s.line_secs ? measuredEnter(now, Math.round(s.line_secs[0] * fps) - 3) : measuredEnter(frame, 20); // when it is said, never before
    const newPx = Math.min(fitLine(s.subtitle ?? "", w, 92, 40, 0.6), h * 0.5);
    // until the answer is spoken the old line stands in the middle of the card, not above an empty half
    const wait = `translateY(${(1 - now2) * (newPx * 1.1 + 8) * 0.5}px) scale(${1 + 0.25 * (1 - now2)})`;
    return (
      <div style={{ ...column, gap: 8 }}>
        <div style={{ ...big, position: "relative", transform: wait, fontSize: Math.min(fitLine(old, w / 1.25, 62, 32, 0.6), h * 0.36), opacity: 1 - 0.4 * measuredEnter(frame, 12) }}>
          {old}
          <div style={{ position: "absolute", left: -10, right: -10, top: "52%", height: 7, borderRadius: 4, background: "#E5533D", transform: `rotate(-2deg) scaleX(${measuredEnter(frame, 10)})`, transformOrigin: "left center" }} />
        </div>
        <div style={{ ...big, fontSize: newPx, opacity: now2, transform: `translateY(${16 * (1 - now2)}px)` }}>{s.subtitle}</div>
      </div>
    );
  }
  if (s.panel === "prompt_bar") {
    const text = s.prompt_text ?? "";
    const size = fitBlock(text, w - 60, h, 60, 34, 0.62, 1.25);
    return (
      <div style={{ width: w, display: "flex", gap: 22, fontFamily: FONT_MONO, fontWeight: 600, fontSize: size, lineHeight: 1.25, color: theme.text, ...ink }}>
        <span style={{ color: bare ? "#fff" : theme.accentText }}>&gt;</span>
        <span style={{ position: "relative", flex: 1 }}>
          <span style={{ visibility: "hidden" }}>{text}&nbsp;</span>
          <span style={{ position: "absolute", inset: 0 }}>
            {typedText(text, frame - 6, fps, 24)}
            {Math.floor(frame / 14) % 2 === 0 || frame < 6 + (text.length / 24) * fps ? <span style={{ display: "inline-block", width: "0.5em", height: "0.95em", marginLeft: 4, verticalAlign: "-0.12em", background: theme.accentText }} /> : null}
          </span>
        </span>
      </div>
    );
  }
  // label, stat_counter: one line (beside the speaker: several) as big as the place allows
  const title = s.title ?? "";
  const stat = s.panel === "stat_counter";
  const room = h - (s.subtitle ? (left ? 200 : 62) : 0);
  // in the narrow column the number stands alone, its unit below it: "20" / "Leute"
  const [num, unit] = stat && left ? [title.split(/[ \u00a0]/)[0], title.split(/[ \u00a0]/).slice(1).join(" ")] : [title, ""];
  const size = stat && left ? fitLine(num, w, 230, 64, 0.62) : stat ? Math.min(fitLine(title, w, 170, 48, 0.62), room / 1.05) : fitBlock(title, w, room, left ? 92 : 112, 44, 0.6, 1.06);
  return (
    <div style={column}>
      <div style={{ fontFamily: bare ? FONT_HOOK : FONT_UI, fontWeight: bare ? 400 : 900, fontSize: bare ? size * 1.2 : size, lineHeight: 1.05, letterSpacing: bare ? 0 : "-0.025em", whiteSpace: stat ? "nowrap" : "normal", textWrap: "balance", fontVariantNumeric: "tabular-nums", paddingBottom: "0.14em", marginBottom: "-0.14em", ...(bare ? { color: theme.text, ...ink } : stat ? { color: theme.accentText } : shineText(frame, theme.text, theme.accentText, 90)) }}>
        {stat ? <CountUp text={num} frame={frame} fps={fps} /> : title}
      </div>
      {unit ? <div style={{ fontFamily: FONT_UI, fontWeight: 900, fontSize: fitLine(unit, w, 84, 40, 0.62), lineHeight: 1.05, color: theme.text }}>{unit}</div> : null}
      {subText}
    </div>
  );
};

/** layout "card": one card in a free place next to the speaker, who keeps the whole screen. */
export const CompactCard: React.FC<{ s: Scene; rect: Rect; frame: number; now: number; fps: number; progress: number; skin: "paper" | "glass" | "bare" | "studio" }> = ({ s, rect, frame, now, fps, progress, skin }) => {
  const bare = skin === "bare" && s.panel !== "ui_screenshot";
  if (isApp(s.panel)) return <div style={{ position: "absolute", left: rect.x, top: rect.y, opacity: progress }}><AppScene s={s} frame={frame} now={now} fps={fps} w={rect.w} h={rect.h} studio={skin === "studio"} /></div>;
  if (skin === "studio" && s.panel !== "ui_screenshot" && s.panel !== "prompt_bar" && (s.slot ?? "low") !== "left" && s.slot !== "right")
    return <div style={{ position: "absolute", left: rect.x, top: rect.y, width: rect.w, height: rect.h, display: "flex", alignItems: "center", justifyContent: "center", opacity: Math.min(1, progress * 2), filter: frame > 30 && progress < 0.99 ? `blur(${14 * (1 - progress)}px)` : undefined }}><StudioCompact s={s} frame={frame} now={now} fps={fps} w={rect.w} h={rect.h} /></div>;
  const glass = skin === "glass" || skin === "studio";
  const dark = themeOf(true);
  const theme = bare ? { ...dark, text: "#fff", text2: "#fff", accentText: "#fff" } : themeOf(s.dark || glass);
  const media = s.panel === "ui_screenshot";
  const upright = s.slot === "left" || s.slot === "right";
  const from = { low: [0, 46], top: [0, -46], left: [-46, 0], right: [46, 0] }[s.slot ?? "low"];
  const pad = media ? 0 : bare ? 8 : 34;
  const w = media && !upright ? Math.min(rect.w, rect.h * (s.tall ? 0.8 : 1.6)) : rect.w;
  return (
    <div style={{ position: "absolute", left: rect.x, top: rect.y, width: rect.w, height: rect.h, display: "flex", alignItems: "center", justifyContent: "center", opacity: progress, transform: `translate(${from[0] * (1 - progress)}px, ${from[1] * (1 - progress)}px)` }}>
      <div style={{ boxSizing: "border-box", padding: pad, maxWidth: rect.w, maxHeight: rect.h, width: media ? w : undefined, height: media ? (upright ? w * 1.2 : rect.h) : undefined, borderRadius: 34, overflow: bare ? "visible" : "hidden", ...(bare ? {} : glass ? { background: "linear-gradient(180deg, rgba(24,25,31,0.9), rgba(10,11,15,0.92))" /* at 62 % a bright wall turned it into a dull grey bar */, backdropFilter: "blur(26px) saturate(1.3)", border: "2px solid rgba(255,255,255,0.14)", boxShadow: "0 26px 60px rgba(0,0,0,0.42)" } : { background: s.dark ? "#17181b" : "#FBF8F3", boxShadow: "0 18px 44px rgba(0,0,0,0.34)", border: media ? "5px solid #FBF8F3" : undefined }) }}>
        <CompactBody s={s} frame={frame} now={now} fps={fps} w={w - pad * 2} h={rect.h - pad * 2} theme={theme} left={upright} bare={bare} />
      </div>
    </div>
  );
};

/** layout "side": the graphic's column next to the speaker's window (no card around it: the column is the surface). */
export const SideColumn: React.FC<{ s: Scene; rect: Rect; frame: number; now: number; fps: number }> = ({ s, rect, frame, now, fps }) => {
  const media = s.panel === "ui_screenshot";
  return (
    <div style={{ position: "absolute", left: rect.x, top: rect.y, width: rect.w, height: rect.h, display: "flex", alignItems: "center", opacity: measuredEnter(frame, 5), transform: `translateY(${24 * (1 - measuredEnter(frame, 5))}px)` }}>
      <div style={media ? { width: rect.w, height: Math.min(rect.h, rect.w * (s.tall ? 1.6 : 1)), borderRadius: 30, overflow: "hidden", boxShadow: "0 18px 40px rgba(0,0,0,0.28)" } : undefined}>
        <CompactBody s={s} frame={frame} now={now} fps={fps} w={rect.w} h={media ? Math.min(rect.h, rect.w * (s.tall ? 1.6 : 1)) : rect.h} theme={themeOf(s.dark)} left />
      </div>
    </div>
  );
};

/** layout "full": the insert over the whole screen while the speaker goes on talking. Its content stays above the caption. */
export const FullInsert: React.FC<{ s: Scene; frame: number; fps: number; frames: number; captionY: number; studio?: boolean }> = ({ s, frame, fps, frames, captionY, studio }) => {
  if (isApp(s.panel)) return <div style={{ position: "absolute", left: 85, top: 250 }}><AppScene s={s} frame={frame} now={Math.round(s.start * fps) + frame} fps={fps} w={890} h={captionY - 80 - 250} studio={studio} /></div>;
  if (studio && (s.panel === "text_mask" || s.panel === "stat_counter")) return <StudioWord s={s} frame={frame} fps={fps} frames={frames} top={288} h={captionY - 90 - 288} />;
  const p = Math.min(1, Math.max(0, frame / Math.max(1, frames)));
  if (isSite(s.src)) {
    const h = captionY - 80 - 250;
    return <div style={{ position: "absolute", left: 140, top: 250 }}><SiteWindow src={s.src!} title={s.title ?? ""} frame={frame} p={p} h={h} /></div>;
  }
  if (s.panel === "ui_screenshot" && s.src) {
    const cover: React.CSSProperties = { position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover" };
    return (
      <div style={{ position: "absolute", inset: 0, overflow: "hidden", backgroundColor: "#141414" }}>
        {s.tall ? (
          <Media src={s.src} style={{ ...cover, transform: `scale(${1.02 + 0.09 * p})` }} />
        ) : (
          <>
            <Media src={s.src} style={{ ...cover, filter: "blur(34px) brightness(0.5) saturate(1.2)", transform: "scale(1.2)" }} />
            <div style={{ position: "absolute", left: 0, right: 0, top: 288, height: captionY - 90 - 288, display: "flex", alignItems: "center" }}>
              <Media src={s.src} style={{ width: "100%", maxHeight: "100%", objectFit: "contain", transform: `scale(${1 + 0.05 * p})`, filter: "drop-shadow(0 24px 50px rgba(0,0,0,0.45))" }} />
            </div>
          </>
        )}
      </div>
    );
  }
  const word = s.panel === "text_mask";
  const text = s.title ?? "";
  const size = word ? fitLine(text, 880, 420, 120, 0.5) : fitLine(text, 880, 330, 120, 0.62);
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
      <div style={{ position: "absolute", left: 85, right: 115, top: 288, height: captionY - 90 - 288, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 26, textAlign: "center", transform: `scale(${1 + 0.06 * p})` }}>
        <div style={{ fontFamily: word ? FONT_HOOK : FONT_UI, fontWeight: word ? 400 : 900, fontSize: size, lineHeight: 1.02, letterSpacing: word ? 0 : "-0.04em", whiteSpace: "nowrap", color: word ? themeOf(true).accentText : "#FFFFFF", textShadow: "0 12px 60px rgba(0,0,0,0.5)", fontVariantNumeric: "tabular-nums" }}>
          {s.panel === "stat_counter" ? <CountUp text={text} frame={frame} fps={fps} /> : text}
        </div>
        {s.subtitle ? <div style={{ fontFamily: FONT_UI, fontWeight: 700, fontSize: fitBlock(s.subtitle, 880, 150, 60, 40, 0.57, 1.2), lineHeight: 1.2, color: "rgba(255,255,255,0.92)", opacity: measuredEnter(frame, 6) }}>{s.subtitle}</div> : null}
      </div>
    </div>
  );
};
