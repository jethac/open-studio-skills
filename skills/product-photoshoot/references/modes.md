# Product Photoshoot Modes Reference

Detailed lighting, camera/lens, surface, aspect ratio, and prompt-construction recipes for all 10 commercial photography modes. Use these building blocks when assembling prompts for `scripts/generate_image.py`.

---

## 1. `product_shot` — Studio & Catalog

- **Use for:** Shopify PDPs, clean lookbooks, neutral studio heroes, color-backdrop catalog grids.
- **Recommended size:** `1024x1024` (1:1) or `1024x1280` (4:5).
- **Lens & camera:** 85mm–100mm macro/telephoto, f/8–f/11 for edge-to-edge sharpness, eye-level or 15° elevated three-quarter angle.
- **Lighting:** Soft diffused key light from 45° camera-left, subtle fill card camera-right, crisp rim light to separate edges from background, grounded natural contact shadow.
- **Surfaces:** Seamless matte paper sweep, brushed plaster plinth, honed limestone, frosted acrylic pedestal.
- **Prompt recipe:**
  > Clean commercial studio product photograph of `[product + fidelity lock]`, centered on a `[matte warm-stone / seamless off-white / muted sage]` plinth. Diffused overhead softbox key light with gentle rim separation and a crisp, realistic contact shadow directly beneath the base. Shot on 90mm macro lens at f/8, razor-sharp label and material texture, zero clutter, no props, no text overlays.

---

## 2. `lifestyle_scene` — Real-World Environment

- **Use for:** IG feed, brand storytelling, showing scale and everyday context.
- **Recommended size:** `1024x1280` (4:5) or `1024x1024` (1:1).
- **Lens & camera:** 35mm–50mm, f/2.8–f/4 for natural environmental depth without losing product detail.
- **Lighting:** Directional natural window light, golden-hour sunbeams with soft leaf gobo shadows, or warm interior practicals.
- **Surfaces:** Oak dining table, honed travertine kitchen counter, linen bedding, café marble bistro table, gym bench.
- **Prompt recipe:**
  > Editorial lifestyle photograph of `[product + fidelity lock]` resting naturally on a `[surface]` in a `[sunlit modern kitchen / cozy Scandinavian living room / outdoor café terrace]`. Supporting context props (`[1–2 subtle props]`) placed slightly behind the focal plane. Warm directional natural light casting soft organic shadows. Shot on 50mm f/2.8, crisp focus on the product, shallow background bokeh, authentic lived-in atmosphere.

---

## 3. `closeup_product_with_person` — Hands & Application

- **Use for:** Skincare/cosmetics application, beverage pour/hold, tech ergonomics, tactile demonstration.
- **Recommended size:** `1024x1280` (4:5) or `1024x1365` (3:4).
- **Lens & camera:** 50mm–85mm tight crop (hands, wrist, jawline, or shoulder—partial face or cropped above the nose unless full portrait requested), f/2.8–f/4.
- **Lighting:** Soft wraparound beauty/window light to flatter natural skin texture (visible pores, natural nails, zero plastic airbrushing).
- **Prompt recipe:**
  > Intimate editorial close-up of a person's `[hands / hand and jawline]` holding and `[applying / pouring / demonstrating]` `[product + fidelity lock]`. Natural skin texture, relaxed authentic grip that keeps the front product label fully visible and unobstructed. Soft diffused daylight, warm skin tones, 85mm f/3.2 lens, crisp focus on product and fingertips, creamy background falloff.

---

## 4. `moodboard_pin` — Vertical Pinterest Aesthetic

- **Use for:** Pinterest organic pins, aesthetic saves, seasonal inspiration boards.
- **Recommended size:** `1024x1536` (2:3 vertical).
- **Lens & camera:** 45° overhead flat-lay or 35mm editorial three-quarter with strong vertical layering.
- **Lighting:** Sun-drenched dappled light, warm editorial shadows, high-taste magazine styling.
- **Prompt recipe:**
  > Vertical 2:3 editorial moodboard photograph featuring `[product + fidelity lock]` styled in a `[cottagecore / quiet-luxury / Mediterranean summer / warm minimalist]` vignette. Layered textures (`[travertine tray, dried botanicals, raw linen, ceramic dish]`) arranged with intentional negative space in the upper third for clean vertical framing. Dappled afternoon sunlight, 50mm f/3.5, rich editorial color grading, filmic grain.

---

## 5. `hero_banner` — Wide Web & Email Header

- **Use for:** Homepage heroes, collection headers, email campaign banners, landing pages.
- **Recommended size:** `1536x1024` (3:2) or `1792x1024` (~16:9).
- **Composition rule:** **Asymmetric rule-of-thirds.** Anchor the product in the right third (or left third) and reserve 40–50% clean, low-contrast negative space on the opposite side for headline/CTA typography.
- **Lighting:** Controlled directional studio or architectural daylight that keeps the text-safe zone smooth and uncluttered.
- **Prompt recipe:**
  > Wide-format horizontal website hero banner featuring `[product + fidelity lock]` positioned cleanly on the `[right / left]` third of the frame on a `[minimalist architectural surface]`. The opposite `[left / right]` half of the frame consists of smooth, softly lit `[warm plaster / muted gradient / out-of-focus studio]` negative space suitable for headline overlay. Soft directional key light, 50mm f/4, ultra-clean commercial finish, no baked-in text.

