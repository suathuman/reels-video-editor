import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, pulse, MEASURED_ENTER_EASING } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, StatusTicker, themeOf, useEntranceStart } from "./panelKit";

// stat_counter (2026-12-14) — generic, topic-independent panel: ONE number that matters, counting up.
// Works for any niche (prices, kilos, followers, minutes, percent). Content fields (no new schema):
//   title    = the number exactly as it should end up, incl. unit: "19.000 €", "87 %", "3×", "−12 kg"
//   subtitle = what the number means ("Angebot der Agentur")
//   statusLines = optional context lines (ticker)
// Motion: counts up from 70% of the target (countUpFromPartial idea: fast, premium, not 0→N), the
// original formatting (thousand dots, decimal comma, prefix/suffix) is preserved; then an accent bar
// sweeps under the number and the glow breathes (M8: never static).
const COUNT_FRAMES = 22;
const SUB_DELAY = 10;
const TICKER_DELAY = 16;

type Parsed = { prefix: string; value: number; decimals: number; thousandSep: string; decimalSep: string; suffix: string };

// "19.000 €" -> value 19000 (German thousand dots); "1,5 Mio." -> 1.5; "87 %" -> 87; "$1,200" -> 1200
export const parseStat = (s: string): Parsed | null => {
  const m = s.match(/^([^0-9]*?)(\d[\d.,   ]*\d|\d)(.*)$/);
  if (!m) return null;
  const [, prefix, num, suffix] = m;
  const raw = num.replace(/[   ]/g, "");
  let thousandSep = "";
  let decimalSep = ",";
  let decimals = 0;
  let norm = raw;
  const lastDot = raw.lastIndexOf(".");
  const lastComma = raw.lastIndexOf(",");
  const sepPos = Math.max(lastDot, lastComma);
  if (sepPos >= 0) {
    const tail = raw.length - sepPos - 1;
    const sep = raw[sepPos];
    const other = sep === "." ? "," : ".";
    if (tail === 3 && !raw.includes(other) && raw.split(sep).length >= 2 && raw.split(sep).every((p, i) => i === 0 || p.length === 3)) {
      thousandSep = sep; // 19.000 / 1,200
      norm = raw.split(sep).join("");
    } else {
      decimalSep = sep; // 1,5 / 2.75
      decimals = tail;
      thousandSep = raw.includes(other) ? other : "";
      norm = raw.split(other).join("").replace(sep, ".");
    }
  }
  const value = parseFloat(norm);
  return Number.isFinite(value) ? { prefix, value, decimals, thousandSep, decimalSep, suffix } : null;
};

export const formatStat = (p: Parsed, v: number) => {
  const fixed = v.toFixed(p.decimals);
  const [int, dec] = fixed.split(".");
  const grouped = p.thousandSep ? int.replace(/\B(?=(\d{3})+(?!\d))/g, p.thousandSep) : int;
  return `${p.prefix}${grouped}${dec ? p.decimalSep + dec : ""}${p.suffix}`;
};

export const StatCounterPanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? true;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathe = pulse(frame, 54);
  const target = content.title ?? "";
  const parsed = parseStat(target);
  const start = useEntranceStart(skipEntranceStagger); // null = settled; else local frame the count starts
  const f = start === null ? 0 : frame - start;
  const settled = start === null;
  const t = settled ? 1 : Math.min(1, Math.max(0, f / COUNT_FRAMES));
  const eased = MEASURED_ENTER_EASING(t);
  const shown = parsed && eased < 0.985 ? formatStat(parsed, parsed.value * (0.7 + 0.3 * eased)) : target;
  // (the last 1.5 % of the ease would read as a wrong price, "18.998 €": show the real number from there on)
  // size from the FINAL string so the layout never jumps while counting
  const size = fitLine(target, PANEL_SAFE_W, 210, PANEL_TYPE.titleMin, 0.6);
  const fade = (d: number) => (settled ? 1 : measuredEnter(f, d));
  // After the count the number must not just stand there (2026-12-16): a light runs across it, and a small whole number
  // gets that many segments underneath, lit one after the other ("3 Rollen" = three).
  const parts = parsed && parsed.decimals === 0 && !parsed.prefix.trim() && parsed.value >= 2 && parsed.value <= 8 && !/[%€$]/.test(parsed.suffix) ? parsed.value : 0;
  const after = settled ? frame : Math.max(0, f - COUNT_FRAMES);
  const shine = ((after % 48) / 48) * 170 - 35;
  const STEP = 13;
  const sweep = settled ? 1 : measuredEnter(f, COUNT_FRAMES - 4, 14);

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.4 : 0.2) + breathe * 0.12} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame gap={22}>
        <div style={{ position: "relative", display: "inline-block" }}>
          <span
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 900,
              fontSize: size,
              letterSpacing: "-0.03em",
              color: "transparent",
              backgroundImage: `linear-gradient(105deg, ${theme.text} ${shine - 16}%, ${theme.accentText} ${shine}%, ${theme.text} ${shine + 16}%)`,
              WebkitBackgroundClip: "text",
              backgroundClip: "text",
              whiteSpace: "nowrap",
              fontVariantNumeric: "tabular-nums",
              display: "inline-block",
              transform: `scale(${0.94 + 0.06 * eased})`,
            }}
          >
            {shown}
          </span>
          {parts ? (
            <div style={{ position: "absolute", left: 0, right: 0, bottom: -12, height: 16, display: "flex", gap: 14 }}>
              {Array.from({ length: parts }, (_, i) => {
                const inn = settled ? 1 : measuredEnter(f, COUNT_FRAMES - 6 + i * 5, 8);
                const lit = Math.floor(after / STEP) % (parts + 1) === i ? 1 : 0;
                const p = lit * Math.sin((Math.PI * ((after % STEP) + 0.5)) / STEP);
                return (
                  <div
                    key={i}
                    style={{
                      flex: 1,
                      borderRadius: 8,
                      background: theme.accentText,
                      opacity: inn * (0.45 + 0.55 * p),
                      transform: `scaleX(${inn}) scaleY(${1 + 0.6 * p})`,
                      boxShadow: `0 0 ${24 * p}px ${theme.accentText}`,
                    }}
                  />
                );
              })}
            </div>
          ) : null}
          <div
            style={{
              display: parts ? "none" : "block",
              position: "absolute",
              left: 0,
              bottom: -6,
              height: 10,
              borderRadius: 5,
              width: `${sweep * 100}%`,
              background: theme.accentText,
              opacity: 0.85,
              boxShadow: `0 0 ${10 + breathe * 10}px ${theme.accentText}`,
            }}
          />
        </div>
        {content.subtitle ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 700,
              fontSize: PANEL_TYPE.line,
              color: theme.text2,
              textAlign: "center",
              maxWidth: PANEL_SAFE_W,
              opacity: fade(SUB_DELAY),
            }}
          >
            {content.subtitle}
          </div>
        ) : null}
        <div style={{ opacity: fade(TICKER_DELAY) }}>
          <StatusTicker lines={content.statusLines} frame={frame} fps={fps} theme={theme} />
        </div>
      </SafePanelFrame>
    </div>
  );
};
