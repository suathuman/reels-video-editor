import React from "react";
import { withFonts } from "./typography";
import { AbsoluteFill, CalculateMetadataFunction, Composition, OffthreadVideo, Sequence, useCurrentFrame } from "remotion";
import { emphasisScale, emphasisZoomWindows, zoomOrigin } from "./EmphasisZoom";
import { SfxTrack } from "./SfxTrack";
import { ALL_FORMATS, Input, UrlSource } from "mediabunny";
import { ReelPackage } from "./types";
import { FPS } from "./timing";
import { PanelSequencer } from "./PanelSequencer";
import { SeamCaption } from "./SeamCaption";
import { TopCTABar } from "./motion/TopCTABar";
import { BrandBadge } from "./motion/BrandBadge";
import { applyLook, applySkin } from "./motion/looks";
import { HookBand, hookBandDurationFrames } from "./HookBand";
import { MixedReel } from "./MixedReel";
import "./typography"; // registers Inter / Anton / JetBrains Mono @font-face globally
import samplePackage from "../public/sample-package.json";

// Shrunk 48%->36% same day as the objectPosition:0% fix, 2026-07-17 —
// even top-aligned, the bottom region's fixed crop height (52% of source =
// 998px of a 1920px source) was tight enough that the subject's neck/collar
// sat right at the crop's bottom edge on a static frame, and real footage
// has the head moving (leaning in, gesturing) throughout a whole video, not
// holding one static position — a margin that just barely fits one frame
// doesn't survive natural movement across 50+ seconds. User was explicit:
// full face AND full neck must show, always, and offered this exact fix
// ("animasyon kısmının split ekranını biraz küçültebilirsin").
//
// Bumped 36%->40%, 2026-07-18 — objectPosition 0% (top-aligned) meant the
// bottom region showed the RAW source frame from its very top edge, which
// on real footage includes a large stretch of pure ceiling/wall above the
// subject's head before any actual hair appears (measured on
// webseite-19k-agentur's footage: hair-top sits at a very stable ~30% of
// the 1920px source, 154 samples every 0.3s across the whole clip, min
// observed 576px). That empty ceiling was eating into the bottom region for
// no reason AND the fixed-height crop window ended before hands (raised
// during gesturing) ever entered frame (skin-detection sample: hands start
// as high as ~1148px, median ~1439px). Combined fix below (bigger top +
// panned-down objectPosition) both shrinks the dead ceiling space and brings
// hands into frame — see the objectPosition comment below for the paired
// vertical-offset change. Re-verify both constants against fresh source
// footage (frame-by-frame hair-top + hand-top measurement, same method as
// this comment) before reusing on a job with a meaningfully different
// camera distance/framing — these are NOT guaranteed to generalize.
const SEAM_FRACTION = 0.4; // top region 0-40%, talking head 40-100%

const calculateMetadata: CalculateMetadataFunction<ReelPackage> = async ({ props }) => {
  let durationTargetSec = props.duration_target_sec;

  if (props.talking_head_src) {
    try {
      const input = new Input({ formats: ALL_FORMATS, source: new UrlSource(props.talking_head_src) });
      durationTargetSec = await input.computeDuration();
    } catch (e) {
      console.warn(
        `Could not read real duration from talking_head_src (${props.talking_head_src}), ` +
          `falling back to duration_target_sec from the package: ${e}`
      );
    }
  }

  return {
    durationInFrames: Math.round(durationTargetSec * FPS),
    fps: FPS,
    width: 1080,
    height: 1920,
    props: { ...props, duration_target_sec: durationTargetSec },
  };
};

