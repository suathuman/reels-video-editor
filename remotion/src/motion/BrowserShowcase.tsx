import { Img, OffthreadVideo, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { tokens } from "./designTokens";
import { measuredEnter, measuredExit } from "./animations";
import { MockupPlacement } from "./types";

// Built 2026-07-18 after explicit correction: "animation" in this project does
// NOT mean reaching for the same handful of generic mockup templates
// (terminal panel, gear spin, chat bubble) regardless of what the video is
// about. It means content-specific, topic-relevant visuals — the user's own
// example: a video about building professional websites needs actual
// QUALITY WEBSITES opening and closing on screen, not a generic card. This
// component is the concrete answer for that example (a real browser window
// that launches, scroll-showcases several site screenshots in sequence, then
// closes) — but the pattern (topic → bespoke showcase, not template reach)
// is the generalizable lesson, not "always use a browser mockup."
export interface ShowcaseSite {
  src?: string; // a full-page screenshot (taller than the viewport) or a video
  label: string; // shown in the address bar, e.g. "acme-studio.com"
}

export interface BrowserShowcaseContent {
  sites: ShowcaseSite[];
  scrollPx?: number; // how far a static screenshot scrolls during its hold, simulating a real page scroll
}

const OPEN_DUR = 16;
const CLOSE_DUR = 14;
const VIEWPORT_W = 780;
const VIEWPORT_H = 560;
const CHROME_H = 40;

const isVideoSrc = (src: string) => /\.(mp4|mov|webm)$/i.test(src);

// A real window-launch/close motion (spring, not the measured card-entrance
// curve — this is genuinely physical secondary motion, same exception this
// project already grants CursorPointer/LaptopMockup3D/PhoneMockup) using the
// "in - out spring" pattern: two springs, one delayed to the end, subtracted.
const windowEnvelope = (frame: number, fps: number, durationInFrames: number) => {
  const inSpring = spring({ frame, fps, config: { damping: 14, mass: 0.7 }, durationInFrames: OPEN_DUR });
  const outSpring = spring({
    frame,
    fps,
    config: { damping: 16, mass: 0.6 },
    durationInFrames: CLOSE_DUR,
    delay: durationInFrames - CLOSE_DUR,
  });
  const progress = Math.min(1, Math.max(0, inSpring - outSpring));
  return progress;
};

export const BrowserShowcase: React.FC<{ content: BrowserShowcaseContent; placement: MockupPlacement }> = ({
  content,
  placement,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = frame - placement.startFrame;
  if (local < 0 || local > placement.durationInFrames || content.sites.length === 0) return null;

  const progress = windowEnvelope(local, fps, placement.durationInFrames);
  const scale = 0.12 + progress * 0.88;
  const opacity = progress;

  const perSite = Math.max(1, Math.floor(placement.durationInFrames / content.sites.length));
  const activeIndex = Math.min(content.sites.length - 1, Math.floor(local / perSite));
  const scrollPx = content.scrollPx ?? 240;

  return (
    <div
      style={{
        position: "absolute",
        top: "50%",
        left: "50%",
        width: VIEWPORT_W,
        height: VIEWPORT_H + CHROME_H,
        transform: `translate(-50%, -50%) scale(${scale})`,
        transformOrigin: "50% 100%", // grows up from a dock-like anchor at its own base, shrinks back the same way
        opacity,
        borderRadius: tokens.radius.window,
        overflow: "hidden",
        boxShadow: "0 30px 64px rgba(0,0,0,0.5)",
        border: `1px solid ${tokens.color.border}`,
        backgroundColor: "#111113",
      }}
    >
      <div
        style={{
          height: CHROME_H,
          display: "flex",
          alignItems: "center",
          gap: 8,
          padding: "0 14px",
          backgroundColor: "#e9e9ea",
          borderBottom: `1px solid ${tokens.color.border}`,
        }}
      >
        <div style={{ display: "flex", gap: 6 }}>
          <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#ff5f56" }} />
          <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#ffbd2e" }} />
          <div style={{ width: 9, height: 9, borderRadius: "50%", backgroundColor: "#27c93f" }} />
        </div>
        <div
          style={{
            flex: 1,
            backgroundColor: "white",
            borderRadius: 6,
            padding: "4px 12px",
            fontFamily: tokens.font.ui,
            fontSize: 13,
            color: "#555",
          }}
        >
          {content.sites[activeIndex]?.label ?? ""}
        </div>
      </div>

      <div style={{ position: "relative", width: VIEWPORT_W, height: VIEWPORT_H, overflow: "hidden", backgroundColor: "#fff" }}>
        {content.sites.map((site, i) => {
          const siteLocal = local - i * perSite;
          const siteOpacity = Math.min(measuredEnter(siteLocal), measuredExit(siteLocal, perSite));
          if (siteOpacity <= 0.002) return null;

          const scrollProgress = Math.min(1, Math.max(0, siteLocal / perSite));
          const translateY = -scrollProgress * scrollPx;

          return (
            <div key={i} style={{ position: "absolute", inset: 0, opacity: siteOpacity }}>
              {site.src ? (
                isVideoSrc(site.src) ? (
                  <OffthreadVideo
                    src={site.src}
                    style={{ width: "100%", display: "block", transform: `translateY(${translateY}px)` }}
                  />
                ) : (
                  <Img
                    src={site.src}
                    style={{ width: "100%", display: "block", transform: `translateY(${translateY}px)` }}
                  />
                )
              ) : (
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    justifyContent: "center",
                    gap: 14,
                    backgroundColor: "#f4f3f0",
                    color: "#8a8680",
                    fontFamily: tokens.font.ui,
                  }}
                >
                  <div style={{ width: 64, height: 64, borderRadius: 16, backgroundColor: "#e2ded6" }} />
                  <div style={{ fontSize: 20, fontWeight: 700 }}>{site.label}</div>
                  <div style={{ fontSize: 14 }}>(placeholder — no screenshot yet)</div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};
