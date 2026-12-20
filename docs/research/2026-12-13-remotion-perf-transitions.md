# Remotion 4.0.489: render memory, transitions, upstream skills, layout-utils

Date: 2026-12-13. Project: `remotion/` (`remotion` / `@remotion/cli` / `@remotion/renderer` 4.0.489, as installed).

## How this was checked

Everything here was checked read-only:

- **Installed package source:** `remotion/node_modules/@remotion/{renderer,cli,bundler}/dist`, plus `remotion/dist/cjs`.
- **Upstream monorepo at tag `v4.0.489`:** fetched with `gh api` (`packages/transitions/src`, `packages/layout-utils/src`, `packages/compositor/rust`, `packages/docs`, `packages/skills/skills`).
- **`remotion-dev/skills` at HEAD:** files that may postdate 4.0.489 are marked **[HEAD]**.
- **Context7 (`/remotion-dev/remotion`, v4.0.489):** used for the docs.

Nothing was installed or rendered. **None of the IMPLEMENT blocks have been tested in this project.**

Machine state when checked:

| Item | Value |
|---|---|
| RAM / cores | 16 GB, 10 cores |
| `os.freemem()` | **0.13 GB** |
| Swap (`vm.swapusage`) | **9.39 GB used of 10.24 GB** |
| Free on `/` | 1.4 GB |

### Things the task brief got wrong, or that matter right away

1. **The threads flag has a different name.** It is `--offthreadvideo-video-threads`, not `--offthreadvideo-threads`. Sources: `cliFlag` in `renderer/dist/options/offthreadvideo-threads.js`, and `docs/cli/render.mdx` at the tag.
2. **Two packages the brief asks about are not installed.**
   - `@remotion/transitions` and `@remotion/layout-utils` are not in `remotion/package.json` and not in `node_modules`.
   - `@remotion/media` is not installed either. That makes `--media-cache-size-in-bytes` a **no-op** here, because it only applies to `@remotion/media`'s `<Video>`/`<Audio>`.
3. **`REMOTION_TMPDIR` (set in `pipeline/ssd_env.sh`) does nothing.** It is referenced nowhere in any installed `@remotion/*` dist. Remotion uses `os.tmpdir()`, so `TMPDIR` is the variable that matters, and it is set correctly.
4. **The webpack cache is not in `$TMPDIR`.** The `render_reel.py` docstring says it is. In fact it lives at `remotion/node_modules/.cache/webpack` (**334 MB, on the internal disk**). `bundler/dist/webpack-cache.js` resolves it from the nearest `package.json`, and no environment variable redirects it.
5. **The Chrome browser lives in `remotion/node_modules/.remotion/chrome-headless-shell`** (**193 MB, internal disk**). `renderer/dist/browser/get-download-destination.js` resolves it from the nearest `package.json`, as `node_modules/.remotion/<mode>`. The browser version is Chrome headless-shell 149.0.7790.0 (`TESTED_VERSION`).

---

## A. Memory and disk use when rendering

### What uses RAM, from most to least likely

**1. The `<OffthreadVideo>` frame cache in the Rust compositor.** This is most likely the biggest lever, but it is unmeasured.

