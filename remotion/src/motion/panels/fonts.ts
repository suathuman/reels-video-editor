import { staticFile } from "remotion";
import "../../typography"; // 2026-12-13: real loading (FontFace + delayRender) happens there; the @font-face below is a harmless fallback

// Real, open-source (OFL) pixel font — pulled in via the canvas-design skill's
// bundled canvas-fonts/, used for PixelTerminalPanel's blocky title text.
// Plain @font-face injection (not @remotion/fonts' loadFont, which does a
// fetch-at-module-eval that failed with a network error in this environment's
// render pipeline) — simple, synchronous, and Remotion's renderer already
// waits for stylesheets/fonts declared this way before capturing a frame.
export const PIXEL_FONT_FAMILY = "PixelifySans";

if (typeof document !== "undefined" && !document.getElementById("pixelify-sans-font")) {
  const style = document.createElement("style");
  style.id = "pixelify-sans-font";
  style.textContent = `
    @font-face {
      font-family: '${PIXEL_FONT_FAMILY}';
      src: url('${staticFile("fonts/PixelifySans-Variable.ttf")}') format('truetype');
      font-weight: 500;
      font-display: block;
    }
  `;
  document.head.appendChild(style);
}
