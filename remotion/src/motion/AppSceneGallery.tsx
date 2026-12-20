import { AbsoluteFill, Composition, useCurrentFrame } from "remotion";
import { withFonts } from "../typography";
import { Scene } from "../types";
import { AppScene, CommentField, StudioSteps } from "./AppScenes";
import { applyLook, applySkin } from "./looks";
import { CompactCard, FullInsert } from "./CompactCards";
import { StudioStage } from "./Studio";

// QA sheet (2026-12-17): every working screen, above in the size of layout full, below in split, at the same moment.
// npx remotion still AppSceneGallery out.png --frame=60 --public-dir=$VE_WORK/remotion-public --gl=angle
const base = { layout: "full" as const, start: 0, end: 5 };
const S: Scene[] = [
  { ...base, panel: "claude_window", title: "Claude Code", src: "/public/logos/claude.svg", prompt_text: "Bau mir eine App", status_lines: ["Oberfläche gebaut", "Datenbank angelegt", "App gestartet"] },
  { ...base, panel: "workflow", title: "n8n", src: "/public/logos/n8n.svg", status_lines: ["Thema suchen", "Text schreiben", "Post planen"] },
  { ...base, panel: "chat", title: "Kalte Nachricht", status_lines: ["> Hey, ich habe genau dieses Angebot für dich", "Klingt gut, erzähl mehr!"] },
  { ...base, panel: "file", title: "Skill-Datei", status_lines: ["Erst ein Storyboard", "Dann das Bild", "Dann das Video"] },
  { ...base, panel: "code_scan", title: "Analyserolle", status_lines: ["Schwachstelle", "Fehler im Login", "Offene Daten"] },
  { ...base, panel: "app_build", title: "Wie es sich anfühlt" },
  { ...base, panel: "calendar", title: "Jeden Tag ein Beitrag" },
  { ...base, panel: "ad_post", title: "Meta", src: "/public/logos/meta.svg", status_lines: ["Teste erst deine Botschaft,", "dann zahl für Anzeigen"] },
  { ...base, panel: "people", title: "20 Leute", subtitle: "zuerst anschreiben" },
];
const Gallery: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "#3a3c42" }}>
      {S.map((s, i) => (
        <div key={i}>
          <div style={{ position: "absolute", left: 30 + i * 950, top: 30 }}><AppScene s={s} frame={frame} now={frame} fps={30} w={890} h={1070} /></div>
          <div style={{ position: "absolute", left: 30 + i * 950, top: 1150 }}><AppScene s={s} frame={frame} now={frame} fps={30} w={895} h={466} /></div>
        </div>
      ))}
      <div style={{ position: "absolute", left: 30, top: 1660 }}><AppScene s={S[0]} frame={frame} now={frame} fps={30} w={895} h={294} /></div>
      <div style={{ position: "absolute", left: 980, top: 1720 }}><CommentField word="Flow" frame={frame} fps={30} /></div>
    </AbsoluteFill>
  );
};
export const AppSceneGalleryComposition: React.FC = () => <Composition id="AppSceneGallery" component={withFonts(Gallery)} width={8580} height={1990} fps={30} durationInFrames={150} />;

// The same for the skin "studio": full scenes above, split versions below, then the cards.
const T: Scene[] = [
  { ...base, panel: "trend", title: "CPA fällt", direction: "down", status_lines: ["erst testen", "dann zahlen"] },
  { ...base, panel: "trend", title: "Reichweite steigt", direction: "up" },
  { ...base, panel: "reveal", title: "Drei Schritte", status_lines: ["Thema suchen", "Text schreiben", "Post planen"], line_secs: [0.4, 1.3, 2.6] },
  { ...base, panel: "chat", title: "Kalte Nachricht", status_lines: ["> Hier ist mein Angebot für dich", "Klingt gut, erzähl mehr!"] },
  { ...base, panel: "workflow", title: "n8n", src: "/public/logos/n8n.svg", status_lines: ["Thema suchen", "Text schreiben", "Post planen"] },
  { ...base, panel: "people", title: "20 Leute", subtitle: "vor der Anzeige" },
  { ...base, panel: "claude_window", title: "Claude Code", src: "/public/logos/claude.svg", prompt_text: "Bau mir eine App", status_lines: ["Oberfläche gebaut", "App gestartet"] },
];
const C: Scene[] = [
  { ...base, layout: "card", panel: "brand_card", brand_name: "Meta", subtitle: "Facebook und Instagram", src: "/public/logos/meta.svg" },
  { ...base, layout: "card", panel: "strike_card", brand_name: "Erst Budget", subtitle: "Erst kalt testen", line_secs: [1] },
  { ...base, layout: "card", panel: "label", title: "CPA", subtitle: "Kosten pro Abschluss" },
  { ...base, layout: "card", panel: "stat_counter", title: "19.000 €", subtitle: "Angebot der Agentur" },
  { ...base, layout: "card", panel: "checklist", status_lines: ["Erst testen", "Dann schalten"] },
  { ...base, layout: "card", panel: "reveal", status_lines: ["Thema", "Text", "Post"], line_secs: [0.3, 1, 2.4] },
];
const StudioGallery: React.FC = () => {
  applyLook("cobalt"); applySkin("studio");
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: "#54575F" }}>
      {T.map((s, i) => (
        <div key={i}>
          <div style={{ position: "absolute", left: i * 1090, top: 0, width: 1080, height: 1400, overflow: "hidden" }}><StudioStage frame={frame} /><FullInsert s={s} frame={frame} fps={30} frames={150} captionY={1400} studio /></div>
          <div style={{ position: "absolute", left: i * 1090, top: 1410, width: 1080, height: 768, overflow: "hidden" }}><StudioStage frame={frame} h={768} /><div style={{ position: "absolute", left: 65, top: 240 }}><AppScene s={s} frame={frame} now={frame} fps={30} w={895} h={442} studio /></div></div>
        </div>
      ))}
      <div style={{ position: "absolute", left: 7 * 1090, top: 0, width: 1080, height: 1400, overflow: "hidden" }}><StudioStage frame={frame} /><FullInsert s={{ ...base, panel: "text_mask", title: "TEXT" }} frame={frame} fps={30} frames={150} captionY={1400} studio /></div>
      <div style={{ position: "absolute", left: 7 * 1090, top: 1410, width: 1080, height: 768, overflow: "hidden" }}><StudioStage frame={frame} h={768} /><div style={{ position: "absolute", left: 65, top: 240 }}><StudioSteps s={{ ...base, panel: "workflow", status_lines: ["Nachricht", "Antwort", "Anzeige"] }} frame={frame} now={frame} fps={30} w={895} h={442} studio /></div></div>
      {C.map((s, i) => <CompactCard key={i} s={s} rect={{ x: 30 + i * 1090, y: 2230, w: 895, h: 290 }} frame={frame} now={frame} fps={30} progress={1} skin="studio" />)}
      <div style={{ position: "absolute", left: 6 * 1090, top: 2180, width: 1080, height: 400, overflow: "hidden" }}><StudioStage frame={frame} /><FullInsert s={{ ...base, panel: "stat_counter", title: "19.000 €", subtitle: "wollte die Agentur" }} frame={frame} fps={30} frames={150} captionY={760} studio /></div>
    </AbsoluteFill>
  );
};
export const StudioGalleryComposition: React.FC = () => <Composition id="StudioGallery" component={withFonts(StudioGallery)} width={8720} height={2590} fps={30} durationInFrames={150} />;