- **How the default is set:** the default is `null`. `packages/compositor/rust/memory.rs` then sets `get_ideal_maximum_frame_cache_size() = max(available/2, 240 MB).min(20 GB)`, where `available = sysinfo total_memory - used_memory`.
- **Why it fills up:** the cache holds decoded frames. One 1080×1920 frame is roughly 6–8 MB, depending on pixel format. A 30–60 s talking head has 900–1800 frames, which is far more than any cap. So the cache grows until it reaches the cap.
- **Why it rarely shrinks:** `emergency_memory_free_up()` halves the cap only when `is_about_to_run_out_of_memory()` sees **less than 100 MB available**. macOS compresses and swaps long before that happens. So the cache can sit at "half of what sysinfo thinks is free" while macOS pushes everything else into swap.
- **Why a small cap costs nothing here:** the talking head is read strictly in order, so frames already shown are never reused. The UI-screenshot `<Loop>` clips are 5 s loops; a small cap only means re-decoding them, which costs CPU, not correctness.
- **What the default comes to on this Mac right now:** `vm_stat` (16 KB pages) shows free 7747, inactive 261650, speculative 1465 and purgeable 781 pages, so free + inactive + purgeable + speculative ≈ 4.45 GB. If you instead count used as active + wired + compressor-occupied (≈ 12.09 GB of 17.18 GB), available comes out at ≈ 5.1 GB. Either way the default cap is about **2.2–2.5 GB of decoded frames**. sysinfo's exact macOS formula depends on its version, so treat these numbers as approximate. Capping at 256 MB therefore saves about 2 GB of RAM, which is in the same range as the 1–2 GB of swap each render was adding.
- **What to do:** cap the cache explicitly.
- **How to see the value in use:** `--log=verbose` prints it ("The used value will be printed when running in verbose mode", from the option's own description).

**2. `--concurrency` (number of Chrome tabs).**

- Each tab is a full 1080×1920 renderer process. A rough estimate is 0.3–0.8 GB each, more with `filter: blur()` glow backdrops and CSS 3D.
- If you pass nothing, the default is `round(min(8, max(1, cpus/2)))`, which is **5** on this 10-core Mac (`get-concurrency.js`). `render_reel.py` already lowers this to 2.
- Going to 1 saves one tab and roughly doubles the frame-render time.

**3. Parallel encoding** (an FFmpeg pre-stitcher running alongside the Chrome tabs).

- `prestitcher-memory-usage.js` estimates FFmpeg at about 1 GB per megapixel, so about 2.07 GB at 1080×1920.
- It enables parallel encoding only if `freemem - estimate > 2 GB` and `estimate/freemem < 0.5`, which means `os.freemem()` above about 4.15 GB.
- macOS `os.freemem()` only counts truly free pages, and it is **0.13 GB right now**. So parallel encoding is **already switched off automatically** on this machine.
- `--disallow-parallel-encoding` therefore changes nothing today. It makes the behaviour deterministic for the day freemem happens to be high, so it is still worth passing.
- The cost of non-parallel mode is disk, not RAM: frames are written as images to `mkdtemp(os.tmpdir()/react-motion-render…)` (`render-media.js`), then stitched. With `TMPDIR` on the SSD, that is about 1800 × ~0.3 MB ≈ 0.5 GB of SSD per render, and it is deleted afterwards.

**4. `--offthreadvideo-video-threads`.** The default is 2 (`DEFAULT_RENDER_FRAMES_OFFTHREAD_VIDEO_THREADS`). Each thread keeps its own decoder state, and its slice of the cache is `max_cache/threads`. Use 1 when RAM is tight.

**5. The x264 encoder.** The default preset is `medium`. `--x264-preset=veryfast` cuts lookahead and reference-frame memory, and CPU use.

- The Remotion output is only an intermediate, because `pipeline/qc_export.py` re-encodes it to the delivery spec (CRF18).
- So a faster preset paired with a slightly lower CRF loses nothing in the final file.
- Alternative: macOS VideoToolbox, via `--hardware-acceleration=if-possible` and a `--video-bitrate`.
  - It uses almost no CPU or RAM.
  - It is **switched off whenever `--crf` is set** (`get-codec-name.js`, `hasSpecifiedUnsupportedHardwareQualifySettings`), so use a bitrate instead of a CRF.

**6. Image format.** `remotion.config.ts` already sets `Config.setVideoImageFormat("jpeg")`; keep it.

- PNG screenshots are 3–5 times larger to transfer, and in non-parallel mode to write to disk.
- `--jpeg-quality` defaults to 80. Raising it to 90–92 costs a little SSD and transfer, but avoids generation loss before the qc re-encode. It has a negligible effect on RAM.

**7. Browser mode and GPU flags.**

- **`--chrome-mode`:** the default `headless-shell` (old headless, lighter) is correct. `chrome-for-testing` would download a second, larger browser into `node_modules/.remotion/chrome-for-testing` on the internal disk. Do not switch.
- **`--gl`:** the valid values are `swangle|angle|egl|swiftshader|vulkan|angle-egl`. The default is `null`, meaning no `--use-gl` flag, so Chrome uses its native Metal-backed ANGLE. `swangle`/`swiftshader` move GPU work onto the CPU and RAM. **Leave `--gl` unset.** (Superseded 2026-12-16: measured on this Mac, `--gl=angle` with concurrency 6 renders a full reel in 65 s instead of 110 s at the same memory; render_reel.py uses it.)

**8. Webpack bundling in the same Node process.**

- `npx remotion render <entry>` runs webpack in-process before it opens Chrome. The Node heap may not shrink back afterwards.
- Pre-bundling (see below) moves that peak into a process that exits before Chrome starts. The saving is moderate; the main gain is bundling time.
- Leave `--bundle-cache` at its default (true). `--bundle-cache=false` saves no RAM and makes every bundle slower.

Two more facts:

- **Chrome's own disk cache** is capped by Remotion's `--disk-cache-size=268435456` (256 MB). It goes in the profile directory `mkdtemp(os.tmpdir()/puppeteer_dev_chrome_profile-)`, which is on the SSD.
- **Chrome's video threads** are set from `os.freemem()` (`get-video-threads-flag.js`, 400 MB per thread with 2 GB reserved). That is already 1 at current freemem.

### My estimate of which flag matters most

`--offthreadvideo-cache-size-in-bytes` comes first: it is the only default here that scales with "half of free RAM" and is almost never released.

`--concurrency` comes second.

Everything else is small or already a no-op on this machine (parallel encoding, Chrome video threads). **This is a hypothesis and has not been measured.** The protocol below can confirm it in a single test render, once disk and swap allow one.

### Pre-built bundle versus `remotion render <entry>`

- **How the CLI's own render handles public files:** it bundles with `symlinkPublicDir: outDir === null`, which is true for render, so `--public-dir` is symlinked and nothing is copied (`cli/dist/setup-cache.js`).
- **`npx remotion bundle`, by contrast:**
  - It **copies** the public dir into the bundle (`copyDir`, a byte copy).
  - It **`rmSync`s an existing out dir** if that dir contains `index.html`. With your never-delete rule, always use a fresh, timestamped `--out-dir`.
  - Job media (`clean.mp4`) must already be in the public dir at bundle time. Hardlink it into `<bundle>/public/<job>/` if you add it afterwards.
- **Rendering from a bundle:** pass the bundle directory as the serve URL: `npx remotion render <bundle-dir> SplitScreenReel out.mp4 --props=…`. This is verified in the installed CLI: `cli/dist/setup-cache.js` treats any existing path that contains `index.html` as a bundle and skips bundling. `--public-dir` is irrelevant then.
- **What it is worth:** it saves the bundling step on repeated renders (re-renders, `--frames` partial tests) and separates webpack's memory peak from Chrome's. **It does not reduce Chrome or compositor RAM.** It is a small win, so do it only if re-rendering often.
- **`renderMedia()` from Node with `bundle()` + `selectComposition()`** accepts the same options (`offthreadVideoCacheSizeInBytes`, `offthreadVideoThreads`, `concurrency`, `disallowParallelEncoding`, `x264Preset`, `jpegQuality`, `hardwareAcceleration`, `chromeMode`). It has no memory advantage over the CLI, which calls the same code. It is only useful if you want everything in one process.

### Where Remotion writes files

| What | Where | Respects `TMPDIR`? |
|---|---|---|
| Per-render frame dir (non-parallel) / pre-encode | `os.tmpdir()/react-motion-render*` | yes, so on the SSD |
| Chrome profile | `os.tmpdir()/puppeteer_dev_chrome_profile-*` | yes |
| Webpack bundle output (render) | `os.tmpdir()/remotion-webpack-bundle-*` | yes |
| Remotion `tmpDir()` helper (downloads etc.) | `os.tmpdir()/<prefix><hash>` | yes |
| **Webpack persistent cache** | `remotion/node_modules/.cache/webpack` (334 MB) | **no**, internal disk |
| **Downloaded browser** | `remotion/node_modules/.remotion/chrome-headless-shell` (193 MB) | **no**, internal disk |
| macOS swap growth from RAM pressure | `/System/Volumes/VM` | **no**, internal disk; this is the real risk |

Neither internal-disk folder needs to be deleted. If they ever have to leave the internal disk, `--browser-executable=<path>` lets the browser run from anywhere (for example a copy on the SSD). Copy and verify first, as your rules require.

### IMPLEMENT A (untested)

**1. `pipeline/render_reel.py`: add flags to `cmd`.**

There is no `Config` setter for the threads flag or the media cache, so the flags must go in the CLI command. The installed `cli/dist/render.js` reads `offthreadVideoThreadsOption`, whose `cliFlag` is `offthreadvideo-video-threads`, so that flag name is confirmed.

```python
    ap.add_argument("--concurrency", default="1")   # was 2; 2 is fine if swap check passes
    ap.add_argument("--ov-cache-mb", default="256",
                    help="cap for <OffthreadVideo> decoded-frame cache (default would be ~50%% of free RAM)")
    ...
    cmd = ["npx", "remotion", "render", a.composition, out,
           f"--props={pkg_path}", f"--public-dir={pub}",
           f"--concurrency={a.concurrency}",
           f"--offthreadvideo-cache-size-in-bytes={int(a.ov_cache_mb) * 1024 * 1024}",
           "--offthreadvideo-video-threads=1",
           "--disallow-parallel-encoding",          # already auto-off at freemem<4.15GB; makes it deterministic
           "--jpeg-quality=90",                     # image format jpeg comes from remotion.config.ts
           "--x264-preset=veryfast", "--crf=16",    # intermediate only; qc_export.py re-encodes to CRF18
           "--log=verbose"]                         # prints the actual OffthreadVideo cache size used
```

To use VideoToolbox instead of x264 (the lowest CPU and RAM option), replace the two x264/CRF flags with:

```
--hardware-acceleration=if-possible --video-bitrate=30M
```

Do not pass `--crf`, or hardware encoding switches itself off and logs a warning.

**2. `remotion/remotion.config.ts`: same defaults for Studio and manual renders.**

The flags in `cmd` override these.

```ts
Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setOffthreadVideoCacheSizeInBytes(256 * 1024 * 1024);
Config.setConcurrency(1);
Config.setDisallowParallelEncoding(true);
Config.setJpegQuality(90);
// do NOT setChromiumOpenGlRenderer / setChromeMode: defaults are right here
```

**3. `render_reel.py`: add a swap guard next to the existing disk guard.**

Swap lives on the internal disk, and macOS grows it on demand. Keep the existing check (less than 2 GB disk free means refuse) as the hard gate. Add the swap check as a *second, independent* refusal, so either one blocks the render (OR, never AND):

```python
def swap_free_gb() -> float:
    out = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    # "total = 10240.00M  used = 9386.38M  free = 853.62M  (encrypted)"
    free = float(out.split("free =")[1].split("M")[0]) / 1024
    return free
# keep: refuse if disk free < 2 GB (existing hard gate)
# add:  ALSO refuse if swap_free_gb() < 1.0 and disk free < 4 GB  (swap must grow onto a nearly full disk)
```

**4. Measuring protocol for the next allowed test render.**

Run 300 frames, once with the cache flag and once without:

```bash
sysctl vm.swapusage > /tmp/s0
( while sleep 2; do ps -axo rss=,comm= | awk '/chrome|remotion|node/{s+=$1} END{print s/1024" MB"}'; done ) > "$VE_LOGS/rss.log" &
python3.12 pipeline/render_reel.py --job <job> --frames 0-299
kill %1; sysctl vm.swapusage; sort -n "$VE_LOGS/rss.log" | tail -1
```

Compare the peak summed RSS and the swap delta between the two runs. If the cache flag barely changes them, concurrency is the main driver.

**5. Optional pre-bundle, only if re-rendering often.** Use a fresh directory every time, because the CLI deletes an existing bundle dir.

```bash
B="$VE_WORK/bundles/$(date +%Y%m%d-%H%M%S)"
cd remotion && npx remotion bundle src/index.ts --out-dir "$B" --public-dir "$VE_WORK/remotion-public"
npx remotion render "$B" SplitScreenReel out.mp4 --props=../projects/<job>/package.json [flags above]
```

**6. Cheaper visual checks than full renders.** The upstream skill recommends this too.

```bash
npx remotion still SplitScreenReel /tmp/f.png --props=... --frame=210 --scale=0.25
```

---

## B. `@remotion/transitions` at 4.0.489

This package is **not installed**. When disk allows, add it with `npx remotion add @remotion/transitions`, which pins it to 4.0.489. It pulls in `@remotion/shapes` and `@remotion/paths`.

### API (from `packages/transitions/src` at the tag)

```ts
import {TransitionSeries, linearTiming, springTiming, useTransitionProgress} from '@remotion/transitions';
import type {TransitionPresentation, TransitionPresentationComponentProps, TransitionTiming} from '@remotion/transitions';
```

- **`<TransitionSeries>`** takes these children:
  - `<TransitionSeries.Sequence durationInFrames offset? …>`. `offset` is an integer that shifts the sequence relative to the previous end, like `Series.Sequence`.
  - `<TransitionSeries.Transition presentation? timing>`
  - `<TransitionSeries.Overlay durationInFrames offset?>`. This is an effect drawn over the cut that does **not** shorten the timeline. Its `offset` is relative to the centre of the cut.
- **`linearTiming({durationInFrames, easing?})`** uses `interpolate` with clamping, and it accepts any `Easing.bezier`. **Use this one with the project's measured curve.**
- **`springTiming({config?, durationInFrames?, durationRestThreshold?, reverse?})`** takes its length from `measureSpring` when `durationInFrames` is omitted, so the length depends on fps. It also clashes with this project's no-spring rule.
- **`TransitionPresentationComponentProps<P>`** has these fields:

  | Field | Notes |
  |---|---|
  | `presentationProgress` | 0 to 1 |
  | `presentationDirection` | `'entering' \| 'exiting'` |
  | `passedProps` | your custom props |
  | `presentationDurationInFrames` | |
  | `children` | |
  | `onElementImage`, `onUnmount`, `bothEnteringAndExiting` | internal, for HTML-in-canvas presentations |

- **`useTransitionProgress()`** lets a scene read the transition state itself. Pair it with `none()` to drive the effect inside the scene.

**Rules** (`transitionseries.mdx`):

1. A transition must not be longer than the sequence before it or the one after it.
2. Two transitions cannot be adjacent.
3. Two overlays cannot be adjacent.
4. A transition and an overlay cannot be adjacent.
5. There must be at least one sequence before or after every transition or overlay.

**How overlaps change total length:** `total = Σ sequence durations − Σ transition durations`. Overlays do not change it.

**Built-in presentations at the tag** come from these subpath exports: `./fade ./slide ./wipe ./flip ./clock-wipe ./iris ./none ./dissolve ./swap ./book-flip ./ripple ./crosswarp ./cross-zoom ./zoom-in-out ./linear-blur ./film-burn ./dreamy-zoom ./zoom-blur`.

- **Plain CSS/SVG, safe in a normal headless render:**
  - `fade({enterStyle?, exitStyle?, shouldFadeOutExitingScene?})`. With the defaults, the outgoing panel stays opaque and the incoming one fades in over it. That is the *opacity part* of today's `PanelSequencer` entrance. Today's entrance also rises 32 px and scales from 0.96 (`panelEnter`), so `fade()` is not identical; use the `lift()` presentation in B-2 for an exact match.
  - `slide({direction})`, with direction `from-left|from-right|from-top|from-bottom`.
  - `wipe(...)`
  - `flip(...)`
  - `clockWipe({width, height})`
  - `iris({width, height})`
  - `none()`
- **WebGL shaders through `makeHtmlInCanvasPresentation`:** `dissolve, swap, book-flip, ripple, crosswarp, cross-zoom, zoom-in-out, linear-blur, film-burn, dreamy-zoom, zoom-blur`. These **throw `HTML_IN_CANVAS_UNSUPPORTED_MESSAGE` unless `HtmlInCanvas.isSupported()`**. That is an experimental Chromium API, tied to the `--allow-html-in-canvas` option, which per its own description covers *client-side rendering in the Studio*. They also cost GPU and RAM. **Do not use them on this machine.**
- **[HEAD] only:** a `motionBlur={{shutterAngle, samples}}` prop on `TransitionSeries.Transition`. It is **not present at 4.0.489** (`grep motionBlur TransitionSeries.tsx` at the tag returns 0). Write motion blur yourself in CSS or SVG, as below.

### Word-timed panels with a fixed total length

**Yes, this works.** Let the trigger frames be `w[0]=0 < w[1] < … < w[n-1]`, let `F` be the composition length, and let `T[i]` be the transition into panel `i+1`, which starts exactly at the word `w[i+1]`, as the current crossfade does.

```
gap[i]  = (i < n-1 ? w[i+1] : F) - w[i]
T[i]    = clamp(desired, 0, gap[i+1])           // no overlap inside panel i+1, satisfies rule 1
d[i]    = gap[i] + T[i]          (i < n-1)
d[n-1]  = gap[n-1]
total   = Σd − ΣT = Σgap = F    ✔  (each panel still *starts* on its word)
```

If `T[i]` comes out as 0, emit no `<Transition>` and leave the two sequences adjacent. The outgoing panel keeps advancing its own frame during the overlap. That matches today's behaviour, because `prevLocalFrame` keeps counting.

### IMPLEMENT B-1: zero-dependency first (works today, nothing to install)

Make `PanelSequencer`'s enter block pluggable. The two-layer structure stays as it is (outgoing underneath, incoming on top), and only the styling function changes. That keeps the guarantee that the panel is fully covered on every frame, and it keeps `panelEnter`/`PANEL_ENTER_FRAMES` imported, which `verify_motion_quality.py` checks for.

```tsx
// src/motion/panelTransitions.ts
import { interpolate } from "remotion";
import { MEASURED_ENTER_EASING, PANEL_ENTER_FRAMES, panelEnter } from "./animations";

export type PanelTransitionKind = "lift" | "maskUp" | "pushLeft" | "scaleThrough";
export type LayerStyle = { outgoing: React.CSSProperties; incoming: React.CSSProperties };

// p = eased 0..1 progress of the incoming panel's entrance
export const panelTransitionStyle = (kind: PanelTransitionKind, localFrame: number, frames = PANEL_ENTER_FRAMES): LayerStyle => {
  const p = interpolate(localFrame, [0, frames], [0, 1], {
    easing: MEASURED_ENTER_EASING, extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  const mid = Math.sin(Math.PI * p); // 0 → 1 → 0, peak velocity proxy for blur
  switch (kind) {
    case "lift": { // today's behaviour
      const e = panelEnter(localFrame);
      return { outgoing: {}, incoming: { opacity: e.opacity, transform: `translateY(${e.translateY}px) scale(${e.scale})` } };
    }
    case "maskUp": // hard-edged reveal from the seam upwards; no opacity → no muddy double image
      return { outgoing: {}, incoming: { clipPath: `inset(${(1 - p) * 100}% 0 0 0 round 0px)` } };
    case "pushLeft": // both move; blur peaks mid-move (CSS blur is isotropic; see B-2 for directional)
      return {
        outgoing: { transform: `translateX(${-p * 100}%)`, filter: `blur(${mid * 6}px)` },
        incoming: { transform: `translateX(${(1 - p) * 100}%)`, filter: `blur(${mid * 6}px)` },
      };
    case "scaleThrough": // outgoing keeps opacity 1 (full-coverage rule: no dark dip over the black bg) and pushes
      return {           // past camera underneath; the incoming panel fades in on top while settling from 0.9
        outgoing: { transform: `scale(${1 + 0.18 * p})` },
        incoming: { transform: `scale(${0.9 + 0.1 * p})`, opacity: p },
      };
  }
};
```

To use it in `PanelSequencer.tsx`, change the entering branch so that it computes `const s = panelTransitionStyle(beat.transition ?? "lift", localFrame)`. Then put `s.outgoing` on the previous panel's wrapper `div` and `s.incoming` on the active one. Add an optional `transition` field to the panel beat type, and keep the package-JSON list rule in mind. **`pushLeft` moves the outgoing panel off-frame while the incoming one moves in. The two edges meet, but sub-pixel rounding can show a hairline of black, so check with a real frame extraction at `trigger+4` frames.**

### IMPLEMENT B-2: custom `@remotion/transitions` presentations (after install)

```tsx
// src/motion/transitions/presentations.tsx
import type { TransitionPresentation, TransitionPresentationComponentProps } from "@remotion/transitions";
import React, { useMemo, useState } from "react";
import { AbsoluteFill, random } from "remotion";
import { panelEnter, PANEL_ENTER_FRAMES } from "../animations";

/* 1) Mask reveal: incoming panel revealed by a growing inset(); exiting untouched underneath */
type MaskRevealProps = { from: "bottom" | "top" | "left" | "right"; radius?: number };
const MaskReveal: React.FC<TransitionPresentationComponentProps<MaskRevealProps>> = ({
  children, presentationDirection, presentationProgress, passedProps,
}) => {
  const h = (1 - presentationProgress) * 100;
  const inset = { bottom: `${h}% 0 0 0`, top: `0 0 ${h}% 0`, left: `0 ${h}% 0 0`, right: `0 0 0 ${h}%` }[passedProps.from];
  const style: React.CSSProperties = useMemo(
    () => (presentationDirection === "entering" ? { clipPath: `inset(${inset} round ${passedProps.radius ?? 0}px)` } : {}),
    [presentationDirection, inset, passedProps.radius],
  );
  return <AbsoluteFill style={style}>{children}</AbsoluteFill>;
};
export const maskReveal = (p: MaskRevealProps): TransitionPresentation<MaskRevealProps> => ({ component: MaskReveal, props: p });

/* 2) Push with directional motion blur (SVG feGaussianBlur stdDeviation="x 0") */
type PushBlurProps = { direction: "left" | "up"; maxBlurPx?: number };
const PushBlur: React.FC<TransitionPresentationComponentProps<PushBlurProps>> = ({
  children, presentationDirection, presentationProgress, passedProps,
}) => {
  const [id] = useState(() => `pushblur-${String(random(null)).slice(2)}`);
  const p = presentationProgress;
  const offset = presentationDirection === "entering" ? (1 - p) * 100 : -p * 100; // %
  const blur = Math.sin(Math.PI * p) * (passedProps.maxBlurPx ?? 14);            // peaks mid-move
  const horizontal = passedProps.direction === "left";
  return (
    <AbsoluteFill style={{
      transform: horizontal ? `translateX(${offset}%)` : `translateY(${offset}%)`,
      filter: blur > 0.3 ? `url(#${id})` : undefined,
    }}>
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id={id} x="-10%" y="-10%" width="120%" height="120%">
          <feGaussianBlur stdDeviation={horizontal ? `${blur} 0` : `0 ${blur}`} />
        </filter>
      </svg>
      {children}
    </AbsoluteFill>
  );
};
export const pushBlur = (p: PushBlurProps): TransitionPresentation<PushBlurProps> => ({ component: PushBlur, props: p });

