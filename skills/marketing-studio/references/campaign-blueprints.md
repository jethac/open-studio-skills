# Campaign Blueprints & Channel Specs

Reference blueprints used by `scripts/campaign_builder.py` for multi-format visual campaigns, copy matrices, and 30s vertical commercials.

---

## 1. Static Deliverable Matrix (`image_prompts.json`)

Every campaign outputs **8 coordinated prompts** across **5 core deliverables** ready for `scripts/generate_image.py --manifest`:

| Deliverable | Count | Aspect | Pixel Size | Composition & Negative-Space Rule |
|---|---|---|---|---|
| **Hero Campaign Poster** | 1 | `4:5` | `1024x1280` | Architectural plinth, 85mm f/2.8, generous clean upper-third negative space for headline typography. |
| **Paid Social Carousel** | 4 | `1:1` | `1024x1024` | Slide 1: Hook contrast (`primary` + `accent`); Slide 2: Macro feature (`surface`); Slide 3: Lifestyle hands-in-frame proof; Slide 4: Symmetrical offer/CTA lockup. |
| **Product-in-Context Banner** | 1 | `16:9` | `1792x1024` | Product anchored right-third, calm softly defocused left half for web hero/display overlay copy. |
| **Story / Reels Cover** | 1 | `9:16` | `1024x1792` | Subject centered in safe middle 60%; top 15% and bottom 22% kept clear of mobile UI chrome. |
| **Marketplace Hero Cutout** | 1 | `1:1` | `1024x1024` | Pure `#FFFFFF` seamless background, ~85% frame fill, base-only contact shadow, zero badges or text overlays. |

---

## 2. Ad Copy Matrix Guardrails (`ad_copy_matrix.json`)

Each campaign generates **3 strategic angles** (`A_pain_hook`, `B_outcome_proof`, `C_curiosity_offer`) tailored to 4 channels:

| Platform | Primary Fields & Hard Limits | Strategic Focus |
|---|---|---|
| **Meta (FB / IG)** | `primary_text` (hook + proof + CTA), `headline` (`<= 40` chars), `description` (`<= 90` chars), `cta_button` | Stop-scroll line 1 before "See More" truncation (~125 chars). |
| **TikTok** | `on_screen_hook_overlay` (`<= 32` chars), `spoken_opening`, `caption` (`<= 150` chars), `cta_button` | Native conversational framing; pair with crisp visual hook. |
| **YouTube Shorts** | `title` (`<= 60` chars), `description`, `pinned_comment_cta`, `cta_button` | Search-friendly benefit headline + high-intent pinned link prompt. |
| **X (Twitter)** | `post_text` (`<= 275` chars), `card_headline` (`<= 50` chars), `cta_button` | Sharp claim + proof stat + single link/offer CTA. |

---

## 3. 30-Second Vertical Commercial Structure (`video_manifest_9x16.json`)

Designed to pass `open-cinema-skills/scripts/validate_manifest.py` with zero errors or warnings (`1080x1920`, `9:16`, `24 fps`):

| Shot ID | Timing | Duration | Mode | Purpose & Audio Spec |
|---|---|---|---|---|
| `s01` | `00s–08s` | `8s` | `t2va` / `i2va` | **Hook & Contrast:** 2 sub-shots (`[Shot 1]`, `[Shot 2] At 00:03.200`), introduces speaker `(S1)` and `<d>[English] ...</d>` hook (`<= 16` words). |
| `s02` | `08s–18s` | `10s` | `t2va` | **Mechanism Demo:** 3 sub-shots (`0s`, `3.5s`, `7.0s`), off-screen `(S1)` VO explaining key feature (`<= 21` words) with lips closed. |
| `s03` | `18s–26s` | `8s` | `t2va` | **Lifestyle Payoff & Proof:** 2 sub-shots (`0s`, `4.2s`), satisfied user + hero orbit (`<= 16` words). |
| `s04` | `26s–30s` | `4s` | `local` | **CTA End-Card:** Deterministic `ffmpeg` `title_card` with brand headline, offer subtitle, and primary hex background (zero garbled text). |

---

## 4. Custom `brief.json` Input Schema

When passing `--brief <brief.json>`, any omitted fields inherit clean defaults:

```json
{
  "brand": {
    "name": "Brand Name",
    "tagline": "One-line brand promise",
    "category": "Category",
    "domain": "brand.example",
    "voice": {
      "tone": "Crisp, concrete, zero-fluff",
      "personality": ["Focused", "Credible"],
      "do": ["Lead with verified specs"],
      "dont": ["Never invent medical claims"]
    }
  },
  "product": {
    "name": "Product Name",
    "summary": "2-sentence description",
    "price_tier": "$29",
    "key_features": ["Feature 1", "Feature 2"],
    "value_props": ["Outcome 1", "Outcome 2"],
    "proof_points": ["4.9/5 rating"],
    "offer_cta": "Try Starter Kit Today"
  },
  "palette": {
    "primary": "#1E1A17",
    "secondary": "#8C4A27",
    "accent": "#D98A3C",
    "surface": "#F5EFE6",
    "ink": "#14110F",
    "muted": "#6E6259"
  }
}
```
