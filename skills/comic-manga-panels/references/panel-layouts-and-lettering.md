# Panel Layouts, Reading Orders & Vector Lettering Reference

Complete reference for `scripts/comic_composer.py` (`page.json` schema, geometric layouts, and SVG lettering primitives).

---

## 1. `page.json` Input Schema

```json
{
  "title": "ECHOES OF IRON BLADE — Ch. 01",
  "style": "manga",
  "layout": "5-panel-dramatic",
  "reading_order": "rtl",
  "screentone": true,
  "panels": [
    {
      "id": "p1",
      "image": "panels/p01.png",
      "shot_type": "WIDE ESTABLISHING",
      "mood": "establishing",
      "screentone": "light",
      "elements": [
        { "type": "caption", "text": "TOKYO SECTOR 9 — 02:14 AM", "x": 0.14, "y": 0.10 },
        { "type": "speech", "text": "You finally climbed thirty floors.", "x": 0.78, "y": 0.28, "tail": "bottom-left" },
        { "type": "sfx", "text": "ゴゴゴ", "x": 0.22, "y": 0.64, "angle": -12, "size": 40 }
      ]
    }
  ]
}
```

### Top-Level Fields
| Field | Values | Notes |
|---|---|---|
| `title` | String | Displayed in HTML gallery header and SVG `aria-label`. |
| `style` | `manga` \| `western` \| `webtoon` | Sets paper stock, border weight, bubble fills, and default reading order. |
| `layout` | See §2 below | Controls geometric panel polygons and canvas dimensions. |
| `reading_order` | `rtl` \| `ltr` | Optional override (`manga` defaults to `rtl`; `western`/`webtoon` default to `ltr`). |
| `screentone` | Boolean | Enables SVG halftone dot `<pattern>` overlays (`light`, `medium`, `dark`). |

### Panel Fields
- `image` *(optional)*: Relative or absolute PNG/JPG/WebP/SVG path. Omit or leave empty to render stylized vector placeholder art matching `mood` (`establishing`, `action`, `impact`, `tension`, `cliffhanger`).
- `aspect` *(optional, `webtoon-vertical`)*: `wide` (`340px` tall), `square` (`480px`), `tall` (`520px`), or default alternating (`420px`/`380px`).
- `screentone` *(optional)*: `"light"`, `"medium"`, or `"dark"` halftone dot pattern overlay.
- `elements`: Ordered list of lettering items placed strictly inside the panel's inscribed safe rectangle (`x`, `y` normalized `0.0–1.0`).

---

## 2. The 6 Panel Layouts (`1000×1420` Standard / `800×N` Webtoon)

| Layout | Panel Slots | Geometry & Pacing |
|---|---|---|
| `2x2-classic` | 4 | Balanced 2-row × 2-col grid with subtle asymmetric split (`52%/48%`, `46%/54%`). |
| `3-tier-cinematic` | 3–5 | Wide horizontal widescreen tiers (3 full-width bars for 3 panels; 1+2+1 for 4 panels). |
| `4-panel-manga-action` | 4 | Slanted top/bottom tiers + **angled diagonal slash gutter** splitting middle duel panels. |
| `5-panel-dramatic` | 5 | Wide hero splash top (`33%`) + 3 angled middle beat panels (`35%`) + wide cliffhanger bottom (`32%`). |
| `6-panel-grid` | 6 | 3 rows × 2 alternating-width columns (`56/44`, `42/58`, `52/48`) respecting RTL/LTR flow. |
| `webtoon-vertical` | 1+ | Single-column `800px` mobile scroll strip with `34px` vertical breathing gutters. |

In `rtl` mode, panels inside every horizontal row are ordered **right-to-left** automatically (`P1` top-right, `P2` top-left, etc.), and diagonal cuts mirror accordingly.

---

## 3. Deterministic Vector Lettering Primitives

All coordinates `(x, y)` map into the panel's inscribed safe box and are automatically wrapped + clamped so text never clips against ink borders or diagonal gutters.

| `type` | Required Fields | Optional Fields |
|---|---|---|
| `speech` | `text` | `x`, `y` (`0..1`), `tail` (`bottom-left`, `bottom-right`, `bottom`, `left`, `right`, `top-left`, `top-right`, `none`), `fill` |
| `thought` | `text` | `x`, `y`, `tail` (directs trailing thought circles), `fill` |
| `shout` | `text` | `x`, `y`, `fill` (auto-uppercased inside jagged star burst) |
| `caption` | `text` | `x`, `y`, `fill`, `text_color` |
| `sfx` | `text` | `x`, `y`, `angle` (degrees, e.g. `-12`), `size` (px), `fill`, `stroke` |

---

## 4. Character & Prompt Continuity Tips

1. **Text-free generation prompts:** Always include `"no speech bubbles, no text, no word balloons, no sound effects"` when calling `scripts/generate_image.py`.
2. **Reserve headroom for bubbles:** Describe `"generous sky or dark wall space in upper third"` in establishing shots so speech ovals do not cover character faces.
3. **Pass character sheets via `--reference`:** Keep outfits, hairstyles, and armor silhouettes identical across all 5 panels by locking a shared turnaround reference sheet.
