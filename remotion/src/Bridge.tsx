import { ReelPackage } from "./types";
import { ContinuousFootage } from "./ContinuousFootage";

export const Bridge: React.FC<{ pkg: ReelPackage; from: number; durationInFrames: number }> = ({
  pkg,
  from,
  durationInFrames,
}) => {
  return (
    <ContinuousFootage
      pkg={pkg}
      sceneFrom={from}
      durationInFrames={durationInFrames}
      legacySegments={pkg.bridge_segment}
      placeholderLabel="Köprü/Dönüş · en yakın plan"
      placeholderColor="#3d2645"
    />
  );
};
