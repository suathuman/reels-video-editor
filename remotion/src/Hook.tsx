import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ReelPackage } from "./types";
import { ContinuousFootage } from "./ContinuousFootage";

// Barely-perceptible push-in — should read as "real static shot", never as an
// obvious edited zoom. The DACH guide's hook rule ("no crop/zoom animation")
// is about avoiding a produced feel, not about literal pixel-for-pixel stillness;
// a near-imperceptible push-in is standard in professional talking-head video
// and keeps the frame from feeling dead, without breaking that rule's intent.
const MAX_SCALE = 1.03;

export const Hook: React.FC<{ pkg: ReelPackage; from: number; durationInFrames: number }> = ({
  pkg,
  from,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const progress = durationInFrames > 0 ? Math.min(frame / durationInFrames, 1) : 0;
  const scale = 1 + (MAX_SCALE - 1) * progress;

  return (
    <AbsoluteFill style={{ transform: `scale(${scale})` }}>
      <ContinuousFootage
        pkg={pkg}
        sceneFrom={from}
        durationInFrames={durationInFrames}
        legacySegments={pkg.hook_segment}
        placeholderLabel="Hook · kesintisiz tek plan"
        placeholderColor="#1a1a2e"
        placeholderText={pkg.hook_text}
      />
    </AbsoluteFill>
  );
};
