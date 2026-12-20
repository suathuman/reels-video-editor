import { tokens } from "./designTokens";

// Generic macOS-style window title bar (three traffic-light dots + title) —
// a ubiquitous UI convention (Terminal.app, VS Code, code-screenshot tools
// like Carbon/Ray.so all use it), not any single creator's design.
export const MacWindowChrome: React.FC<{ title?: string }> = ({ title }) => (
  <div
    style={{
      display: "flex",
      alignItems: "center",
      gap: 8,
      padding: "12px 16px",
      backgroundColor: tokens.color.windowBgAlt,
      borderBottom: `1px solid ${tokens.color.border}`,
    }}
  >
    <div style={{ display: "flex", gap: 7 }}>
      <div style={{ width: 11, height: 11, borderRadius: "50%", backgroundColor: tokens.color.trafficRed }} />
      <div style={{ width: 11, height: 11, borderRadius: "50%", backgroundColor: tokens.color.trafficYellow }} />
      <div style={{ width: 11, height: 11, borderRadius: "50%", backgroundColor: tokens.color.trafficGreen }} />
    </div>
    {title ? (
      <div
        style={{
          flex: 1,
          textAlign: "center",
          marginRight: 44,
          fontFamily: tokens.font.ui,
          fontSize: 15,
          fontWeight: 600,
          color: tokens.color.textDim,
        }}
      >
        {title}
      </div>
    ) : null}
  </div>
);
