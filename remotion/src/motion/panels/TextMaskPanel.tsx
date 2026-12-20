import { Loop, OffthreadVideo, interpolate, useVideoConfig } from "remotion";
import { lightTokens } from "../designTokens";
import { hashNoise, kenBurnsScale, measuredEnter, popIn } from "../animations";
import { PanelProps } from "./types";
import { fitSize, FONT_HOOK } from "../../typography";
import { PANEL_ROOT, PANEL_SAFE, PANEL_SAFE_W, PANEL_TYPE, SafePanelFrame, themeOf, useEntranceStart, useCtaProgress, usePanelBottom } from "./panelKit";

// text_mask (2026-12-14) — moving footage seen THROUGH one huge word ("19.000 €", "GRATIS", "3×").
// Idea from OpenCut-classic's text masks (MIT; rust/crates/masks). Implementation is our own and needs
// no WebGL: a "knockout" via blend modes inside the panel's isolated stacking context —
//   light theme: overlay = cream background + BLACK text, mix-blend-mode: lighten
//                -> max(video, cream) ≈ cream everywhere, max(video, black) = video inside the letters
//   dark theme:  overlay = dark background + WHITE text, mix-blend-mode: darken (mirror image)
// The text's own blurred text-shadow (same colour as the text) widens the knockout softly = a feathered
// edge, like OpenCut's SDF feather but cheap. Fonts are normal HTML text, so the loaded Anton is used.
// Fields: title (required, the word — keep it 1-2 words, ≤ 10 chars), src (optional video/still under
// /public/; default moving light in the accent colour), subtitle (optional, plain text under the word), dark.
// Motion (M8, never static): footage loops + Ken Burns, word pops in (POP_EASING, non-spring overshoot),
// then a slow tracking breathe + tiny non-periodic drift for the whole hold.
const LOOP_SEC = 5.04;
const isVideo = (s: string) => /\.(mp4|mov|webm)$/i.test(s);

export const TextMaskPanel: React.FC<PanelProps> = ({ frame, durationInFrames, zoomDirection, content, skipEntranceStagger }) => {
  const { fps } = useVideoConfig();
  const dark = content.dark ?? false;
  const theme = themeOf(dark);
  const word = (content.title ?? "").trim() || "—";
  const src = content.src;
  const sweep = ((frame % 75) / 75) * 160 - 30;
  const start = useEntranceStart(skipEntranceStagger);
  const settled = start === null; // first panel without a covering HookBand = render settled (cover rule)
  const f = settled ? 0 : frame - start;
  const pop = settled ? 1 : popIn(f, 2, 12);
  const scale = kenBurnsScale(frame, durationInFrames, zoomDirection) * 1.08;
  const tracking = interpolate(Math.sin((frame / fps) * 0.9), [-1, 1], [-0.01, 0.025]);
  const driftX = hashNoise(frame, 3, 0.04) * 6;
  const driftY = hashNoise(frame, 7, 0.04) * 4;
  // the word stays on ONE line (nowrap), so size by the whole string, not its longest word (fitSize default)
  const size = fitSize(word.replace(/\s/g, "x"), PANEL_SAFE_W - 40, 300, 110, 0.6) * (1 - 0.25 * useCtaProgress());
  const subOpacity = settled ? 1 : measuredEnter(f, 10);
  const knockBg = dark ? "#16171A" : lightTokens.color.bgCream;
  const knockInk = dark ? "#FFFFFF" : "#000000";
  const centreY = PANEL_SAFE.top + (usePanelBottom() - PANEL_SAFE.top) * (content.subtitle ? 0.42 : 0.5);

  return (
    <div style={PANEL_ROOT}>
      {/* footage layer */}
      <div style={{ position: "absolute", inset: 0, transform: `scale(${scale})`, filter: dark ? "brightness(1.7) saturate(1.15)" : undefined }}>
        {!src ? (
          <div style={{ position: "absolute", inset: 0, background: `linear-gradient(105deg, #1b1b1b ${sweep - 34}%, #ffffff ${sweep}%, #1b1b1b ${sweep + 34}%)` }} />
        ) : isVideo(src) ? (
          <Loop durationInFrames={Math.round(LOOP_SEC * fps)}>
            <OffthreadVideo src={src} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </Loop>
        ) : (
          <img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        )}
      </div>
      {/* accent tint: raw footage is often dark and grey, which made the letters look like dirty black text */}
      <div style={{ position: "absolute", inset: 0, background: lightTokens.color.accentTerracotta, opacity: 0.62 }} />
      {/* knockout layer */}
      <div style={{ position: "absolute", inset: 0, background: knockBg, mixBlendMode: dark ? "darken" : "lighten" }}>
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            top: centreY,
            transform: `translate(${driftX}px, calc(-50% + ${driftY}px)) scale(${0.6 + 0.4 * pop})`,
            textAlign: "center",
            fontFamily: FONT_HOOK,
            fontSize: size,
            lineHeight: 1,
            letterSpacing: `${tracking}em`,
            color: knockInk,
            opacity: Math.min(1, pop * 1.4),
            whiteSpace: "nowrap",
          }}
        >
          {word}
        </div>
      </div>
      {/* thin outline on top so the word still reads where the footage is close to the background tone */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: centreY,
          transform: `translate(${driftX}px, calc(-50% + ${driftY}px)) scale(${0.6 + 0.4 * pop})`,
          textAlign: "center",
          fontFamily: FONT_HOOK,
          fontSize: size,
          lineHeight: 1,
          letterSpacing: `${tracking}em`,
          color: "transparent",
          WebkitTextStroke: `2px ${dark ? "rgba(255,255,255,0.35)" : "rgba(29,35,51,0.28)"}`,
          opacity: Math.min(1, pop * 1.4),
          whiteSpace: "nowrap",
        }}
      >
        {word}
      </div>
      {content.subtitle ? (
        <SafePanelFrame ambience={false} align="top" style={{ justifyContent: "flex-end", paddingBottom: 24, boxSizing: "border-box" }}>
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 800,
              fontSize: fitSize(content.subtitle, PANEL_SAFE_W, PANEL_TYPE.line + 6, PANEL_TYPE.body, 0.55),
              color: theme.text,
              opacity: subOpacity,
              textAlign: "center",
            }}
          >
            {content.subtitle}
          </div>
        </SafePanelFrame>
      ) : null}
    </div>
  );
};
