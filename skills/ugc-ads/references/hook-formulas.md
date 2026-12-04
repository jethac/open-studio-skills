# UGC Hook Formulas, Platform Safe Zones & Virality Rubric

Reference guide for `scripts/ugc_ad_planner.py` covering direct-response hook templates, vertical UI safe margins, and deterministic scoring thresholds.

---

## 1. The 6 Direct-Response Archetypes & Beat Timing

### Standard `30s` Split (`6s + 8s + 10s + 6s`)
- **Beat 1 (`00s–06s`):** Scroll-stop visual + 0–3s hook line (`<= 11` words inside H3 dialogue budget, 2 visual cuts).
- **Beat 2 (`06s–14s`):** Agitation / Old-Way Failure / Skeptic Setup (`<= 16` words, 3 visual cuts).
- **Beat 3 (`14s–24s`):** Product Mechanism Demo + Quantified Proof (`<= 21` words, 3–4 visual cuts with macro B-roll).
- **Beat 4 (`24s–30s`):** Lifestyle Payoff + Single Low-Friction CTA (`<= 11` words, 2 visual cuts).

### `15s` Sprint (`5s + 6s + 4s`)
- **Beat 1 (`00s–05s`):** Hook + Contrast (`<= 8` words).
- **Beat 2 (`05s–11s`):** Live Demo + Proof (`<= 11` words).
- **Beat 3 (`11s–15s`):** Direct CTA (`<= 6` words).

### `45s` Storyteller (`8s + 12s + 15s + 10s`)
- Ideal for `founder-story`, `testimonial`, and `comparison` where deeper proof or objection handling boosts conversion.

---

## 2. Proven 0–3s Hook Formulas (Zero Throat-Clearing)

Never open with *"Hey guys"*, *"Welcome back"*, or *"In today's video"*. Pick from these 6 high-retention patterns:

1. **Cost / Time Callout:** *"Stop spending $7 a morning on [pain point] — try this 10-second fix."*
2. **Skeptic Confession:** *"Honestly, I expected [product] to be another gimmick for [pain point]."*
3. **Payoff-First Snap:** *"Look at the before-and-after once I replaced [old habit] with [product]."*
4. **Live Challenge:** *"Everyone told me [product] couldn't fix [pain point] — let's test it live."*
5. **Split-Screen Versus:** *"Old way vs. [product] — one saves 15 minutes every morning."*
6. **Founder Bottleneck:** *"I built [product] after 6 months of fighting [pain point] myself."*

---

## 3. Platform Safe Zones (`1080x1920` Vertical 9:16)

Keep burned-in captions `<= 32 characters per line` and inside the safe center window:

| Platform | Top Margin | Bottom Margin | Right Margin | Safe Center Box (`1080x1920`) | Special Notes |
|---|---|---|---|---|---|
| **TikTok** | `130 px` | `380 px` | `140 px` | `x:60..940, y:130..1540` | Bottom-left caption stack & right-rail like/comment/share buttons cover edges. |
| **Instagram Reels** | `220 px` | `350 px` | `120 px` | `x:60..960, y:220..1570` | Keep opening hook title inside `4:5` feed crop (`y:285..1635`). |
| **YouTube Shorts** | `160 px` | `360 px` | `130 px` | `x:60..950, y:160..1560` | Keep captions above `y:1480` to clear channel handle & Subscribe pill. |

---

## 4. Virality Predictor Scoring Breakdown (`100` Points)

| Dimension | Max Pts | Full-Credit Target | Common Penalties |
|---|---|---|---|
| **0–3s Hook Punch** | `25` | Zero greeting filler, pattern-interrupt cue or number, `4–15` words | `-8` pts for `"Hey guys"` / `"Welcome back"` |
| **Pacing & Cut Rhythm** | `20` | `1.8–3.2s` avg cut interval, `>= 40%` B-roll cutaways | Static single-shot talking head (`8/20`) |
| **Spoken WPM & Breathability** | `15` | `145–170` WPM active speech, `<= 17` words/sentence | Dragging `< 125` WPM or breathless `> 185` WPM |
| **Value Proof & Specificity** | `15` | Concrete numbers/units + observable demo verb | `-2.5` pts per vague hype cliché (`"revolutionary"`, `"magic"`) |
| **CTA Friction & Timing** | `15` | Single clear action verb in final `3–5s`, `<= 18` words | Missing CTA or competing multi-step asks |
| **Platform Safe-Zone & Captions** | `10` | Overlay lines `<= 32` chars + safe-zone coordinates verified | Lines `> 32` chars wrapping behind UI icons |

**Grades:** `A` (`85–100`), `B` (`70–84`), `C` (`55–69`), `D` (`< 55`).
