import { ReelPackage } from "./types";
import { ContinuousFootage } from "./ContinuousFootage";

export const CTA: React.FC<{ pkg: ReelPackage; from: number; durationInFrames: number }> = ({
  pkg,
  from,
  durationInFrames,
}) => {
  return (
    <ContinuousFootage
      pkg={pkg}
      sceneFrom={from}
      durationInFrames={durationInFrames}
      legacySegments={pkg.cta_segment}
      placeholderLabel="CTA · kesme yok, sabit göz teması"
      placeholderColor="#1a1a2e"
    />
  );
};