// Talking-head window placement. With `framing.crop` (pipeline/analyze_framing.py, measured on THIS clip:
// whole head always in frame, zoom for wide shots, landscape sources cropped around the face) the video
// is sized so the crop rectangle exactly fills the window. Without it: the legacy constant below, which
// was hand-measured on one creator's DJI framing (see the long comment) and does NOT generalize.
const talkingHeadStyle = (pkg: ReelPackage): React.CSSProperties => {
  const c = pkg.framing?.crop;
  if (!c || !(c.w > 0) || !(c.h > 0)) {
    return { width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 62%" };
  }
  return {
    position: "absolute",
    width: `${100 / c.w}%`,
    height: `${100 / c.h}%`,
    left: `${(-c.x / c.w) * 100}%`,
    top: `${(-c.y / c.h) * 100}%`,
    maxWidth: "none",
    objectFit: "fill",
  };
};

// The split-screen layout the user asked for as a replacement for the
// overlay-card approach: top region (0-48%) is a continuously-filled content
// panel (PanelSequencer, P1-P6), bottom region (48-100%) is the talking head,
// caption sits on the seam (SeamCaption, hard-swap per ANIMATION-SYSTEM.md's
// M1). See CLAUDE.md's "Split-screen layout" section for the full spec.
export const SplitScreenReelComposition: React.FC<ReelPackage> = (pkg) => {
  applyLook(pkg.look);
  applySkin(pkg.stage?.skin);
  // plans with layouts (pipeline/scenes.py) are a different composition; everything below stays the old split screen
  if (pkg.scenes?.length && pkg.stage) return <MixedReel {...pkg} />;
  return <ClassicSplit {...pkg} />;
};

const ClassicSplit: React.FC<ReelPackage> = (pkg) => {
  const frame = useCurrentFrame();
  const zoomWindows = React.useMemo(() => emphasisZoomWindows(pkg), [pkg]);
  const zoom = emphasisScale(frame, FPS, zoomWindows);
  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: `${SEAM_FRACTION * 100}%`, overflow: "hidden" }}>
        <PanelSequencer pkg={pkg} panel0RevealFrame={bandText(pkg) ? hookBandDurationFrames(bandText(pkg)!, FPS) - 4 : 0} ctaFromFrame={ctaFrom(pkg)} />
      </div>

      <div style={{ position: "absolute", top: `${SEAM_FRACTION * 100}%`, left: 0, right: 0, bottom: 0, overflow: "hidden" }}>
        {pkg.talking_head_src ? (
          <div style={{ position: "absolute", inset: 0, transform: `scale(${zoom})`, transformOrigin: zoomOrigin(pkg) }}>
          <OffthreadVideo
            src={pkg.talking_head_src}
            // objectPosition vertical anchor: was top-aligned (0%) as of
            // 2026-07-17, after two earlier attempts at a fixed Y>0% clipped
            // the subject's hair for that footage's framing. HEAD-SAFETY
            // still outranks anything else whenever the two conflict — this
            // new value is not a return to blindly assuming a margin, it's
            // measured.
            //
            // Bumped 0%->62%, 2026-07-18, after the user flagged excess dead
            // ceiling space above the head AND hands being cropped out of
            // frame during gesturing. Measured directly against THIS job's
            // actual rendered clean.mp4 (not eyeballed): a frame-by-frame
            // hair-top scan (dark-pixel band detection, center columns,
            // sampled every 0.3s across the whole clip) found hair-top is
            // extremely stable at ~30% of the 1920px source, worst case
            // (highest/least-margin frame) at 576px. A parallel skin-tone
            // scan in the left/right thirds (below y=750, avoiding the face)
            // found raised hands enter frame as high as y=1148px, median
            // ~1439px. With SEAM_FRACTION=0.40 the bottom window is 1152px
            // tall (in source pixels, since source width already equals
            // target width so cover-scale is 1x); objectPosition "center 62%"
            // places that window at source Y=[476, 1628] — ~100px safety
            // margin below the worst-case hair-top (576) and comfortably
            // past the hand-top range (covers even the 1148px outlier).
            // Formula: offset = (sourceHeight - windowHeight) * (Y%/100).
            // This is a measured value for THIS footage's camera distance/
            // framing, same as the 0% value it replaces — re-run the same
            // frame-by-frame hair-top + hand-top scan before reusing on a
            // job whose raw framing looks meaningfully different, don't
            // assume it generalizes.
            style={talkingHeadStyle(pkg)}
          />
          </div>
        ) : null}
      </div>

      <SeamCaption pkg={pkg} seamFraction={SEAM_FRACTION} hideBeforeSec={hookDuplicateUntilSec(pkg)} />
      <SfxTrack pkg={pkg} />

      {bandText(pkg) ? <HookBand text={bandText(pkg)!} seamFraction={SEAM_FRACTION} /> : null}

      {pkg.cta_text ? (() => {
        // 2026-12-13: CTA appears when the CTA sentence is actually SPOKEN (start of the last
        // sentence in word_timings), not at a blind 90% of the duration. Fallback: last 10%.
        const total = Math.round(pkg.duration_target_sec * FPS);
        const from = ctaFrom(pkg)!;
        return (
          <Sequence from={from} durationInFrames={total - from}>
            <TopCTABar text={pkg.cta_text!} durationInFrames={total - from} top={600} />
          </Sequence>
        );
      })() : null}
      {pkg.brand_badge_initial ? <BrandBadge initial={pkg.brand_badge_initial} /> : null}
    </AbsoluteFill>
  );
};

