import { AbsoluteFill, OffthreadVideo, Sequence } from "remotion";
import { VideoSegment } from "./types";
import { Placeholder } from "./Placeholder";
import { FPS } from "./timing";

export const SegmentedFootage: React.FC<{
  segments?: VideoSegment[];
  durationInFrames: number;
  placeholderLabel: string;
  placeholderColor: string;
  placeholderText?: string;
}> = ({ segments, durationInFrames, placeholderLabel, placeholderColor, placeholderText }) => {
  if (!segments || segments.length === 0) {
    return <Placeholder label={placeholderLabel} color={placeholderColor} text={placeholderText} />;
  }

  const perSegment = Math.floor(durationInFrames / segments.length);

  return (
    <AbsoluteFill>
      {segments.map((segment, i) => {
        const isLast = i === segments.length - 1;
        const from = i * perSegment;
        const segmentDuration = isLast ? durationInFrames - from : perSegment;
        return (
          <Sequence key={segment.src + i} from={from} durationInFrames={segmentDuration}>
            <OffthreadVideo
              src={segment.src}
              startFrom={Math.round((segment.start_from_sec ?? 0) * FPS)}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
