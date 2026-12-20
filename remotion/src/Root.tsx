import "./typography"; // global @font-face registration for every composition (2026-12-13)
import "./index.css";
import { DachReel } from "./DachReel";
import { MotionGraphicsDemo } from "./motion/MotionGraphicsDemo";
import { SplitScreenReel } from "./SplitScreenReel";
import { InstaPostSlides } from "./InstaPost";
import { PanelGallery } from "./motion/panels/PanelGallery";
import { AppSceneGalleryComposition, StudioGalleryComposition } from "./motion/AppSceneGallery";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <DachReel />
      <MotionGraphicsDemo />
      <SplitScreenReel />
      <InstaPostSlides />
      <PanelGallery />
      <AppSceneGalleryComposition />
      <StudioGalleryComposition />
    </>
  );
};
