import React from "react";
import { AbsoluteFill, Easing, interpolate, OffthreadVideo, Sequence, useCurrentFrame, useVideoConfig } from "remotion";
import { emphasisScale, emphasisZoomWindows } from "./EmphasisZoom";
import { HookBand, hookBandDurationFrames } from "./HookBand";
import { contentOf, enterStyle, exitStyle, PANEL_COMPONENTS, TRANSITION_FRAMES, transitionsFor } from "./PanelSequencer";
import { SeamCaption } from "./SeamCaption";
import { MixedSfx } from "./SfxTrack";
import { bandText, hookDuplicateUntilSec } from "./SplitScreenReel";
import { FPS } from "./timing";
import { PanelBeat, ReelPackage, Scene, Stage } from "./types";
import { PanelType } from "./motion/panels/types";
import { CompactCard, FullInsert, isSite, SideColumn } from "./motion/CompactCards";
import { AppScene, CommentField, isApp } from "./motion/AppScenes";
import { TopCTABar } from "./motion/TopCTABar";
import { StudioStage } from "./motion/Studio";
import { StudioSteps } from "./motion/AppScenes";
import { BrandBadge } from "./motion/BrandBadge";
import { MEASURED_EXIT_FRAMES, measuredEnter, measuredExit } from "./motion/animations";
import { CtaFromContext, ForegroundRevealContext, PANEL_ROOT, PANEL_SAFE, PANEL_SAFE_H, PANEL_SAFE_W, themeOf } from "./motion/panels/panelKit";

// Mixed edit (2026-12-16, owner: "the animation must not cover half the screen from start to end"). The speaker is ONE video
// layer that moves between the layouts; graphics come and go around it. Every time, place and size comes from
// pipeline/scenes.py, so the checks look at exactly what is rendered here.
const W = 1080;
const H = 1920;
const SEAM = 768;
/** Frames the speaker needs from one layout to the next, frames a card needs, strength of the emphasis zoom. */
const PACE = { calm: { move: 17, card: 12, zoom: 0.7 }, normal: { move: 13, card: 9, zoom: 1 }, fast: { move: 9, card: 6, zoom: 1.3 } };
const EDGE = 30; // air between the speaker's window and the edge of the screen (layout side)
const SIDE_COL = 450;

/** Where the speaker's video lies, and the window it is seen through. */
type Geo = { x: number; y: number; w: number; h: number; l: number; t: number; r: number; b: number; radius: number };

/** The shot the camera is on at a moment, and since when. */
const shotAt = (stage: Stage, sec: number) => {
  const all = stage.shots ?? [];
  let k = 0;
  while (k + 1 < all.length && all[k + 1].t <= sec + 1e-3) k++;
  return all[k];
};
const geoOf = (s: Scene, pkg: ReelPackage, stage: Stage, sec: number): Geo => {
  const shot = s.layout === "side" ? undefined : shotAt(stage, sec);
  const c = (shot && stage.frames?.[shot.size]) || stage.crop;
  const full = { w: W / c.w, h: H / c.h };
  const solo: Geo = { ...full, x: -c.x * full.w, y: -c.y * full.h, l: 0, t: 0, r: W, b: H, radius: 0 };
  if (s.layout === "split") {
    const k = pkg.framing?.crop;
    if (!k) return { ...solo, y: solo.y + 300, t: SEAM };
    const w = W / k.w;
    const h = (H - SEAM) / k.h;
    return { w, h, x: -k.x * w, y: SEAM - k.y * h, l: 0, t: SEAM, r: W, b: H, radius: 0 };
  }
  if (s.layout === "side") {
    const k = stage.side_scale ?? 1;
    const h = H * k;
    const edge = k < 1 ? EDGE : 0;
    const l = s.slot === "right" ? edge : SIDE_COL;
    const r = s.slot === "right" ? W - SIDE_COL : W - edge;
    const t = (H - h) * 0.4;
    const cx = ((stage.face.x0 + stage.face.x1) / 2) * k;
    const shift = Math.min(l, Math.max(r - W * k, (l + r) / 2 - cx)); // the face in the middle, no empty edge
    return { w: full.w * k, h: full.h * k, x: solo.x * k + shift, y: solo.y * k + t, l, t, r, b: t + h, radius: k < 1 ? 46 : 0 };
  }
  return solo;
};
const plain = (t: string) => t.toLowerCase().replace(/[^\p{L}\p{N} ]+/gu, "").trim();
/** A picture or clip hides the speaker; a number or a single word keeps them in sight, dark and out of focus (on a plain colour it looked empty). */
const veiled = (s?: Scene) => s?.layout === "full" && (s.panel === "stat_counter" || s.panel === "text_mask" || isApp(s.panel) || isSite(s.src));
/** A website gets a tall window; the face is out of sight there, so the caption may go lower. */
const siteScene = (s?: Scene) => s?.layout === "full" && (isApp(s.panel) || isSite(s.src));
const SITE_CAPTION = 1400;
const covers = (s?: Scene) => s?.layout === "full" && !veiled(s);
const MOOD = { clean: undefined, cinema: "contrast(1.14) saturate(0.8) brightness(0.86) sepia(0.1)", drive: "contrast(1.17) saturate(1.12) brightness(0.97)" };
const mix = (a: Geo, b: Geo, p: number): Geo =>
  Object.fromEntries(Object.keys(a).map((k) => [k, a[k as keyof Geo] + (b[k as keyof Geo] - a[k as keyof Geo]) * p])) as Geo;

