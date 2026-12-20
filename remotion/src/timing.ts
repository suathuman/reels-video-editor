export const FPS = 30;
export const HOOK_DURATION_SEC = 3;
export const BODY_END_FRACTION = 0.7;
export const BRIDGE_END_FRACTION = 0.9;

export interface SceneWindow {
  from: number;
  durationInFrames: number;
}

export interface SceneFrames {
  totalFrames: number;
  hook: SceneWindow;
  body: SceneWindow;
  bridge: SceneWindow;
  cta: SceneWindow;
}

export const computeSceneFrames = (durationTargetSec: number): SceneFrames => {
  const totalFrames = Math.round(durationTargetSec * FPS);
  const hookFrames = Math.round(HOOK_DURATION_SEC * FPS);
  const bodyEndFrame = Math.round(BODY_END_FRACTION * totalFrames);
  const bridgeEndFrame = Math.round(BRIDGE_END_FRACTION * totalFrames);

  return {
    totalFrames,
    hook: { from: 0, durationInFrames: hookFrames },
    body: { from: hookFrames, durationInFrames: bodyEndFrame - hookFrames },
    bridge: { from: bodyEndFrame, durationInFrames: bridgeEndFrame - bodyEndFrame },
    cta: { from: bridgeEndFrame, durationInFrames: totalFrames - bridgeEndFrame },
  };
};