/* 3) Scale-through: exiting zooms past camera but stays OPAQUE underneath (full-coverage rule —
      fading both over a black background would dip to dark), entering fades/settles in on top */
type ScaleThroughProps = { overshoot?: number };
const ScaleThrough: React.FC<TransitionPresentationComponentProps<ScaleThroughProps>> = ({
  children, presentationDirection, presentationProgress, passedProps,
}) => {
  const p = presentationProgress;
  const style: React.CSSProperties = presentationDirection === "exiting"
    ? { transform: `scale(${1 + (passedProps.overshoot ?? 0.2) * p})` }
    : { transform: `scale(${0.9 + 0.1 * p})`, opacity: p };
  return <AbsoluteFill style={style}>{children}</AbsoluteFill>;
};
export const scaleThrough = (p: ScaleThroughProps = {}): TransitionPresentation<ScaleThroughProps> => ({ component: ScaleThrough, props: p });

/* 4) Lift: the project's CURRENT panel entrance (panelEnter: opacity + 32px rise + 0.96→1 scale) as a
      presentation. The built-in fade() only does opacity, so it is NOT identical to today's look.
      Drive it with linearTiming({durationInFrames: PANEL_ENTER_FRAMES}) WITHOUT extra easing:
      panelEnter() already applies the measured curve to a frame index. */
