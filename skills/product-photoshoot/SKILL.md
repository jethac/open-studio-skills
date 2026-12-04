---
name: product-photoshoot
description: |
  Generate commercial, brand-quality product photography and paid-social
  creatives using OpenAI-compatible image generation and editing endpoints via
  scripts/generate_image.py. Supports 10 studio, lifestyle, editorial, social,
  and conceptual modes with built-in prompt-enhancement templates and strict
  product-fidelity preservation rules.
  Use when: "product photo", "studio shot", "lifestyle image", "Pinterest pin",
  "hero/banner", "carousel", "ad creative", "Meta ads", "virtual try-on",
  "model wearing", "person holding product", "closeup with hands",
  "levitating/floating/splash product", "CGI/surreal product", "restyle",
  "seasonal/aesthetic variation", or any brand/paid-social visual.
  NOT for: marketplace compliance cards with callouts/A+ modules (use
  marketplace-cards) or brand identity systems/SVG logos (use brandkit).
argument-hint: "[--mode <mode>] [--count N] [prompt]"
---

# Product Photoshoot

Generate commercial brand photography through the repo's vendor-neutral `scripts/generate_image.py` CLI (targeting any OpenAI-compatible `/v1/images/generations` or `/v1/images/edits` endpoint via `IMAGE_API_BASE_URL`, `IMAGE_API_KEY`, and `IMAGE_MODEL`).

Because there is no opaque server-side prompt enhancer, **you** assemble the structured photography prompt using the mode recipes and product-fidelity rules below, then execute single or batch (`--manifest`) generations.

Read [modes.md](references/modes.md) for detailed lighting, lens, surface, aspect ratio, and prompt-construction recipes for all 10 modes.

## 1. UX & Workflow Rules

1. **Be concise.** Deliver output file paths (and brief labels) cleanly without dumping raw JSON or internal debug logs unless asked.
2. **Respond in the user's language.** Keep mode identifiers and CLI flags in English.
3. **Ask at most 4 short questions** before generating. Use labeled options, never open-ended prompts. Skip any question already answered by context or an uploaded reference image.
4. **Prefer a reference photo.** Whenever the user supplies a product photo, pass `--reference <product_image>` so `scripts/generate_image.py` routes to `/v1/images/edits` and preserves packaging, label typography, proportions, and finish.
5. **Dry-run first for batches.** When generating multi-variant packs (`--manifest`), validate with `--dry-run` before executing live API calls.

## 2. Mode Selection

Pick by intent, not surface keyword. When two modes could apply, prefer the more specific one:

| Mode | When user wants… | Default Size |
|---|---|---|
| `product_shot` | Product on neutral, studio, or catalog background | `1024x1024` (1:1) |
| `lifestyle_scene` | Product in a real-world environment with atmosphere | `1024x1280` (4:5) |
| `closeup_product_with_person` | Tight crop with hands or partial face demonstrating/applying | `1024x1280` (4:5) |
| `moodboard_pin` | Vertical Pinterest-native aesthetic / editorial moodboard | `1024x1536` (2:3) |
| `hero_banner` | Wide-format website, landing page, or email header | `1536x1024` (3:2) or `1792x1024` |
| `social_carousel` | 3–10 connected slides sharing one locked visual system | `1024x1280` (4:5) |
| `ad_creative_pack` | Coordinated static ad variants (Meta / TikTok / Pinterest) | `1024x1024` or `1024x1792` |
| `virtual_model_tryout` | Apparel, eyewear, or accessories worn by a model | `1024x1365` (3:4) |
| `conceptual_product` | Levitating, splash, frozen-motion, or sculptural CGI look | `1024x1280` (4:5) |
| `restyle` | Transform an existing image's mood/season without changing subject | Match input |

Tie-breakers:
- "Pinterest pin of my product on a kitchen counter" → `moodboard_pin` (platform wins).
- "Hero banner showing my product in use" → `hero_banner` (banner format wins).
- "Carousel of my product in different scenes" → `social_carousel` (multi-slide lock wins).
- "Closeup of person applying my serum" → `closeup_product_with_person` (specific genre wins).

## 3. Pre-Generation Interview (Max 4 Questions)

Skip questions already answered by context.

- **Type A — Product photo uploaded, general request ("make me photoshoots"):**
  1. Count: `[1 / 3 / 5]`
  2. Style: `[Clean studio / Lifestyle / Conceptual / With a model]`
  3. Channel: `[Shopify / Instagram / Pinterest / Paid ads / Website hero]`
  4. Brand colors or props to include/avoid? (skip if obvious)
- **Type B — Product photo uploaded, named use case ("make a hero banner"):**
  Mode is clear. Ask only missing gaps: count (if multi-output), offer/mood/hook, key feature to emphasize.
