# review-rubric — Pre-deploy mechanical gate

Run §A BEFORE `wrangler deploy` as a completion gate. Most items are verified by
grep/code inspection. **Item 9f is the hard machine gate for the
animated-website path: a site configured with `Animation mode: animated-website`
that ships without the scroll-scrub component + scene media FAILS, no matter how
polished the rest is.**

## §A. Mechanical gate (pre-deploy, code-level)

Check each item; fix every hit before deploying.

1. **Placeholders** — zero `<...>`-style tokens (e.g. `<brand name>`, `<product>`),
   `lorem`, `REMOVE_THIS`, `blank-app-v1`, or empty `src=""`. Grep for literal
   markers: `grep -rniE 'lorem ipsum|REMOVE_THIS|blank-app-v1' src/`,
   and scan for any remaining `<...>` placeholder tokens in quoted strings.
2. **Em-dash ban** — `grep -rn "—\|–" src/` over user-visible strings returns
   nothing (code comments exempt).
3. **Banned default palette** — none of the banned palette families from
   `design-recipe.md` §2 appear in `styles.css`/tokens: beige/brass/espresso
   hexes, graphite/near-black + orange/amber/ember accent, near-black + neon
   cyan/blue/green accent, AI purple/violet glow, or the palette family of your
   previous build in this project. Overridable ONLY by the user's explicit brand
   colors, justified in the design brief.
4. **Eyebrow ration** — count **eyebrow-position section labels only**. An
   eyebrow is a small uppercase/mono kicker sitting DIRECTLY above the
   section's display headline in the same column; nothing else counts. Must
   be ≤ ceil(sectionCount / 3). Uppercase mono in non-eyebrow roles (spec
   strips, table/metric captions, rail labels, footer column heads) is
   exempt. Grep for `uppercase tracking` to find candidates, then classify by
   position.
5. **Asset kit complete + referenced** — every file saved into `public/` is
   actually referenced by a route/component; the hero references a real
   generated or supplied asset (no picsum/stock/CSS-gradient-only hero).
5b. **Head kit complete** — favicon (ico/svg + png sizes), apple-touch-icon,
   192/512 + maskable icons with a `site.webmanifest`, `theme-color`, and the
   full OG + Twitter card block with absolute image URLs are present and wired.
6. **`h-screen`** — zero occurrences; use `h-dvh` / `min-h-dvh`.
7. **SSR safety** — no `window` / `document` / `localStorage` / `navigator` at
   module top level or in render; browser-only `[C]` and WebGL `[W]` components
   sit behind a mounted gate (`useEffect`), with `[W]` lazy-loaded (`React.lazy`).
8. **Reduced motion** — every animation source (`motion/react`, GSAP, CSS
   keyframes) paired with a `prefers-reduced-motion` guard or static fallback.
9. **CTA integrity + bespoke chrome** — one label per intent page-wide (no "Get
   in touch" + "Contact us"); no CTA label longer than ~3 words for primaries;
   AND no shared site-wide button style on marketing sites: grep for a repeated
   CTA class string / `Button` utility component reused across marketing sections —
   every CTA per the brief's inventory has its own component with its own
   interaction identity.
9b. **Screenshot-safe reveals** — flag any `opacity: 0` / `opacity-0` **whose
   removal depends on a viewport/scroll trigger** (`whileInView`,
   IntersectionObserver entry, ScrollTrigger-gated fade-ins). Hover-state
   decorations at opacity-0 are fine. Nothing may sit invisible waiting for a
   viewport trigger; animate from visible states (y-offset/blur) or fire on
   mount. Video elements need a `poster` (or a rendered first frame) so
   headless shots never show a black box.
9c. **Clean brand ownership** — `grep -rinE "TODO|placeholder|example\.com" src/`
   returns no leftover template strings or unintended third-party marks in page
   chrome.
9d. **Anti-convergence ledger honored** — if a `design-brief.md` tracks the
   six identity axes (palette family, type pairing, hero architecture, Tier-1
   technique, CTA garments, corner language), verify this build differs cleanly
   from prior builds; the rationed garments (drawing underline, hover
   flood-fill, framed block) appear at most once page-wide combined.
9e. **Animated website — seam-locked scroll scrub (when `Animation mode: animated-website`)** —
   verify every media segment has a first-frame poster extracted from the exact
   deployed clip; chapter copy is server-rendered in semantic document flow
   (not hidden until a viewport callback); `prefers-reduced-motion` performs no
   video fetch and shows the complete static story; desktop and lighter mobile
   encodes are wired; connector/leg handoffs use the neighboring rendered clips'
   ACTUAL boundary frames; camera velocity does not reverse accidentally;
   initialization runs only in an effect; and teardown aborts fetches, removes
   listeners/video nodes, cancels RAF, and revokes Blob URLs. Scrub videos
   directly from seekable MP4/Blob URLs, ensure CSP `media-src` permits `blob:`,
   and ensure no second ScrollTrigger timeline drives the same media.
9f. **Animation mode gate (machine-verifiable when `design-brief.md` is used).**
   1. `grep -n "^Animation mode:" design-brief.md` — confirm the mode is declared.
   2. If the value is **`animated-website`**, ALL of these must hold:
      - the scroll-scrub component exists (`src/components/scroll-scrub/scroll-scrub.tsx`)
        and is imported/rendered by a route;
      - at least ONE encoded clip (`single-shot` ships one; `multi-leg` ships one
        per leg) exists under `public/assets/**/*.mp4`, each with a matching
        first-frame poster;
      - the brief records the Journey scenes + Camera architecture.
   3. If the value is **`non-animated`**, no scroll-scrub artifacts are required;
      verify bespoke assets, typography, and any chosen interactive effect are
      actually built.
10. **Section plan honored** — the built page matches `design-brief.md`'s
    section plan (families, order, no consecutive family repeats).
11. **Copy self-audit** — every visible string re-read; nothing grammatically
    broken, referent-unclear, filler-verb ("Elevate", "Seamless"…), or fake-precise
    (`92%`, `4.1×` without a source).
