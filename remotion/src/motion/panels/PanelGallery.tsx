import { withFonts } from "../../typography";
import { AbsoluteFill, Composition, useCurrentFrame } from "remotion";
import { PixelTerminalPanel } from "./PixelTerminalPanel";
import { BrandCardPanel } from "./BrandCardPanel";
import { StrikeCardPanel } from "./StrikeCardPanel";
import { PromptBarPanel } from "./PromptBarPanel";
import { BeforeAfterPanel } from "./BeforeAfterPanel";
import { BarChartPanel } from "./BarChartPanel";
import { VersusPanel } from "./VersusPanel";
import { TextMaskPanel } from "./TextMaskPanel";
import { StatCounterPanel } from "./StatCounterPanel";
import { ChecklistPanel } from "./ChecklistPanel";
import { FlowPanel } from "./FlowPanel";
import { PanelBeatContent, PanelProps } from "./types";
import { FONT_UI, strokeText } from "../../typography";
import { CtaFromContext } from "./panelKit";
import { applyLook } from "../looks";
import { TopCTABar } from "../TopCTABar";

// QA contact sheet (2026-12-13): all 6 panel types in one 2160x2304 still (2 cols x 3 rows of the real
// 1080x768 split-screen panel box), each wrapped exactly like PanelSequencer wraps it (a transformed
// div — that wrapper is what made GlowBackdrop's zIndex:-1 disappear), with the readability guides drawn
// on top: red = platform-UI zone (y<288), blue = seam-caption zone (y>720) + a sample one-line caption.
// Render: npx remotion still PanelGallery out.png --frame=<local frame> --public-dir=$VE_WORK/remotion-public
// Not part of any reel.

const W = 1080;
const H = 768;
const HOLD = 210; // 7s = the longest dwell the planner may use

type Cell = { name: string; C: React.FC<PanelProps>; content: PanelBeatContent };
const CELLS: Cell[] = [
  { name: "pixel_terminal", C: PixelTerminalPanel, content: { title: "Deine Anleitung", subtitle: "Kommt per Nachricht" } },
  { name: "brand_card (no logo)", C: BrandCardPanel, content: { brandName: "Skill-Datei", subtitle: "Design aus einem Prompt" } },
  { name: "strike_card", C: StrikeCardPanel, content: { brandName: "Zielgruppe", subtitle: "Dein Text ist das Problem" } },
  { name: "before_after", C: BeforeAfterPanel, content: { title: "So lange dauert es", statusLines: ["Vorher: stundenlange Arbeit", "Jetzt: 1 Nachmittag"] } },
  { name: "prompt_bar", C: PromptBarPanel, content: { promptText: "Baue mir eine Landingpage für ein Café in Zürich", statusLines: ["Struktur steht", "Texte geschrieben", "Seite ist online"] } },
  { name: "bar_chart", C: BarChartPanel, content: { title: "Dieselbe Webseite", statusLines: ["Agentur: 19.000 €", "Selbst gebaut: 20 €"] } },
  { name: "stat_counter", C: StatCounterPanel, content: { title: "19.000 €", subtitle: "Angebot der Agentur" } },
  { name: "checklist", C: ChecklistPanel, content: { title: "Die fertige Webseite", statusLines: ["Scrollt", "Bewegt sich", "Sieht sauber aus"] } },
  { name: "versus", C: VersusPanel, content: { title: "Was Apps verdienen", subtitle: "Grosses Budget / Richtiges Setup", statusLines: ["Preis: 19.000 € / 20 €", "Dauer: 3 Wochen / 1 Nachmittag", "Ablauf: von Hand / Automatik"] } },
  { name: "flow 3", C: FlowPanel, content: { title: "Genau diese Reihenfolge", statusLines: ["Design", "Backend", "Analyse"] } },
  { name: "flow 4 dark", C: FlowPanel, content: { title: "Vom Text zur Anzeige", dark: true, statusLines: ["Schreiben", "Verschicken", "Antworten", "Anzeige"] } },
  { name: "brand_card logo", C: BrandCardPanel, content: { brandName: "Stripe", subtitle: "Umsatz direkt verifiziert", src: "/public/logos/stripe.svg" } },
  { name: "brand_card dark", C: BrandCardPanel, content: { brandName: "Trust MRR", subtitle: "Die Seite für echte Umsätze", dark: true } },
  { name: "stat_counter 3", C: StatCounterPanel, content: { title: "3 Rollen", subtitle: "statt einer" } },
  { name: "strike_card dark", C: StrikeCardPanel, content: { brandName: "Idee raten", subtitle: "Wissen, was Geld bringt", dark: true } },
  { name: "text_mask", C: TextMaskPanel, content: { title: "CPA FÄLLT", subtitle: "Message hat vorher funktioniert" } },
];

