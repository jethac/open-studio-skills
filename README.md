# Open Studio Skills

Vendor-neutral, MIT-licensed **Agent Skills** for complete **visual brand systems**, **commercial product photography**, **e-commerce marketplace cards**, **local seamless PBR & GLB 3D game assets**, and **native Cloudflare Workers full-stack web apps** — decoupled completely from proprietary wrappers and wired directly to standard OpenAI-compatible `/v1/images` APIs, local Python tooling, and `wrangler`.

> Looking for multi-minute filmmaking, MiniMax H3 prompting, simulated-gameplay trailers, narrated explainers, local-GPU LoRA training (DGX Spark / Strix Halo), and ComfyUI post-production? See the companion repo **[`jethac/open-cinema-skills`](https://github.com/jethac/open-cinema-skills)**.

---

## Install

```bash
# Cross-agent (Claude Code, Codex, Cursor, Antigravity, OpenCode)
npx skills add jethac/open-studio-skills

# Or via GitHub CLI (v2.90+)
gh skill install jethac/open-studio-skills

# Or clone directly
git clone https://github.com/jethac/open-studio-skills.git
```

---

## Skills Included (7)

| Skill | Path | What It Does |
|---|---|---|
| **Brandkit** | [`skills/brandkit/SKILL.md`](skills/brandkit/SKILL.md) | Complete visual identity system: intake, palettes, editable SVG logo marks, typography, concept boards, mockups, packaging, signage, merchandise, social templates, decks, and PPTX/PDF brandbooks via local `brandkit.py` + `scripts/generate_image.py`. |
| **Marketing Studio** | [`skills/marketing-studio/SKILL.md`](skills/marketing-studio/SKILL.md) | URL or brief -> unified Brand Kit + multi-format ad campaign pack (`campaign_builder.py`): 8 batch image prompts, A/B/C ad copy matrix, interactive HTML campaign deck, and `9:16` `open-cinema-skills` video manifest. |
| **UGC Ads & Hook Scorer** | [`skills/ugc-ads/SKILL.md`](skills/ugc-ads/SKILL.md) | Direct-response creator ad factory (`ugc_ad_planner.py`) across 6 archetypes (`pas`, `unboxing`, `testimonial`, `comparison`, `before-after`, `founder-story`) + deterministic 0–100 **Hook & Virality Predictor** with safe-zone checks and `9:16` video manifests. |
| **Product Photoshoot** | [`skills/product-photoshoot/SKILL.md`](skills/product-photoshoot/SKILL.md) | All 10 commercial photography modes (`product_shot`, `lifestyle_scene`, `closeup_product_with_person`, `moodboard_pin`, `hero_banner`, `social_carousel`, `ad_creative_pack`, `virtual_model_tryout`, `conceptual_product`, `restyle`) with built-in prompt enhancement and product-fidelity rules. |
| **Marketplace Cards** | [`skills/marketplace-cards/SKILL.md`](skills/marketplace-cards/SKILL.md) | Compliant e-commerce visuals: `#FFFFFF` 85%-fill main hero images, secondary benefit/dimension callout cards, lifestyle cards, and A+ / Enhanced Brand Content modules. |
| **PBR & 3D Assets** | [`skills/pbr-3d-assets/SKILL.md`](skills/pbr-3d-assets/SKILL.md) | Self-contained **Moisan FFT seamless PBR texture factory** (`pipeline.py`: basecolor/normal/roughness/height maps), GLB/FBX animation & rigging toolkit (`fbx2glb.py`, `glb_inspect.py`, `glb_merge_anims.py`, `glb_patch.py`, `rig_transfer.py`), and direct Meshy/Tripo/local-3D guides. |
| **Cloudflare Full-Stack Web** | [`skills/cf-fullstack-web/SKILL.md`](skills/cf-fullstack-web/SKILL.md) | React 19 + TanStack Start + Cloudflare Workers (`wrangler` CLI directly, D1 / R2 / KV / Durable Objects / Containers), scroll-scrubbed motion recipes, and 2D/3D browser-game design systems. |

---

## Quick Start

### 1. Configure your image endpoint
Copy `.env.example` to `.env` (or export environment variables):

```bash
export IMAGE_API_BASE_URL="https://your-provider.example/v1"
export IMAGE_API_KEY="your-key"
export IMAGE_MODEL="gpt-image-1"
```

### 2. Generate or edit commercial / brand visuals
```bash
# Text-to-image dry-run
python scripts/generate_image.py --prompt "Minimalist Scandinavian pine cabin emblem" --output logo.png --dry-run

# Reference-anchored product edit (/v1/images/edits)
python scripts/generate_image.py --prompt "Place product on wet cedar boardwalk in overcast PNW mist" --reference product.png --output lifestyle.png --dry-run
```

### 3. Build a full marketing campaign or score UGC ad scripts
```bash
# URL or brief -> Brand Kit + 8 static ad prompts + 9:16 video manifest + HTML campaign board
python scripts/campaign_builder.py --sample-brief --out campaign_out

# UGC Ad Factory (PAS/unboxing/testimonial/etc.) + deterministic 0-100 Hook & Virality Scorer
python scripts/ugc_ad_planner.py plan --product "Cedar Roast Coffee" --audience "Remote engineers" \
  --pain-point "Afternoon caffeine crash" --benefit "Clean 6-hour focus" --archetype pas --duration 30 --platform tiktok --out ugc_out
python scripts/ugc_ad_planner.py score ugc_out/ugc_plan_pas.json
```

### 4. Generate seamless PBR textures locally
```bash
python skills/pbr-3d-assets/scripts/pipeline.py tile.png -o textures/cedar_planks --trim 0
```

### 5. Run the offline smoke test
```bash
python scripts/smoke_test.py
```

---

## License & Notices

MIT License — see [`LICENSE`](LICENSE) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
