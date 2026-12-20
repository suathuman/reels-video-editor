import { lightTokens } from "./designTokens";

// Fixed series-identity element: small, same size/position in every video.
export const BrandBadge: React.FC<{ initial: string }> = ({ initial }) => (
  <div
    style={{
      position: "absolute",
      bottom: 40,
      left: 32,
      width: 44,
      height: 44,
      borderRadius: "50%",
      backgroundColor: lightTokens.color.bgCream,
      border: `2px solid ${lightTokens.color.accentTerracotta}`,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      boxShadow: "0 6px 16px rgba(0,0,0,0.3)",
    }}
  >
    <span
      style={{
        fontFamily: lightTokens.font.sans,
        fontWeight: 800,
        fontSize: 18,
        color: lightTokens.color.inkNavy,
      }}
    >
      {initial}
    </span>
  </div>
);