type LiftProps = Record<string, never>;
const Lift: React.FC<TransitionPresentationComponentProps<LiftProps>> = ({
  children, presentationDirection, presentationProgress,
}) => {
  if (presentationDirection === "exiting") return <AbsoluteFill>{children}</AbsoluteFill>; // holds steady underneath
  const e = panelEnter(presentationProgress * PANEL_ENTER_FRAMES);
  return (
    <AbsoluteFill style={{ opacity: e.opacity, transform: `translateY(${e.translateY}px) scale(${e.scale})` }}>
      {children}
    </AbsoluteFill>
  );
};
export const lift = (): TransitionPresentation<LiftProps> => ({ component: Lift, props: {} });
```

### IMPLEMENT B-3: word-timed `TransitionSeries` with a fixed total length

```tsx
// src/WordTimedPanels.tsx
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { MEASURED_ENTER_EASING, PANEL_ENTER_FRAMES } from "./motion/animations";
import { lift, maskReveal, pushBlur, scaleThrough } from "./motion/transitions/presentations";

type Panel = { triggerFrame: number; render: (frame: number, durationInFrames: number) => React.ReactNode; transition?: "lift" | "fade" | "mask" | "push" | "scale" };

// Integer frames only; panels whose trigger lands on/before the previous one are merged away
// (validateDurationInFrames throws on 0-length sequences). Returns the kept panel indices too.
export const buildTimeline = (triggers: number[], total: number, desired = PANEL_ENTER_FRAMES) => {
  const keep: number[] = [];
  const w: number[] = [];
  triggers.forEach((t, i) => {
    const f = i === 0 ? 0 : Math.min(total - 1, Math.max(0, Math.round(t)));  // first panel always covers t=0
    if (i === 0 || f > w[w.length - 1]) { keep.push(i); w.push(f); }
  });
  const gap = w.map((t, i) => (i < w.length - 1 ? w[i + 1] : total) - t);    // every gap >= 1
  const T = gap.slice(1).map((g) => Math.max(0, Math.min(desired, g)));       // T[i] ≤ gap[i+1]
  const d = gap.map((g, i) => (i < gap.length - 1 ? g + T[i] : g));
  const sum = d.reduce((a, b) => a + b, 0) - T.reduce((a, b) => a + b, 0);
  if (sum !== total) throw new Error(`panel timeline ${sum} != composition ${total}`);
  return { keep, d, T };
};

