---
name: comic-manga-panels
description: |
  Compose sequential comic, Japanese manga, and vertical webtoon pages with
  deterministic SVG gutters, angled diagonal action cuts, halftone screentones,
  and hallucination-free vector speech bubbles, thought clouds, shout bursts,
  narrator captions, and kinetic SFX typography via scripts/comic_composer.py
  (Python 3.11+ stdlib only). Supports zero-asset placeholder previews
  (--sample-page) and real generated panel artwork (--page-spec + --embed-images).
  Use when: "manga page", "comic panel", "comic strip", "webtoon", "speech
  bubble", "panel layout", "sequential story", "graphic novel", or "SFX lettering".
  NOT for: standalone product photography (use product-photoshoot) or paid-social
  ad decks (use marketing-studio).
argument-hint: "[--sample-page --style manga|western|webtoon | --page-spec <page.json>] --output <page.html>"
---

# Comic & Manga Panel Composer

Build clean, print-ready sequential comic, manga, and vertical webtoon pages without AI-garbled dialogue text. Artwork is rendered per-panel (or previewed via stylized vector placeholders), while **gutters, reading order (`rtl`/`ltr`), halftone screentones, and all dialogue lettering** are composed deterministically in pure SVG + HTML by `scripts/comic_composer.py`.

Read [panel-layouts-and-lettering.md](references/panel-layouts-and-lettering.md) for the complete `page.json` schema, all 6 layout presets, bubble/SFX coordinates, and multi-panel consistency tips.

## 1. Quick Start

### Preview Built-In Sample Pages (Zero Assets Required)

```bash
# 5-panel dramatic Japanese Manga (RTL reading order + halftone screentones)
python scripts/comic_composer.py \
  --sample-page \
  --style manga \
  --layout 5-panel-dramatic \
  --output outputs/sample_manga.html \
  --svg-out outputs/sample_manga.svg

# 4-panel Manga action page with angled diagonal slash gutter
python scripts/comic_composer.py \
  --sample-page \
  --style manga \
  --layout 4-panel-manga-action \
  --output outputs/action_manga.html

# Western comic page (LTR) or Webtoon vertical scroll strip
python scripts/comic_composer.py --sample-page --style western --layout 6-panel-grid --output outputs/western.html
python scripts/comic_composer.py --sample-page --style webtoon --layout webtoon-vertical --output outputs/webtoon.html
```

### Compose a Custom Page (`--page-spec`)

```bash
python scripts/comic_composer.py \
  --page-spec path/to/page.json \
  --output outputs/chapter_01_p01.html \
  --svg-out outputs/chapter_01_p01.svg \
  --embed-images
```

## 2. Two-Stage Production Workflow (Art + Deterministic Lettering)

1. **Draft & verify pacing first:** Author `page.json` with empty `"image"` fields and run `comic_composer.py` to inspect panel cadence, RTL/LTR reading flow, safe-zone bubble placement, and SFX contrast using stylized placeholder panels.
2. **Generate clean text-free panel art:** Generate each panel image separately with `scripts/generate_image.py`, appending `"no speech bubbles, no text, no captions, no SFX lettering"` to every prompt and passing `--reference <character_sheet.png>` when locking character continuity across panels.
3. **Assemble final self-contained page:** Point each panel's `"image"` field in `page.json` at its rendered PNG/JPG and re-run `comic_composer.py --embed-images` to produce a crisp, standalone HTML + SVG comic page.

## 3. Supported Styles, Layouts & Vector Lettering

- **Visual Styles (`--style`):**
  - `manga` — Default `rtl` reading order, `#FAF8F3` paper stock, `#111113` sumi ink borders, optional diagonal halftone dot screentone `<pattern>` layers.
  - `western` — Default `ltr` reading order, `#FBF6EA` comic stock, warm `#FFE89E` narrator captions, bold primary accents.
  - `webtoon` — Default `ltr` reading order, `800px` wide vertical scroll strip with generous vertical breathing gutters.
- **6 Panel Layouts (`--layout`):** `2x2-classic`, `3-tier-cinematic`, `4-panel-manga-action` (angled diagonal slash gutter), `5-panel-dramatic` (wide hero splash + 3 dynamic beat panels + wide cliffhanger), `6-panel-grid`, `webtoon-vertical`.
- **5 Vector Lettering Types (`elements[]`):**
  - `speech` — Seamless oval with directional pointer tail (`bottom-left`, `bottom-right`, `bottom`, `left`, `right`, `top-left`, `top-right`, `none`).
  - `thought` — Scalloped puffy cloud with trailing thought circles.
  - `shout` — Jagged multi-spike comic burst star with bold uppercase text.
  - `caption` — Rectangular narrator box with drop shadow.
  - `sfx` — Rotated kinetic sound-effect typography (`KRA-KOOM!`, `WHOOSH`, `ゴゴゴ`) with thick vector halo stroke.

## 4. Guardrails

1. **Keep AI art 100% text-free:** Never ask the image generator to draw speech bubbles or SFX; let `comic_composer.py` render crisp vector lettering inside each panel's safe inscribed bounds.
2. **Respect reading order (`rtl` vs `ltr`):** Place opening establishing bubbles toward the upper-right of panels in `rtl` manga pages and upper-left in `ltr` Western/Webtoon pages.
3. **Never overcrowd narrow beat panels:** In `5-panel-dramatic` middle beat panels, keep speech lines concise (`<= 10` words) so bubbles stay airy over artwork.
