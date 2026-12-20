import { lightTokens } from "../designTokens";
import { measuredEnter, pulse, typedText, typingDurationFrames } from "../animations";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { PANEL_ROOT, PANEL_SAFE, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, shineText, themeOf, usePanelBottom } from "./panelKit";

// P5 — AI prompt bar that types. Rebuilt 2026-12-13 (docs/research/2026-12-13-panel-motion-premium.md §1 P5):
//  - FIXED SLOTS: the input bar is pinned to the top of the readable band and the response area below it has
//    reserved height — the old `justifyContent: center` column re-centred (jumped up) every time the
//    "denkt…" line or a response line appeared
//  - typing 32 cps (was 2 chars/frame = 60 cps, unreadable); bar text 40px, responses 34px (were 22px)
//  - responses are the beat's own status_lines; without them the bar keeps a "thinking" pulse instead of
//    the old hard-coded "Kommentare werden geprüft… / Datei wird vorbereitet… / Fertig ✓" (every video)
//  - first panel of a video (skipEntranceStagger) renders the finished prompt + responses on frame 0
//    (first-frame-as-cover) instead of an empty bar
const CPS = 32;
const CURSOR_BLINK_FRAMES = 16;
const THINK_FRAMES = 20;
const RESPONSE_STAGGER = 10;
const MAX_RESPONSES = 3;
const LIGHT_FRAMES = 34; // after the answers are in, a light goes through them one by one
const BAR_PX = 50;
const ROW = 60; // one response line incl. gap

export const PromptBarPanel: React.FC<PanelProps> = ({ frame, fps, content, skipEntranceStagger }) => {
  const theme = themeOf(true);
  const text = content.promptText ?? "";
  // responses that fit above the band bottom (shrinks when the CTA bar appears) — keep the LATEST ones
  const bandBottom = usePanelBottom();
  const responseTop = PANEL_SAFE.top + 20 + (2 * BAR_PX * 1.3 + 52) + 26;
  const fit = Math.max(0, Math.floor((bandBottom - responseTop) / ROW));
  const allLines = (content.statusLines ?? []).slice(0, MAX_RESPONSES);
  const lines = allLines.slice(Math.max(0, allLines.length - fit));
  const typeFrames = typingDurationFrames(text, fps, CPS);
  const f = skipEntranceStagger ? typeFrames + THINK_FRAMES + RESPONSE_STAGGER * MAX_RESPONSES + 30 + frame : frame;
  const shown = typedText(text, f, fps, CPS);
  const typingDone = f >= typeFrames;
  const sinceDone = f - typeFrames;
  const thinking = typingDone && (allLines.length === 0 || sinceDone < THINK_FRAMES);
  const cursorOn = Math.floor(frame / CURSOR_BLINK_FRAMES) % 2 === 0;

  return (
    <div style={{ ...PANEL_ROOT, background: theme.bg }}>
      <GlowBackdrop opacity={0.3} color={lightTokens.color.accentTerracottaSoft} />

      <SafePanelFrame align="top" gap={26} style={{ paddingTop: 20 }}>
        <div
          style={{
            width: PANEL_SAFE_W,
            boxSizing: "border-box",
            backgroundColor: "rgba(255,255,255,0.05)",
            border: `1px solid ${theme.chipBorder}`,
            borderRadius: 20,
            padding: "26px 32px",
            minHeight: 2 * BAR_PX * 1.3 + 52, // two lines reserved -> the bar never grows while typing
            fontFamily: lightTokens.font.mono,
            fontSize: BAR_PX,
            lineHeight: 1.3,
            color: theme.text,
            boxShadow: "0 24px 50px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.12)",
          }}
        >
          <span style={{ color: theme.accentText, fontWeight: 700 }}>&gt;</span> {shown}
          {cursorOn ? (
            <span style={{ display: "inline-block", width: "0.55em", height: "1em", verticalAlign: "-0.15em", backgroundColor: theme.text }} />
          ) : null}
        </div>

        {/* reserved response area: fixed height, top-aligned, nothing above it moves */}
        <div style={{ width: PANEL_SAFE_W, height: MAX_RESPONSES * ROW, display: "flex", flexDirection: "column", gap: 12 }}>
          {thinking ? (
            <div style={{ display: "flex", gap: 12, paddingLeft: 6, paddingTop: 10 }}>
              {[0, 1, 2].map((i) => (
                <span
                  key={i}
                  style={{ width: 14, height: 14, borderRadius: "50%", backgroundColor: theme.accentText, opacity: 0.25 + 0.75 * pulse(frame + i * 6, 30) }}
                />
              ))}
            </div>
          ) : (
            lines.map((line, i) => {
              const settledAt = THINK_FRAMES + lines.length * RESPONSE_STAGGER + 8;
              const lit = sinceDone > settledAt && Math.floor((sinceDone - settledAt) / LIGHT_FRAMES) % lines.length === i;
              const o = measuredEnter(sinceDone, THINK_FRAMES + i * RESPONSE_STAGGER);
              return (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 14,
                    fontFamily: lightTokens.font.mono,
                    fontSize: PANEL_TYPE.body,
                    color: theme.text2,
                    opacity: o,
                    transform: `translateY(${(1 - o) * 10}px)`,
                    whiteSpace: "nowrap",
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                  }}
                >
                  <span style={{ width: 10, height: 10, borderRadius: "50%", backgroundColor: theme.accentText, flexShrink: 0 }} />
                  <span style={lit ? shineText(sinceDone - settledAt, theme.text, theme.accentText, LIGHT_FRAMES) : { color: i === lines.length - 1 ? theme.accentText : theme.text2 }}>{line}</span>
                </div>
              );
            })
          )}
        </div>
      </SafePanelFrame>
    </div>
  );
};
