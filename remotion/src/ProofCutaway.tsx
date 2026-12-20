import { AbsoluteFill, Img, OffthreadVideo } from "remotion";
import { ProofCutaway as ProofCutawayData } from "./types";
import { Placeholder } from "./Placeholder";

const isVideoSrc = (src: string) => /\.(mp4|mov|webm)$/i.test(src);

export const ProofCutaway: React.FC<{ cutaway: ProofCutawayData }> = ({ cutaway }) => {
  if (!cutaway.src) {
    return (
      <Placeholder label="Kanıt kesmesi" color="#0f3d3e" text={cutaway.caption ?? "sonuç görseli"} />
    );
  }

  return (
    <AbsoluteFill style={{ backgroundColor: "black" }}>
      {isVideoSrc(cutaway.src) ? (
        <OffthreadVideo src={cutaway.src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      ) : (
        <Img src={cutaway.src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      )}
      {cutaway.caption ? (
        <div
          style={{
            position: "absolute",
            bottom: 120,
            left: 0,
            right: 0,
            textAlign: "center",
            color: "white",
            fontFamily: "sans-serif",
            fontSize: 32,
            fontWeight: 700,
            textShadow: "0 2px 8px rgba(0,0,0,0.6)",
          }}
        >
          {cutaway.caption}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
