import { tokens } from "./designTokens";

// Spec section 1: small badge, fixed position/size, fixed for every video in
// the system (the other constant "series identity" layer alongside CTABand).
export const MascotBadge: React.FC<{ initial: string }> = ({ initial }) => (
  <div
    style={{
      position: "absolute",
      bottom: 36,
      left: 36,
      width: 56,
      height: 56,
      borderRadius: "50%",
      backgroundColor: tokens.color.accent,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      boxShadow: "0 8px 20px rgba(0,0,0,0.4)",
      border: `2px solid ${tokens.color.text}`,
    }}
  >
    <span style={{ fontFamily: tokens.font.ui, fontWeight: 800, fontSize: 22, color: tokens.color.ctaBg }}>
      {initial}
    </span>
  </div>
);
