# Marketplace Card Specs & Compliance Checklists

Platform-ready framing, background, fill-ratio, and layout specifications for e-commerce listings (Amazon, Shopify, Rakuten, and general marketplaces).

---

## 1. Platform Compliance Quick Matrix

| Rule | Amazon | Shopify | Rakuten |
|---|---|---|---|
| **Main Image Background** | Strict pure white (`#FFFFFF` / RGB 255,255,255) | Clean studio white or cohesive brand sweep | Clean white/light neutral (no clutter) |
| **85% Product Fill Rule** | Product must fill **~85%** of main image frame | Recommended 75–85% for grid consistency | Recommended 80–85% with clear silhouette |
| **Text / Badges on Main** | **Strictly forbidden** (no text, logos, ribbons, or props not included) | Allowed on promo collections, avoid on PDP hero | Strictly limited; avoid promotional banners on main |
| **Minimum Resolution** | `1000x1000`+ (enable zoom; `1600x1600`–`2000x2000` ideal) | `1024x1024` or `2048x2048` square / 4:5 | `1000x1000`+ square |
| **Secondary Cards** | Infographics, dimensions, lifestyle, comparison allowed | Full creative freedom; keep mobile legibility | Callouts & feature badges common in gallery |
| **A+ / EBC Banners** | Wide modules (`970x600` / `1464x600` ratio ~16:9 / 5:2) | Full-width section banners (`16:9` / `3:2`) | Rich vertical/wide product story blocks |

---

## 2. Main Image (`main_image`) Checklist

Before approving `01_main_image.png`:
- [ ] **Pure `#FFFFFF` background:** No warm/gray vignette cast across the edges.
- [ ] **85% fill:** Product spans ~85% of the longest axis with ~7–8% clean breathing room on all sides (never cropped at edges).
- [ ] **Zero phantom props:** Only the exact product (and packaging if sold together) appears.
- [ ] **Grounded shadow:** Subtle, tight contact shadow directly under the base only—no harsh studio floor horizon line.
- [ ] **Label fidelity:** Front-facing brand mark and product name match `--reference` cleanly.

---

## 3. Secondary Gallery Card Recipes (`product-images`)

Keep all secondary cards visually cohesive (shared palette, font hierarchy, and lighting temperature).

### `infographic` (Benefit Callouts)
- **Base plate framing:** Place product on the **left 40%** (or bottom 45%) against a clean `#F6F6F4` or soft brand-tinted backdrop.
- **Typography-safe zone:** Reserve at least **50% clean negative space** for 3–4 short callout rows (icon + 3-word bold header + 6–8 word subline).
- **Safe margins:** Keep all text and badges at least **64px** (6% of `1024px`) inside every edge so rounded marketplace thumbnails never clip copy.

### `multi_angle` (Front / Side / Back / Top)
- **Layout:** Clean 2x2 grid or 3-angle staggered studio lineup on uniform neutral sweep.
- **Prompt note:** Emphasize consistent studio lighting direction and scale across every angle.

### `detail_shot` (Macro Craftsmanship / Ingredients / Ports)
- **Layout:** Hero product softly visible in background or corner + 1–2 circular/rounded-square macro inset crops (or tight 100mm macro shot of texture/stitching/ports).
- **Safe zone:** Top-left or bottom-left corner reserved for a short 2–4 word material callout.

### `lifestyle` (In-Use Context)
- **Framing:** Natural environment matching target buyer, product clearly in the foreground focal plane (40–60% of frame) with authentic scale cues (hand, counter, desk).
- **Mobile check:** Product must remain immediately recognizable at 200px thumbnail size.

### `whats_in_box` (Included Contents)
- **Layout:** Clean 45° overhead flat-lay or neat studio grid showing the main unit + every included cable, manual, or accessory evenly spaced on a `#F5F5F5` surface.
- **Overlay:** Add clean SVG item count badges (`1x`, `2x`) and short part labels locally.

---

## 4. A+ / Enhanced Brand Content Modules (`aplus`)

Generate wide `1792x1024` or `1536x1024` base plates (or crop to `1464x600` / `970x600` after generation) with explicit **left/right or center text-safe zones**:

| Module | Visual Composition | Safe Zone for Overlay Copy |
|---|---|---|
| `aplus_hero_banner` | Cinematic brand-world wide shot, product anchored right third | Left 45% smooth low-contrast negative space for brand headline + tagline |
| `aplus_pain_points` | Split or moody before/after visual contrast | Top header bar + 2–3 labeled comparison columns |
| `aplus_features` | Clean 3-column or 4-column modular studio vignette | Dedicated bottom caption strip under each feature crop |
| `aplus_ingredients` | Hero product surrounded by raw natural ingredients/materials | Outer perimeter ring or right-side ingredient list zone |
| `aplus_efficacy` | Clean clinical/lab-inspired visual with minimalist backdrop | Large clear area for stat callouts (`94%`, `24h`, etc.) via SVG |
| `aplus_how_to_use` | 3-step sequential visual flow (Step 1 → Step 2 → Step 3) | Consistent 64px top/bottom step-label bands |
| `aplus_endorsement` | Warm editorial trust/award/craftsmanship scene | Clean badge strip along lower third |

---

## 5. Callout & Badge Layout Rules

1. **Maximum 3–4 callouts per card:** Dense paragraphs fail on mobile screens; keep each callout to **1–4 bold words** + **max 8-word sub-caption**.
2. **Contrast ratio:** Dark charcoal (`#1A1A1A`) on light `#F7F7F5` backgrounds, or `#FFFFFF` on dark `#141414` / deep brand overlays (minimum 4.5:1 contrast).
3. **Leader lines:** Use thin `1.5px–2px` crisp SVG lines with a `4px` anchor dot pointing directly to the relevant product feature—never cross lines over the main logo.
4. **Badge placement:** Keep dimension bars (`H: 210mm`, `W: 72mm`) parallel to the product edges with `16px` clearance so they never overlap the product silhouette.
