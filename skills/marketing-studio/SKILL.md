---
name: marketing-studio
description: |
  Turn a product URL, JSON brand brief, or offline sample brief into a unified
  Brand Kit and multi-format paid-social + commercial video campaign workspace
  via scripts/campaign_builder.py. Outputs campaign_brief.json, batch image
  prompts for scripts/generate_image.py (Hero Poster 4:5, Carousel 1:1 x4,
  Product-in-Context 16:9, Story/Reels Cover 9:16, Marketplace Cutout 1:1), a
  valid 30s 9:16 open-cinema-skills video_manifest_9x16.json, A/B/C ad copy
  across Meta/TikTok/Shorts/X, and a self-contained HTML campaign_board.html.
  Use when: "campaign from URL", "marketing campaign", "ad pack", "launch kit",
  "multi-channel ad copy", "campaign board", or "brand to ads".
  NOT for: direct-response creator UGC scripts and virality scoring (use
  ugc-ads), full SVG logo/brandbook creation (use brandkit), or marketplace-only
  compliance card sets (use marketplace-cards).
argument-hint: "[--list-templates | --template <slug>] [--url <https://...> | --brief <brief.json> | --sample-brief] --out <dir>"
---

# Marketing Studio

Convert any product landing page URL or structured JSON brief into a complete, deterministic, multi-channel campaign workspace using Python 3.11+ stdlib tooling (`scripts/campaign_builder.py`), `scripts/generate_image.py`, and `open-cinema-skills` video assembly.

Read [campaign-blueprints.md](references/campaign-blueprints.md) for the 5-deliverable visual layout rules, platform character budgets, URL extraction heuristics, and cross-repo render pipelines.

## 1. Quick Start

```bash
# Option A: Build from a live product landing page URL
python scripts/campaign_builder.py \
  --url https://example-brand.com/product \
  --out outputs/launch_campaign

# Option B: Build from a local brief JSON (with optional product reference photo)
python scripts/campaign_builder.py \
  --brief path/to/brief.json \
  --reference assets/product.png \
  --out outputs/launch_campaign

# Option C: Build from one of 12 curated vertical templates (standalone or merged with --brief / --url)
python scripts/campaign_builder.py --list-templates
python scripts/campaign_builder.py \
  --template indie-game-reveal \
  --out outputs/game_reveal

python scripts/campaign_builder.py \
  --template saas-launch \
  --brief path/to/my_saas_brief.json \
  --out outputs/saas_campaign

# Option D: Zero-network offline / sample brief verification
python scripts/campaign_builder.py \
  --sample-brief \
  --out outputs/sample_campaign
```

## 2. Curated Vertical Template Packs (`skills/marketing-studio/templates/`)

Run `python scripts/campaign_builder.py --list-templates` to inspect all 12 built-in parameterized templates (`saas-launch`, `skincare-drop`, `indie-game-reveal`, `specialty-coffee`, `hardware-gadget`, `restaurant-promo`, `fitness-app`, `fashion-lookbook`, `b2b-webinar`, `mobile-game-ua`, `dtc-supplement`, `podcast-launch`).

Each template pre-tunes brand voice, palette, compliance guardrails, visual art direction (lighting, lens, set design), hook formulas, 5 static ad layout recipes, and 30s vertical video beat pacing. Passing `--brief <file>` or `--url <https://...>` alongside `--template <slug>` merges your product details cleanly over the template defaults.

## 3. Generated Campaign Workspace

Every run creates 5 coordinated files inside `--out`:

| Output File | Purpose | Downstream Consumer |
|---|---|---|
| `campaign_brief.json` | Brand voice, 6-token hex palette, value props, personas, compliance guardrails | Human review & agent context |
| `image_prompts.json` | 8 batch jobs across 5 deliverables (`4:5`, `1:1` x4, `16:9`, `9:16`, `#FFFFFF` cutout) | `scripts/generate_image.py --manifest` |
| `video_manifest_9x16.json` | 30s `1080x1920` 4-shot commercial spot (`t2va`/`i2va` + `local` CTA end-card) | `open-cinema-skills` `validate_manifest.py` & `render_pipeline.py` |
| `ad_copy_matrix.json` | A/B/C angles (`pain_hook`, `outcome_proof`, `curiosity_offer`) × 4 platforms | Paid media trafficking (Meta, TikTok, YouTube Shorts, X) |
| `campaign_board.html` | Self-contained dark editorial campaign deck with palette swatches & beat sheet | Stakeholder review in any browser |

## 4. URL Extraction & Safety Rules

When `--url <https://...>` is supplied (without `--offline`):
- Validates public `http`/`https` schemes and rejects loopback/private IP targets.
- Parses `<title>`, `meta[name="description"]`, `og:title`, `og:description`, `og:image`, `theme-color`, headings (`h1`–`h3`), product claims, and inline/stylesheet hex colors using Python stdlib (`urllib.request` + `html.parser`).
- Never fabricates clinical claims, unverified percentages, or discount offers not present in the source HTML or brief.
- Pass `--offline` with `--url` in zero-network CI environments to synthesize a deterministic starter brief from the URL host without making HTTP requests.

## 5. Executing Downstream Image & Video Renders

### Step 1 — Dry-Run & Render Static Ad Assets

```bash
python scripts/generate_image.py \
  --manifest outputs/launch_campaign/image_prompts.json \
  --dry-run

# Live generation (requires IMAGE_API_BASE_URL, IMAGE_API_KEY, IMAGE_MODEL)
python scripts/generate_image.py \
  --manifest outputs/launch_campaign/image_prompts.json
```

### Step 2 — Validate & Render the 30s 9:16 Commercial Spot

Point `open-cinema-skills` at the generated `video_manifest_9x16.json`:

```bash
python path/to/open-cinema-skills/scripts/validate_manifest.py \
  outputs/launch_campaign/video_manifest_9x16.json

python path/to/open-cinema-skills/scripts/render_pipeline.py \
  outputs/launch_campaign/video_manifest_9x16.json --dry-run
```

## 6. UX & Grounding Rules

1. **Confirm factual constraints first:** Ask before inventing prices, guarantee terms, clinical stats, or shipping offers missing from the URL or brief.
2. **Preserve reference product geometry:** Whenever the user supplies a product photo, pass `--reference <image>` to `campaign_builder.py` so every image prompt routes to `/v1/images/edits` and shot `s01` switches cleanly to `i2va`.
3. **Inspect `campaign_board.html` before paid renders:** Review the extracted palette, A/B/C copy matrix, and 30s beat sheet with the user prior to live API calls.
