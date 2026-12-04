# app-layouts — dark AI/creative web app layouts

Reference patterns for full-stack AI/creative web apps built on React 19 +
TanStack Start + Cloudflare Workers (D1 + R2). Use standard Tailwind CSS +
accessible primitives (Radix UI / React Aria / custom components) — keep one
coherent dark design system across the workspace.

## Choose the closest layout

| Layout | When to pick |
|---|---|
| `StudioLayout` | A full creative workspace: projects-first `Sidebar` + hero + a floating prompt dock (mode toggle, inline setting pills, primary Generate CTA) over an edge-to-edge generations feed. Best for multi-project generation tools. |
| `PresetLayout` | **Pick-a-style-then-generate**: a persistent left creation rail (composer + setting trigger rows + primary Generate CTA) beside a browsable preset gallery (Presets / History / How-it-works tabs + search). Match tile ratio (`16:9` vs `9:16`) to the output. |
| `ToolDetailLayout` | A single tool's **public landing + runner page**: a centered `max-w-7xl` scroll page with a two-column generator hero (dropzone inputs on the left, a large live `Media` preview on the right seeded with an example output) and a "how it works in 3 steps" explainer. |
| `ConfigureWorkspaceLayout` | **Configure-then-generate workspace**: a persistent creation rail (upload fields → asset library modal, preset picker, select/setting rows, primary Generate CTA) beside a segmented `Tabs` workspace (Options / Live Results / Personal History / How-it-works). Best for try-on, restyle, or character workflows. |
| `CompareLayout` | **Before/after enhance tool**: a centered single-tool page built around a draggable before/after compare slider — upload → enhance → compare original vs result, plus How-it-works and a personal `HistoryGrid`. Best for upscale, restore, or retouch tools. |
| `WizardLayout` | **Step-by-step wizard** with a numbered step rail: step 1 upload input → step 2 generate variations grid and favorite the best → step 3 upscale/refine (with before/after compare). Best for linear generate → select → refine flows. |

## Core reusable UI components (`src/components/`)

Keep these concerns modular instead of duplicating them per route:
- `prompt-box/` — studio prompt dock (mode rail, inline setting pills, upload tiles, Generate CTA).
- `composer/` — side-rail prompt pane (caption + textarea + footer action pills).
- `setting-trigger/` — compact labelled picker row (label + value + chevron).
- `upload-field/` & `dropzone/` — bordered upload/select tiles connected to `AssetLibraryModal`.
- `rail-footer/` — pinned Generate CTA footer for a scrollable creation rail (`sticky bottom-0` + gradient scrim).
- `asset-library-modal.tsx` — unified upload + existing-R2-assets picker modal.
- `generation-card/` & `generation-detail.tsx` — pending/ready/failed generation tile + fullscreen inspect modal with keyboard Left/Right navigation.
- `history-grid.tsx` — personal batch-grouped generation history backed by D1.
- `before-after-compare/` — draggable before↔after image comparison slider.
- `step-rail/` — numbered multi-step wizard indicator.

## Layout & UX invariants

- **Compact panels — progressive disclosure.** Show only primary inputs plus the
  primary Generate CTA by default. If a tool has more than ~6 controls, put
  secondary controls inside an "Additional settings" collapsible accordion
  (`multiple={false}`). On a left creation rail, keep at most 3 large upload/preview
  fields and 4 compact setting rows visible before collapsing the rest, make the
  rail a true scroll container (`min-h-0 overflow-y-auto overscroll-contain`),
  and pin the Generate CTA with `RailFooter` respecting mobile safe areas.
- **Responsive mobile stacking.** Below desktop breakpoints, stack settings above
  the result canvas or move them into a mobile drawer/sheet instead of squeezing
  the desktop rail. Verify at `375px`, tablet, and desktop.
- **Seed single-tool previews.** On `ToolDetailLayout`, never show an empty box
  in the default state — seed the right preview pane with a real representative
  example output so visitors immediately see what the tool produces.
- **Dark workspace tokens.** Pin a cohesive dark surface hierarchy on `<html>`,
  keep body full-bleed, and constrain inner tool shells to `mx-auto w-full max-w-7xl`
  (except `StudioLayout`, which is full-bleed).
- **Accepted generation becomes visible immediately.** Once submit returns
  queued/running jobs, insert pending cards into the visible Results/History
  view and focus it immediately while polling `/api/jobs/:id` (or WebSocket/DO)
  in place. On failure, keep a failed card with a retry button and preserve the
  user's composer inputs.
- **Responsive, uncropped media galleries.** Derive each pending/ready card's
  aspect ratio from result dimensions or submitted `aspectRatio`, and preserve
  the full image/video (`object-contain` or natural ratio) rather than forcing
  1:1, 16:9, and 9:16 outputs into a single fixed crop.
- **History stays inspectable in place.** Clicking any ready History card opens
  `GenerationDetail` with Previous/Next + Left/Right arrow key navigation over
  the current filtered list, and closing restores the exact History tab,
  filters, sort, and scroll position.
- **Real full-stack persistence.** Store user sessions, presets, favorites, and
  generation job history in **D1**, store uploaded inputs and outputs in **R2**,
  and proxy all external AI provider calls strictly through server routes /
  `createServerFn` using Cloudflare Worker secrets (`env.*`).