const PanelFrame: React.FC<{ p: Panel; dur: number }> = ({ p, dur }) => {
  const frame = useCurrentFrame();                               // local to the TransitionSeries.Sequence
  return <>{p.render(frame, dur)}</>;
};

export const WordTimedPanels: React.FC<{ panels: Panel[] }> = ({ panels }) => {
  const { durationInFrames } = useVideoConfig();
  const { keep, d, T } = buildTimeline(panels.map((p) => p.triggerFrame), durationInFrames);
  const kept = keep.map((i) => panels[i]);
  const presentationFor = (kind?: Panel["transition"]) =>
    kind === "mask" ? maskReveal({ from: "bottom" })
    : kind === "push" ? pushBlur({ direction: "left" })
    : kind === "scale" ? scaleThrough()
    : kind === "fade" ? fade()                                   // opacity only
    : lift();                                                    // default = today's panelEnter look
  return (
    <TransitionSeries>
      {kept.flatMap((p, i) => {
        const seq = (
          <TransitionSeries.Sequence key={`s${i}`} durationInFrames={d[i]}>
            <PanelFrame p={p} dur={d[i]} />
          </TransitionSeries.Sequence>
        );
        if (i === kept.length - 1 || T[i] === 0) return [seq];
        const kind = kept[i + 1].transition;
        return [seq, (
          <TransitionSeries.Transition key={`t${i}`}
            presentation={presentationFor(kind)}
            // lift() applies the measured curve itself via panelEnter → linear progress here;
            // the other presentations take the measured bezier through the timing.
            timing={linearTiming({ durationInFrames: T[i], easing: kind && kind !== "lift" ? MEASURED_ENTER_EASING : undefined })} />
        )];
      })}
    </TransitionSeries>
  );
};
```

Before trusting B-3, check a few things:

- `Σ d − Σ T === durationInFrames` (add an assertion).
- The first panel has no entrance (that is HOOK-SYSTEM's first-frame rule). The structure above handles it, because the first sequence has no incoming transition.
- `verify_word_beats.py` still passes, since the triggers come from the same `findWordWindow`.
- Real frames extracted at `trigger−1`, `trigger+4` and `trigger+9`.

---

## C. Upstream `remotion-dev/skills` compared with the local skills

### Layout

**At tag v4.0.489**, the skills live in `packages/skills/skills/`:

- `remotion-best-practices/SKILL.md` is now only a **router** to sub-skills: `remotion-markup`, `mediabunny`, `remotion-captions`, `remotion-create`, `remotion-interactivity`, `remotion-render`, `remotion-saas`.
- `remotion-markup/` holds these rule files: `3d, audio-visualization, audio, calculate-metadata, compositions, effects, embedding-videos, ffmpeg, gifs, google-fonts, html-in-canvas, images, light-leaks, local-fonts, lottie, map, mapbox, maplibre, measuring-dom-nodes, measuring-text, parameters, sequencing, sfx, silence-detection, timing, transitions, trimming, voiceover`.
- `remotion-render/` holds `SKILL.md` and `transparent-videos.md`.
- `remotion-create/` holds `tailwind.md` and `video-layout.md`.

**At HEAD of github.com/remotion-dev/skills** (may postdate 4.0.489), the same tree lives under `skills/remotion-best-practices/<sub>/REFERENCE.md`, plus top-level copies. HEAD adds these files to `remotion-markup`: `arabic-text, color-correction, connected-compositions, cropping, motion-blur, multi-scene-video, text-highlights, timing-props, video-editing, video-matting`. It also adds the sub-skills `remotion-docs, remotion-elements, remotion-license, remotion-maps, remotion-multimedia, remotion-studio, remotion-upgrade`, and `remotion-render/opentimeline.md`.

**Locally**, `.claude/skills/remotion/references/` and `.claude/skills/remotion-best-practices/rules/` are **the same content** (`diff -rq` differs only in the charts asset). Both are the **older flat 28-rule layout**, from before the markup/render split.

### Upstream rules that would change how this project writes components

1. **"Use `interpolate()` over `spring()`. Use `Easing.bezier()` …; `Easing.spring()` if you want springs"** (tag, `remotion-markup/SKILL.md`).
   - **The local `timing.md` still teaches `spring()` first**, with "`{damping: 200}` recommended". That contradicts both upstream and this project's own `verify_motion_quality.py` and measured-curve rule.
   - **Replace the local `timing.md`** with the tag version.
   - `Easing.spring()` exists in the installed `remotion` (`easing.d.ts`). It gives a spring feel *inside* `interpolate`, without a `spring({` call.
2. **"CSS transitions or animations are FORBIDDEN"** (and so are Tailwind animate classes). The project is clean: the only hit is `transition: "none"` in `WorkflowDiagram.tsx`. Consider adding this check to `verify_motion_quality.py` (grep for `transition:` with a non-`none` value, `animation:`, and `@keyframes`).
3. **Prefer the separate `scale` / `translate` / `rotate` CSS properties, with `interpolate` written inline in `style`, over `transform` template strings** (tag, `SKILL.md` and `timing.md`).
   - The only effect is that values become editable in Studio; nothing changes in the render.
   - The project has 57 `` transform: `…` `` strings. **Do not convert them mechanically**: the separate properties always apply in the fixed order translate → rotate → scale, while a transform string applies in the order written.
   - Use the separate properties for new code only.
4. **Video embedding now defaults to `<Video>` from `@remotion/media`, not `<OffthreadVideo>`** (tag, `SKILL.md` and `embedding-videos.md`). For this machine, **stay on `<OffthreadVideo>`**:
   - `@remotion/media` decodes inside each Chrome tab using WebCodecs/mediabunny.
   - Its cache defaults to 50% of available memory, with a floor of 500 MB and a ceiling of 20 GB, per Context7 `media/cache.mdx`.
   - So it is not a memory win, and switching would need a re-verification pass.
   - Note that the local `videos.md` *already* tells agents to use `@remotion/media`, which conflicts with this project's code. Add a local override note.
5. **Install `@remotion/*` with `npx remotion add <pkg>`**, which pins the matching version. The tag drops the bun/yarn/pnpm variants.
6. **A one-frame render check (`npx remotion still <id> --scale=0.25 --frame=30`)** is upstream's recommended verification. It is a far cheaper way to follow this project's verify-renders-visually rule than full renders.
7. **Name your `Sequence`s** (`name="Panel 3"`), and use `<Interactive.Div name=…>` for elements you want draggable in Studio. `Interactive` is exported at 4.0.489. This is a Studio convenience only.
8. **`<Sequence layout="none">`** is for inline content. `premountFor` was removed from the upstream sequencing examples, and in the installed `Sequence.js` it is **inert during renders** (`!env.isRendering`). The three `premountFor` mentions in the local `sequencing.md` are preview-only advice.
9. **Transitions** (tag `transitions.md`): this is new compared with the local copy.
   - `TransitionSeries.Overlay` covers a cut without shortening the timeline (for example `@remotion/light-leaks`).
   - The rule that an overlay cannot be adjacent to a transition.
   - The local copy also lacks `iris`, `none`, custom presentations, and `Sequence.offset`.
10. **Fonts:** upstream's order is `@remotion/google-fonts` first, then `@remotion/fonts` `loadFont()`. This project's FontFace + `delayRender` + `cancelRender` in `src/typography.ts` is the documented "manual" equivalent, and it is fine. **What's missing is a fonts-ready gate for text measurement** (see D).
11. **Effects** (tag `effects.md`, about 60 built-ins like `glow()`, `chromaticAberration()`, `zoomBlur()`, `lightLeak()`, plus `createEffect()`). They come from `npx remotion add @remotion/effects` (also `@remotion/light-leaks` and `@remotion/starburst`) and are applied through an `effects={[…]}` prop.
    - They work **only on canvas-based components**: `<Video>` from `@remotion/media`, `<Solid>`, `<CanvasImage>` and `<HtmlInCanvas>`. **They do not work on `<OffthreadVideo>`** or on plain DOM panels, unless those are wrapped in `<HtmlInCanvas>`, which has the `isSupported` limitation from B.
    - The WebGL2 effects need **`Config.setChromiumOpenGlRenderer('angle')`** (or `--gl=angle`) in renders. That is the one case where `--gl` should change. `createEffect({backend: "2d"})` avoids WebGL.
    - Upstream's own priority order is plain HTML/CSS/SVG/filter/mask first, and effects second.
12. **Video layout** (tag `remotion-create/video-layout.md`). This is the upstream rule set closest to this project's split-screen reels:
    - **Safe area:** keep key text at least **80 px from the sides** and **100 px from the top and bottom** at 1080 wide. `typography.ts` uses `SAFE.left = 65`, which is tighter than upstream's 80. Its top and bottom margins (288/672) are already far stricter.
    - **Minimum text sizes at 1080 wide:** headline **84 px**, important supporting text **44 px**, labels **32 px**. Compare with the project's `TYPE` table.
    - **Prevent overlap by construction:** readable elements go in flex/grid slots with `gap`; absolute positioning is only for backgrounds, glows and decoration. Elements animate *from* their reserved slot, never into another element's space. Text of unknown length must be given room to wrap.
    - **One focal point per frame; solve crowding with time** (reveal in sequence), not by shrinking text.
    - **Pre-render check:** inspect one representative frame at normal size. "Would it make sense if seen for less than one second?"
13. **[HEAD] `text-highlights.md`:** `@remotion/rough-notation` (`<Highlight>`, `<Circle>`, `<Underline>`, `<StrikeThrough>`…), with `progress` driven by `useCurrentFrame()`. This is a candidate for keyword emphasis, but check that the package exists at 4.0.489 before adding it.
14. **[HEAD] `cropping.md`:** the `cropLeft`/`cropRight`/`cropTop`/`cropBottom` ratio props on `<Img>`, `<Sequence layout="absolute-fill">` and `@remotion/media` `<Video>`, and "do not combine with `clipPath`". These are Studio-editable; verify them against the installed `.d.ts` before use.
15. **[HEAD] items to ignore at 4.0.489:**
    - `<Track>` is not exported by the installed `remotion`.
    - The `motionBlur` prop on transitions is absent at the tag.
    - `@remotion/motion-blur`'s `HtmlInCanvasMotionBlur` needs HtmlInCanvas.
    - `Interactive.create()` and the `video-editing.md` "one source component per clip" pattern are Studio-editing patterns.
    - Timing props (`from`/`trimBefore`/`durationInFrames`) directly on `<Img>`: the installed `Img.d.ts` does have `trimBefore`, so verify the type before using.

### What's missing locally (by priority)

- **Most urgent:** an updated `timing.md` (interpolate plus bezier first, no spring default).
- **Also needed:**
  - an updated `transitions.md` (Overlay, rules, custom presentations, the HTML-in-canvas warning);
  - an updated `measuring-text.md` (`fitTextOnNLines`, the fonts-ready gate);
  - a project override note in `videos.md` ("this project uses `<OffthreadVideo>`; `@remotion/media` is not installed").
- **Missing entirely:** `effects.md`, `light-leaks.md`, `html-in-canvas.md`, `ffmpeg.md`, `silence-detection.md`, `parameters.md`, `remotion-render` (render flags and transparent video).

The local skills are vendored, upstream-managed content. Update them with the upstream mechanism (`npx skills add remotion-dev/skills`) rather than hand-editing, or put project-specific overrides in the project's own `dach-reels` skill.

---

## D. `@remotion/layout-utils` at 4.0.489

This package is **not installed**. Add it with `npx remotion add @remotion/layout-utils`. Exports (`src/index.ts` at the tag): `measureText`, `fitText`, `fitTextOnNLines`, `fillTextBox`, and the types `Dimensions` and `TextTransform`.

```ts
measureText({ text, fontFamily, fontSize, fontWeight?, letterSpacing?, fontVariantNumeric?, textTransform?,
              validateFontIsLoaded?, additionalStyles? }): { width: number; height: number }

fitText({ text, withinWidth, fontFamily, fontWeight?, letterSpacing?, fontVariantNumeric?, textTransform?,
          validateFontIsLoaded?, additionalStyles? }): { fontSize: number }
// = withinWidth / measureText(..., fontSize: 100).width * 100 — single line (white-space: pre), no max → cap it yourself

fitTextOnNLines({ text, maxLines, maxBoxWidth, fontFamily, fontWeight?, letterSpacing?, fontVariantNumeric?,
                  textTransform?, validateFontIsLoaded?, additionalStyles?, maxFontSize? /* default 2000 */ })
  : { fontSize: number; lines: string[] }   // binary search, splits on ' ' only