// If the hook band repeats what is being SAID during it (hook_text defaults to the first spoken
// sentence), showing the seam caption too would print the same words twice. Hide captions while the
// band is up in that case; a hook band with DIFFERENT text keeps captions running underneath.
export const HOOK_TEXT_BAND_MAX_CHARS = 48;
export const bandText = (pkg: ReelPackage): string | null => {
  if (pkg.hook_band === false) return null;
  if (pkg.hook_band_text?.trim()) return pkg.hook_band_text.trim();
  const h = pkg.hook_text?.trim();
  return h && h.length <= HOOK_TEXT_BAND_MAX_CHARS ? h : null;
};

export const hookDuplicateUntilSec = (pkg: ReelPackage): number => {
  const text = bandText(pkg);
  if (!text) return 0;
  const bandSec = hookBandDurationFrames(text, FPS) / FPS;
  const norm = (x: string) => x.toLowerCase().replace(/[^a-zäöüß0-9 ]/g, "").split(/\s+/).filter(Boolean);
  const hook = new Set(norm(text));
  const spoken = (pkg.word_timings ?? []).filter((w) => w.start_sec < bandSec).flatMap((w) => norm(w.word));
  if (!spoken.length || !hook.size) return 0;
  const overlap = spoken.filter((x) => hook.has(x)).length / spoken.length;
  return overlap >= 0.6 ? bandSec : 0;
};

// CTA timing from what is actually said: the LAST sentence containing the CTA keyword (the quoted word
// in cta_text, e.g. "HOOK") or a CTA verb (Kommentar/schreib/kommentier/folg). Measured on the 10 real
// jobs, "just the last sentence" was wrong in 3 of 10 (e.g. "Das entscheidet über alles").
// Always on screen >= 3s (CTA_MIN_SEC); falls back to the last 4s.
// frame the CTA bar appears (same value drives the bar and the panels' band shrink); null = no CTA
const ctaFrom = (pkg: ReelPackage): number | null => {
  if (!pkg.cta_text) return null;
  const total = Math.round(pkg.duration_target_sec * FPS);
  return Math.min(ctaStartFrame(pkg) ?? Math.round(0.9 * total), total - FPS);
};

const CTA_MIN_SEC = 3;
const ctaStartFrame = (pkg: ReelPackage): number | null => {
  const w = pkg.word_timings ?? [];
  if (w.length < 2) return null;
  const clean = (x: string) => x.toLowerCase().replace(/[^a-zäöüß0-9]/g, "");
  const kw = (pkg.cta_text ?? "").match(/["„“”']([^"„“”']+)["„“”']/)?.[1];
  const isCta = (x: string) =>
    (kw && clean(x) === clean(kw)) ||
    /^(kommentare?n?|kommentier(e|t)?|schreib(t)?|folg(e|t)?)$/.test(clean(x)); // not "schreibst" (body text)
  const end = w[w.length - 1].end_sec;
  let hit = -1;
  for (let i = w.length - 1; i >= 0 && hit < 0 && w[i].start_sec > end * 0.65; i--) if (isCta(w[i].word)) hit = i;
  let startSec = end - 4;
  if (hit >= 0) {
    let i = hit;
    while (i > 0 && !/[.!?]$/.test(w[i - 1].word)) i--;
    startSec = w[i].start_sec;
  }
  return Math.round(Math.min(startSec, end - CTA_MIN_SEC) * FPS);
};

const SplitScreenReelCompositionWithFonts = withFonts(SplitScreenReelComposition);

export const SplitScreenReel: React.FC = () => {
  return (
    <Composition
      id="SplitScreenReel"
      component={SplitScreenReelCompositionWithFonts}
      fps={FPS}
      width={1080}
      height={1920}
      durationInFrames={FPS * 30}
      calculateMetadata={calculateMetadata}
      defaultProps={samplePackage as ReelPackage}
    />
  );
};
