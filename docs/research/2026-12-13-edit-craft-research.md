# Edit-Craft Research Report — DACH split-screen talking-head Reels/Shorts
Date: 2026-12-13 · Scope: gaps vs. existing specs (ANIMATION-SYSTEM.md, HOOK-SYSTEM.md, SCRIPT-SYSTEM.md, dach-video-kurgu-rehberi.md, ADVANCED-MOTION-TECHNIQUES.md, captionStyles.ts, designTokens.ts) · Read-only research, no project files changed.

## Evidence-tier legend (applies to every number below)
- **[P]** = primary source (platform doc / standards body / official license page), fetched or quoted.
- **[C]** = third-party consensus (multiple tool vendors/blogs agree; no primary page found).
- **[D]** = my own derivation (arithmetic from P/C values + this codebase's real constants). Verify on device.
- **[NO-EVIDENCE]** = widely repeated claim with no traceable data; treated as craft opinion only.

Honest caveat: almost all "retention data" in the short-form space is vendor-blog material (OpusClip, CapCut, vidIQ, etc.) with unnamed datasets. Figures like "pattern interrupts every 4 s → 58 % vs 41 % retention" are **not** presented as data here.

## Codebase facts found during research (these drive several recommendations)
1. **Seam is at 40 %, not 48 %.** `remotion/src/SplitScreenReel.tsx`: `SEAM_FRACTION = 0.4` → seam at **y = 768 px**. CLAUDE.md / brief still say 48 % (doc drift). All px values below use **768**.
2. **The caption font is not loaded.** `SeamCaption.tsx` asks for `'Inter', -apple-system` weight 800, but `remotion/public/fonts/` only holds `PixelifySans-Medium.ttf`; no `@font-face`/`@fontsource`/Google-Fonts loader for Inter exists anywhere in `remotion/src` or `package.json`. Captions therefore render in whatever system fallback headless Chrome picks (non-deterministic across machines). `designTokens.ts` `lightTokens.font.sans` has the same problem.
3. **No hook band exists in the default layout.** `SplitScreenReelComposition` renders only `PanelSequencer`, the video, `SeamCaption`, `TopCTABar`, `BrandBadge`. HOOK-SYSTEM §4 / ANIMATION-SYSTEM M2 require a hook band (K3) — it is specified but not built for split-screen.
4. **Safe-zone collisions already in code:** `TopCTABar` at `top: 8%` (≈154 px) with `fontSize: 24`; `ListChip` at `top: 12%` (≈230 px); `WordCaptions` (DachReel path) at `bottom: 18%` (≈ y 1574, inside the bottom UI). Panel text sizes of **18–24 px** in `BrandCardPanel`, `StrikeCardPanel`, `ObjectShowcasePanel`, `PixelTerminalPanel`, `PromptBarPanel`, `UIScreenshotPanel`.
5. **No audio layer** in `remotion/src` (no `<Audio>`); master target −14 LUFS / −1 dBTP enforced by `pipeline/qc_export.py`; voice chain applied once (enhance_audio.py).
6. **Doc conflict:** `docs/dach-video-kurgu-rehberi.md` §7 still says "Arka plan müziği: düşük ses seviyesi…" — contradicts the owner's standing no-music rule. Flag for owner; do not silently edit.

---

## 1. UI safe zones in 1080×1920 (2025/2026)

**Findings**
- **Instagram Reels:** Meta states the margins as percentages in its Reels ads guide: **top 14 % (≈269 px), bottom 35 % (≈672 px), sides 6 % (≈65 px)** [C — attributed to Meta's ads guide by Socialync, Hopper, Inro; Meta's current help page ("Text-Overlays und Safe Zones für Werbeanzeigen in Stories und Reels", facebook.com/business/help/980593475366490) states the rule in words only; I could not fetch numeric text from it]. Some sources add "bottom 40 % if an ad carries a disclaimer". **Meta publishes no organic-Reels figure** — ad values are the de-facto standard.
- **TikTok:** TikTok's own Creative Best Practices page defers to "ad specifications" and gives no px [P, fetched]. Third-party measurements of TikTok's template: **top 240 px, bottom 660 px, sides 120 px; right column widens to ~300 px from y ≈ 840 down** (like/comment/share stack) [C — ManyPixels, Adkit]. Other templates say top 150–160, bottom 440 — they vary by ad type; TikTok's TopView page notes RTL/LTR and stage-specific zones [P].
- **YouTube Shorts:** no official numeric spec found. Third-party: **top 288 px, bottom 422–672 px, left 48–65 px, right 120–192 px** [C, wide spread].
- Practical consensus: the **vertical middle band** is the only region clean on all three apps; right-hand action column is the most frequent occluder of centred-but-wide text.

**Union (conservative, all three platforms) [D]:**
| Edge | px | Note |
|---|---|---|
| Top | **288** (hard min 240) | YT 288 is the max of the three |
| Bottom | **672** → content text must end at **y ≤ 1248** | IG/YT 35 % |
| Left | **65** | |
| Right | **120** for y < 840; **192** for y ≥ 840 | TikTok/YT action stack |
| → **Critical-text box** | **x 65–960, y 288–1248** (895 × 960 px) | |

**Consequence for this layout [D]:** the top panel (0–768) loses its upper **288 px** to platform UI (search bar, "Reels" header, camera icon, gradient scrim). Usable panel text band = **y 288–720** (432 px). Decorative/ambient motion may fill 0–288, but no titles, numbers or brand names there. Face region 768–1920: everything below y 1248 is under username/caption/audio UI — fine for chin/hands, never for text.

**IMPLEMENT:**
```ts
// remotion/src/safeZones.ts (new)
export const SAFE = { top: 288, topHardMin: 240, bottom: 672, left: 65,
  rightUpper: 120, rightLower: 192, rightSplitY: 840,
  textBox: { x0: 65, x1: 960, y0: 288, y1: 1248 } };
```
- Add a dev-only `<SafeZoneOverlay/>` (semi-transparent red over 0–288, 1248–1920, x>960) toggled by a prop; render one still per job for QC.
- `TopCTABar`: move from `top: 8%` → `top: 300px` (or render inside the panel band), font 24 → **≥ 40 px**.
- `ListChip`: `top: 12%` → **`top: 300px`**, `left: 65`.
- `WordCaptions` (DachReel): `bottom: 18%` → caption **center at y ≈ 1050–1150** (i.e. `top: 56%`), never below 1248.
- Panel components: no text whose bounding box enters y < 288 or x > 960 (for y ≥ 840: x > 888).
- Add a check to `qc_export.py`'s report: "safe-zone still rendered: yes/no" (manual visual gate).

---

## 2. Caption typography for retention

**Findings**
- Captions matter: Verizon Media × Publicis Media (Apr 2019, n≈5,600 US): **80 %** more likely to watch a whole video when captions available; **69 %** watch with sound off in public, **25 %** in private [C — study widely reported by 3Play Media, NextTV, StreamingMedia; original PDF not fetched].
- Reading speed: Netflix German guide — **max 42 chars/line, max 2 lines, ≤ 17 chars/second (adult)**; break at grammatical boundaries, **bottom-heavy pyramid**, **never hyphenate a word across lines** unless already hyphenated; numbers 1–12 spelled out, >12 digits; space between number and unit ("14 %"); thousands separator "." for ≥5 digits; **ALL CAPS: "ß" becomes "SS"**; italics only for stressed words [P, fetched partnerhelp.netflixstudios.com/hc/en-us/articles/217351587]. TikTok: text overlays at **5–10 words/second** reading rate [P, ads.tiktok.com creative-best-practices]. (Burned-in short-form captions run faster than Netflix because they are word-synced to audio — the viewer reads *and* hears.)
- Short-form craft consensus [C — Opus, Kapwing, Rev, Captions.ai]: bold geometric/grotesk sans (Montserrat, Inter, Poppins, "The Bold Font"/Komika-style for entertainment), **1–4 words per chunk**, **3–4 px black stroke** on white/yellow, or a dark pill; one highlight colour for the active/keyword word; size ≈ **7–10 % of frame height for headline captions** is quoted but that's for big "Hormozi-style" single-word captions; centre or middle-third placement.
- "Hormozi-style" (category): ALL CAPS, 1–3 words, heavy weight (800–900), thick stroke, active word in yellow/green, pop-scale per word. "Clean/editorial" style: sentence case, 2–5 words, no stroke but dark pill or strong shadow, highlight via colour only. For DACH educational content the editorial style fits the owner's "sakin ama diri" tone better.

**German-specific [D + P]:**
- **Sentence case, not ALL CAPS.** German capitalises all nouns — the case pattern is a parsing cue (e.g. "Arm"/"arm"). ALL CAPS removes it and forces ß→SS [P Netflix]. Use ALL CAPS only for 1–2-word hook bands/labels.
- **Character budget, not word budget.** German averages noticeably longer words than English, and compounds hit 20–28 chars ("Automatisierungsworkflow" 24, "Kundenakquisitionsprozess" 25). `SeamCaption`'s fixed `MAX_WORDS_PER_GROUP = 3` can yield 35+ chars.
- **Glyph-width math [D]:** Inter ExtraBold/Black lowercase-mixed advance ≈ 0.56–0.60 em. Usable width at the seam (y 768, above the action column) = 1080 − 2·65 = **950 px**. At 68 px font → ≈ 39 px/char → **~24 chars/line**. At 60 px → ~27 chars. A 25-char compound at 68 px ≈ 975 px → overflows ⇒ need fit-to-width.
- **Hyphenation:** Chrome supports `hyphens: auto` (since 55) and `hyphenate-limit-chars` (since 109) [C — caniuse/web-features]; requires `lang="de"`. **Unverified in Remotion's headless Chrome Shell** (dictionary availability differs by OS/build) — render one still with a long compound before relying on it. Deterministic alternative: insert `&shy;` (U+00AD) via a German hyphenation pattern library at package-generation time, only for words > 16 chars. But note Netflix says *never* hyphenate across lines — for 1–2-line captions, **shrink-to-fit beats hyphenation**; hyphenate only as last resort.
- Font must include full Latin-1 (ä ö ü ß Ä Ö Ü, „ " quotes, €). All Google-Fonts candidates below do. **Bebas Neue is caps-only — unusable for German captions.** Wide fonts (Montserrat) burn character budget; narrower grotesks (Inter Tight, Archivo) fit ~10–15 % more chars.

**Freely-licensed font picks (SIL OFL, Google Fonts):**
| Role | Font | Weight |
|---|---|---|
| Captions (default) | **Inter** / **Inter Tight** (narrower) | 800–900 |
| Captions alt. | Archivo (variable width) / Manrope | 800 |
| Hook band / big titles | **Anton** (condensed, OFL) or Archivo Black | 400 (Anton) / 900 |
| Mono (terminal panels) | JetBrains Mono (OFL) — already referenced but also not bundled | 500–700 |

**IMPLEMENT:**
- Bundle `Inter-ExtraBold.ttf`, `Inter-Black.ttf` (or variable `InterVariable.ttf`), `Anton-Regular.ttf`, `JetBrainsMono-*.ttf` + OFL.txt into `remotion/public/fonts/`; load with the same plain `@font-face` + `font-display: block` pattern as `motion/panels/fonts.ts` (NOT `@remotion/fonts` — known NetworkError here).
- `SeamCaption.tsx` spec:
  - `fontSize: 68` (floor 56 via `@remotion/layout-utils` `fitText`/`measureText`, width 950), `fontWeight: 900` (Inter) / 800 (Inter Tight), `lineHeight: 1.08`, `letterSpacing: -0.01em`.
  - Stroke: `WebkitTextStroke: '7px #000'` + `paintOrder: 'stroke fill'` (stroke sits outside the fill) **plus** `textShadow: '0 4px 14px rgba(0,0,0,0.55)'`. (≈10 % of font size is the usual stroke ratio for 1080-wide.)
  - Colour: inactive words `#FFFFFF`; **active word** `#FFD84D` (warm yellow) or the project accent `#E3A583`/terracotta only if contrast ≥ 4.5:1 against the stroke — colour flip is instantaneous (frame-exact), which is consistent with M1's hard-swap rule (no motion, no fade). Keyword emphasis (`keyword_emphasis`) = accent colour + 1.0 scale (no size jump → no layout jitter).
  - Grouping: replace `MAX_WORDS_PER_GROUP = 3` with **≤ 3 words AND ≤ 24 chars per line, ≤ 2 lines, ≤ 32 chars per group**; break on punctuation and pauses > 0.25 s (existing `PAUSE_GAP_SEC`); never orphan a 1–2-letter word on line 1 (pyramid rule).
  - Sentence case; ALL CAPS allowed only in hook band.
  - Numbers: follow Netflix DE — digits are fine in captions for impact (exception: space-limited), "14 %" with thin/normal space, "31.247".
- `captionStyles.ts`: replace `fontFamily: "sans-serif"` in all 5 presets with the bundled family; raise sizes 40–46 → **60–72**.
- Owner decision flagged: any per-word "pop/scale" (Hormozi-style) conflicts with M1 hard-swap + no-spring rule. Recommend keeping hard swap + colour-only highlight.

---

## 3. Hook visuals (0–3 s)

**Findings**
- TikTok [P]: "Introduce your content proposition in the **first 3 seconds**"; "Prioritize your hook in the **first 6 seconds**". Older TikTok Creative Codes: ~**90 % of ad-recall impact captured in first 6 s** [C/P-secondary]. The often-quoted "63 % of highest-CTR TikTok ads highlight key message in first 3 s" traces to TikTok but I could only confirm it second-hand [C].
- YouTube: from 24 Aug 2026, Shorts "views" count from the first frame; the stricter "engaged view" (plays for some seconds) drives most analytics; Studio exposes **"Viewed vs. swiped away"** % [P — support.google.com/youtube/answer/12220281; blog.youtube "engaged views explained", read via search snippet only]. ⇒ frame 0 is literally the start of the measured funnel.
- Instagram (Mosseri, 2025): top ranking signals = **watch time, likes per reach, sends per reach** (sends weigh more for non-follower reach) [C — direct quotes reported by Social Media Today/Buffer]. Trial Reels lets you test on non-followers first.
- Craft consensus [C]: stack three hook channels (spoken + on-screen text + visual motion) in the first second; face visible early (TikTok-cited "person in first 2 s" claim — unverified [C]).

**Gaps vs existing specs:** HOOK-SYSTEM already covers formulas, first-frame rules, re-hook. Missing: the **actual hook-band component in split-screen**, its px/typography, and a word-count/reading-time rule.

**IMPLEMENT (new `HookBand.tsx` in SplitScreenReel, timing per existing M2):**
- Text: distilled hook, **3–7 words, ≤ 32 chars**, sentence case or ALL CAPS (caps OK here: 1 line, no ß issue — if word has ß, use sentence case).
- Reading-time check: on-screen ≥ max(1.5 s, words / 4 w/s) and ≤ M2's 4.6 s. (4 w/s is a conservative point inside TikTok's 5–10 w/s band, chosen because viewers also read the seam caption simultaneously [D].)
- Position: **inside the panel band**, centred, block centre **y ≈ 420–520**, max width 900 px, never below y 700 (keeps clear of seam caption) and never above y 288.
- Type: Anton 96–120 px or Inter Black 84–96 px; white on a solid pill `rgba(15,15,20,0.88)` radius 20, padding 20×32, or black-on-cream (`#F3EFE7` / `#1D2333`) matching lightTokens.
- Motion: M2 exactly (enter frames 0–9 translateY −28 → 0; exit 7 f). **Exception for frame 0** (HOOK-SYSTEM first-frame-as-cover): render the band fully visible at frame 0 — skip the entrance for the cover frame, same reasoning as `PanelSequencer` idx 0.
- Visual hook options (pick 1, rotate across jobs): (a) panel already in Ken-Burns motion at frame 0 (existing rule); (b) one **push-in on the face 1.00 → 1.06 over the hook** (Hook.tsx currently 1.03 in DachReel only — not applied to split-screen); (c) physical prop/screen in hand at frame 0 (script-time note `[PROP]`); (d) "result-first" panel (end state shown first, then rewound).
- Pattern-interrupt at hook end (≈ 2.5–3.5 s): first panel switch or first punch-in cut lands here — gives the eye a new event exactly where swipe-aways peak [D].
- Audio: speech within first 100 ms (already HOOK-SYSTEM); no SFX at frame 0 that masks the first word.

---

## 4. Intro and outro / CTA

**Findings**
- No primary platform doc explicitly says "branded intros hurt", but TikTok's own guidance ("proposition in first 3 s") and YouTube's first-frame view counting [P] make any non-content intro time a direct loss. Universal creator-education consensus: **no logo sting/intro on Shorts/Reels** [C].
- Outro: viewer completion and rewatch count toward watch time (IG/TikTok/YT). A loop (ending flows into the start) can raise replays; platforms have **not** said loop count itself is weighted [C — CapCut, vidIQ, Vimeo]. Two loop types: **visual loop** (last frame ≈ first frame) and **narrative loop** (last line re-contextualises/leads into the first). Seam failures: subject position, framing, motion direction, light, **audio click/gap** [C].
- CTA mechanics already defined in SCRIPT-SYSTEM (single CTA, "Kommentiere [WORT]…", no "link in bio"). IG: sends per reach is a top signal [C/Mosseri] → a "send this to someone who…" CTA aligns with the ranking signal, alternative to comment-keyword CTA.
- "Thanks for watching"/subscribe end cards: dead air → completion-rate drop [C].

**IMPLEMENT:**
- **Intro:** 0 frames. Brand presence only as the existing small `BrandBadge` (keep ≥ 65 px from edges, y ≥ 288, ≤ 64 px tall, opacity ≤ 0.85) or nothing. Guide §8 already says "ilk 1 sn köşe filigranı" — recommend dropping it in the first 3 s to keep the cover frame clean.
- **CTA duration:** spoken CTA 2.0–4.0 s; on-screen CTA appears at CTA's first word (via word_timings, not `0.9 × duration_target_sec` — current code uses a fixed 90 % fraction of the *package* duration, which can drift from real speech), stays until the end.
- **CTA visual:** inside panel band, y 300–620, 44–56 px Inter ExtraBold, keyword in accent pill (e.g. „VIDEO"), max 1 line + 1 keyword.
- **End:** cut **≤ 6 frames (0.2 s)** after the last word's end (word tail protected per CUT-SYSTEM first 0.20 s, so ≈ 0.2–0.3 s total). No end card, no fade-to-black (a black last frame breaks the loop and reads as "over").
- **Loop option (per job, owner choice):** (a) visual — final panel = same panel type/composition as panel 0; face framing at the last frame equals frame 0 framing (same punch scale); (b) narrative — script ends on a clause that grammatically leads into the hook line (write at script stage, SCRIPT-SYSTEM). Audio: no tail silence > 3 frames; 1-frame (33 ms) fade-out only on the last frame to avoid a click.

---

## 5. Transitions

**Findings** [C — craft consensus; no controlled data exists]
- Talking-head: the **hard cut/jump cut** remains the backbone; static framing is where drop-off happens; a reframe/zoom resets attention. Alternating 5–10 % punch-in already implemented (`apply_punch_in.py`).
- Current/"premium" look (2025–26): hard cuts, subtle punch-ins, **mask/clip-path reveals**, directional pushes/slides with motion blur, match cuts on motion, short crossfades for content panels, kinetic type. 
- Reads dated or "template-y" when overused: star/iris/page-curl/3D-cube wipes, spin transitions, generic light-leak overlays on a talking head, heavy glitch/RGB-split, long dissolves (> 15 f) between talking-head takes, whip pans on a locked-off single camera (no real camera motion to motivate it).
- Glitch is fine **topic-motivated** (bug/error/hack/"falsch"), ≤ 6 frames, ≤ 1× per video. Whip pan is fine between **panels** with lateral content, not on the face.

**IMPLEMENT (30 fps):**
| Transition | Where | Frames | Spec | Frequency |
|---|---|---|---|---|
| Hard cut + punch alternate | face cuts | 0 | scale 1.00 ↔ 1.06–1.10, eye-line anchor 0.35 (existing) | every cut |
| Smash zoom (emphasis) | face, on stressed word | 3–4 in, hold | 1.00 → 1.12, measured curve, **hard cut back** at next cut | ≤ 2 per video, never in first 3 s |
| Crossfade | panel→panel (existing) | 9 | `panelEnter` | default |
| Directional push | panel→panel, sequence/"next step" | 10–12 | outgoing x 0 → −100 %, incoming +100 % → 0, `MEASURED_ENTER_EASING`, `velocityBlurPx` ≤ 12 px | ≤ 1/3 of switches |
| Mask/wipe reveal | panel, reveal "result" | 10–14 | `clip-path: inset()` or circle from cursor point | 1–2 per video |
| Scale-through | panel, "zoom into detail" | 8–10 | outgoing 1.0 → 1.15 + fade, incoming 0.92 → 1.0 | ≤ 1 |
| Glitch | panel only, topic-motivated | 4–6 | 2–3 frames RGB offset ≤ 8 px + 1 frame slice | ≤ 1 |
| Whip | panel only | 6–8 | 40–60 px directional blur peak mid-transition | ≤ 1 |
| **Avoid** | — | — | star/iris/cube/page-curl, light-leak overlays on face, dissolves > 15 f on face | 0 |
- Add `transition` field per `panel_beat` (`crossfade|push|mask|scale|glitch|whip`, default `crossfade`); variety rule: no 3 identical non-crossfade transitions in a row.
- Must still satisfy `verify_motion_quality.py` (no new spring() in card entrances).

---

## 6. Sound design without music

**Findings**
- No platform guidance or controlled study on SFX vs retention found [NO-EVIDENCE]. TikTok recommends sound generically [P]. Craft consensus: SFX on **meaningful** visual events only; whoosh-on-every-cut is a recognised amateur tell [C — Overseeros, Descript].
- Levels (editing-education sites, absolute peak dBFS): dialogue −6 to −12 dBFS peaks; SFX **−10 to −20 dBFS**, rarely above dialogue [C — PremiumBeat, Epidemic Sound, Pixflow]. No source gives an LU offset relative to voice.
- Without music, SFX are more exposed (no bed to mask them) → keep quieter and fewer than in music-backed edits [D].

**Licenses (checked):**
| Source | License | Notes |
|---|---|---|
| Kenney **UI Audio** (50 assets) | **CC0** [P, kenney.nl/assets/ui-audio] | clicks/switches; credit optional |
| Kenney **Interface Sounds** (100 assets) | **CC0** [P, kenney.nl/assets/interface-sounds] | clicks, confirms, drops, "maximize/minimize" swishes |
| Freesound.org | per-file (filter License = CC0) | check each file; avoid CC-BY-NC |
| Pixabay sound effects | **Pixabay Content License** (not CC0): free, commercial OK, no attribution; **no standalone redistribution**; no use in trademarks [P, pixabay.com/service/license-summary] | fine for embedding in videos |
| Mixkit SFX | Mixkit Free License, commercial OK, no attribution — but some items are restricted; check per item [C] | |
| Sonniss GDC bundles | royalty-free, commercial, no attribution (verify current bundle EULA) [C] | best-quality whooshes |
| Higgsfield `search_sound_effects` (available MCP) | check per-asset terms before use | |

**IMPLEMENT (owner decision — music is off, SFX is open):**
- New optional `sfx_cues: [{ word|frame, kind, gain_db }]` in `ReelPackage` (list → write `[]`, never omit, per the standing JSON rule) + `<SfxTrack/>` using Remotion `<Audio>` per cue; store files in `remotion/public/sfx/` (gitignore-safe: small wav/ogg, add license txt).
- Event → sound map: panel switch = soft **whoosh/swish 150–350 ms**, start **2–3 frames before** the visual entrance peak; chip/badge/check = **click/pop 30–80 ms** on frame of entrance; prompt_bar typing = keyboard ticks at **−30 LUFS-ish (barely audible)**, max 1.5 s; counter (M5) = none or one soft tick at landing. **No risers** (they imply music build-ups and fill speech gaps unnaturally).
- Levels [D, from C ranges + −14 LUFS voice master]: SFX **peaks −16 to −20 dBFS**, i.e. roughly **8–12 dB below voice peaks**; clicks −20 to −24 dBFS. Never on top of a stressed word — place in inter-word gaps (word_timings) or ≥ 80 ms away from a word onset.
- Density cap: **≤ 1 SFX per 2.5 s, ≤ 10 per 30 s**, none in the first 0.5 s (protect first word).
- Order of operations: voice chain stays applied once; SFX mixed in Remotion; re-run `qc_export.py` loudness (sparse SFX shift integrated LUFS < 0.3 LU — verify; −1 dBTP limiter must hold).
- Fix guide §7 music line (owner decision).

---

## 7. Retention pacing

**Findings**
- No primary/peer-reviewed data gives an "every N seconds" visual-change number for Shorts. Vendor claims range 2–7 s; 4–7 s appears more often than 2–3 s [NO-EVIDENCE/C]. General film ASL ≈ 4 s (HubSpot quoting a filmmaker) [C].
- Benchmarks [C, vendor datasets]: median Shorts average view-through ~45 % (Quso, ~508 k posts); target ≥ 70 % completion for < 30 s videos (Sendible).
- **Progress bars:** no independent evidence they lift completion (only a vendor selling the feature claims so) [NO-EVIDENCE]. Burned-in bars also collide with the bottom UI / IG's native scrubber. → Skip.
- Numbered lists on screen: HOOK-SYSTEM §5 already requires numbered steps when a number is promised — consistent with consensus [C].
- Emoji: no evidence; craft consensus = sparing, semantic only [C].
- Existing internal rules already conflict mildly: guide §5 (4–6 cuts per 30–40 s, "sakin ama diri") vs ANIMATION M7 (jump cut every 2.5–4 s) vs CUT-SYSTEM (≤ 6 cuts/10 s). These are owner decisions; the reconciliation below uses "visual events", not cuts.

**IMPLEMENT ("visual event" cadence — reconciles the three specs) [D]:**
- Define a *visual event* = any of: face cut (with punch alternation), panel switch, chip/badge entrance, smash zoom, hook band in/out, keyword colour highlight does **not** count.
- Rule: **max gap between visual events ≤ 4.0 s** (≤ 3.0 s in the first 10 s); **min gap ≥ 1.0 s** between overlay events (looser than M7's 1.5 s overlay gap only for *cuts*, not overlays — keep M7's 45-frame overlay rule).
- Panel dwell: **3–6 s** per panel_beat (8–11 beats over 30–45 s already ≈ 4 s ✔). Add a lint: warn if any panel > 7 s or < 2 s.
- Smash zooms ≤ 2 per video; face punch scale alternation every cut.
- Re-hook at 12–18 s (existing) should coincide with a non-crossfade panel transition + optional SFX.
- Progress bar: **do not add**.
- Emoji: max 1 per caption group, only ✅ ❌ ⚠️ ➡️ 💡-class semantic glyphs, never mid-sentence decoration; bundle **Noto Color Emoji (OFL)** for deterministic rendering, or use the existing SVG icon set (`icons.tsx`) instead.
- Implement as `pipeline/verify_pacing.py` (reads package.json + word_timings + edl.json, prints gaps > 4 s).

---

## 8. Text placement on the split-screen layout

**Geometry (current code) [D]:** panel 0–768; seam 768; face 768–1920; platform UI top 0–288, bottom 1248–1920, right column x > 888–960 from y ≈ 840.

| Zone | y range | Allowed content |
|---|---|---|
| Z0 panel-UI-occluded | 0–288 | ambient motion/background only — **no text, no logos, no numbers** |
| Z1 panel text band | 288–700 | panel titles, hook band, CTA, numbers, chips, keywords |
| Z2 seam caption | ≈ 700–840 (block centred at 768) | captions only |
| Z3 face | 840–1248 | **no text ever** (face, eyes, mouth) |
| Z4 lower UI | 1248–1920 | nothing (platform username/caption/audio) |

- Seam caption block: 2 lines × 68 px × 1.08 ≈ 147 px → spans **y ≈ 695–842**. The face crop must keep hair-top ≥ y **860** (≥ 18 px clearance). Re-run the existing hair-top crop simulation after enlarging captions (memory: head-crop priority; fine-tune pending).
- Keywords/titles go in **Z1**, horizontally x 65–960 (right side tolerance in Z1 is 65 px since the action column starts lower — but keep 120 px for TikTok/YT top-right icons in y < 400) [D].
- Panel internal type scale (1080 canvas viewed on ~390 pt phone ≈ 0.36× → 18 px ≈ 6.5 pt, illegible) [D]: **body/labels ≥ 32 px, subtitles ≥ 40 px, titles ≥ 56–64 px, hero numbers ≥ 96 px**; mono/terminal lines ≥ 28 px.
- One emphasis element in Z1 at a time (M-global "max 1 overlay"); never stack a chip and a hook band.

**IMPLEMENT:**
- Fix `SEAM_FRACTION` doc drift: update CLAUDE.md "0-48 %" text to 0-40 % (owner/doc decision) or vice-versa; keep all components reading `SEAM_FRACTION` instead of hard-coded 48 %.
- Panels: wrap text content in a container `paddingTop = max(0, 288 − panelTop)`; i.e. inside the 0–768 panel, text lives in local y **288–700**.
- Raise panel font sizes: `BrandCardPanel`/`StrikeCardPanel` 18 → 32, 30 → 40; `ObjectShowcasePanel` 18/20 → 32; `PixelTerminalPanel` 20/24 → 32; `PromptBarPanel` 22 → 32, 32 → 44; `UIScreenshotPanel` 18 → 32.
- `StatusBadge` at `top: 39%` (≈ 749 px) collides with the seam caption block → move to `top: 620px` or into Z1.

---

## Top-10 ranked changes (impact × effort)
1. **Bundle the caption/UI fonts (Inter/Inter Tight 800–900, Anton, JetBrains Mono — all OFL) via plain `@font-face`.** Today `'Inter'` is not loaded anywhere → captions use a system fallback.
2. **Fix safe-zone violations:** add `safeZones.ts` (top 288, bottom 672, sides 65, right 120/192) + debug overlay; move `TopCTABar` (top 8 %, 24 px) and `ListChip` (top 12 %) to y ≥ 300; `WordCaptions` off bottom 18 %; `StatusBadge` off the seam.
3. **Upgrade `SeamCaption`:** 54 → 68 px (fitText floor 56), weight 900, 7 px outside stroke (`paint-order`) + shadow, active-word yellow colour flip (hard, no motion), sentence case.
4. **German-aware grouping:** ≤ 3 words AND ≤ 24 chars/line, ≤ 2 lines, ≤ 32 chars/group, pyramid breaks, shrink-to-fit before hyphenation; no ALL CAPS in captions (noun-case cue, ß→SS).
5. **Build the missing split-screen `HookBand`:** 3–7 words, Anton 96–120 / Inter Black 84–96 px, centred y 420–520, fully visible at frame 0, M2 timing, reading time ≥ words/4 s.
6. **Panel text legibility:** minimum 32 px body / 56 px titles / 96 px hero numbers; all text inside local y 288–700.
7. **CTA/outro:** CTA triggered from word_timings (not fixed 90 %), y 300–620, 44–56 px; cut ≤ 0.2–0.3 s after last word; no end card/fade-to-black; optional visual/narrative loop.
8. **Pacing lint (`verify_pacing.py`):** visual event every ≤ 4 s (≤ 3 s in first 10 s), panel dwell 3–6 s, ≤ 2 smash zooms; no progress bar.
9. **Panel transition vocabulary:** add `transition` per panel_beat (crossfade 9 f default, push 10–12 f, mask 10–14 f, scale-through 8–10 f, topic-motivated glitch 4–6 f); avoid cube/star/page-curl/light-leaks on face.
10. **Optional sparse SFX layer (owner decision):** `sfx_cues` + `<SfxTrack>`, Kenney CC0 UI/Interface packs, peaks −16 to −20 dBFS (≈ 8–12 dB under voice), ≤ 1 per 2.5 s, placed in word gaps, re-QC loudness. Also flag guide §7's stale background-music line.

## Sources
- Meta Business Help — "Text-Overlays und Safe Zones für Werbeanzeigen in Stories und Reels": https://www.facebook.com/business/help/980593475366490 (numeric text not retrievable)
- Socialync IG Reels safe zones (attributes 14/35/6 % to Meta ads guide): https://www.socialync.io/tools/safe-zones/instagram-reels
- Hopper HQ IG Reel size 2026: https://www.hopperhq.com/blog/instagram-reel-size/
- Inro IG Reels safe-zone checker: https://www.inro.social/tools/instagram-reels-safe-zone-checker
- ManyPixels TikTok ad specs (measured safe zones): https://www.manypixels.co/blog/social-media-design/tiktok-ad-specs
- Adkit TikTok safe zones: https://adkit.so/tools/safe-zones/tiktok
- TikTok TopView specs: https://ads.tiktok.com/help/article/tiktok-reservation-topview
- TikTok Creative best practices (fetched): https://ads.tiktok.com/help/article/creative-best-practices
- TikTok Creative Codes: https://ads.tiktok.com/business/library/Creative_Codes_ENG.pdf
- Socialync YT Shorts safe zones: https://www.socialync.io/tools/safe-zones/youtube-shorts
- Reap — Shorts/Reels/TikTok safe zones: https://reap.video/blog/short-form-video-safe-zones
- YouTube Help — content performance (Viewed vs swiped away): https://support.google.com/youtube/answer/12220281
- YouTube blog — engaged views: https://blog.youtube/inside-youtube/engaged-views-youtube-explained/
- Social Media Today — Instagram algorithm insights 2025: https://www.socialmediatoday.com/news/instagram-shares-algorithm-insights-2025/738034/
- Buffer — Instagram algorithm guide: https://buffer.com/resources/instagram-algorithms/
- Netflix German Timed Text Style Guide (fetched): https://partnerhelp.netflixstudios.com/hc/en-us/articles/217351587
- 3Play Media on Verizon Media/Publicis captions study: https://www.3playmedia.com/blog/verizon-media-and-publicis-media-find-viewers-want-captions/
- Opus caption design/placement: https://www.opus.pro/blog/video-caption-design-placement
- Rev caption font sizes: https://www.rev.com/blog/best-open-caption-font-sizes-for-videos-on-social-media
- Kapwing caption styles: https://www.kapwing.com/resources/social-media-captions-styles-a-complete-guide/
- caniuse hyphens: https://caniuse.com/hyphens ; hyphenate-limit-chars: https://caniuse.com/mdn-css_properties_hyphenate-limit-chars ; MDN: https://developer.mozilla.org/docs/Web/CSS/hyphenate-limit-chars
- CapCut seamless loops: https://www.capcut.com/create/seamless-loop-videos-continuity-techniques ; loop count: https://www.capcut.com/create/short-form-video-loop-count
- vidIQ looping Shorts: https://vidiq.com/blog/post/double-youtube-watch-time-looping-shorts
- Opus talking-head guide: https://www.opus.pro/blog/talking-head-videos-guide ; CapCut cut types: https://www.capcut.com/create/video-transitions-crossfade-hard-cut-jump-cut
- PremiumBeat audio levels: https://premiumbeat.com/blog/how-to-set-audio-levels-for-video ; Epidemic Sound mixing: https://www.epidemicsound.com/blog/audio-editing-techniques/ ; Pixflow: https://pixflow.net/blog/audio-mixing-premiere-pro/ ; Overseeros YouTube sound design: https://www.overseeros.com/blog/youtube-sound-design
- Kenney UI Audio (CC0, fetched): https://www.kenney.nl/assets/ui-audio ; Interface Sounds (CC0, fetched): https://kenney.nl/assets/interface-sounds
- Pixabay license summary (fetched): https://pixabay.com/service/license-summary/
- Mixkit license info: https://mixkit.co/llm-info/ , https://mixkit.co/terms/
- Quso retention benchmarks: https://quso.ai/research/video-retention-benchmarks ; Sendible video metrics: https://www.sendible.com/insights/video-metrics ; HubSpot short-form psychology: https://blog.hubspot.com/marketing/short-form-video-psychology
- Zubtitle (progress-bar vendor claim, no data): https://zubtitle.com/blog/why-mid-form-video-is-making-a-comeback-on-tiktok-and-reels
