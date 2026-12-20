import { Img, Loop, OffthreadVideo, useVideoConfig } from "remotion";
import { lightTokens } from "../designTokens";
import { PanelProps } from "./types";
import { GlowBackdrop } from "../GlowBackdrop";
import { PANEL_ROOT } from "./panelKit";

const isVideoSrc = (src: string) => /\.(mp4|mov|webm)$/i.test(src);

// Higgsfield-generated premium loop clips used as ui_screenshot video sources are ~5.04s each
// (measured: 121 frames @ 24fps source). Looped at the COMPOSITION's fps (30) so it plays back
// seamlessly regardless of how long this beat's hold window actually is — real continuous video
// motion instead of a still image with a simulated Ken Burns zoom.
const VIDEO_LOOP_SEC = 5.04;

// P4 — a real screenshot/screen-recording from assets/, full-bleed, slow
// vertical pan for the whole hold (M8) instead of Ken Burns scale.
// Visual polish pass: a glass-frame vignette + diagonal sheen over the raw
// footage so it reads as a mounted mockup rather than a flat crop, and a
// dressed-up placeholder card (glow + dashed icon) for the no-asset case —
// the pan/timing logic itself is untouched.
export const UIScreenshotPanel: React.FC<PanelProps> = ({ frame, durationInFrames, content }) => {
  const { fps } = useVideoConfig();
  const progress = durationInFrames > 0 ? Math.min(1, Math.max(0, frame / durationInFrames)) : 0;
  const translateYPercent = -3 * progress; // 0% -> -3%, linear

  if (!content.src) {
    return (
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "radial-gradient(120% 130% at 50% 30%, #1e1e1e 0%, #141414 55%, #0a0a0a 100%)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <GlowBackdrop opacity={0.35} color={lightTokens.color.accentTerracottaSoft} />
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 14,
            padding: "36px 48px",
            borderRadius: 22,
            backgroundColor: "rgba(255,255,255,0.04)",
            border: "1px solid rgba(255,255,255,0.14)",
            boxShadow: "0 20px 40px rgba(0,0,0,0.4), inset 0 1px 0 rgba(255,255,255,0.08)",
          }}
        >
          <div
            style={{
              width: 46,
              height: 46,
              borderRadius: 12,
              border: "2px dashed rgba(255,255,255,0.35)",
            }}
          />
          <div
            style={{
              fontFamily: lightTokens.font.mono,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "rgba(255,255,255,0.45)",
              fontSize: 32,
            }}
          >
            Asset fehlt — ui_screenshot ohne src
          </div>
        </div>
      </div>
    );
  }

  const still = !isVideoSrc(content.src);
  // 2026-12-14: stills (generated images, screenshots) no longer pan upward — the -3% pan + 1.06 scale cut the
  // top of the subject (generated coin stack) and pushed it under the platform's top UI. A still is contained
  // in a box that starts STILL_TOP px down (below most of the app header) and gets a slow centred push-in
  // 1.00 -> 1.06 for M8 motion; the blurred cover copy still fills the whole panel.
  const STILL_TOP = 150;
  const push = 1 + 0.06 * progress;
  // Generated pictures are always 3:2, almost the panel's own shape: shown edge to edge (2026-12-16; framed on a blurred
  // copy they looked like a small print pinned to a wall). 1080x720 at the bottom, the upper edge melts into the blur.
  const full = content.src.includes("/gen/");
  const melt = "linear-gradient(180deg, transparent 0%, #000 16%)";
  // A phone recording shown whole is a 280 px strip nobody can read: a wide window that slowly travels down it instead.
  const own = content.src.includes("/own/");
  const tall = own && /-hoch\.\w+$/.test(content.src);
  const win: React.CSSProperties = { position: "absolute", left: 170, top: STILL_TOP, width: 740, height: 700, borderRadius: 36, objectFit: "cover", objectPosition: `50% ${6 + 50 * progress}%`, boxShadow: "0 24px 60px rgba(0,0,0,0.5)" };
  return (
    <div style={{ ...PANEL_ROOT, backgroundColor: "#141414" }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          transform: still || own ? undefined : `translateY(${translateYPercent}%) scale(1.06)`,
        }}
      >
        {/* 2026-12-14: aspect-agnostic fit. The panel is landscape (1080x768) but assets are often portrait
            (the shared loop clips are 720x1280): a cover-crop cut their subject off and showed an empty
            surface (first out-of-sample auto run). Now: blurred, darkened COVER copy as backdrop + the whole
            asset CONTAINED on top (OpenCut-classic's blurred-background fill idea) — any aspect ratio keeps
            its subject visible, no per-asset focus data needed. */}
        {isVideoSrc(content.src) && own ? (
          // the creator's own recording (pipeline/own_media.py): 10 s long, so no loop; shown whole, below the app header
          <>
            <OffthreadVideo src={content.src} muted style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", filter: "blur(28px) brightness(0.55) saturate(1.2)", transform: "scale(1.15)" }} />
            <OffthreadVideo src={content.src} muted style={tall ? win : { position: "absolute", left: 0, top: STILL_TOP, width: "100%", height: `calc(100% - ${STILL_TOP}px)`, objectFit: "contain", transform: `scale(${push})`, filter: "drop-shadow(0 24px 40px rgba(0,0,0,0.35))" }} />
          </>
        ) : isVideoSrc(content.src) ? (
          <Loop durationInFrames={Math.round(VIDEO_LOOP_SEC * fps)}>
            <OffthreadVideo
              src={content.src}
              muted
              style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", filter: "blur(28px) brightness(0.55) saturate(1.2)", transform: "scale(1.15)" }}
            />
            <OffthreadVideo src={content.src} muted style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "contain" }} />
          </Loop>
        ) : (
          <>
            <Img
              src={content.src}
              style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", filter: "blur(28px) brightness(0.55) saturate(1.2)", transform: "scale(1.15)" }}
            />
            <Img
              src={content.src}
              style={
                tall
                  ? win
                  : full
                  ? { position: "absolute", left: 0, bottom: 0, width: "100%", height: 720, objectFit: "cover", transform: `scale(${push})`, transformOrigin: "50% 60%", WebkitMaskImage: melt, maskImage: melt }
                  : { position: "absolute", left: 0, right: 0, top: STILL_TOP, bottom: 0, width: "100%", height: `calc(100% - ${STILL_TOP}px)`, objectFit: "contain", transform: `scale(${push})`, filter: "drop-shadow(0 24px 40px rgba(0,0,0,0.35))" }
              }
            />
          </>
        )}
      </div>

      {/* glass-frame vignette + top sheen so the raw footage reads as a
          mounted mockup, not a flat crop */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          pointerEvents: "none",
          boxShadow: [
            "inset 0 0 0 1px rgba(255,255,255,0.08)",
            "inset 0 60px 90px -40px rgba(0,0,0,0.55)",
            "inset 0 -60px 90px -40px rgba(0,0,0,0.55)",
          ].join(", "),
        }}
      />
      <div
        style={{
          position: "absolute",
          inset: 0,
          pointerEvents: "none",
          background: "linear-gradient(115deg, rgba(255,255,255,0.10) 0%, transparent 30%)",
        }}
      />
    </div>
  );
};
