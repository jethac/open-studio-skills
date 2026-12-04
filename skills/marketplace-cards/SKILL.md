---
name: marketplace-cards
description: |
  Generate e-commerce marketplace product cards and A+ / Enhanced Brand Content
  modules using OpenAI-compatible image endpoints via scripts/generate_image.py,
  with optional local SVG/ffmpeg callout overlays for crisp, hallucination-free
  typography.
  Use when: the user asks for marketplace listing images, Amazon/Shopify/Rakuten
  main white-background hero images, secondary infographic/dimension cards,
  lifestyle listing shots, "what's in the box" layouts, or A+ brand content
  modules.
  NOT for: general brand/social photoshoots without marketplace compliance needs
  (use product-photoshoot) or brand identity systems/SVG logos (use brandkit).
argument-hint: "[--scope main|product-images|aplus|full-set] [prompt]"
---

# Marketplace Cards

Build conversion-ready, platform-compliant e-commerce listing visuals using the repo's `scripts/generate_image.py` CLI and optional local SVG / `ffmpeg` overlay compositing.

Read [card-specs.md](references/card-specs.md) for Amazon, Shopify, and Rakuten compliance rules (85% product fill, `#FFFFFF` main-image rules, typography-safe zones, and badge/callout layouts).

## 1. UX & Workflow Rules

1. **Respond in the user's language.** Keep asset identifiers and CLI flags in English.
2. **Ask at most 1 concise confirmation question** before generating (only if product details, target platform, or key selling points are missing).
3. **Prefer a product reference photo.** Always pass `--reference <product_image>` to `scripts/generate_image.py` when available so product geometry, packaging, and label typography stay locked.
4. **Never trust image models with dense small text.** Generate clean, clutter-free base plates with reserved negative-space zones, then composite crisp dimension lines, badges, and feature callouts locally via SVG or `ffmpeg` `drawtext` when exact copy is required.
5. **Dry-run batch manifests first.** Validate `--manifest` payloads with `--dry-run` before running multi-card sets.

## 2. Scope & Asset Selection

| Scope | Assets Included |
|---|---|
| `main` | 1 compliant pure-white `main_image` |
| `product-images` | `main_image` + 5 secondary gallery cards (`infographic`, `multi_angle`, `detail_shot`, `lifestyle`, `whats_in_box`) |
| `aplus` | `main_image` + 7 A+ / Enhanced Brand Content modules |
| `full-set` | `main_image` + 5 secondary gallery cards + 7 A+ modules |

Individual asset types for custom subsets:
- **Gallery cards (1:1 `1024x1024` or 4:5 `1024x1280`):** `main_image`, `infographic`, `multi_angle`, `detail_shot`, `lifestyle`, `whats_in_box`.
- **A+ / EBC modules (wide 16:9 `1792x1024` or `1536x1024`):** `aplus_hero_banner`, `aplus_pain_points`, `aplus_features`, `aplus_ingredients`, `aplus_efficacy`, `aplus_how_to_use`, `aplus_endorsement`.

## 3. Generating Clean Base Plates via `scripts/generate_image.py`

### Main Hero Image (`main_image`)

Strict pure-white `#FFFFFF` background, product centered filling ~85% of the frame, zero badges, zero text overlays, zero unrequested props:

```bash
python scripts/generate_image.py \
  --prompt "Compliant e-commerce marketplace main product photograph of the product from the reference image, preserving exact proportions, finish, and front label typography unchanged. Centered upright on a pure #FFFFFF solid white seamless background, filling approximately 85% of the square frame with balanced margins on all four sides. Crisp commercial studio lighting, subtle natural contact shadow directly beneath the base only, no props, no badges, no text overlays, no watermarks." \
  --reference assets/product.png \
  --output outputs/01_main_image.png \
  --size 1024x1024
```

### Batch Gallery & A+ Set (`--manifest`)

Assemble a JSON manifest where each card reserves clean negative space for callouts (see [card-specs.md](references/card-specs.md) for per-card composition zones):

```json
{
  "jobs": [
    {
      "output": "outputs/01_main_image.png",
      "size": "1024x1024",
      "reference": "assets/product.png",
      "prompt": "Compliant e-commerce marketplace main product photograph..."
    },
    {
      "output": "outputs/02_infographic_base.png",
      "size": "1024x1024",
      "reference": "assets/product.png",
      "prompt": "Clean studio product photograph of the product from the reference image positioned on the left third against a soft off-white #F7F7F5 studio backdrop, leaving the entire right 55% smooth and uncluttered for 3 vertical benefit callouts. Crisp studio key light, sharp label, no baked-in text."
    },
    {
      "output": "outputs/03_lifestyle.png",
      "size": "1024x1024",
      "reference": "assets/product.png",
      "prompt": "Warm commercial lifestyle photograph of the product from the reference image in everyday use on a sunlit kitchen counter, natural daylight, crisp focus on product, no text overlays."
    }
  ]
}
```

Run with:

```bash
python scripts/generate_image.py --manifest outputs/listing_manifest.json --dry-run
python scripts/generate_image.py --manifest outputs/listing_manifest.json
```

## 4. Optional Local Callout & Badge Overlays (`ffmpeg` / SVG)

For `infographic`, `whats_in_box`, and dimension cards, render crisp typography locally onto the generated clean base plate instead of relying on diffusion/image models for small labels:

### Option A — Quick `ffmpeg` Headline + Callout Burn-In

```bash
ffmpeg -y -i outputs/02_infographic_base.png \
  -vf "drawtext=text='3-IN-1 INSULATED':x=560:y=220:fontsize=38:fontcolor=0x111111,drawtext=text='24h Cold / 12h Hot':x=560:y=275:fontsize=26:fontcolor=0x555555" \
  outputs/02_infographic_final.png
```

*(Escape any apostrophes in `drawtext` as typographic `’` `\u2019` so `ffmpeg` filter parsing never breaks.)*

### Option B — SVG Callout Overlay (Recommended for Icons, Leader Lines & Dimension Bars)

1. Embed the generated base PNG inside a `1024x1024` (or `1464x600` / `970x600` A+ aspect) SVG wrapper with `<image href="02_infographic_base.png" width="1024" height="1024"/>`.
2. Draw crisp vector leader lines, rounded pill badges, dimension arrows, and exact spec typography on top in SVG.
3. Rasterize to final PNG via `rsvg-convert`, `magick` (ImageMagick), or headless Chromium.

## 5. Delivering Results

Print the output file paths with clear slot labels:

```text
Marketplace cards ready:
- Main image (pure white, 85% fill): outputs/01_main_image.png
- Infographic callout card: outputs/02_infographic_final.png
- Multi-angle / Detail / Lifestyle: outputs/03_lifestyle.png
```
