import { tokens } from "./designTokens";

// Spec section 1: the top CTA band stays identical for the full duration of
// every video in this system — it's the "series identity", so it takes no
// timing props, just the CTA copy itself.
export const CTABand: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      position: "absolute",
      top: 0,
      left: 0,
      right: 0,
      padding: "34px 40px 20px",
      backgroundColor: tokens.color.ctaBg,
      borderBottom: `1px solid ${tokens.color.border}`,
      textAlign: "center",
    }}
  >
    <span
      style={{
        fontFamily: tokens.font.ui,
        fontWeight: 800,
        fontSize: 30,
        lineHeight: 1.3,
        color: tokens.color.text,
      }}
    >
      {text.split(/(✅)/).map((part, i) =>
        part === "✅" ? (
          <span key={i}>{part}</span>
        ) : (
          <span key={i} style={{ color: tokens.color.accent }}>
            {part}
          </span>
        )
      )}
    </span>
  </div>
);
