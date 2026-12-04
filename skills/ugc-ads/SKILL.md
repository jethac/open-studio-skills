---
name: ugc-ads
description: |
  Plan direct-response vertical UGC creator video ads across 6 proven
  archetypes (pas, unboxing, testimonial, comparison, before-after,
  founder-story) and deterministically predict hook & virality performance
  (0-100 scorecard across 6 weighted dimensions) via scripts/ugc_ad_planner.py.
  Generates second-by-second creator scripts with <d>...</d> dialogue cues,
  B-roll cut lists, <=32-char caption overlays, TikTok/Reels/Shorts safe-zone
  specs, open-cinema-skills 9:16 manifest.json, and avatar-lipsync cues.
  Use when: "UGC ad", "TikTok ad script", "Reels hook", "YouTube Shorts ad",
  "virality score", "hook predictor", "PAS script", "unboxing ad", "testimonial
  script", "before and after ad", or "founder story ad".
  NOT for: full URL-to-brand-campaign kits with static carousels and HTML
  boards (use marketing-studio) or standalone product photography (use
  product-photoshoot).
argument-hint: "[plan --product <name> --archetype <type> | score --input <file>]"
---

# UGC Ads & Hook Predictor

Create high-converting short-form vertical UGC ads (`15s` / `30s` / `45s`) and score any draft script or plan deterministically on a transparent `0–100` virality rubric using `scripts/ugc_ad_planner.py` (Python 3.11+ stdlib only).

Read [hook-formulas.md](references/hook-formulas.md) for all 6 archetype beat structures, 0–3s hook templates, platform safe-zone pixel coordinates, and the exact 6-dimension scoring weights.

## 1. Quick Start

### Plan a Single UGC Ad (`plan`)

```bash
python scripts/ugc_ad_planner.py plan \
  --product "Kuroha Cold Brew Concentrate" \
  --audience "remote designers spending $7/day at cafes" \
  --pain-point "watered-down morning iced coffee and messy espresso cleanup" \
  --benefit "velvety dark-cacao iced coffee in 10 seconds for $2/glass" \
  --proof "18-hour cold steep, 4.9/5 across 1,400+ buyers" \
  --cta "Grab the 2-Bottle Starter Kit" \
  --archetype pas \
  --duration 30 \
  --platform tiktok \
  --out outputs/ugc_pas
```

### Generate All 6 Archetypes for Split-Testing (`--all-archetypes`)

```bash
python scripts/ugc_ad_planner.py plan \
  --product "Kuroha Cold Brew Concentrate" \
  --audience "home coffee drinkers" \
  --pain-point "expensive bitter cafe iced lattes" \
  --benefit "smooth 10-second iced coffee at home" \
  --duration 30 \
  --platform reels \
  --all-archetypes \
  --out outputs/ugc_matrix
```

### Score Any UGC Script or Plan (`score`)

```bash
# Score a generated plan JSON, open-cinema manifest.json, or raw .txt/.md script
python scripts/ugc_ad_planner.py score --input outputs/ugc_pas/ugc_plan.json
python scripts/ugc_ad_planner.py score --input draft_script.txt --platform tiktok --duration 30 --json
```

## 2. The 6 Direct-Response Archetypes

| Archetype | Opening Hook Strategy | Best Used For |
|---|---|---|
| `pas` | Problem-Agitate-Solve pattern interrupt | High-friction everyday pain points |
| `unboxing` | Tactile parcel reveal + live day-1 test | Physical packaging, tactile texture, starter kits |
| `testimonial` | Skeptic-to-convert candid confession | Trust-building & overcoming category skepticism |
| `comparison` | Split-screen old way vs. new way | Replacing an entrenched habit or competitor |
| `before-after` | Payoff-first snap-cut to painful "before" | Visual or time-saving transformation |
| `founder-story` | Workshop origin + why shelf options failed | Craftsmanship, engineering differentiation, early adopters |

## 3. Outputs & Cross-Repo Interoperability

Every `plan` directory writes:
1. `ugc_plan.json` — Timed beats (`15s`/`30s`/`45s`), `<d>[English] ...</d>` spoken cues, `2.0–2.8s` A-roll/B-roll cut list, `<= 32`-char caption overlays, platform safe-zone box, `avatar_lipsync_cues`, and built-in `virality_score`.
2. `script.md` — Creator-ready shooting script with exact second-by-second visual and spoken direction.
3. `manifest.json` — Valid `open-cinema-skills` `9:16` (`1080x1920`, `30 fps`) production manifest (`validate_manifest.py` passes with zero errors).

### Rendering with `open-cinema-skills`

- **Full multi-shot video render:**
  ```bash
  python path/to/open-cinema-skills/scripts/validate_manifest.py outputs/ugc_pas/manifest.json
  python path/to/open-cinema-skills/scripts/render_pipeline.py outputs/ugc_pas/manifest.json --dry-run
  ```
- **Talking-creator avatar clips:** Use the `suggested_cli` commands in `ugc_plan.json -> avatar_lipsync_cues` with `open-cinema-skills/scripts/lipsync_pipeline.py` (`vlog`, `product-demo`, `car-talk`, `podcast` presets + delivery emotions).

## 4. Open Hook & Virality Predictor Rubric (`100` pts)

`score` grades scripts across **6 transparent weighted dimensions** and generates targeted rewrite fixes:
1. **0–3s Hook Punch (`25` pts):** Zero throat-clearing ("Hey guys"), pattern interrupt/specificity, `<= 15` opening words.
2. **Pacing & Visual Cut Rhythm (`20` pts):** Target `1.8–3.2s` between cuts and `>= 40%` B-roll cutaways.
3. **Spoken WPM & Breathability (`15` pts):** Target `145–170` WPM and `<= 17` words/sentence.
4. **Value Proof & Specificity (`15` pts):** Concrete numbers/units + observable demo cues; penalizes vague hype clichés.
5. **CTA Friction & Timing (`15` pts):** Single low-friction action verb in the closing `3–5s`.
6. **Platform Safe-Zone & Caption Fit (`10` pts):** Overlay lines `<= 32` characters, clear of TikTok/Reels/Shorts UI chrome.

## 5. Workflow Guardrails

1. **Always score before rendering:** Run `ugc_ad_planner.py score` on any custom or edited script and fix dimensions scoring `< 70%` before spending video API / GPU time.
2. **Never invent proof stats:** Only put verified ratings, prices, or metrics supplied by the user into `--proof` and `--benefit`.
