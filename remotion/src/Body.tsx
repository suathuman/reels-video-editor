import { AbsoluteFill, Sequence, interpolate, useCurrentFrame } from "remotion";
import { ReelPackage } from "./types";
import { ContinuousFootage } from "./ContinuousFootage";
import { ProofCutaway } from "./ProofCutaway";
import { FPS } from "./timing";

const DEFAULT_FRACTIONS: Record<number, number[]> = {
  1: [0.4],
  2: [0.3, 0.65],
};

// Calm, barely-there framing drift — NOT a hard jump-cut. The guide only ever asked for
// a "hafif" (slight) framing change; a sharp snap between shots reads as edited and
// pulls attention away from the words on screen, which the user explicitly doesn't want.
const JUMP_CUT_INTERVAL_SEC = 7;
const TRANSITION_SEC = 0.9;

const FRAMING_PRESETS = [
  { scale: 1.0, x: 0, y: 0 },
  { scale: 1.05, x: 0, y: -14 },
  { scale: 1.03, x: 8, y: -6 },
];

const easeInOutCubic = (t: number) => (t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2);

const MicroJumpCutFraming: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const frame = useCurrentFrame();
  const intervalFrames = JUMP_CUT_INTERVAL_SEC * FPS;
  const transitionFrames = TRANSITION_SEC * FPS;

  const shotIndex = Math.floor(frame / intervalFrames);
  const localFrame = frame - shotIndex * intervalFrames;
  const holdUntil = intervalFrames - transitionFrames;

  const current = FRAMING_PRESETS[shotIndex % FRAMING_PRESETS.length];
  const next = FRAMING_PRESETS[(shotIndex + 1) % FRAMING_PRESETS.length];

  // Hold perfectly still for most of the shot, then ease smoothly into the next
  // framing only in the final TRANSITION_SEC — no instant snap.
  const eased =
    localFrame > holdUntil ? easeInOutCubic((localFrame - holdUntil) / transitionFrames) : 0;

  const scale = interpolate(eased, [0, 1], [current.scale, next.scale]);
  const x = interpolate(eased, [0, 1], [current.x, next.x]);
  const y = interpolate(eased, [0, 1], [current.y, next.y]);

  return (
    <AbsoluteFill style={{ transform: `scale(${scale}) translate(${x}px, ${y}px)` }}>
      {children}
    </AbsoluteFill>
  );
};

export const Body: React.FC<{ pkg: ReelPackage; from: number; durationInFrames: number }> = ({
  pkg,
  from,
  durationInFrames,
}) => {
  const cutaways = (pkg.proof_cutaways ?? []).slice(0, 2);
  const fractions = DEFAULT_FRACTIONS[cutaways.length] ?? [];

  return (
    <>
      <MicroJumpCutFraming>
        <ContinuousFootage
          pkg={pkg}
          sceneFrom={from}
          durationInFrames={durationInFrames}
          legacySegments={pkg.body_segments}
          placeholderLabel="Gövde · talking-head omurga"
          placeholderColor="#16213e"
          placeholderText={pkg.full_script.slice(0, 80)}
        />
      </MicroJumpCutFraming>
      {cutaways.map((cutaway, i) => {
        const clampedDurationSec = Math.min(2.5, Math.max(1.5, cutaway.duration_sec));
        const cutawayFrames = Math.round(clampedDurationSec * FPS);
        const fraction = cutaway.at_fraction_of_body ?? fractions[i] ?? 0.5;
        const cutawayFrom = Math.min(
          Math.max(0, Math.round(fraction * durationInFrames)),
          Math.max(0, durationInFrames - cutawayFrames)
        );
        return (
          <Sequence key={i} from={cutawayFrom} durationInFrames={cutawayFrames}>
            <ProofCutaway cutaway={cutaway} />
          </Sequence>
        );
      })}
    </>
  );
};