const Guides: React.FC = () => (
  <>
    <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 248, background: "rgba(255,0,0,0.10)", borderBottom: "2px dashed rgba(255,0,0,0.7)" }} />
    <div style={{ position: "absolute", left: 0, right: 0, top: 720, bottom: 0, background: "rgba(0,90,255,0.12)", borderTop: "2px dashed rgba(0,90,255,0.8)" }} />
    <div style={{ position: "absolute", top: 0, bottom: 0, left: 65, borderLeft: "1px dashed rgba(255,0,0,0.5)" }} />
    <div style={{ position: "absolute", top: 0, bottom: 0, left: 960, borderLeft: "1px dashed rgba(255,0,0,0.5)" }} />
    <div style={{ position: "absolute", left: 0, right: 0, top: 731, textAlign: "center", fontFamily: FONT_UI, fontWeight: 900, fontSize: 64, color: "#fff", ...strokeText(7) }}>
      Muster Untertitel
    </div>
  </>
);

// ctaFrom: global frame the CTA bar appears (CTA mode: bar drawn at top 600 + panels' band shrink)
// plain: no guides or frame counter (pipeline/verify_panel_motion.py measures the panels themselves)
// titleOverride: stress-test long titles (e.g. a two-line pixel_terminal title)
const Gallery: React.FC<{ dark?: boolean; statusLines?: string[]; ctaFrom?: number; titleOverride?: string; look?: string; plain?: boolean }> = ({
  look,
  plain,
  dark,
  statusLines,
  ctaFrom,
  titleOverride,
}) => {
  applyLook(look);
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ backgroundColor: "#444" }}>
      {CELLS.map((cell, i) => (
        <div key={cell.name} style={{ position: "absolute", left: (i % 2) * W, top: Math.floor(i / 2) * H, width: W, height: H, overflow: "hidden" }}>
          <CtaFromContext.Provider value={ctaFrom ?? null}>
            <div style={{ position: "absolute", inset: 0, transform: "translateY(0px) scale(1)" }}>
              <cell.C
                frame={frame}
                fps={30}
                durationInFrames={HOLD}
                zoomDirection={1}
                content={{ ...cell.content, ...(titleOverride && cell.content.title ? { title: titleOverride } : {}), dark: dark ?? cell.content.dark, statusLines: statusLines ?? cell.content.statusLines }}
              />
            </div>
          </CtaFromContext.Provider>
          {ctaFrom !== undefined && frame >= ctaFrom ? (
            <TopCTABar text={'Schreib „BAUPLAN“ in die Kommentare'} durationInFrames={HOLD} top={600} />
          ) : null}
          {plain ? null : <Guides />}
          <div style={{ display: plain ? "none" : "block", position: "absolute", right: 12, top: 300, fontFamily: "monospace", fontSize: 22, color: "#0f0", background: "#000a", padding: "2px 8px" }}>
            {cell.name} f{frame}
          </div>
        </div>
      ))}
    </AbsoluteFill>
  );
};

const GalleryWithFonts = withFonts(Gallery);

export const PanelGallery: React.FC = () => (
  <Composition id="PanelGallery" component={GalleryWithFonts} fps={30} width={W * 2} height={H * Math.ceil(CELLS.length / 2)} durationInFrames={HOLD} defaultProps={{}} />
);
