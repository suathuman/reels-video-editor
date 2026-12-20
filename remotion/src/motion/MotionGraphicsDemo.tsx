import { withFonts } from "../typography";
import { AbsoluteFill, Composition } from "remotion";
import { CTABand } from "./CTABand";
import { MascotBadge } from "./MascotBadge";
import { ScreenshotOverlay } from "./ScreenshotOverlay";
import { InstallCard } from "./InstallCard";
import { WorkflowDiagram } from "./WorkflowDiagram";
import { ModelViewer3D } from "./ModelViewer3D";
import { PhoneMockup } from "./PhoneMockup";
import { LaptopMockup3D } from "./LaptopMockup3D";
import { TechniqueShowcase } from "./TechniqueShowcase";
import { BrowserShowcase } from "./BrowserShowcase";

const FPS = 30;
const SCENE_FRAMES = 110; // ~3.7s per scene, room for enter+hold+exit
const PANEL_SCENE_FRAMES = 210; // ~7s — typing + thought + tool-call reveal needs room

// Corrected against the user's own real reference reels (frame-by-frame
// inspection, 2026-07-15): no persistent top CTA band / corner mascot in
// practice — those below are kept as optional layers, not a mandatory frame.
// Premium pass (2026-07-15, later same day): added real character-by-character
// typing (ClaudeCodePanel, InstallCard's command line), a glow backdrop behind
// every floating card, a moving/clicking cursor, and a 3D-tilted phone —
// matching reference screenshots of "the AI panel opens and types itself".
const scenes = [
  { from: 0, kind: "ai-panel" },
  { from: PANEL_SCENE_FRAMES, kind: "install-card" },
  { from: PANEL_SCENE_FRAMES + SCENE_FRAMES, kind: "browser-shot-cursor" },
  { from: PANEL_SCENE_FRAMES + 2 * SCENE_FRAMES, kind: "logo-card" },
  { from: PANEL_SCENE_FRAMES + 3 * SCENE_FRAMES, kind: "phone-tilt" },
  { from: PANEL_SCENE_FRAMES + 4 * SCENE_FRAMES, kind: "workflow" },
  { from: PANEL_SCENE_FRAMES + 5 * SCENE_FRAMES, kind: "model3d" },
  { from: PANEL_SCENE_FRAMES + 6 * SCENE_FRAMES, kind: "laptop3d" },
  { from: PANEL_SCENE_FRAMES + 7 * SCENE_FRAMES, kind: "flip3d" },
  { from: PANEL_SCENE_FRAMES + 8 * SCENE_FRAMES, kind: "technique-showcase" },
  { from: PANEL_SCENE_FRAMES + 9 * SCENE_FRAMES, kind: "browser-showcase" },
] as const;

const BROWSER_SHOWCASE_FRAMES = 240; // room for open (16) + 3 sites (~70 each) + close (14)
const TOTAL_FRAMES = PANEL_SCENE_FRAMES + 9 * SCENE_FRAMES + BROWSER_SHOWCASE_FRAMES;

const MotionGraphicsDemoComposition: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#0b0b0c" }}>
      <CTABand text="Yorumlara CLAUDE yaz ✅, sistemi sana DM'den göndereyim." />

      <ScreenshotOverlay
        content={{
          claudePanel: {
            windowTitle: "studio — claude — 80×24",
            promptText: "research where users are dropping off, and update the dashboard",
            toolLabel: "Bash(make research-cohorts)",
            subLines: ["sweeping 90 days · 6 cohorts · 9 telemetry tables", "exports flagged — weakest step funnel-wide"],
            thoughtSeconds: 9,
          },
        }}
        placement={{ startFrame: scenes[0].from, durationInFrames: PANEL_SCENE_FRAMES, position: "center" }}
      />

      <InstallCard
        content={{
          heading: "Terminal Üzerinden",
          headingAccent: "Kurulum",
          subheading: "Tek bir komutla Claude Code'u global olarak sistemine yüklüyorsun.",
          command: "npm install -g @anthropic-ai/claude-code",
        }}
        placement={{ startFrame: scenes[1].from, durationInFrames: SCENE_FRAMES }}
      />
      <ScreenshotOverlay
        content={{
          src: "/public/sample/skills-registry.png",
          chrome: "browser",
          title: "skills.claude.com",
          glow: true,
          cursorClick: { from: { x: 40, y: 40 }, to: { x: 420, y: 180 } },
        }}
        placement={{ startFrame: scenes[2].from, durationInFrames: SCENE_FRAMES, position: "center" }}
      />
      <ScreenshotOverlay
        content={{ src: "/public/sample/nano-banana-logo.png", chrome: "logo-card", title: "Nano Banana 2", glow: true }}
        placement={{ startFrame: scenes[3].from, durationInFrames: SCENE_FRAMES, position: "corner-tr" }}
      />
      <PhoneMockup
        content={{
          liveLabel: "Claude Code",
          statusLines: ["> npx claude", "✓ oturum başlatıldı"],
          tilt: true,
        }}
        placement={{ startFrame: scenes[4].from, durationInFrames: SCENE_FRAMES, position: "center" }}
      />
      <WorkflowDiagram
        content={{
          nodes: [
            { label: "Trigger", x: 0.15, y: 0.5 },
            { label: "n8n", x: 0.5, y: 0.2 },
            { label: "AI Agent", x: 0.5, y: 0.8 },
            { label: "Yayınla", x: 0.85, y: 0.5 },
          ],
          edges: [
            [0, 1],
            [0, 2],
            [1, 3],
            [2, 3],
          ],
        }}
        placement={{ startFrame: scenes[5].from, durationInFrames: SCENE_FRAMES }}
      />
      <ModelViewer3D
        content={{ label: "TRELLIS — 3D model" }}
        placement={{ startFrame: scenes[6].from, durationInFrames: SCENE_FRAMES }}
      />
      <LaptopMockup3D
        content={{
          screenLabel: "acme-dashboard",
          screenLines: ["$ npm run build", "✓ derlendi · 2.1s"],
        }}
        placement={{ startFrame: scenes[7].from, durationInFrames: SCENE_FRAMES }}
      />
      <ScreenshotOverlay
        content={{ src: "/public/sample/skills-registry.png", chrome: "browser", title: "skills.claude.com", glow: true, entrance3D: true }}
        placement={{ startFrame: scenes[8].from, durationInFrames: SCENE_FRAMES, position: "center" }}
      />
      <TechniqueShowcase
        content={{ title: "Arc + Blur + Noise", subtitle: "anticipation → arc-slide → idle sway" }}
        placement={{ startFrame: scenes[9].from, durationInFrames: SCENE_FRAMES }}
      />
      <BrowserShowcase
        content={{
          sites: [
            { label: "acme-studio.com" },
            { label: "north-loop.design" },
            { label: "atlas-commerce.io" },
          ],
        }}
        placement={{ startFrame: scenes[10].from, durationInFrames: BROWSER_SHOWCASE_FRAMES }}
      />

      <MascotBadge initial="C" />
    </AbsoluteFill>
  );
};

const MotionGraphicsDemoCompositionWithFonts = withFonts(MotionGraphicsDemoComposition);

export const MotionGraphicsDemo: React.FC = () => (
  <Composition
    id="MotionGraphicsDemo"
    component={MotionGraphicsDemoCompositionWithFonts}
    fps={FPS}
    width={1080}
    height={1920}
    durationInFrames={TOTAL_FRAMES}
  />
);
