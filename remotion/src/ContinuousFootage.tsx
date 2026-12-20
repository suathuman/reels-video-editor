import { OffthreadVideo } from "remotion";
import { ReelPackage, VideoSegment } from "./types";
import { SegmentedFootage } from "./SegmentedFootage";
import { Placeholder } from "./Placeholder";

export const ContinuousFootage: React.FC<{
  pkg: ReelPackage;
  sceneFrom: number;
  durationInFrames: number;
  legacySegments?: VideoSegment | VideoSegment[];
  placeholderLabel: string;
  placeholderColor: string;
  placeholderText?: string;
}> = ({ pkg, sceneFrom, durationInFrames, legacySegments, placeholderLabel, placeholderColor, placeholderText }) => {
  if (pkg.talking_head_src) {
    return <OffthreadVideo src={pkg.talking_head_src} startFrom={sceneFrom} />;
  }

  const segments = legacySegments
    ? Array.isArray(legacySegments)
      ? legacySegments
      : [legacySegments]
    : undefined;

  if (segments && segments.length > 0) {
    return (
      <SegmentedFootage
        segments={segments}
        durationInFrames={durationInFrames}
        placeholderLabel={placeholderLabel}
        placeholderColor={placeholderColor}
        placeholderText={placeholderText}
      />
    );
  }

  return <Placeholder label={placeholderLabel} color={placeholderColor} text={placeholderText} />;
};
