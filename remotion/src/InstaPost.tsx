import { withFonts } from "./typography";
import { AbsoluteFill, Composition, Img, staticFile } from "remotion";
import { lightTokens } from "./motion/designTokens";

// Original 4-slide Instagram carousel template — our own design system (the
// project's existing cream/terracotta palette + a plain eyebrow/headline/body
// layout), not a clone of any specific creator's visual identity. Background
// illustrations are original Higgsfield/Recraft vector art generated fresh
// per job, never a scraped screenshot. One static PNG per slide, rendered via
// `npx remotion still InstaSlide1 out.png` (etc.) — no animation, no timeline.

export interface InstaSlideContent {
  [key: string]: unknown;
  bgSrc: string;
  eyebrow: string;
  headline: string;
  body?: string;
  list?: string[];
  ctaText?: string;
  handle?: string;
  slideIndex: number;
  slideCount: number;
}

const WIDTH = 1080;
const HEIGHT = 1350; // Instagram's max-height portrait ratio (4:5)

export const InstaSlideComposition: React.FC<InstaSlideContent> = ({
  bgSrc,
  eyebrow,
  headline,
  body,
  list,
  ctaText,
  handle,
  slideIndex,
  slideCount,
}) => {
  return (
    <AbsoluteFill style={{ backgroundColor: lightTokens.color.bgCream }}>
      {/* Illustration band — top ~44% of the slide */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: "44%",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          padding: "6% 10% 0",
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            borderRadius: lightTokens.radius.card,
            backgroundColor: lightTokens.color.white,
            boxShadow: "0 24px 48px rgba(29,35,51,0.10)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            overflow: "hidden",
            padding: "6%",
          }}
        >
          <Img src={bgSrc} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
        </div>
      </div>

      {/* Text band */}
      <div
        style={{
          position: "absolute",
          top: "46%",
          left: 0,
          right: 0,
          bottom: 0,
          padding: "0 88px",
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        <div
          style={{
            fontFamily: lightTokens.font.sans,
            fontWeight: 800,
            fontSize: 26,
            letterSpacing: 2,
            color: lightTokens.color.accentTerracotta,
            textTransform: "uppercase",
          }}
        >
          {eyebrow}
        </div>
        <div
          style={{
            fontFamily: lightTokens.font.sans,
            fontWeight: 800,
            fontSize: 58,
            lineHeight: 1.14,
            color: lightTokens.color.inkNavy,
          }}
        >
          {headline}
        </div>
        {body ? (
          <div
            style={{
              fontFamily: lightTokens.font.sans,
              fontWeight: 500,
              fontSize: 32,
              lineHeight: 1.42,
              color: lightTokens.color.inkNavyDim,
            }}
          >
            {body}
          </div>
        ) : null}
        {list ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 16, marginTop: 4 }}>
            {list.map((item, i) => (
              <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 18 }}>
                <div
                  style={{
                    flexShrink: 0,
                    width: 44,
                    height: 44,
                    borderRadius: 12,
                    backgroundColor: lightTokens.color.accentTerracotta,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontFamily: lightTokens.font.sans,
                    fontWeight: 800,
                    fontSize: 22,
                    color: lightTokens.color.white,
                  }}
                >
                  {i + 1}
                </div>
                <div
                  style={{
                    fontFamily: lightTokens.font.sans,
                    fontWeight: 600,
                    fontSize: 30,
                    lineHeight: 1.3,
                    color: lightTokens.color.inkNavy,
                    paddingTop: 6,
                  }}
                >
                  {item}
                </div>
              </div>
            ))}
          </div>
        ) : null}
        {ctaText ? (
          <div
            style={{
              alignSelf: "flex-start",
              marginTop: 8,
              backgroundColor: lightTokens.color.inkNavy,
              borderRadius: lightTokens.radius.pill,
              padding: "18px 32px",
              fontFamily: lightTokens.font.sans,
              fontWeight: 700,
              fontSize: 28,
              color: lightTokens.color.bgCream,
            }}
          >
            {ctaText}
          </div>
        ) : null}
      </div>

      {/* Account handle — small, bottom-left, opposite the slide counter.
          Own account credit, not a copied creator's identity. */}
      {handle ? (
        <div
          style={{
            position: "absolute",
            bottom: 48,
            left: 88,
            fontFamily: lightTokens.font.sans,
            fontWeight: 700,
            fontSize: 22,
            letterSpacing: 0.4,
            color: lightTokens.color.inkNavyDim,
            opacity: 0.7,
          }}
        >
          {handle}
        </div>
      ) : null}

      {/* Slide counter */}
      <div
        style={{
          position: "absolute",
          bottom: 44,
          right: 88,
          display: "flex",
          gap: 8,
        }}
      >
        {Array.from({ length: slideCount }).map((_, i) => (
          <div
            key={i}
            style={{
              width: i === slideIndex - 1 ? 28 : 10,
              height: 10,
              borderRadius: 999,
              backgroundColor:
                i === slideIndex - 1 ? lightTokens.color.accentTerracotta : "rgba(29,35,51,0.18)",
            }}
          />
        ))}
      </div>
    </AbsoluteFill>
  );
};

// Sample default props — only used for the Root preview / as a schema example.
// Real jobs pass their own content via --props, e.g. `npx remotion still InstaSlide
// out.png --props=projects/<job>/instagram-post/slide-2.json` — one JSON file per
// slide, matching InstaSlideContent's shape. This is what makes the template
// job-agnostic instead of hardcoded to a single carousel.
//
// IMPORTANT: keep every optional field (body/list/ctaText) OUT of this object.
// Remotion's `--props` does a shallow merge with defaultProps, not a full
// replace — a real job's slide JSON that legitimately omits e.g. `body` (because
// that slide uses `list` instead) would otherwise silently inherit whatever
// sample text sits here. Bug hit for real on 2026-07-16 (a `list`-only slide
// rendered with a stray leftover `body` paragraph from an earlier sample). Every
// per-job slide JSON should also explicitly set unused optional fields to `null`
// rather than omitting them, as a second layer of defense.
const SAMPLE_SLIDE: InstaSlideContent = {
  bgSrc: staticFile("produktvideo-5szenen/instapost/slide1-bg.svg"),
  eyebrow: "SAMPLE",
  headline: "Sample headline for schema preview only.",
  slideIndex: 1,
  slideCount: 4,
};

const InstaSlideCompositionWithFonts = withFonts(InstaSlideComposition);

export const InstaPostSlides: React.FC = () => {
  return (
    <Composition
      id="InstaSlide"
      component={InstaSlideCompositionWithFonts}
      fps={30}
      width={WIDTH}
      height={HEIGHT}
      durationInFrames={1}
      defaultProps={SAMPLE_SLIDE}
    />
  );
};
