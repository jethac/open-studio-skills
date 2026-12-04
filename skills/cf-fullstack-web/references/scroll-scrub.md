# scroll-scrub — the animated website (`Animation mode: animated-website`)

This is the **animated website** pattern. The visitor's scroll plays a
generated film while the page's semantic chapters read over it. By default that
is ONE continuous film (`single-shot`); a multi-scene seam-locked chain is
opt-in. It is the reference for any brief that asks for a scrollable world,
continuous camera journey, diorama fly-through, or cinematic product reveal.

The bundled Markdown assets provide an SSR-safe React/TanStack implementation,
layout contract, and deterministic `ffmpeg` video helper. Keep them in
`references/`; materialize only the fenced code needed by the generated site.

## Fit it into the website pipeline

### Phase 0 — lock the journey

Write these decisions into `design-brief.md` before generating media or code:

#### Journey shape — pick ONE (this is the big cost lever)

- **`single-shot` — the DEFAULT.** ONE continuous ~10–15s film, generated in
  ONE call, scrubbed end to end. No seams, because there is only one clip. The
  chapters are HTML that read over it. Choose this for a brand, a product, a
  service, a portfolio, a launch — anything whose story is one subject seen
  ever more closely. **When in doubt, single-shot.**
- **`multi-leg` — opt in only when the brief genuinely needs several WORLDS.**
  4–7 distinct places the visitor travels between, where each destination is a
  different environment rather than a closer look at the same one. Costs one
  generation per leg, strictly sequential (each leg starts from the previous
  leg's real last frame), plus a per-leg encode and inspection.

"It would look cooler with more scenes" is NOT a reason for `multi-leg`. A
tighter single-shot film beats a loosely-seamed chain.

- **Journey:** for `single-shot`, 3–6 chapters mapped to moments of the one
  film; for `multi-leg`, 4–7 scenes as a real narrative or value chain. Give
  each a physical subject, one focal point, one short headline, one sentence,
  and at most 0–3 proof tags. Keep the existing eyebrow ration; do not turn
  every scene label into an eyebrow.
- **World grammar:** lock one byte-identical style preamble, perspective,
  palette, light direction, surface finish, and background behavior across all
  scene prompts. Change only the scene subject and focal action.
- **Camera architecture** (`multi-leg` only): choose A or B below. Default to A for grounded,
  realistic, architectural, product, and first-person work. Use B only when
  the world is explicitly miniature, isometric, map-like, or toy-like.
- **Mobile framing:** include mobile by default. Keep every focal point inside
  the center-safe area and plan lighter mobile encodes. Use a separately
  generated portrait source only when center-safe composition cannot preserve
  a critical scene.
- **Delivery budget:** record an aggregate byte budget in the brief. Start at
  ≤32 MiB for all desktop clips and ≤16 MiB for all mobile clips; shorten or
  re-encode before relaxing it.

## The footage contract — what makes a scrub look expensive

The page plays the film forward AND backward at the speed of the user's scroll,
and holds any single frame as a still whenever they pause. That dictates the
footage. Direct it like a high-end product film, and obey these or the scrub
looks broken regardless of how good the render is:

- **One continuous move — no hard cuts.** A cut becomes a jarring jump
  mid-scrub. Stage it as a single unbroken camera move (slow orbit, push-in,
  rise, fly-through) or one continuous transformation of the subject.
- **One hero subject, kept centered, with clean negative space** around it —
  that space is where the chapter copy sits. The video fills the viewport and
  crops the edges (`cover`), so keep the subject center-safe.
- **A background the copy can survive.** Dark, seamless, low-detail (studio
  black/charcoal, a soft gradient, the subject emerging from darkness) is the
  reliable choice. A bright, busy, full-frame environment behind body copy is
  the single most common reason a beautiful film reads as unusable.
- **Slow, steady motion** — constant speed, gentle ease only at the very start
  and end. The scroll supplies the pacing.
- **Locked exposure and white balance, no flicker; minimal motion blur.** Every
  frame is shown as a still, so exposure pumping shimmers and heavy blur smears.
- **Resolves at both ends:** the first frame reads as the establishing shot, the
  last as the closing beauty state. START state ≠ END state, or the scrub has no
  payoff.
- **No on-screen text, logos, or watermarks** — all type is HTML over the video.

Subjects that scrub beautifully: a product slowly orbiting on black; an
exploded-view assembly; a macro detail traveling along a surface; a
transformation or morph; a hero object emerging from darkness. Avoid: cuts,
fast pans, handheld shake, busy bright backgrounds, and colour/exposure flicker.

### Phase 1 — storyboard / reference boards

Compose boards and generation-source stills center-safe. Keep essential subjects
away from the far left/right edges because the full-viewport video deliberately
uses `cover` on portrait screens. Generate a separate portrait source only for a
scene whose story cannot survive that crop.

**`single-shot` uses ONE storyboard instead of per-scene boards.** Generate a
single 16:9 storyboard image (`scripts/generate_image.py --size 1792x1024`)
laying the film out as **6 keyframes of one continuous move, in a 6-panel grid**
— it pins palette, look, lens, and camera progression before you spend on video.
Prompt it explicitly as one continuous move ("NOT six different scenes") and
with no text anywhere in the image.

### Phase 2 — generate & encode the film

Use any configured video-generation API or local I2V pipeline (e.g. Seedance /
Kling / Veo / Wan / CogVideoX).

#### `single-shot` (the default) — ONE film, no chain

1. Generate ONE continuous 16:9 take at the longest duration the chosen video
   model supports (~10–15s), audio disabled (the page scrubs frames, not sound).
2. Pass the approved storyboard as a **style/look reference** — **not as a literal
   start frame** (using a 6-panel grid as start frame freezes the grid on
   scroll=0). Put the continuous camera move in the prompt, name the color
   grade and hexes, and restate `"no cuts, no camera shake, slow steady motion
   only, locked exposure, no on-screen text"`.
3. Encode desktop, mobile, and exact first-frame posters using
   `references/scroll-scrub-asset-video.md`.

#### `multi-leg` — the seam-locked chain

1. Generate the entry still (Architecture A) or per-scene stills (Architecture B)
   via `scripts/generate_image.py`, reusing the locked world grammar verbatim.
2. Generate the video chain with one qualifying video model and one visual grade.
   Never mix models mid-chain: their grain, color, and motion signatures create
   a visible seam even when position matches.
3. Read `references/scroll-scrub-asset-video.md`, save its fenced Bash script to
   a temp path (`scroll-scrub-video.sh`), and run it for boundary frames and
   scrub encodes:

   ```bash
   bash scroll-scrub-video.sh bounds source.mp4 /tmp/scene-a
   bash scroll-scrub-video.sh desktop source.mp4 public/assets/world/scene-a.mp4
   bash scroll-scrub-video.sh mobile source.mp4 public/assets/world/scene-a-mobile.mp4
   bash scroll-scrub-video.sh poster public/assets/world/scene-a.mp4 public/assets/world/scene-a-poster.png
   bash scroll-scrub-video.sh poster public/assets/world/scene-a-mobile.mp4 public/assets/world/scene-a-mobile-poster.png
   ```

   `bounds` writes `<prefix>-first.png` and `<prefix>-last.png`. Pass the
   extracted boundary PNG directly as the start/end frame of the next video
   generation. The public poster commands run AFTER encoding, so each
   `poster`/`mobilePoster` matches the first frame of the exact clip the browser
   will decode.

#### Architecture A — continuous forward flight (default)

Generate the legs sequentially:

1. Start leg 1 from the approved scene-1 still.
2. Extract the completed leg's ACTUAL last rendered frame (`bounds`) and use that
   exact frame as the next leg's start frame. Never use a Phase 1 board or an
   independently imagined destination still as the seam handoff or runtime poster.
3. Do not constrain the next leg with a wide end frame. Prompt it to continue
   the same gentle forward velocity into the next scene, settling in the final
   second into the same slow forward drift that the following leg begins with.
4. Inspect the last frame before spending on the next leg. Re-roll a leg that
   ends mid-orbit, with sideways blur, or facing the wrong exit direction.

Position continuity comes from the exact-frame handoff; velocity continuity
comes from matching the direction and speed on both sides.

#### Architecture B — diorama dives plus aerial connectors

Use this only when pulling back to a world map is part of the concept:

1. Generate all scene dives independently from their approved stills. A dive
   begins outside/above the miniature and moves into its focal point.
2. Extract the ACTUAL last frame of dive `i` and ACTUAL first frame of dive `i+1`.
3. Generate connector `i` from those two boundary frames (`start_frame` + `end_frame`).
4. Make the connector pull out of scene `i`, cross the connected miniature
   world, and begin descending into scene `i+1`.

Require both equalities at every join:

```text
dive[i].last pixels == connector[i].start pixels
connector[i].end pixels == dive[i+1].first pixels
```

### Encode direct MP4s for scrubbing

Scrub the optimized MP4 chain directly. Do not export thousands of frame images.

- Desktop: preserve native resolution, H.264/yuv420p, CRF ~20, GOP 8,
  scene-cut keyframes disabled, audio removed, `faststart` enabled.
- Mobile: cap height at 720px, CRF ~23, GOP 4, audio removed, `faststart`
  enabled. A tighter GOP reduces decoder work during repeated seeks.
- Extract a mandatory poster from the first frame of every final desktop clip
  and `mobilePoster` from every mobile clip. Never show a black video box while
  a clip downloads or before iOS paints its first decoded frame.
- Store only final encoded assets in `public/assets/`; keep raw clips and
  boundary frames outside `public/`.
- Measure both encoded chains against the brief's aggregate byte budget.

### Phase 3 — assemble the SSR-safe React page

Read both bundled code assets and adapt them:

- `references/scroll-scrub-asset-react.md` — semantic React chapters plus the
  scrub controller (lazy nearby clip loading, Blob seekability, seek
  coalescing, iOS priming, mobile sources, active-section navigation, full
  teardown).
- `references/scroll-scrub-asset-css.md` — layout contract only. Replace its
  composition values through the design brief; do not add generic shared CTA
  chrome.

Extract the fenced sources into
`src/components/scroll-scrub/scroll-scrub.tsx` and
`src/components/scroll-scrub/scroll-scrub.css`, then provide real scene data.
Render each scene's CTA as its own `actions` node/component from the brief's
CTA inventory. Keep all chapter copy server-rendered in ordinary semantic
`<article>` flow; the client controller owns media time only. Never drive
per-frame values through React state. Keep the `scenes`/`connectors` arrays as
module constants or memoize them in the parent; changing their identity
intentionally rebuilds the controller.

Keep the media controller inside `useEffect`; no browser global may run during SSR.

### Phase 4 — motion and interaction

Let the scroll-scrub controller own scroll-to-video time for the scrub stage.
Keep a Lenis-to-GSAP ticker bridge for surrounding motion if used, but do not
attach a second scrub timeline to the same video elements.

Support reverse scroll as a first-class path. Every seam that works only in the
forward direction is still broken.

## Runtime requirements

- Fetch same-origin clips to Blob URLs before scrubbing so `currentTime` remains
  seekable even when byte-range behavior differs. Fall back to the poster if a
  clip fails.
- Add `blob:` to the site's CSP `media-src` because the controller assigns Blob
  URLs to `<video src>`. Keep clip fetches same-origin, with `connect-src 'self'`.
- Load only the active/nearby segment, keep its poster until `loadeddata` plus a
  real painted/seeked frame, and coalesce seeks while `video.seeking` is true. A
  failed source settles on its poster without a retry loop.
- Prime muted inline videos on the first pointer/touch gesture for iOS, then
  pause them; scrolling controls time, never autoplay.
- Ignore touch-browser height-only resize events caused by URL chrome; relayout
  on width/orientation changes and replace an already loaded desktop/mobile
  Blob when the selected source changes.
- Respect safe areas and use `dvh`. Keep focal media center-safe on mobile.
- Under `prefers-reduced-motion`, skip all video fetch/decode and present the
  same semantic chapters over static posters.
- On unmount, abort pending fetches, remove listeners, cancel animation frames,
  remove created video nodes, and revoke every Blob URL.

## Pre-delivery QA

- Every seam uses an actual rendered boundary frame; inspect just before and
  after the seam in both scroll directions.
- `currentTime` follows scroll across every segment; a fast flick does not
  build a seek backlog or freeze playback.
- First paint and every unloaded/failed clip show the exact deployed clip's
  first-frame poster, never a destination still, black box, or blank media.
- Desktop loads desktop encodes; a 375px/coarse-pointer viewport loads mobile
  encodes. Test portrait crop, safe areas, rotation, and a 4–6× CPU-throttled
  fast scroll.
- Reduced motion performs zero video fetches and keeps the full story usable.
- Route buttons are keyboard accessible, active state is not hover-only, and
  chapter headings remain in DOM/reading order.
- React unmount/remount produces no duplicate listeners, live RAF loop, stale
  video node, or unreleased Blob URL.
- The measured desktop/mobile clip totals stay inside the brief's byte budgets.
