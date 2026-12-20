import { withFonts } from "./typography";
import { AbsoluteFill, CalculateMetadataFunction, Composition, Sequence } from "remotion";
import { ALL_FORMATS, Input, UrlSource } from "mediabunny";
import { ReelPackage } from "./types";
import { computeSceneFrames, FPS } from "./timing";
import { Hook } from "./Hook";
import { Body } from "./Body";
import { Bridge } from "./Bridge";
import { CTA } from "./CTA";
import { CaptionTrack } from "./CaptionTrack";
import { WordCaptions } from "./WordCaptions";
import { BrandMark } from "./BrandMark";
import { ListChip } from "./ListChip";
import { TopInsetPanel } from "./TopInsetPanel";
import { StatusBadge } from "./StatusBadge";
import { IconBeats } from "./IconBeats";
import { MediaBeats } from "./MediaBeats";
import { ConceptBeats } from "./ConceptBeats";
import { TopCTABar } from "./motion/TopCTABar";
import { BrandBadge } from "./motion/BrandBadge";
import samplePackage from "../public/sample-package.json";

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

  const { totalFrames } = computeSceneFrames(durationTargetSec);
  return {
    durationInFrames: totalFrames,
    fps: FPS,
    width: 1080,
    height: 1920,
    props: { ...props, duration_target_sec: durationTargetSec },
  };
};

export const DachReelComposition: React.FC<ReelPackage> = (pkg) => {
  const scenes = computeSceneFrames(pkg.duration_target_sec);

  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      <Sequence from={scenes.hook.from} durationInFrames={scenes.hook.durationInFrames}>
        <Hook pkg={pkg} from={scenes.hook.from} durationInFrames={scenes.hook.durationInFrames} />
      </Sequence>
      <Sequence from={scenes.body.from} durationInFrames={scenes.body.durationInFrames}>
        <Body pkg={pkg} from={scenes.body.from} durationInFrames={scenes.body.durationInFrames} />
      </Sequence>
      <Sequence from={scenes.bridge.from} durationInFrames={scenes.bridge.durationInFrames}>
        <Bridge pkg={pkg} from={scenes.bridge.from} durationInFrames={scenes.bridge.durationInFrames} />
      </Sequence>
      <Sequence from={scenes.cta.from} durationInFrames={scenes.cta.durationInFrames}>
        <CTA pkg={pkg} from={scenes.cta.from} durationInFrames={scenes.cta.durationInFrames} />
      </Sequence>
      {pkg.cta_text ? (
        <Sequence from={scenes.cta.from} durationInFrames={scenes.cta.durationInFrames}>
          <TopCTABar text={pkg.cta_text} durationInFrames={scenes.cta.durationInFrames} />
        </Sequence>
      ) : null}

      <Sequence from={0} durationInFrames={FPS}>
        <BrandMark src={pkg.brand_mark_src} />
      </Sequence>
      <Sequence from={scenes.cta.from} durationInFrames={scenes.cta.durationInFrames}>
        <BrandMark src={pkg.brand_mark_src} />
      </Sequence>

      {(pkg.top_inset_panels ?? []).map((panel, i) => (
        <Sequence
          key={i}
          from={Math.round(panel.start_sec * FPS)}
          durationInFrames={Math.round(panel.duration_sec * FPS)}
        >
          <TopInsetPanel panel={panel} />
        </Sequence>
      ))}
      {(pkg.status_badges ?? []).map((badge, i) => (
        <StatusBadge key={i} badge={badge} sceneFrom={0} />
      ))}

      <ListChip pkg={pkg} />
      <IconBeats pkg={pkg} />
      <MediaBeats pkg={pkg} />
      <ConceptBeats pkg={pkg} />
      {pkg.word_timings && pkg.word_timings.length > 0 ? (
        <WordCaptions pkg={pkg} />
      ) : (
        <CaptionTrack pkg={pkg} totalFrames={scenes.totalFrames} />
      )}

      {pkg.brand_badge_initial ? <BrandBadge initial={pkg.brand_badge_initial} /> : null}
    </AbsoluteFill>
  );
};

const DachReelCompositionWithFonts = withFonts(DachReelComposition);

export const DachReel: React.FC = () => {
  return (
    <Composition
      id="DachReel"
      component={DachReelCompositionWithFonts}
      fps={FPS}
      width={1080}
      height={1920}
      durationInFrames={FPS * 30}
      calculateMetadata={calculateMetadata}
      defaultProps={samplePackage as ReelPackage}
    />
  );
};