fillTextBox({ maxBoxWidth, maxLines }).add({ text, fontFamily, fontSize, ... }): { exceedsBox: boolean; newLine: boolean }
```

How measuring works:

- It appends an off-screen `<span>` (`inline-block`, `position: absolute`, `top: -10000px`, `white-space: pre`) to `document.body` and reads `getBoundingClientRect()`.
- It works **in the browser only**; it throws in Node.
- Padding and border are not modelled. Upstream says to use `outline` instead of `border` on measured text.

**Font-loading caveats:**

1. **Results are cached in a module-level `Map`.** The key is text, family, weight, size, letterSpacing, textTransform and additionalStyles, and it does not include whether the font was loaded. A measurement taken while the fallback font is active is **cached for the life of the tab**, so every later frame uses the wrong size. (`fontVariantNumeric` is also missing from the key.)
2. **`src/typography.ts`'s `delayRender` holds the *screenshot*, but not React rendering.** A component that calls `fitText` during render can still run before `document.fonts` has the face. The docs' answer (`layout-utils/best-practices.mdx`) is a gate that **does not mount** measuring children until the fonts are loaded.
3. **`validateFontIsLoaded: true`** measures a second time with the fallback font, and throws if the two widths match while the computed family differs. This needs more than 4 unique characters.
   - Pass a **single family name** ('InterV'), not the `FONT_UI` stack.
   - With a stack, an unloaded 'InterV' silently falls back to 'Inter' or `-apple-system`, so the check proves nothing.
4. Keep `fontWeight`, `letterSpacing` and `textTransform` identical between the measurement and the rendered element.

### IMPLEMENT D (untested)

```ts
// src/typography.ts — expose the promise it already builds
export let fontsReady: Promise<void> = Promise.resolve();
if (typeof window !== "undefined" && typeof FontFace !== "undefined" && !window.__veFontsRequested) {
  window.__veFontsRequested = true;
  const handle = delayRender("Loading project fonts (typography.ts)");
  fontsReady = Promise.all(FACES.map(/* …unchanged… */)).then(() => undefined);
  fontsReady.then(() => continueRender(handle)).catch((err) => cancelRender(err));
}
```

```tsx
// src/WaitForFonts.tsx — mount measuring children only after fonts are in document.fonts
import React, { useEffect, useState } from "react";
import { cancelRender, useDelayRender } from "remotion";
import { fontsReady } from "./typography";