const SplitPanel: React.FC<{ s: Scene; first: boolean; dir: 1 | -1; dark: boolean; studio?: boolean }> = ({ s, first, dir, dark, studio }) => {
  const now = useCurrentFrame();
  const { fps } = useVideoConfig();
  const from = Math.round(s.start * fps);
  const steps = studio && s.panel === "flow"; // the stations of a flow stand on glass there
  if (isApp(s.panel) || steps) return (
    <div style={{ ...PANEL_ROOT, background: themeOf(dark).bg }}>
      {studio ? <StudioStage frame={now} h={768} /> : null}
      <div style={{ position: "absolute", left: PANEL_SAFE.left, top: PANEL_SAFE.top - 8 }}>{steps ? <StudioSteps s={s} frame={now - from} now={now} fps={fps} w={PANEL_SAFE_W} h={PANEL_SAFE_H - 30} studio /> : <AppScene s={s} frame={now - from} now={now} fps={fps} w={PANEL_SAFE_W} h={PANEL_SAFE_H - (studio ? 30 : 6)} studio={studio} />}</div>
    </div>
  );
  const C = PANEL_COMPONENTS[s.panel as PanelType];
  return <C frame={now - from} fps={fps} durationInFrames={Math.max(1, Math.round(s.end * fps) - from)} zoomDirection={dir} content={contentOf({ ...s, dark: s.dark || dark } as Omit<PanelBeat, "word" | "panel">)} skipEntranceStagger={first} />;
};

