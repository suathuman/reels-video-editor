import { AbsoluteFill, Img, OffthreadVideo } from "remotion";
import { TopInsetPanel as TopInsetPanelData } from "./types";

const isVideoSrc = (src: string) => /\.(mp4|mov|webm)$/i.test(src);

const PANEL_HEIGHT_FRACTION = 0.38;

export const TopInsetPanel: React.FC<{ panel: TopInsetPanelData }> = ({ panel }) => {
  return (
    <AbsoluteFill
      style={{
        height: `${PANEL_HEIGHT_FRACTION * 100}%`,
        overflow: "hidden",
        borderBottomLeftRadius: 28,
        borderBottomRightRadius: 28,
        boxShadow: "0 12px 24px rgba(0,0,0,0.35)",
      }}
    >
      {panel.text ? (
        <AbsoluteFill
          style={{
            backgroundColor: "#12141c",
            justifyContent: "center",
            alignItems: "center",
            padding: 48,
          }}
        >
          <div
            style={{
              fontFamily: "sans-serif",
              fontWeight: 800,
              fontSize: 72,
              lineHeight: 1.05,
              color: "white",
              textAlign: "center",
              letterSpacing: -1,
            }}
          >
            {panel.text}
          </div>
        </AbsoluteFill>
      ) : panel.src ? (
        isVideoSrc(panel.src) ? (
          <OffthreadVideo src={panel.src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        ) : (
          <Img src={panel.src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        )
      ) : null}

      {panel.caption ? (
        <div
          style={{
            position: "absolute",
            bottom: 18,
            left: 0,
            right: 0,
            textAlign: "center",
            fontFamily: "sans-serif",
            fontWeight: 700,
            fontSize: 26,
            color: "white",
            backgroundColor: "rgba(0,0,0,0.45)",
            padding: "6px 0",
          }}
        >
          {panel.caption}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
