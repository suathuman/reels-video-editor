import { useCurrentFrame } from "remotion";
import { lightTokens } from "../designTokens";
import { kenBurnsScale, measuredEnter, pulse } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { fitLine } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, shineText, themeOf, tint, usePanelBottom, PANEL_SAFE, useEntranceStart } from "./panelKit";

// checklist (2026-12-14) — generic, topic-independent panel: 2-4 steps / points / ingredients / rules
// that get ticked off one by one. Content fields (no new schema):
//   title       = optional heading ("3 Schritte", "Du brauchst")
//   statusLines = the items (2-4, short; required)
// Motion: rows enter 6 frames apart (M3), each checkmark draws in after its row, then a soft highlight
// keeps cycling through the rows for the rest of the hold (M8: never static). Rows that don't fit above
// the (CTA-shrunk) band bottom are not drawn — the latest ones are kept, like prompt_bar.
const ROW_STAGGER = 7;
const CHECK_DELAY = 5;
const CYCLE_FRAMES = 36;
const ROW_MIN = 74;
const ROW_MAX = 128;

const Check: React.FC<{ p: number; color: string }> = ({ p, color }) => (
  <svg width={46} height={46} viewBox="0 0 46 46" style={{ flexShrink: 0 }}>
    <circle cx={23} cy={23} r={21} fill="none" stroke={color} strokeWidth={3} opacity={0.35 + 0.65 * p} />
    <path
      d="M13 24 L20 31 L34 16"
      fill="none"
      stroke={color}
      strokeWidth={5}
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeDasharray={34}
      strokeDashoffset={34 * (1 - p)}
    />
  </svg>
);

export const ChecklistPanel: React.FC<PanelProps> = ({ frame, fps, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection);
  const breathe = pulse(frame, 60);
  const bandBottom = usePanelBottom();
  const titleH = content.title ? 90 : 0;
  const fit = Math.max(1, Math.floor((bandBottom - PANEL_SAFE.top - 40 - titleH) / ROW_MIN));
  const all = (content.statusLines ?? []).slice(0, 4);
  const skipped = Math.max(0, all.length - fit);
  const items = all.slice(skipped);
  // lineSecs: each row is ticked and highlighted at the moment it is SAID (rows still to come stay dimmed)
  const now = useCurrentFrame();
  const said = content.lineSecs?.length === all.length ? content.lineSecs.slice(skipped).map((s) => now - Math.round(s * fps)) : null;
  const rowH = Math.min(ROW_MAX, Math.floor((bandBottom - PANEL_SAFE.top - 40 - titleH) / Math.max(1, items.length)));
  const longest = items.reduce((m, s) => (s.length > m.length ? s : m), "");
  const itemSize = fitLine(longest, PANEL_SAFE_W - 120, Math.min(62, rowH * 0.58), PANEL_TYPE.body - 4, 0.57);
  const start = useEntranceStart(skipEntranceStagger);
  const settled = start === null;
  const f = settled ? 0 : frame - start;
  // rows themselves are visible from frame 0 for the first panel (cover rule); only the ticks animate late
  const appear = (i: number) => (settled || skipEntranceStagger ? 1 : measuredEnter(f, 4 + i * ROW_STAGGER));
  const checkP = (i: number) => (said ? measuredEnter(said[i], 0, 8) : settled ? 1 : measuredEnter(f, 4 + i * ROW_STAGGER + CHECK_DELAY, 10));
  const allDone = (settled ? 0 : start) + 4 + items.length * ROW_STAGGER + CHECK_DELAY + 10;
  const active = said ? said.filter((d) => d >= 0).length - 1 : frame > allDone && items.length > 1 ? Math.floor((frame - allDone) / CYCLE_FRAMES) % items.length : -1;

  // the row being talked about carries the light; the others rest
  const sweep = ((frame % CYCLE_FRAMES) / CYCLE_FRAMES) * 170 - 35;
  const rowTint = (a: number) => (dark ? `rgba(255,255,255,${a * 0.8})` : tint(theme.accentFill, a));

  return (
    <div style={PANEL_ROOT}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, background: theme.bg }} />
      <GlowBackdrop opacity={(dark ? 0.32 : 0.16) + breathe * 0.08} color={lightTokens.color.accentTerracotta} />
      <SafePanelFrame gap={14}>
        {content.title ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 900,
              fontSize: fitLine(content.title, PANEL_SAFE_W - 40, 76, 44, 0.58),
              color: theme.text,
              letterSpacing: "-0.02em",
              textAlign: "left",
              width: "100%",
              paddingLeft: 20,
              boxSizing: "border-box",
              opacity: settled || skipEntranceStagger ? 1 : measuredEnter(f, 0),
            }}
          >
            {content.title}
          </div>
        ) : null}
        {items.map((it, i) => (
          <div
            key={it + i}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 22,
              height: rowH - 10,
              width: "100%",
              boxSizing: "border-box",
              padding: "0 20px",
              borderRadius: 18,
              background: i === active ? `linear-gradient(90deg, ${rowTint(0.1)} ${sweep - 30}%, ${rowTint(0.3)} ${sweep}%, ${rowTint(0.1)} ${sweep + 30}%)` : "transparent",
              opacity: appear(i) * (said ? 0.5 + 0.5 * checkP(i) : 1),
              transform: `translateX(${(1 - appear(i)) * 28}px)`,
            }}
          >
            <Check p={checkP(i)} color={theme.accentText} />
            <span
              style={{
                fontFamily: lightTokens.font.sans,
                fontWeight: 700,
                fontSize: itemSize,
                ...(i === active ? shineText(frame, theme.text, theme.accentText, CYCLE_FRAMES) : { color: theme.text }),
                whiteSpace: "nowrap",
                overflow: "hidden",
                textOverflow: "ellipsis",
              }}
            >
              {it}
            </span>
          </div>
        ))}
      </SafePanelFrame>
    </div>
  );
};