---

## 6. `social_carousel` — Connected Multi-Slide Story

- **Use for:** 3–10 slide Instagram/LinkedIn carousels that maintain one cohesive visual system.
- **Recommended size:** `1024x1280` (4:5).
- **Visual lock:** Keep the exact same color palette, lighting temperature, and surface family across all slides in `--manifest`, while varying camera distance and role per slide:
  - **Slide 1 (Hook):** Bold centered hero shot, high contrast, clean top margin.
  - **Slide 2 (Texture / Detail):** Macro crop showing material, formula, or craftsmanship.
  - **Slide 3 (In-Use):** Hands or lifestyle context demonstrating benefit.
  - **Slide 4 (Flat-lay / Lineup):** Overhead arrangement or ingredient/component pairing.
  - **Slide 5 (CTA / Closing):** Clean studio shot with generous lower-third breathing room.

---

## 7. `ad_creative_pack` — Paid Social Variants

- **Use for:** Meta, TikTok, and Pinterest static ad testing (multiple hooks/angles from one product).
- **Recommended size:** `1024x1024` (Meta feed), `1024x1280` (4:5 feed), or `1024x1792` (9:16 Stories/Reels/TikTok).
- **Composition rule:** Leave clean top-20% and bottom-20% UI-safe margins (especially for 9:16) so platform overlays and CTA buttons never cover the product.
- **Variant diversity in `--manifest`:**
  1. **Clean high-contrast studio:** Bold brand-color backdrop, crisp shadow, scroll-stopping clarity.
  2. **Problem/benefit visual:** Dynamic angle or tactile proof (e.g., water droplets, texture smear, glow).
  3. **Native UGC/lifestyle feel:** Handheld natural light on a real counter or desk.
  4. **Editorial split/pedestal:** Architectural block with generous headline safe zone.

---

## 8. `virtual_model_tryout` — On-Body / Fashion Lookbook

- **Use for:** Apparel, outerwear, bags, jewelry, eyewear, footwear, wearable tech.
- **Recommended size:** `1024x1365` (3:4) or `1024x1536` (2:3).
- **Lens & camera:** 50mm (full body) or 85mm (waist-up / accessory close-up), f/3.2–f/4.
- **Fidelity rule:** Describe the exact garment/accessory cut, fabric drape, hardware, and logo placement from `--reference` so the model wears the true product rather than a stylized substitute.
- **Prompt recipe:**
  > Commercial fashion lookbook photograph of a `[model archetype: e.g., mid-20s woman with relaxed natural styling]` wearing `[product + fidelity lock]`, framed `[full-body / three-quarter / waist-up]` in a `[minimalist daylight loft / clean studio cyclorama / sunlit city street]`. Natural posture that showcases the `[garment drape / bag strap / eyewear frame]` clearly. Soft directional daylight, authentic skin and fabric texture, 85mm f/3.5, editorial color balance.

---

## 9. `conceptual_product` — Surreal, Levitating & CGI

- **Use for:** High-impact launch visuals, splash/frozen-motion, floating monoliths, sculptural beauty.
- **Recommended size:** `1024x1280` (4:5) or `1024x1024` (1:1).
- **Lens & camera:** 85mm–100mm, f/8, ultra-crisp high-speed shutter aesthetic (`1/4000s` frozen droplets/particles).
- **Lighting:** High-contrast specular rim lighting, dramatic studio chiaroscuro or luminous translucent backlighting.
- **Prompt recipe:**
  > High-end CGI-style commercial photograph of `[product + fidelity lock]` levitating mid-air above a `[rippling dark water surface / fractured obsidian slab / suspended botanical cloud]`. Surrounded by `[frozen crystal-clear water splashes / floating citrus mist / warm golden light ribbons]` captured at ultra-high shutter speed. Dramatic rim lighting highlighting every edge and specular reflection, 100mm f/8, razor-sharp product label, hyper-clean luxury campaign finish.

---

## 10. `restyle` — Aesthetic & Seasonal Transformation

- **Use for:** Adapting an existing approved product shot for Holiday, Valentine's, Black Friday, or a new brand aesthetic without re-shooting the product geometry.
- **Recommended size:** Match the input reference aspect ratio.
- **Fidelity rule:** Always pass the existing shot via `--reference` and explicitly lock the product's position, angle, and label while transforming only lighting, background, palette, and seasonal props.
- **Prompt recipe:**
  > Restyle this existing product photograph into a `[Christmas quiet-luxury / sunlit summer / dark-academia / minimalist pastel]` aesthetic while keeping the central product's exact position, camera angle, proportions, and label typography completely unchanged. Replace the surrounding environment and lighting with `[pine boughs and warm candlelight / crisp linen and Mediterranean shadows / moody walnut and brass accents]`, matching realistic reflections and contact shadows onto the original product surfaces.