export const MixedReel: React.FC<ReelPackage> = (pkg) => {
  const frame = useCurrentFrame();
  const { durationInFrames: total } = useVideoConfig();
  const scenes = pkg.scenes!;
  const stage = pkg.stage!;
  const { move: MOVE, card: CARD_IN, zoom: ZOOM } = PACE[stage.pace ?? "normal"];
  const skin = stage.skin ?? "paper";
  const studio = skin === "studio";
  const dark = skin !== "paper"; // a white panel between free-standing text and a dark room was glaring (2026-12-17)
  const from = scenes.map((s) => Math.round(s.start * FPS));
  const end = (n: number) => from[n + 1] ?? total;
  let i = 0;
  while (i + 1 < scenes.length && frame >= from[i + 1]) i++;
  const s = scenes[i];
  const local = frame - from[i];
  const prev = scenes[i - 1];
  const next = scenes[i + 1];

  // the speaker; pictures over the whole screen come and go as a straight cut (a dissolve laid a ghost over the face)
  const geos = scenes.map((x, n) => geoOf(x, pkg, stage, n === i ? frame / FPS : (end(n) - 1) / FPS)); // others: as they end
  let g = geos[i];
  if (prev && !covers(s) && !covers(prev) && local < MOVE) g = mix(geos[i - 1], geos[i], measuredEnter(local, 0, MOVE));
  // one emphasis zoom per video, at its peak; never one per keyword
  const zoomWindows = React.useMemo(() => emphasisZoomWindows(pkg).filter((z) => stage.peak_sec !== undefined && z.start <= stage.peak_sec + 1.5 && z.end >= stage.peak_sec - 0.5).slice(0, 1), [pkg, stage]);
  // the emphasis zoom belongs to solo and split; it fades with the layout change instead of snapping back in one frame
  const zoomOn = (x?: Scene) => (x?.layout === "solo" || x?.layout === "split" ? 1 : 0);
  const zoomShare = prev ? zoomOn(prev) + (zoomOn(s) - zoomOn(prev)) * measuredEnter(local, 0, MOVE) : zoomOn(s);
  // owner 2026-12-17: "far too much zooming in and out". The camera stands still; only the cinema mood keeps its slow push.
  const driftAt = (n: number, f: number) => {
    const shot = shotAt(stage, f / FPS);
    if (!shot || stage.mood !== "cinema" || scenes[n].layout === "split" || scenes[n].layout === "side") return 1;
    return 1 + Math.min(0.04, 0.006 * Math.max(0, f / FPS - shot.t));
  };
  let drift = driftAt(i, frame);
  if (prev && !covers(s) && !covers(prev) && local < MOVE) drift = driftAt(i - 1, from[i] - 1) + (drift - driftAt(i - 1, from[i] - 1)) * measuredEnter(local, 0, MOVE);
  // the opening is a move, not a still: the camera lands on the speaker in about a second
  const landing = !stage.shots || s.layout !== "solo" || i !== 0 ? 1
    : stage.person ? 1   // a slow push here snapped back when the hook text left (2026-12-17); the owner wants a still camera
    : 1 + 0.05 * (1 - interpolate(frame, [0, 34], [0, 1], { extrapolateRight: "clamp", easing: Easing.bezier(0.3, 0.1, 0.2, 1) }));
  // drive: every new shot hits with a short snap
  const lastShot = shotAt(stage, frame / FPS);
  const sinceShot = lastShot ? frame - Math.round(lastShot.t * FPS) : 99;
  const snap = stage.mood === "drive" && s.layout === "solo" && frame > 30 && sinceShot < 7 ? 1 + 0.02 * (1 - measuredEnter(sinceShot, 0, 7)) : 1;
  const wanted = snap * landing * drift * (1 + (emphasisScale(frame, FPS, zoomWindows) - 1) * ZOOM * zoomShare);
  const veil = veiled(s) ? (i === 0 ? 1 : measuredEnter(local, 0, studio ? 11 : 8)) : veiled(prev) ? 1 - measuredEnter(local, 0, studio ? 12 : 7) : 0;
  // studio: the graphic leaves towards the viewer, out of focus, and the speaker is behind it
  const LEAVE = 9;
  const out = interpolate(local, [0, LEAVE], [0, 1], { extrapolateRight: "clamp", easing: Easing.bezier(0.45, 0, 0.75, 0.6) });
  const stageOn = (x?: Scene) => veiled(x) && !isSite(x?.src);
  const eye = { x: g.x + (pkg.framing?.face?.cx ?? 0.5) * g.w, y: g.y + (pkg.framing?.face?.eye_y ?? 0.3) * g.h };

  // whatever the moves add up to: the top of the hair (measured, highest point of the whole clip) never leaves the picture
  const hair = g.y + (stage.crop.y + (stage.face.y0 / H) * stage.crop.h) * g.h;
  const zoom = !stage.shots || s.layout === "split" ? wanted : Math.max(1, Math.min(wanted, (eye.y - g.t - 14) / Math.max(1, eye.y - hair)));

  // the split panel slides in and out with the speaker's upper edge
  const shown = s.layout === "split" ? i : prev?.layout === "split" && !covers(s) && local < MOVE ? i - 1 : -1;
  // its own way in and out: tied to the speaker's window it stayed half in the picture when that window did not go to the top (side)
  const panelIn = s.layout !== "split" ? 1 - measuredEnter(local, 0, MOVE) : prev && prev.layout !== "split" && !covers(prev) && local < MOVE ? measuredEnter(local, 0, MOVE) : 1;
  const kinds = React.useMemo(() => transitionsFor(scenes.map((x) => (x.panel ?? "brand_card") as PanelType), pkg.transition_style), [scenes, pkg.transition_style]);
  const switching = s.layout === "split" && prev?.layout === "split" && local < TRANSITION_FRAMES[kinds[i]];
  const side = s.layout === "side" ? i : prev?.layout === "side" && local < MOVE && !covers(s) ? i - 1 : -1;

  const band = bandText(pkg);
  const bandEnd = band ? Math.min(hookBandDurationFrames(band, FPS), next ? from[1] : total) : 0;
  const cta = pkg.cta_text && stage.cta_start !== null ? Math.min(Math.round(stage.cta_start * FPS), total - FPS) : null;

  // captions and the CTA bar follow the layout
  const sceneAt = (sec: number) => scenes.reduce((k, x, n) => (sec >= x.start ? n : k), 0);
  // while the speaker slides up or down for a split, the caption rides along (on the seam / on the chest): at its final place it lay on the face
  const sliding = prev && !covers(s) && !covers(prev) && local < MOVE && (s.layout === "split") !== (prev.layout === "split");
  const chest = (stage.caption_y / H + stage.crop.y / stage.crop.h) * stage.crop.h; // the same point of the source picture
  const captionTop = (sec: number) => {
    const n = sceneAt(sec);
    if (sliding && n === i) return s.layout === "split" ? g.t : Math.max(stage.caption_y, g.y + chest * g.h);
    // a big graphic is leaving: the caption stays below it until it is almost gone, then settles (it was unreadable on top of it)
    if (n === i && siteScene(prev) && !siteScene(s) && s.layout !== "split" && local < 15) return SITE_CAPTION + (stage.caption_y - SITE_CAPTION) * measuredEnter(local, 5, 9);
    return scenes[n].layout === "split" ? SEAM : siteScene(scenes[n]) ? SITE_CAPTION : stage.caption_y;
  };
  const captionBox = (sec: number) => {
    const n = sceneAt(sec);
    return scenes[n].layout === "side" ? { l: geos[n].l, r: geos[n].r } : null;
  };
  // a huge word on the screen is its own caption
  const captionSkip = (words: string[], sec: number) => {
    const x = scenes[sceneAt(sec)];
    if (x.layout !== "full" || x.panel !== "text_mask") return false;
    const shown = plain(`${x.title ?? ""} ${x.subtitle ?? ""}`).split(" ");
    return words.every((w) => shown.includes(plain(w)));
  };
  const word = pkg.cta_text?.match(/[„"“]([^„"“”]+)[“”"]/)?.[1]; // the comment that is asked for is typed under the bar
  const low = word ? stage.text.y + Math.max(0, (stage.text.h - 212) / 2) : stage.text.y + stage.text.h * 0.3;
  const barTop = (n: number) => (scenes[n].layout === "split" ? 600 : low);
  const ctaTop = prev ? barTop(i - 1) + (barTop(i) - barTop(i - 1)) * measuredEnter(local, 0, MOVE) : barTop(i);

  const fullLayer = (n: number, f: number) => <FullInsert s={scenes[n]} frame={f} fps={FPS} frames={end(n) - from[n]} captionY={siteScene(scenes[n]) ? SITE_CAPTION : stage.caption_y} studio={studio} />;
  const cardIn = (n: number) => Math.min(measuredEnter(frame - from[n], 2, CARD_IN), n + 1 < scenes.length ? measuredExit(frame - from[n], end(n) - from[n], MEASURED_EXIT_FRAMES) : 1);

  // depth: text behind the head. Only for a layer that covers the whole band and a first scene with the speaker in the full picture
  const behind = !!(stage.person && band && scenes[0].layout === "solo" && bandEnd <= from[1]);
  const hook = band ? <HookBand text={band} seamFraction={SEAM / H} place={scenes[0].layout === "split" ? undefined : stage.text} endFrame={bandEnd} behind={behind} studio={studio} /> : null;
  // studio: the room behind the hook text gets dark, the speaker (own layer) stays lit in front of it; below the caption the picture darkens for good
  const splitShare = (x?: Scene) => (x?.layout === "split" ? 1 : 0);
  const inSplit = prev ? splitShare(prev) + (splitShare(s) - splitShare(prev)) * measuredEnter(local, 0, MOVE) : splitShare(s);
  const shadeAt = stage.caption_y - 190 + (1300 - stage.caption_y + 190) * inSplit;
  const dim = studio && band && scenes[0].layout === "solo" ? 1 - measuredEnter(frame, bandEnd - 4, 14) : 0;
  const speaker = (src: string, transparent = false) => (
    <div style={{ position: "absolute", left: g.l, top: g.t, width: g.r - g.l, height: g.b - g.t, overflow: "hidden", borderRadius: g.radius }}>
      <div style={{ position: "absolute", left: -g.l, top: -g.t, width: W, height: H, transform: `scale(${zoom * (1 + 0.07 * veil)})`, transformOrigin: veil > 0.01 ? "50% 50%" : `${eye.x}px ${eye.y}px`, filter: veil > 0.01 ? `blur(${(veil * 16).toFixed(1)}px) brightness(${(1 - 0.62 * veil).toFixed(3)})` : MOOD[stage.mood ?? "clean"] }}>
        <OffthreadVideo src={src} transparent={transparent} muted={transparent} style={{ position: "absolute", left: g.x, top: g.y, width: g.w, height: g.h, maxWidth: "none", objectFit: "fill" }} />
      </div>
    </div>
  );

  return (
    <AbsoluteFill style={{ background: side >= 0 ? themeOf(scenes[side].dark || dark).bg : "black" }}>
      {side >= 0 ? (
        <div style={{ opacity: side === i ? 1 : 1 - measuredEnter(local, 0, 5) }}>
          <SideColumn s={{ ...scenes[side], dark: scenes[side].dark || dark }} rect={scenes[side].rect!} frame={frame - from[side] + (covers(scenes[side - 1]) ? 8 : 0) /* after a straight cut the column is already there */} now={frame} fps={FPS} />
        </div>
      ) : null}

      {pkg.talking_head_src ? speaker(pkg.talking_head_src) : null}
      {studio && !covers(s) && s.layout !== "side" ? <div style={{ position: "absolute", inset: 0, pointerEvents: "none", background: `linear-gradient(180deg, transparent ${(shadeAt / H) * 100}%, rgba(6,7,10,0.5) ${((shadeAt + 200) / H) * 100}%, rgba(6,7,10,0.74) 100%)` }} /> : null}
      {studio && inSplit > 0.01 && !covers(s) ? <div style={{ position: "absolute", left: 0, right: 0, top: g.t - 1, height: 130, opacity: inSplit, background: "linear-gradient(180deg, #08090B, rgba(8,9,11,0.82) 36%, rgba(8,9,11,0))" }} /> : null}
      {dim > 0.01 ? <div style={{ position: "absolute", inset: 0, pointerEvents: "none", opacity: dim, background: behind ? "linear-gradient(180deg, rgba(6,7,10,0.8), rgba(6,7,10,0.66) 45%, rgba(6,7,10,0.1) 72%)" : "linear-gradient(180deg, rgba(6,7,10,0.72), rgba(6,7,10,0) 34%)" }} /> : null}
      {behind ? hook : null}
      {behind && frame < bandEnd ? speaker(stage.person!, true) : null}

      {stage.mood && stage.mood !== "clean" && !covers(s) ? <div style={{ position: "absolute", inset: 0, pointerEvents: "none", background: stage.mood === "cinema" ? "radial-gradient(80% 52% at 52% 40%, transparent 48%, rgba(5,9,18,0.55) 100%), linear-gradient(180deg, rgba(5,9,18,0.45) 0%, transparent 14%, transparent 74%, rgba(5,9,18,0.45) 100%)" : "radial-gradient(105% 70% at 50% 42%, transparent 62%, rgba(0,0,0,0.42) 100%)" }} /> : null}

      {shown >= 0 ? (
        <div style={{ position: "absolute", left: 0, top: SEAM * (panelIn - 1), width: W, height: SEAM, overflow: "hidden" }}>
          <CtaFromContext.Provider value={cta}>
            <ForegroundRevealContext.Provider value={shown === 0 && band ? bandEnd + 1 : 0} /* after the hook text is gone, never through it */>
              {switching ? (
                <div style={{ position: "absolute", inset: 0, ...exitStyle(kinds[i], local) }}>
                  <SplitPanel s={scenes[i - 1]} first={i === 1} dir={i % 2 ? 1 : -1} dark={dark} studio={studio} />
                </div>
              ) : null}
              <div style={{ position: "absolute", inset: 0, ...(switching ? enterStyle(kinds[i], local) : {}) }}>
                <SplitPanel s={scenes[shown]} first={shown === 0} dir={shown % 2 ? -1 : 1} dark={dark} studio={studio} />
              </div>
            </ForegroundRevealContext.Provider>
          </CtaFromContext.Provider>
        </div>
      ) : null}

      {s.layout === "card" && s.rect ? <CompactCard s={s} skin={skin} rect={s.rect} frame={local} now={frame} fps={FPS} progress={cardIn(i)} /> : null}

      {studio && veil > 0.01 && (stageOn(s) || stageOn(prev)) ? <div style={{ position: "absolute", inset: 0, opacity: veil }}><StudioStage frame={frame} /></div> : null}
      {s.layout === "full" ? (
        <div style={{ position: "absolute", inset: 0, opacity: covers(s) || i === 0 ? 1 : studio ? Math.min(1, veil * 2) : veil, transform: i === 0 || (studio && !covers(s)) ? undefined : `scale(${1.1 - 0.1 * measuredEnter(local, 0, 12)})` }}>{fullLayer(i, local)}</div>
      ) : null}
      {studio && veiled(prev) && local < LEAVE ? <div style={{ position: "absolute", inset: 0, opacity: 1 - out, filter: `blur(${(out * 22).toFixed(1)}px)`, transform: `scale(${(1 + 0.24 * out).toFixed(4)})` }}>{fullLayer(i - 1, frame - from[i - 1])}</div> : null}
      {!studio && veiled(prev) && local < 5 ? <div style={{ position: "absolute", inset: 0, opacity: 1 - (local + 1) / 6 }}>{fullLayer(i - 1, frame - from[i - 1])}</div> : null}

      <SeamCaption pkg={pkg} seamFraction={SEAM / H} hideBeforeSec={band ? Math.min(hookDuplicateUntilSec(pkg), bandEnd / FPS) : 0} topAt={captionTop} boxAt={captionBox} skip={captionSkip} onPicture={(sec) => covers(scenes[sceneAt(sec)])} breaks={scenes.slice(1).map((x) => x.start)} />
      <MixedSfx pkg={pkg} />
      {behind ? null : hook}
      {cta !== null ? (
        <Sequence from={cta} durationInFrames={total - cta}>
          <TopCTABar text={pkg.cta_text!} durationInFrames={total - cta} top={ctaTop} dark={dark || stage.mood === "cinema"} />
          {word && s.layout !== "split" ? <div style={{ position: "absolute", top: ctaTop + 116, left: 0, width: W, display: "flex", justifyContent: "center" }}><CommentField word={word} frame={frame - cta} fps={FPS} /></div> : null}
        </Sequence>
      ) : null}
      {pkg.brand_badge_initial ? <BrandBadge initial={pkg.brand_badge_initial} /> : null}
    </AbsoluteFill>
  );
};