- **Type C — Text only, no product photo:**
  1. Ask if they can provide a product photo (strongly preferred for label fidelity).
  2. If not: category, packaging shape, material/finish, colors, and exact label text.
  3. Style & target channel.
- **Type D — Existing shot uploaded ("redo / seasonal / new vibe") → `restyle`:**
  1. Target aesthetic (`[Clean minimal / Cottagecore / Quiet luxury / Dark editorial / Y2K]`) or season (`[Holiday / Valentine's / Autumn / Summer]`).
  2. What must stay locked vs. what should change.
- **Type E — Wearable product → `virtual_model_tryout`:**
  1. Model archetype (age range, styling vibe).
  2. Environment (`[Studio clean / Outdoor natural / Street style / Editorial / Home cozy]`).
  3. Framing (`[Full body / Three-quarter / Waist up / Closeup on product area]`).

## 4. Product-Fidelity Preservation Rules

Always embed these guardrails in your assembled prompt when `--reference` is provided:

1. **Lock identity & geometry:** Explicitly state *"Preserve the exact product silhouette, proportions, cap/closure geometry, material finish, and colorways from the reference image."*
2. **Protect label & typography:** Explicitly state *"Keep all front-facing brand logos, typography, and label layout crisp, legible, and unaltered—do not invent, warp, or paraphrase text."*
3. **Match lighting physics:** Ground the product with realistic contact shadows, specular reflections matching the product's surface (matte vs. gloss vs. brushed metal vs. translucent glass), and natural bounce light from the surrounding surface.
4. **No phantom props or clutter:** Specify clean negative space where needed (especially for `hero_banner` and `ad_creative_pack`) and forbid extra unrequested bottles, hands, or watermarked text.

## 5. Prompt-Enhancement Template

Assemble every prompt using this 6-slot commercial photography structure (see [modes.md](references/modes.md) for mode-specific vocabulary):

```text
[1. Shot Type & Mode Framing] + [2. Exact Product Subject & Fidelity Lock] +
[3. Surface, Environment & Supporting Props] + [4. Lighting & Atmosphere] +
[5. Camera, Lens & Depth of Field] + [6. Color Palette, Composition & Negative Constraints]
```

**Example assembled prompt (`lifestyle_scene` with `--reference`):**
> Editorial 4:5 commercial lifestyle photograph of the cold-brew coffee bottle from the reference image, preserving its exact amber glass silhouette, black cap, and front label typography unchanged. Placed on a sunlit honed-travertine kitchen counter beside a linen napkin and a half-filled glass with ice cubes. Warm morning window light from camera-left casting soft elongated contact shadows and natural amber caustics through the glass. Shot on 50mm f/2.8 full-frame lens, crisp focus on the product label with gentle background kitchen bokeh. Warm neutral palette, clean upper-third breathing room, no extra text overlays or watermarks.

## 6. Running `scripts/generate_image.py`

Configure any OpenAI-compatible image endpoint via environment variables or `.env`:

```bash
export IMAGE_API_BASE_URL="https://your-provider.example/v1"
export IMAGE_API_KEY="sk-..."
export IMAGE_MODEL="your-image-model"
```

### Single Shot (with Product Reference)

```bash
# 1. Dry-run to inspect resolved payload
python scripts/generate_image.py \
  --prompt "Editorial 4:5 commercial lifestyle photograph of the cold-brew bottle..." \
  --reference assets/bottle.jpg \
  --output outputs/lifestyle_01.png \
  --size 1024x1280 \
  --dry-run

# 2. Live generation
python scripts/generate_image.py \
  --prompt "Editorial 4:5 commercial lifestyle photograph of the cold-brew bottle..." \
  --reference assets/bottle.jpg \
  --output outputs/lifestyle_01.png \
  --size 1024x1280
```

### Multi-Variant / Carousel / Ad Pack (`--manifest`)

For `count > 1`, `social_carousel`, or `ad_creative_pack`, write a JSON manifest so each variant varies lighting, angle, or scene while locking the product reference and palette:

```json
{
  "jobs": [
    {
      "output": "outputs/carousel_01_hook.png",
      "size": "1024x1280",
      "reference": "assets/serum.jpg",
      "prompt": "..."
    },
    {
      "output": "outputs/carousel_02_texture.png",
      "size": "1024x1280",
      "reference": "assets/serum.jpg",
      "prompt": "..."
    }
  ]
}
```

Run with:

```bash
python scripts/generate_image.py --manifest outputs/pack_manifest.json --dry-run
python scripts/generate_image.py --manifest outputs/pack_manifest.json
```

## 7. Delivering Results

List the generated image paths cleanly with short mode/variant labels:

```text
3 lifestyle shots ready:
- outputs/lifestyle_01.png (sunlit travertine counter)
- outputs/lifestyle_02.png (minimalist café table)
- outputs/lifestyle_03.png (morning windowsill)
```
