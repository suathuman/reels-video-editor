import { AbsoluteFill } from "remotion";

export const Placeholder: React.FC<{ label: string; color: string; text?: string }> = ({
  label,
  color,
  text,
}) => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: color,
        justifyContent: "center",
        alignItems: "center",
        padding: 80,
      }}
    >
      <div style={{ textAlign: "center", color: "white", fontFamily: "sans-serif" }}>
        <div style={{ fontSize: 28, opacity: 0.7, marginBottom: 16, letterSpacing: 2 }}>
          {label.toUpperCase()}
        </div>
        {text ? <div style={{ fontSize: 40, fontWeight: 700 }}>{text}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