export const WaitForFonts: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [ok, setOk] = useState(false);
  const { delayRender, continueRender } = useDelayRender();
  const [handle] = useState(() => delayRender("WaitForFonts"));
  useEffect(() => {
    fontsReady.then(() => { setOk(true); continueRender(handle); }).catch((e) => cancelRender(e));
  }, [continueRender, handle]);
  return ok ? <>{children}</> : null;
};
```

```tsx
// usage: auto-fit a hook/caption line inside the safe width
import { fitTextOnNLines } from "@remotion/layout-utils";
import { SAFE_WIDTH, TYPE } from "./typography";

const HookLine: React.FC<{ text: string }> = ({ text }) => {
  const { fontSize, lines } = React.useMemo(() => fitTextOnNLines({
    text, maxLines: 2, maxBoxWidth: SAFE_WIDTH, fontFamily: "AntonV", fontWeight: 400,
    maxFontSize: 120, validateFontIsLoaded: true,
  }), [text]);
  return <div style={{ fontFamily: "AntonV", fontWeight: 400, fontSize: Math.max(fontSize, TYPE.captionMin) }}>
    {lines.map((l, i) => <div key={i}>{l.trim()}</div>)}
  </div>;
};
// <WaitForFonts><HookLine text={pkg.hook_text} /></WaitForFonts>
```

---

## Top concrete changes (summary)

1. **Cap the `<OffthreadVideo>` cache** in `render_reel.py`: `--offthreadvideo-cache-size-in-bytes=268435456`. The default is about 50% of what sysinfo calls available, which is about 2.2–2.5 GB on this Mac by `vm_stat`. It is only released below 100 MB free, which makes it the likely main source of swap growth. Also pass `--offthreadvideo-video-threads=1` (correct flag name), `--concurrency=1`, `--disallow-parallel-encoding`, `--jpeg-quality=90`, `--x264-preset=veryfast --crf=16` (or VideoToolbox: `--hardware-acceleration=if-possible --video-bitrate=30M` with no `--crf`), and `--log=verbose`. Add a swap guard. Confirm with the RSS and swap protocol.
2. **No-op settings to know about:** `REMOTION_TMPDIR`, `--media-cache-size-in-bytes`, and (at current freemem) the parallel-encoding flag. `TMPDIR` correctly moves frames, profile and bundle to the SSD. The webpack cache (334 MB) and Chrome (193 MB) stay in `remotion/node_modules` on the internal disk.
3. **Transitions:** the zero-dependency pluggable `panelTransitionStyle` (B-1) can ship today. After `npx remotion add @remotion/transitions`, use B-2/B-3 for word-timed panels: `d[i] = gap[i] + T[i]` and `T[i] ≤ gap[i+1]` keep the total length fixed. Use the custom `lift()` presentation for today's exact look (`fade()` is opacity-only), and `linearTiming` with `MEASURED_ENTER_EASING` for the others. Avoid the 11 HTML-in-canvas WebGL presentations and the HEAD-only `motionBlur` prop.
4. **Skills:** the local skills are the old flat layout. Their `timing.md` pushes `spring()`, against both upstream and this project's linter. Their `videos.md` pushes `@remotion/media`, against this project's `<OffthreadVideo>`. Update them through the upstream mechanism and add project overrides.
5. **layout-utils:** gate every `measureText`/`fitText`/`fitTextOnNLines` call behind a `fontsReady` / `WaitForFonts` mount gate. Measure with a single family name and `validateFontIsLoaded: true`, because a fallback-font measurement is cached for the life of the tab.
