#!/usr/bin/env python3
"""Sequential Comic & Manga Panel Composer (Python 3.11+ stdlib only).

Deterministic SVG + HTML sequential page composer with:
- Reading orders: rtl (Japanese Manga right-to-left) and ltr (Western / Webtoon)
- 6 dynamic layouts: 2x2-classic, 3-tier-cinematic, 4-panel-manga-action
  (with angled diagonal slash gutter), 5-panel-dramatic, 6-panel-grid,
  and webtoon-vertical
- Vector speech bubbles & lettering: speech, thought, shout, caption, sfx
- Optional halftone screentone SVG patterns & paper finishes (manga, western, webtoon)
- Graceful stylized placeholder artwork or real PNG/JPG/WebP/SVG image embedding
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import mimetypes
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

STYLES = ("manga", "western", "webtoon")
LAYOUTS = (
    "2x2-classic",
    "3-tier-cinematic",
    "4-panel-manga-action",
    "5-panel-dramatic",
    "6-panel-grid",
    "webtoon-vertical",
)
READING_ORDERS = ("rtl", "ltr")

STYLE_THEMES: dict[str, dict[str, str]] = {
    "manga": {
        "name": "Manga Ink & Screentone",
        "default_reading_order": "rtl",
        "outer_bg": "#15161A",
        "page_bg": "#FAF8F3",
        "gutter_bg": "#FAF8F3",
        "ink": "#111113",
        "bubble_fill": "#FFFFFF",
        "caption_fill": "#141418",
        "caption_text": "#FAF8F3",
        "shout_fill": "#FFFFFF",
        "sfx_fill": "#111113",
        "sfx_stroke": "#FFFFFF",
        "accent": "#E11D48",
        "border_width": "3.2",
        "font_stack": "'Anime Ace', 'Comic Neue', 'BIZ UDPGothic', 'Yu Gothic UI', 'Segoe UI', sans-serif",
        "sfx_font": "'Impact', 'Arial Black', 'Yu Gothic UI', 'Meiryo', sans-serif",
    },
    "western": {
        "name": "Western Comic Color",
        "default_reading_order": "ltr",
        "outer_bg": "#141720",
        "page_bg": "#FBF6EA",
        "gutter_bg": "#FBF6EA",
        "ink": "#141418",
        "bubble_fill": "#FFFFFF",
        "caption_fill": "#FFE89E",
        "caption_text": "#141418",
        "shout_fill": "#FFF3B0",
        "sfx_fill": "#F59E0B",
        "sfx_stroke": "#141418",
        "accent": "#2563EB",
        "border_width": "3.5",
        "font_stack": "'Comic Sans MS', 'Trebuchet MS', 'Segoe UI', sans-serif",
        "sfx_font": "'Impact', 'Arial Black', sans-serif",
    },
    "webtoon": {
        "name": "Webtoon Vertical Scroll",
        "default_reading_order": "ltr",
        "outer_bg": "#0C0E14",
        "page_bg": "#0F121A",
        "gutter_bg": "#0F121A",
        "ink": "#E2E8F0",
        "bubble_fill": "#FFFFFF",
        "caption_fill": "#1E293B",
        "caption_text": "#F8FAFC",
        "shout_fill": "#FEF08A",
        "sfx_fill": "#38BDF8",
        "sfx_stroke": "#0F172A",
        "accent": "#38BDF8",
        "border_width": "2.4",
        "font_stack": "'Inter', 'Segoe UI', 'Noto Sans', sans-serif",
        "sfx_font": "'Impact', 'Arial Black', 'Yu Gothic UI', sans-serif",
    },
}


@dataclass
class PanelGeom:
    """Geometric polygon and safe interior rectangle for a single comic panel."""

    index: int
    points: list[tuple[float, float]]
    bbox: tuple[float, float, float, float]  # x0, y0, x1, y1
    safe_rect: tuple[float, float, float, float]  # sx0, sy0, sx1, sy1


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _poly_bbox(pts: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _inscribed_safe_rect(
    pts: list[tuple[float, float]], inset: float = 16.0
) -> tuple[float, float, float, float]:
    """Compute a conservative axis-aligned safe box strictly inside a 4-vertex quad."""
    if len(pts) == 4:
        # Sort by y to separate top 2 vertices from bottom 2 vertices
        by_y = sorted(pts, key=lambda p: (p[1], p[0]))
        top_pair = sorted(by_y[:2], key=lambda p: p[0])
        bot_pair = sorted(by_y[2:], key=lambda p: p[0])
        sx0 = max(top_pair[0][0], bot_pair[0][0]) + inset
        sx1 = min(top_pair[1][0], bot_pair[1][0]) - inset
        sy0 = max(top_pair[0][1], top_pair[1][1]) + inset
        sy1 = min(bot_pair[0][1], bot_pair[1][1]) - inset
        if sx1 - sx0 >= 80 and sy1 - sy0 >= 60:
            return (sx0, sy0, sx1, sy1)
    x0, y0, x1, y1 = _poly_bbox(pts)
    return (x0 + inset, y0 + inset, max(x0 + inset + 40, x1 - inset), max(y0 + inset + 40, y1 - inset))


def _make_rect_panel(index: int, x: float, y: float, w: float, h: float, inset: float = 16.0) -> PanelGeom:
    pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    return PanelGeom(
        index=index,
        points=pts,
        bbox=(x, y, x + w, y + h),
        safe_rect=_inscribed_safe_rect(pts, inset=inset),
    )


def _make_poly_panel(index: int, pts: list[tuple[float, float]], inset: float = 18.0) -> PanelGeom:
    return PanelGeom(
        index=index,
        points=pts,
        bbox=_poly_bbox(pts),
        safe_rect=_inscribed_safe_rect(pts, inset=inset),
    )


def _row_order(items: list[Any], reading_order: str) -> list[Any]:
    return list(reversed(items)) if reading_order == "rtl" else list(items)


def compute_layout(
    layout: str,
    reading_order: str,
    panel_count: int,
    panels_meta: list[dict[str, Any]] | None = None,
) -> tuple[float, float, list[PanelGeom]]:
    """Compute canvas dimensions and panel polygons ordered in exact reading order."""
    if layout == "webtoon-vertical":
        canvas_w = 800.0
        margin_x = 36.0
        margin_y = 44.0
        gutter = 34.0
        inner_w = canvas_w - 2 * margin_x
        n = max(1, panel_count)
        heights: list[float] = []
        for idx in range(n):
            aspect = ""
            if panels_meta and idx < len(panels_meta):
                aspect = str(panels_meta[idx].get("aspect", "")).lower()
            if aspect == "tall":
                heights.append(520.0)
            elif aspect == "wide":
                heights.append(340.0)
            elif aspect == "square":
                heights.append(480.0)
            else:
                heights.append(420.0 if idx % 2 == 0 else 380.0)
        canvas_h = margin_y * 2 + sum(heights) + gutter * max(0, n - 1)
        geoms: list[PanelGeom] = []
        y_cur = margin_y
        for idx, ph in enumerate(heights):
            geoms.append(_make_rect_panel(idx, margin_x, y_cur, inner_w, ph, inset=20.0))
            y_cur += ph + gutter
        return canvas_w, canvas_h, geoms

    canvas_w = 1000.0
    canvas_h = 1420.0
    mx = 40.0
    my = 42.0
    g = 18.0
    cw = canvas_w - 2 * mx
    ch = canvas_h - 2 * my

    geoms: list[PanelGeom] = []

    if layout == "2x2-classic":
        r1_h = (ch - g) * 0.48
        r2_h = ch - g - r1_h
        c1_w = (cw - g) * 0.52
        c2_w = cw - g - c1_w
        row1 = [
            [(mx, my), (mx + c1_w, my), (mx + c1_w, my + r1_h), (mx, my + r1_h)],
            [(mx + c1_w + g, my), (mx + cw, my), (mx + cw, my + r1_h), (mx + c1_w + g, my + r1_h)],
        ]
        y2 = my + r1_h + g
        c3_w = (cw - g) * 0.46
        c4_w = cw - g - c3_w
        row2 = [
            [(mx, y2), (mx + c3_w, y2), (mx + c3_w, y2 + r2_h), (mx, y2 + r2_h)],
            [(mx + c3_w + g, y2), (mx + cw, y2), (mx + cw, y2 + r2_h), (mx + c3_w + g, y2 + r2_h)],
        ]
        ordered = _row_order(row1, reading_order) + _row_order(row2, reading_order)
        for i, pts in enumerate(ordered):
            geoms.append(_make_poly_panel(i, pts))

    elif layout == "3-tier-cinematic":
        t1_h = (ch - 2 * g) * 0.32
        t2_h = (ch - 2 * g) * 0.35
        t3_h = ch - 2 * g - t1_h - t2_h
        y2 = my + t1_h + g
        y3 = y2 + t2_h + g
        geoms.append(_make_rect_panel(0, mx, my, cw, t1_h))
        if panel_count <= 3:
            geoms.append(_make_rect_panel(1, mx, y2, cw, t2_h))
            geoms.append(_make_rect_panel(2, mx, y3, cw, t3_h))
        elif panel_count == 4:
            w_l = (cw - g) * 0.50
            w_r = cw - g - w_l
            mid_row = [
                [(mx, y2), (mx + w_l, y2), (mx + w_l, y2 + t2_h), (mx, y2 + t2_h)],
                [(mx + w_l + g, y2), (mx + cw, y2), (mx + cw, y2 + t2_h), (mx + w_l + g, y2 + t2_h)],
            ]
            for i, pts in enumerate(_row_order(mid_row, reading_order), start=1):
                geoms.append(_make_poly_panel(i, pts))
            geoms.append(_make_rect_panel(3, mx, y3, cw, t3_h))
        else:
            w_l = (cw - g) * 0.54
            w_r = cw - g - w_l
            mid_row = [
                [(mx, y2), (mx + w_l, y2), (mx + w_l, y2 + t2_h), (mx, y2 + t2_h)],
                [(mx + w_l + g, y2), (mx + cw, y2), (mx + cw, y2 + t2_h), (mx + w_l + g, y2 + t2_h)],
            ]
            bot_row = [
                [(mx, y3), (mx + w_r, y3), (mx + w_r, y3 + t3_h), (mx, y3 + t3_h)],
                [(mx + w_r + g, y3), (mx + cw, y3), (mx + cw, y3 + t3_h), (mx + w_r + g, y3 + t3_h)],
            ]
            ordered = _row_order(mid_row, reading_order) + _row_order(bot_row, reading_order)
            for i, pts in enumerate(ordered, start=1):
                geoms.append(_make_poly_panel(i, pts))

    elif layout == "4-panel-manga-action":
        # Dynamic angled diagonal slash gutter separating middle action panels!
        # Slight horizontal slant on tier borders + bold diagonal cut in tier 2
        slant = 18.0 if reading_order == "rtl" else -18.0
        t1_bot_l = my + ch * 0.27 - slant
        t1_bot_r = my + ch * 0.27 + slant
        tier1 = [(mx, my), (mx + cw, my), (mx + cw, t1_bot_r), (mx, t1_bot_l)]

        t2_top_l = t1_bot_l + g
        t2_top_r = t1_bot_r + g
        t2_bot_l = my + ch * 0.72 + slant
        t2_bot_r = my + ch * 0.72 - slant

        # Diagonal slash divider across tier 2
        if reading_order == "rtl":
            # Right-to-left: Panel 2 on right-top wedge, Panel 3 on left-bottom wedge
            cut_top = mx + cw * 0.44
            cut_bot = mx + cw * 0.60
        else:
            cut_top = mx + cw * 0.56
            cut_bot = mx + cw * 0.40

        # Compute horizontal offset so perpendicular diagonal gutter is ~g wide
        dy = (t2_bot_l - t2_top_l)
        dx = cut_bot - cut_top
        seg_len = math.hypot(dx, dy) or 1.0
        horiz_gap = g * seg_len / abs(dy) if abs(dy) > 1 else g
        half_gap = horiz_gap / 2.0

        # Interpolate y along slanted top & bottom edges at x
        def _y_on_line(x: float, y_l: float, y_r: float) -> float:
            t = (x - mx) / cw
            return y_l + t * (y_r - y_l)

        lx_top = cut_top - half_gap
        lx_bot = cut_bot - half_gap
        rx_top = cut_top + half_gap
        rx_bot = cut_bot + half_gap

        left_wedge = [
            (mx, t2_top_l),
            (lx_top, _y_on_line(lx_top, t2_top_l, t2_top_r)),
            (lx_bot, _y_on_line(lx_bot, t2_bot_l, t2_bot_r)),
            (mx, t2_bot_l),
        ]
        right_wedge = [
            (rx_top, _y_on_line(rx_top, t2_top_l, t2_top_r)),
            (mx + cw, t2_top_r),
            (mx + cw, t2_bot_r),
            (rx_bot, _y_on_line(rx_bot, t2_bot_l, t2_bot_r)),
        ]
        mid_ordered = _row_order([left_wedge, right_wedge], reading_order)

        t3_top_l = t2_bot_l + g
        t3_top_r = t2_bot_r + g
        tier3 = [(mx, t3_top_l), (mx + cw, t3_top_r), (mx + cw, my + ch), (mx, my + ch)]

        for i, pts in enumerate([tier1, *mid_ordered, tier3]):
            geoms.append(_make_poly_panel(i, pts, inset=20.0))

    elif layout == "5-panel-dramatic":
        # Wide hero splash top + 3 angled beat panels + wide cliffhanger bottom
        t1_h = (ch - 2 * g) * 0.33
        t2_h = (ch - 2 * g) * 0.35
        t3_h = ch - 2 * g - t1_h - t2_h
        y2 = my + t1_h + g
        y3 = y2 + t2_h + g

        # Panel 1: wide hero splash top
        geoms.append(_make_rect_panel(0, mx, my, cw, t1_h, inset=18.0))

        # Middle tier: 3 dynamic beat panels with subtle dramatic slash angles
        skew = 16.0 if reading_order == "rtl" else -16.0
        c1_top = mx + cw * 0.33 + skew
        c1_bot = mx + cw * 0.33 - skew
        c2_top = mx + cw * 0.67 + skew
        c2_bot = mx + cw * 0.67 - skew

        seg1_len = math.hypot(c1_bot - c1_top, t2_h) or 1.0
        hg = (g * seg1_len / t2_h) / 2.0

        beat_left = [
            (mx, y2),
            (c1_top - hg, y2),
            (c1_bot - hg, y2 + t2_h),
            (mx, y2 + t2_h),
        ]
        beat_mid = [
            (c1_top + hg, y2),
            (c2_top - hg, y2),
            (c2_bot - hg, y2 + t2_h),
            (c1_bot + hg, y2 + t2_h),
        ]
        beat_right = [
            (c2_top + hg, y2),
            (mx + cw, y2),
            (mx + cw, y2 + t2_h),
            (c2_bot + hg, y2 + t2_h),
        ]
        for i, pts in enumerate(_row_order([beat_left, beat_mid, beat_right], reading_order), start=1):
            geoms.append(_make_poly_panel(i, pts, inset=16.0))

        # Panel 5: wide cliffhanger bottom
        geoms.append(_make_rect_panel(4, mx, y3, cw, t3_h, inset=18.0))

    elif layout == "6-panel-grid":
        ratios = [(0.56, 0.32), (0.42, 0.35), (0.52, 0.33)]
        total_rh = sum(r[1] for r in ratios)
        avail_h = ch - 2 * g
        y_cur = my
        idx = 0
        for col_split, rh_frac in ratios:
            row_h = avail_h * (rh_frac / total_rh)
            w_l = (cw - g) * col_split
            w_r = cw - g - w_l
            row_polys = [
                [(mx, y_cur), (mx + w_l, y_cur), (mx + w_l, y_cur + row_h), (mx, y_cur + row_h)],
                [(mx + w_l + g, y_cur), (mx + cw, y_cur), (mx + cw, y_cur + row_h), (mx + w_l + g, y_cur + row_h)],
            ]
            for pts in _row_order(row_polys, reading_order):
                geoms.append(_make_poly_panel(idx, pts))
                idx += 1
            y_cur += row_h + g

    else:
        raise ValueError(f"Unsupported layout '{layout}'. Valid layouts: {', '.join(LAYOUTS)}")

    # If user supplied extra panels beyond template slots, append a final extra row cleanly
    while len(geoms) < panel_count:
        extra_idx = len(geoms)
        last = geoms[-1]
        x0, y0, x1, y1 = last.bbox
        geoms.append(_make_rect_panel(extra_idx, x0, y0, x1 - x0, y1 - y0))

    return canvas_w, canvas_h, geoms[:panel_count]


def _char_width_units(ch: str) -> float:
    """Estimate relative glyph width for deterministic wrapping (Latin vs CJK)."""
    code = ord(ch)
    if code >= 0x3000:
        return 1.85
    if ch.isupper():
        return 1.15
    if ch in "ilIjtf.,!':; ":
        return 0.65
    return 0.98


def _str_width_units(text: str) -> float:
    return sum(_char_width_units(c) for c in text)


def _wrap_text_units(text: str, max_units: float) -> list[str]:
    """Deterministically wrap text (space-separated or CJK run) to max_units."""
    clean = " ".join(text.strip().split())
    if not clean:
        return [""]
    words = clean.split(" ")
    lines: list[str] = []
    cur = ""
    for word in words:
        candidate = word if not cur else f"{cur} {word}"
        if _str_width_units(candidate) <= max_units:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            # Break overly long single tokens (e.g. CJK or unbroken shout)
            if _str_width_units(word) > max_units:
                buf = ""
                for ch in word:
                    if _str_width_units(buf + ch) <= max_units or not buf:
                        buf += ch
                    else:
                        lines.append(buf)
                        buf = ch
                cur = buf
            else:
                cur = word
    if cur:
        lines.append(cur)
    return lines


def _fit_text_box(
    text: str,
    max_box_w: float,
    max_box_h: float,
    base_font_px: float = 15.0,
    min_font_px: float = 10.5,
    pad_x: float = 28.0,
    pad_y: float = 20.0,
    target_ratio: float = 1.65,
) -> tuple[list[str], float, float, float]:
    """Wrap text and shrink font only if needed so it never overflows safe panel bounds."""
    avail_w = max(56.0, max_box_w - pad_x)
    avail_h = max(34.0, max_box_h - pad_y)

    font_px = base_font_px
    while font_px >= min_font_px:
        unit_px = font_px * 0.56
        # Aim for pleasant comic oval width while obeying panel width ceiling
        ideal_w = min(avail_w, max(96.0, math.sqrt(max(1.0, _str_width_units(text)) * unit_px * font_px * 1.35 * target_ratio)))
        max_units = max(6.0, ideal_w / unit_px)
        lines = _wrap_text_units(text, max_units)
        line_h = font_px * 1.24
        text_w = max((_str_width_units(ln) * unit_px for ln in lines), default=40.0)
        text_h = len(lines) * line_h
        if text_w <= avail_w and text_h <= avail_h:
            return lines, font_px, text_w + pad_x, text_h + pad_y
        # Try wider up to avail_w before dropping font size
        if ideal_w < avail_w - 4.0:
            max_units_wide = max(6.0, avail_w / unit_px)
            lines_w = _wrap_text_units(text, max_units_wide)
            text_w2 = max((_str_width_units(ln) * unit_px for ln in lines_w), default=40.0)
            text_h2 = len(lines_w) * line_h
            if text_w2 <= avail_w and text_h2 <= avail_h:
                return lines_w, font_px, text_w2 + pad_x, text_h2 + pad_y
        font_px -= 1.0

    unit_px = min_font_px * 0.56
    lines = _wrap_text_units(text, max(5.0, avail_w / unit_px))
    line_h = min_font_px * 1.22
    text_w = min(avail_w, max((_str_width_units(ln) * unit_px for ln in lines), default=40.0))
    text_h = min(avail_h, len(lines) * line_h)
    return lines, min_font_px, text_w + pad_x, text_h + pad_y


def _render_multiline_text(
    lines: list[str],
    cx: float,
    cy: float,
    font_px: float,
    fill: str,
    font_family: str,
    weight: str = "700",
    anchor: str = "middle",
    extra_attrs: str = "",
) -> str:
    line_h = font_px * 1.22
    total_h = (len(lines) - 1) * line_h
    start_y = cy - total_h / 2.0
    tspans = []
    for idx, line in enumerate(lines):
        y = start_y + idx * line_h
        tspans.append(f'<tspan x="{cx:.1f}" y="{y:.1f}">{html.escape(line)}</tspan>')
    return (
        f'<text text-anchor="{anchor}" dominant-baseline="central" '
        f'font-family="{html.escape(font_family)}" font-size="{font_px:.1f}" '
        f'font-weight="{weight}" fill="{fill}" {extra_attrs}>'
        f'{"".join(tspans)}</text>'
    )


def _tail_vector(tail: str) -> tuple[float, float]:
    mapping = {
        "bottom-left": (-0.65, 1.0),
        "bottom-right": (0.65, 1.0),
        "bottom": (0.0, 1.05),
        "left": (-1.05, 0.25),
        "right": (1.05, 0.25),
        "top-left": (-0.65, -1.0),
        "top-right": (0.65, -1.0),
        "top": (0.0, -1.05),
    }
    return mapping.get(tail.lower(), (0.45, 1.0))


def _render_speech_bubble(
    elem: dict[str, Any],
    safe_rect: tuple[float, float, float, float],
    theme: dict[str, str],
) -> str:
    sx0, sy0, sx1, sy1 = safe_rect
    sw, sh = sx1 - sx0, sy1 - sy0
    text = str(elem.get("text", "")).strip()
    if not text:
        return ""
    x_pct = float(elem.get("x", 0.28))
    y_pct = float(elem.get("y", 0.22))
    tail = str(elem.get("tail", "bottom-right")).lower()

    lines, font_px, box_w, box_h = _fit_text_box(
        text, max_box_w=sw * 0.90, max_box_h=sh * 0.56, base_font_px=14.5, pad_x=34.0, pad_y=24.0
    )
    rx = max(36.0, box_w * 0.56)
    ry = max(24.0, box_h * 0.58)
    rx = min(rx, sw * 0.46)
    ry = min(ry, sh * 0.34)

    tail_pad_y = 18.0 if tail != "none" and ("bottom" in tail or "top" in tail) else 4.0
    tail_pad_x = 14.0 if tail != "none" and ("left" in tail or "right" in tail) else 4.0

    cx = _clamp(sx0 + x_pct * sw, sx0 + rx + tail_pad_x, sx1 - rx - tail_pad_x)
    cy = _clamp(sy0 + y_pct * sh, sy0 + ry + tail_pad_y, sy1 - ry - tail_pad_y)
    # Re-center cleanly if bubble fills almost full safe width/height
    if sx0 + rx + tail_pad_x > sx1 - rx - tail_pad_x:
        cx = (sx0 + sx1) / 2.0
    if sy0 + ry + tail_pad_y > sy1 - ry - tail_pad_y:
        cy = (sy0 + sy1) / 2.0

    ink = theme["ink"]
    fill = str(elem.get("fill") or theme["bubble_fill"])
    bw = 2.4

    tail_path = ""
    if tail != "none":
        vx, vy = _tail_vector(tail)
        tip_x = _clamp(cx + vx * (rx * 0.72 + 24.0), sx0 + 4.0, sx1 - 4.0)
        tip_y = _clamp(cy + vy * (ry * 0.78 + 24.0), sy0 + 4.0, sy1 - 4.0)
        ang = math.atan2(tip_y - cy, tip_x - cx)
        a1 = ang - 0.24
        a2 = ang + 0.24
        b1x = cx + math.cos(a1) * (rx * 0.78)
        b1y = cy + math.sin(a1) * (ry * 0.78)
        b2x = cx + math.cos(a2) * (rx * 0.78)
        b2y = cy + math.sin(a2) * (ry * 0.78)
        ctrl_x = (b1x + tip_x) / 2.0 + math.sin(ang) * 4.0
        ctrl_y = (b1y + tip_y) / 2.0 - math.cos(ang) * 4.0
        d = f"M {b1x:.1f} {b1y:.1f} Q {ctrl_x:.1f} {ctrl_y:.1f} {tip_x:.1f} {tip_y:.1f} L {b2x:.1f} {b2y:.1f} Z"
        # Two-pass stroke then fill guarantees seamless zero-interior-line tail union
        tail_stroke = f'<path d="{d}" fill="none" stroke="{ink}" stroke-width="{bw * 2:.1f}" stroke-linejoin="round" />'
        tail_fill = f'<path d="{d}" fill="{fill}" stroke="none" />'
    else:
        tail_stroke = ""
        tail_fill = ""

    body_stroke = f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="none" stroke="{ink}" stroke-width="{bw * 2:.1f}" />'
    body_fill = f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{fill}" stroke="none" />'
    txt_svg = _render_multiline_text(lines, cx, cy, font_px, "#111113", theme["font_stack"], weight="700")
    return f"<g>{body_stroke}{tail_stroke}{body_fill}{tail_fill}{txt_svg}</g>"


def _render_thought_bubble(
    elem: dict[str, Any],
    safe_rect: tuple[float, float, float, float],
    theme: dict[str, str],
) -> str:
    sx0, sy0, sx1, sy1 = safe_rect
    sw, sh = sx1 - sx0, sy1 - sy0
    text = str(elem.get("text", "")).strip()
    if not text:
        return ""
    x_pct = float(elem.get("x", 0.50))
    y_pct = float(elem.get("y", 0.25))
    tail = str(elem.get("tail", "bottom-left")).lower()

    lines, font_px, box_w, box_h = _fit_text_box(
        text, max_box_w=sw * 0.88, max_box_h=sh * 0.52, base_font_px=13.5, pad_x=38.0, pad_y=28.0
    )
    rx = min(max(42.0, box_w * 0.56), sw * 0.44)
    ry = min(max(28.0, box_h * 0.60), sh * 0.30)

    cx = _clamp(sx0 + x_pct * sw, sx0 + rx + 10.0, sx1 - rx - 10.0)
    cy = _clamp(sy0 + y_pct * sh, sy0 + ry + 10.0, sy1 - ry - 26.0)
    if sx0 + rx + 10.0 > sx1 - rx - 10.0:
        cx = (sx0 + sx1) / 2.0
    if sy0 + ry + 10.0 > sy1 - ry - 26.0:
        cy = (sy0 + sy1) / 2.0

    # Generate scalloped cloud path around ellipse
    lobes = 14
    pts = []
    for i in range(lobes):
        th = (2.0 * math.pi * i) / lobes
        pts.append((cx + rx * math.cos(th), cy + ry * math.sin(th)))
    d_parts = [f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(lobes):
        p0 = pts[i]
        p1 = pts[(i + 1) % lobes]
        mx_p = (p0[0] + p1[0]) / 2.0
        my_p = (p0[1] + p1[1]) / 2.0
        nx = mx_p - cx
        ny = my_p - cy
        norm = math.hypot(nx, ny) or 1.0
        bump = min(13.0, min(rx, ry) * 0.28)
        ctrl_x = mx_p + (nx / norm) * bump
        ctrl_y = my_p + (ny / norm) * bump
        d_parts.append(f"Q {ctrl_x:.1f} {ctrl_y:.1f} {p1[0]:.1f} {p1[1]:.1f}")
    d_parts.append("Z")
    cloud_d = " ".join(d_parts)

    ink = theme["ink"]
    fill = str(elem.get("fill") or theme["bubble_fill"])
    vx, vy = _tail_vector(tail)
    beads = []
    for frac, rad in ((0.96, 6.2), (1.16, 4.0)):
        bx = _clamp(cx + vx * (rx * frac + 6.0), sx0 + rad + 3, sx1 - rad - 3)
        by = _clamp(cy + vy * (ry * frac + 12.0), sy0 + rad + 3, sy1 - rad - 3)
        beads.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{rad:.1f}" fill="{fill}" stroke="{ink}" stroke-width="2.0" />')

    cloud = f'<path d="{cloud_d}" fill="{fill}" stroke="{ink}" stroke-width="2.3" stroke-linejoin="round" />'
    txt_svg = _render_multiline_text(lines, cx, cy, font_px, "#111113", theme["font_stack"], weight="600")
    return f"<g>{''.join(beads)}{cloud}{txt_svg}</g>"


def _render_shout_bubble(
    elem: dict[str, Any],
    safe_rect: tuple[float, float, float, float],
    theme: dict[str, str],
    seed_idx: int,
) -> str:
    sx0, sy0, sx1, sy1 = safe_rect
    sw, sh = sx1 - sx0, sy1 - sy0
    text = str(elem.get("text", "")).strip().upper()
    if not text:
        return ""
    x_pct = float(elem.get("x", 0.50))
    y_pct = float(elem.get("y", 0.50))

    lines, font_px, box_w, box_h = _fit_text_box(
        text, max_box_w=sw * 0.84, max_box_h=sh * 0.50, base_font_px=16.5, pad_x=36.0, pad_y=28.0
    )
    inner_rx = min(max(44.0, box_w * 0.56), sw * 0.36)
    inner_ry = min(max(28.0, box_h * 0.58), sh * 0.25)
    outer_rx = min(inner_rx * 1.32, sw * 0.47)
    outer_ry = min(inner_ry * 1.36, sh * 0.33)

    cx = _clamp(sx0 + x_pct * sw, sx0 + outer_rx + 4.0, sx1 - outer_rx - 4.0)
    cy = _clamp(sy0 + y_pct * sh, sy0 + outer_ry + 4.0, sy1 - outer_ry - 4.0)
    if sx0 + outer_rx + 4.0 > sx1 - outer_rx - 4.0:
        cx = (sx0 + sx1) / 2.0
    if sy0 + outer_ry + 4.0 > sy1 - outer_ry - 4.0:
        cy = (sy0 + sy1) / 2.0

    spikes = 18
    poly_pts = []
    for i in range(spikes * 2):
        th = (math.pi * i) / spikes
        is_peak = (i % 2 == 0)
        jitter = 1.0 + 0.08 * math.sin((i + seed_idx) * 2.3)
        rx_i = (outer_rx if is_peak else inner_rx * 0.94) * jitter
        ry_i = (outer_ry if is_peak else inner_ry * 0.94) * jitter
        poly_pts.append(f"{cx + rx_i * math.cos(th):.1f},{cy + ry_i * math.sin(th):.1f}")

    ink = theme["ink"]
    fill = str(elem.get("fill") or theme["shout_fill"])
    burst = f'<polygon points="{" ".join(poly_pts)}" fill="{fill}" stroke="{ink}" stroke-width="2.6" stroke-linejoin="miter" />'
    txt_svg = _render_multiline_text(lines, cx, cy, font_px, "#111113", theme["font_stack"], weight="900")
    return f"<g>{burst}{txt_svg}</g>"


def _render_caption_box(
    elem: dict[str, Any],
    safe_rect: tuple[float, float, float, float],
    theme: dict[str, str],
) -> str:
    sx0, sy0, sx1, sy1 = safe_rect
    sw, sh = sx1 - sx0, sy1 - sy0
    text = str(elem.get("text", "")).strip()
    if not text:
        return ""
    x_pct = float(elem.get("x", 0.12))
    y_pct = float(elem.get("y", 0.08))

    lines, font_px, box_w, box_h = _fit_text_box(
        text, max_box_w=sw * 0.92, max_box_h=sh * 0.40, base_font_px=13.5, pad_x=24.0, pad_y=16.0, target_ratio=2.4
    )
    box_w = min(box_w, sw * 0.96)
    box_h = min(box_h, sh * 0.45)

    bx = _clamp(sx0 + x_pct * sw - box_w / 2.0, sx0, sx1 - box_w)
    by = _clamp(sy0 + y_pct * sh - box_h / 2.0, sy0, sy1 - box_h)
    cx = bx + box_w / 2.0
    cy = by + box_h / 2.0

    fill = str(elem.get("fill") or theme["caption_fill"])
    txt_color = str(elem.get("text_color") or theme["caption_text"])
    ink = theme["ink"]

    shadow = f'<rect x="{bx + 3.5:.1f}" y="{by + 3.5:.1f}" width="{box_w:.1f}" height="{box_h:.1f}" rx="2" fill="{ink}" opacity="0.85" />'
    box = f'<rect x="{bx:.1f}" y="{by:.1f}" width="{box_w:.1f}" height="{box_h:.1f}" rx="2" fill="{fill}" stroke="{ink}" stroke-width="2.2" />'
    txt_svg = _render_multiline_text(lines, cx, cy, font_px, txt_color, theme["font_stack"], weight="700")
    return f"<g>{shadow}{box}{txt_svg}</g>"


def _render_sfx_text(
    elem: dict[str, Any],
    safe_rect: tuple[float, float, float, float],
    theme: dict[str, str],
) -> str:
    sx0, sy0, sx1, sy1 = safe_rect
    sw, sh = sx1 - sx0, sy1 - sy0
    text = str(elem.get("text", "")).strip()
    if not text:
        return ""
    x_pct = float(elem.get("x", 0.50))
    y_pct = float(elem.get("y", 0.72))
    angle = float(elem.get("angle", -10.0))
    desired_size = float(elem.get("size", 34.0))

    # Clamp font size so rotated SFX fits cleanly inside panel safe bounds
    rad = abs(math.radians(angle))
    cos_a, sin_a = math.cos(rad), math.sin(rad)
    units = max(2.0, _str_width_units(text))
    max_w_font = (sw * 0.88) / (units * 0.62 * max(0.45, cos_a) + 1.2 * sin_a)
    max_h_font = (sh * 0.42) / (1.25 * cos_a + units * 0.5 * sin_a)
    font_px = _clamp(desired_size, 16.0, min(desired_size, max_w_font, max_h_font))

    est_w = units * font_px * 0.62
    est_h = font_px * 1.15
    rot_w = est_w * cos_a + est_h * sin_a
    rot_h = est_w * sin_a + est_h * cos_a

    half_rw = min(sw * 0.46, rot_w / 2.0 + 6.0)
    half_rh = min(sh * 0.44, rot_h / 2.0 + 6.0)
    cx = _clamp(sx0 + x_pct * sw, sx0 + half_rw, sx1 - half_rw)
    cy = _clamp(sy0 + y_pct * sh, sy0 + half_rh, sy1 - half_rh)
    if sx0 + half_rw > sx1 - half_rw:
        cx = (sx0 + sx1) / 2.0
    if sy0 + half_rh > sy1 - half_rh:
        cy = (sy0 + sy1) / 2.0

    fill = str(elem.get("fill") or theme["sfx_fill"])
    halo = str(elem.get("stroke") or theme["sfx_stroke"])
    shadow_col = theme["ink"]
    font_fam = theme["sfx_font"]
    esc_txt = html.escape(text)
    stroke_w = max(4.5, font_px * 0.18)

    return (
        f'<g transform="translate({cx:.1f}, {cy:.1f}) rotate({angle:.1f})">'
        f'<text x="3.5" y="3.5" text-anchor="middle" dominant-baseline="central" '
        f'font-family="{html.escape(font_fam)}" font-size="{font_px:.1f}" font-weight="900" '
        f'letter-spacing="1.5" fill="{shadow_col}" opacity="0.75">{esc_txt}</text>'
        f'<text x="0" y="0" text-anchor="middle" dominant-baseline="central" '
        f'font-family="{html.escape(font_fam)}" font-size="{font_px:.1f}" font-weight="900" '
        f'letter-spacing="1.5" fill="{fill}" stroke="{halo}" stroke-width="{stroke_w:.1f}" '
        f'stroke-linejoin="round" paint-order="stroke fill">{esc_txt}</text>'
        f"</g>"
    )


def _resolve_image_href(image_path: str, base_dir: Path | None, embed: bool) -> str | None:
    p = Path(image_path)
    if not p.is_absolute() and base_dir is not None:
        p = (base_dir / p).resolve()
    if not p.is_file():
        return None
    if embed:
        mime, _ = mimetypes.guess_type(str(p))
        if not mime:
            mime = "image/png"
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    return p.as_uri()


def _render_placeholder_art(
    panel_idx: int,
    geom: PanelGeom,
    panel_spec: dict[str, Any],
    style: str,
    theme: dict[str, str],
) -> str:
    """Render stylized vector artwork + screentone finish when no image file is supplied."""
    x0, y0, x1, y1 = geom.bbox
    w, h = x1 - x0, y1 - y0
    cx, cy = x0 + w / 2.0, y0 + h / 2.0
    mood = str(panel_spec.get("mood", "dramatic")).lower()
    shot_type = str(panel_spec.get("shot_type", "MEDIUM SHOT")).upper()
    prompt = str(panel_spec.get("prompt", "")).strip()

    if style == "manga":
        palettes = [
            ("#E7E5DF", "#C9C6BE", "#222328"),
            ("#D6D3CB", "#9EA0A8", "#18191D"),
            ("#262830", "#4A4D58", "#F4F2EC"),
            ("#ECEAE4", "#B7B5AE", "#1E1F24"),
            ("#1A1C22", "#3A3D49", "#E11D48"),
        ]
    elif style == "western":
        palettes = [
            ("#1E293B", "#3B82F6", "#FDE047"),
            ("#451A03", "#D97706", "#FEF3C7"),
            ("#31102F", "#9D174D", "#FBCFE8"),
            ("#0F172A", "#0284C7", "#E0F2FE"),
            ("#18181B", "#DC2626", "#FCA5A5"),
        ]
    else:
        palettes = [
            ("#0F172A", "#1E3A5F", "#38BDF8"),
            ("#1E1B4B", "#4338CA", "#A5B4FC"),
            ("#132A2E", "#0F766E", "#5EEAD4"),
            ("#1F122B", "#7E22CE", "#E9D5FF"),
            ("#18181B", "#BE123C", "#FDA4AF"),
        ]

    bg1, bg2, fg = palettes[panel_idx % len(palettes)]
    grad_id = f"pgrad-{panel_idx}"
    layers: list[str] = [
        f'<defs><linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{bg1}" /><stop offset="100%" stop-color="{bg2}" />'
        f"</linearGradient></defs>",
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" fill="url(#{grad_id})" />',
    ]

    # Motif geometry by mood
    if mood in {"action", "impact", "clash"}:
        # Radial manga speed lines around offset impact core
        fcx = x0 + w * 0.56
        fcy = y0 + h * 0.52
        rad_max = math.hypot(w, h)
        spokes = []
        for k in range(36):
            ang = (2.0 * math.pi * k) / 36.0
            r_in = min(w, h) * (0.16 + 0.05 * ((k % 3)))
            px1 = fcx + math.cos(ang) * r_in
            py1 = fcy + math.sin(ang) * r_in
            px2 = fcx + math.cos(ang) * rad_max
            py2 = fcy + math.sin(ang) * rad_max
            sw_line = 2.4 if k % 3 == 0 else 1.1
            spokes.append(
                f'<line x1="{px1:.1f}" y1="{py1:.1f}" x2="{px2:.1f}" y2="{py2:.1f}" '
                f'stroke="{fg}" stroke-width="{sw_line:.1f}" opacity="0.32" />'
            )
        layers.extend(spokes)
        # Dynamic diagonal slash arc
        layers.append(
            f'<path d="M {x0 - 20:.1f} {y0 + h * 0.78:.1f} Q {cx:.1f} {cy * 0.92:.1f} {x1 + 20:.1f} {y0 + h * 0.18:.1f} '
            f'L {x1 + 20:.1f} {y0 + h * 0.25:.1f} Q {cx:.1f} {cy * 0.98:.1f} {x0 - 20:.1f} {y0 + h * 0.84:.1f} Z" '
            f'fill="{fg}" opacity="0.88" />'
        )
    elif mood in {"establishing", "skyline", "cliffhanger"}:
        # Dramatic horizon + stylized architecture / shrine silhouettes
        hy = y0 + h * 0.66
        layers.append(f'<rect x="{x0:.1f}" y="{hy:.1f}" width="{w:.1f}" height="{y1 - hy:.1f}" fill="{fg}" opacity="0.22" />')
        moon_x = x0 + w * (0.28 if panel_idx % 2 == 0 else 0.74)
        moon_y = y0 + h * 0.42
        moon_r = min(w, h) * 0.15
        layers.append(f'<circle cx="{moon_x:.1f}" cy="{moon_y:.1f}" r="{moon_r:.1f}" fill="#FFFFFF" opacity="0.45" />')
        # Stepped skyline blocks
        b_count = 9
        bw_step = w / b_count
        for b in range(b_count):
            bh = h * (0.14 + 0.16 * ((b * 7 + panel_idx * 3) % 5) / 4.0)
            bx = x0 + b * bw_step
            layers.append(
                f'<rect x="{bx:.1f}" y="{y1 - bh:.1f}" width="{bw_step + 1:.1f}" height="{bh:.1f}" '
                f'fill="{fg}" opacity="0.48" />'
            )
        # Foreground cloak silhouette
        sil_x = x0 + w * (0.68 if mood == "establishing" else 0.34)
        layers.append(
            f'<path d="M {sil_x - 38:.1f} {y1:.1f} L {sil_x - 22:.1f} {y0 + h * 0.54:.1f} '
            f'L {sil_x:.1f} {y0 + h * 0.48:.1f} L {sil_x + 26:.1f} {y0 + h * 0.56:.1f} '
            f'L {sil_x + 42:.1f} {y1:.1f} Z" fill="{fg}" opacity="0.85" />'
        )
    else:
        # Tension / closeup: vertical rain/speed streaks + shoulder/head silhouette
        for k in range(18):
            lx = x0 + (w / 18.0) * (k + 0.4)
            layers.append(
                f'<line x1="{lx:.1f}" y1="{y0:.1f}" x2="{lx - 18:.1f}" y2="{y1:.1f}" '
                f'stroke="{fg}" stroke-width="1.2" opacity="0.16" />'
            )
        head_x = x0 + w * (0.56 if panel_idx % 2 else 0.44)
        head_y = y0 + h * 0.54
        hr = min(w, h) * 0.14
        layers.append(f'<circle cx="{head_x:.1f}" cy="{head_y:.1f}" r="{hr:.1f}" fill="{fg}" opacity="0.58" />')
        layers.append(
            f'<path d="M {head_x - hr * 1.9:.1f} {y1:.1f} Q {head_x:.1f} {head_y + hr * 0.7:.1f} '
            f'{head_x + hr * 1.9:.1f} {y1:.1f} Z" fill="{fg}" opacity="0.58" />'
        )

    # Screentone halftone overlay on manga style (or subtle texture on all)
    if style == "manga":
        tone_id = "halftone-medium" if mood in {"cliffhanger", "tension"} else "halftone-light"
        layers.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" fill="url(#{tone_id})" />')

    # Subtle bottom-edge shot badge (only in placeholder mode)
    sx0, sy0, sx1, sy1 = geom.safe_rect
    avail_badge_w = max(80.0, sx1 - sx0)
    raw_badge = f"P{panel_idx + 1} · {prompt}" if prompt else f"P{panel_idx + 1} · {shot_type}"
    max_chars = max(10, int((avail_badge_w - 18.0) / 6.4))
    if len(raw_badge) > max_chars:
        badge_txt = raw_badge[: max(4, max_chars - 3)].rstrip() + "..."
    else:
        badge_txt = raw_badge
    badge_w = min(avail_badge_w, max(92.0, len(badge_txt) * 6.4 + 18.0))
    bx = sx0
    by = sy1 - 22.0
    layers.append(
        f'<g opacity="0.80">'
        f'<rect x="{bx:.1f}" y="{by:.1f}" width="{badge_w:.1f}" height="20" rx="3" fill="{theme["ink"]}" />'
        f'<text x="{bx + 8:.1f}" y="{by + 10.5:.1f}" dominant-baseline="central" '
        f'font-family="ui-monospace, Consolas, monospace" font-size="10.5" font-weight="600" '
        f'fill="#F8FAFC">{html.escape(badge_txt)}</text>'
        f"</g>"
    )
    return "".join(layers)


def build_sample_page_spec(style: str, layout: str, reading_order: str | None) -> dict[str, Any]:
    """Generate a rich zero-asset demo comic/manga page tuned to style and layout."""
    order = reading_order or STYLE_THEMES[style]["default_reading_order"]
    if style == "manga":
        title = "ECHOES OF IRON BLADE — Chapter 01"
        base_panels = [
            {
                "id": "p1",
                "shot_type": "WIDE ESTABLISHING",
                "mood": "establishing",
                "prompt": "Rain-swept neon shrine rooftop overlooking Sector 9 skyline",
                "screentone": "light",
                "elements": [
                    {"type": "caption", "text": "TOKYO SECTOR 9 — 02:14 AM", "x": 0.14, "y": 0.10},
                    {"type": "speech", "text": "You finally climbed thirty floors to find me, Kaito.", "x": 0.78, "y": 0.28, "tail": "bottom-left"},
                    {"type": "sfx", "text": "ゴゴゴ", "x": 0.22, "y": 0.64, "angle": -12, "size": 40},
                ],
            },
            {
                "id": "p2",
                "shot_type": "CLOSE-UP DRAW",
                "mood": "tension",
                "prompt": "Thumb pushing tsuba guard free in steady rain",
                "screentone": "medium",
                "elements": [
                    {"type": "speech", "text": "I didn't come here just to talk.", "x": 0.50, "y": 0.24, "tail": "bottom"},
                    {"type": "sfx", "text": "SHING!", "x": 0.62, "y": 0.76, "angle": -14, "size": 30},
                ],
            },
            {
                "id": "p3",
                "shot_type": "IMPACT CLASH",
                "mood": "action",
                "prompt": "High-speed blade parry erupting with sparks",
                "screentone": "light",
                "elements": [
                    {"type": "shout", "text": "TOO SLOW!!", "x": 0.52, "y": 0.26},
                    {"type": "sfx", "text": "KRA-KOOM!", "x": 0.50, "y": 0.74, "angle": -9, "size": 32},
                ],
            },
            {
                "id": "p4",
                "shot_type": "REACTION BEAT",
                "mood": "tension",
                "prompt": "Widened eyes catching the inverted parry stance",
                "screentone": "medium",
                "elements": [
                    {"type": "thought", "text": "Wait—he switched grips mid-strike?!", "x": 0.48, "y": 0.28, "tail": "bottom-right"},
                    {"type": "sfx", "text": "WHOOSH", "x": 0.52, "y": 0.74, "angle": 11, "size": 26},
                ],
            },
            {
                "id": "p5",
                "shot_type": "CLIFFHANGER SPLASH",
                "mood": "cliffhanger",
                "prompt": "Twin blades ignited against storm clouds above city",
                "screentone": "medium",
                "elements": [
                    {"type": "speech", "text": "Show me what four years of exile forged.", "x": 0.76, "y": 0.26, "tail": "bottom-left"},
                    {"type": "sfx", "text": "ドドド", "x": 0.24, "y": 0.46, "angle": -8, "size": 38},
                    {"type": "caption", "text": "TO BE CONTINUED →", "x": 0.84, "y": 0.86},
                ],
            },
            {
                "id": "p6",
                "shot_type": "AFTERGLOW EPILOGUE",
                "mood": "establishing",
                "prompt": "Distant rooftop lightning flash over silent street",
                "screentone": "light",
                "elements": [
                    {"type": "caption", "text": "END OF PROLOGUE", "x": 0.50, "y": 0.16},
                    {"type": "speech", "text": "Round two begins at dawn.", "x": 0.52, "y": 0.54, "tail": "bottom-left"},
                ],
            },
        ]
    elif style == "western":
        title = "SOLAR GUARDIAN #14 — The Relay Breach"
        base_panels = [
            {
                "id": "p1",
                "shot_type": "ORBITAL SPLASH",
                "mood": "establishing",
                "prompt": "Stratos Relay burning above golden cloud deck",
                "elements": [
                    {"type": "caption", "text": "LOW EARTH ORBIT — 400 KM UP", "x": 0.18, "y": 0.12},
                    {"type": "speech", "text": "Shield core is down to four percent!", "x": 0.72, "y": 0.28, "tail": "bottom-left"},
                ],
            },
            {
                "id": "p2",
                "shot_type": "HERO CLOSE-UP",
                "mood": "tension",
                "prompt": "Visor reflection catching incoming meteor swarm",
                "elements": [
                    {"type": "speech", "text": "Then cut the safeties and boost!", "x": 0.48, "y": 0.26, "tail": "bottom-right"},
                    {"type": "sfx", "text": "CLANG!", "x": 0.54, "y": 0.76, "angle": -11, "size": 28},
                ],
            },
            {
                "id": "p3",
                "shot_type": "IMPACT BURST",
                "mood": "action",
                "prompt": "Kinetic shockwave punching through steel bulkhead",
                "elements": [
                    {"type": "shout", "text": "HOLD THE LINE!!", "x": 0.50, "y": 0.26},
                    {"type": "sfx", "text": "KRA-KOOM!", "x": 0.50, "y": 0.74, "angle": -8, "size": 32},
                ],
            },
            {
                "id": "p4",
                "shot_type": "INTERNAL BEAT",
                "mood": "tension",
                "prompt": "Pilot grasping emergency thruster lever",
                "elements": [
                    {"type": "thought", "text": "One spark and this whole hull splits...", "x": 0.50, "y": 0.28, "tail": "bottom-left"},
                ],
            },
            {
                "id": "p5",
                "shot_type": "CLIFFHANGER REVEAL",
                "mood": "cliffhanger",
                "prompt": "Colossal silhouette emerging through orbital smoke",
                "elements": [
                    {"type": "speech", "text": "That wasn't a meteor shower—it's a fleet.", "x": 0.28, "y": 0.26, "tail": "bottom-right"},
                    {"type": "caption", "text": "NEXT ISSUE: ZERO HORIZON", "x": 0.82, "y": 0.86},
                ],
            },
            {
                "id": "p6",
                "shot_type": "FINAL TAG",
                "mood": "establishing",
                "prompt": "Dawn light cresting Earth's blue horizon",
                "elements": [
                    {"type": "caption", "text": "MEANWHILE, ON GROUND CONTROL...", "x": 0.50, "y": 0.20},
                ],
            },
        ]
    else:  # webtoon
        title = "STARLIGHT COURIER — Episode 08"
        base_panels = [
            {
                "id": "p1",
                "shot_type": "WIDE ESTABLISHING",
                "mood": "establishing",
                "aspect": "wide",
                "prompt": "Floating glass monorail glinting over twilight harbor",
                "elements": [
                    {"type": "caption", "text": "SECTOR HARBOR — LAST TRAIN", "x": 0.22, "y": 0.14},
                    {"type": "speech", "text": "The parcel disappears at midnight.", "x": 0.72, "y": 0.34, "tail": "bottom-left"},
                ],
            },
            {
                "id": "p2",
                "shot_type": "TENSION BEAT",
                "mood": "tension",
                "aspect": "square",
                "prompt": "Courier tightening satchel strap under neon canopy",
                "elements": [
                    {"type": "thought", "text": "Forty seconds until the bridge locks...", "x": 0.44, "y": 0.26, "tail": "bottom-right"},
                    {"type": "sfx", "text": "WHOOSH!", "x": 0.68, "y": 0.74, "angle": -10, "size": 30},
                ],
            },
            {
                "id": "p3",
                "shot_type": "ACTION LEAP",
                "mood": "action",
                "aspect": "tall",
                "prompt": "Courier vaulting across train roof mid-rain",
                "elements": [
                    {"type": "shout", "text": "CATCH THIS!!", "x": 0.50, "y": 0.24},
                    {"type": "sfx", "text": "DASH!", "x": 0.52, "y": 0.76, "angle": -12, "size": 36},
                ],
            },
            {
                "id": "p4",
                "shot_type": "REACTION CLOSEUP",
                "mood": "tension",
                "aspect": "square",
                "prompt": "Glowing holographic keycard snapping into slot",
                "elements": [
                    {"type": "speech", "text": "Delivery confirmed—two seconds to spare.", "x": 0.50, "y": 0.24, "tail": "bottom"},
                ],
            },
            {
                "id": "p5",
                "shot_type": "CLIFFHANGER",
                "mood": "cliffhanger",
                "aspect": "wide",
                "prompt": "Mysterious sender smiling from upper glass balcony",
                "elements": [
                    {"type": "speech", "text": "Now open the second envelope.", "x": 0.34, "y": 0.28, "tail": "bottom-right"},
                    {"type": "caption", "text": "NEXT EPISODE FRIDAY", "x": 0.80, "y": 0.86},
                ],
            },
            {
                "id": "p6",
                "shot_type": "EPILOGUE",
                "mood": "establishing",
                "aspect": "wide",
                "prompt": "City lanterns drifting above calm harbor water",
                "elements": [
                    {"type": "caption", "text": "TO BE CONTINUED", "x": 0.50, "y": 0.50},
                ],
            },
        ]

    desired_counts = {
        "2x2-classic": 4,
        "3-tier-cinematic": 4,
        "4-panel-manga-action": 4,
        "5-panel-dramatic": 5,
        "6-panel-grid": 6,
        "webtoon-vertical": 5,
    }
    count = desired_counts.get(layout, 5)
    return {
        "title": title,
        "style": style,
        "layout": layout,
        "reading_order": order,
        "screentone": style == "manga",
        "panels": base_panels[:count],
    }


def render_comic_svg(
    spec: dict[str, Any],
    base_dir: Path | None = None,
    embed_images: bool = False,
) -> tuple[str, float, float, dict[str, str]]:
    """Render complete vector SVG comic/manga page with gutters, screentones, and lettering."""
    style = str(spec.get("style", "manga")).lower()
    if style not in STYLE_THEMES:
        raise ValueError(f"Unsupported style '{style}'. Choose from: {', '.join(STYLES)}")
    theme = STYLE_THEMES[style]

    layout = str(spec.get("layout", "5-panel-dramatic")).lower()
    if layout not in LAYOUTS:
        raise ValueError(f"Unsupported layout '{layout}'. Choose from: {', '.join(LAYOUTS)}")

    reading_order = str(spec.get("reading_order") or theme["default_reading_order"]).lower()
    if reading_order not in READING_ORDERS:
        raise ValueError(f"Unsupported reading_order '{reading_order}'. Choose 'rtl' or 'ltr'.")

    panels = spec.get("panels") or []
    if not isinstance(panels, list) or not panels:
        raise ValueError("Page spec must include a non-empty 'panels' array.")

    use_screentone = bool(spec.get("screentone", style == "manga"))
    canvas_w, canvas_h, geoms = compute_layout(layout, reading_order, len(panels), panels_meta=panels)

    defs_parts: list[str] = [
        # Halftone dot patterns for Manga Screentone & Paper Finish
        '<pattern id="halftone-light" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<circle cx="3.5" cy="3.5" r="1.05" fill="#111113" opacity="0.16" /></pattern>',
        '<pattern id="halftone-medium" width="6.5" height="6.5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<circle cx="3.25" cy="3.25" r="1.65" fill="#111113" opacity="0.24" /></pattern>',
        '<pattern id="halftone-dark" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<circle cx="3" cy="3" r="2.1" fill="#111113" opacity="0.34" /></pattern>',
    ]

    for idx, geom in enumerate(geoms):
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in geom.points)
        defs_parts.append(f'<clipPath id="clip-panel-{idx}"><polygon points="{pts_str}" /></clipPath>')

    panel_groups: list[str] = []
    for idx, (geom, pspec) in enumerate(zip(geoms, panels)):
        pts_str = " ".join(f"{px:.1f},{py:.1f}" for px, py in geom.points)
        x0, y0, x1, y1 = geom.bbox
        pw, ph = x1 - x0, y1 - y0

        img_href = None
        if pspec.get("image"):
            img_href = _resolve_image_href(str(pspec["image"]), base_dir=base_dir, embed=embed_images)

        if img_href:
            artwork = (
                f'<image href="{html.escape(img_href)}" x="{x0:.1f}" y="{y0:.1f}" '
                f'width="{pw:.1f}" height="{ph:.1f}" preserveAspectRatio="xMidYMid slice" />'
            )
            tone_name = str(pspec.get("screentone", "")).lower()
            if use_screentone and tone_name in {"light", "medium", "dark"}:
                artwork += f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="url(#halftone-{tone_name})" />'
        else:
            artwork = _render_placeholder_art(idx, geom, pspec, style=style, theme=theme)

        # Render speech bubbles, thoughts, shouts, captions, and SFX strictly inside panel safe bounds
        elements_svg: list[str] = []
        for el in pspec.get("elements", []):
            etype = str(el.get("type", "speech")).lower()
            if etype == "speech":
                elements_svg.append(_render_speech_bubble(el, geom.safe_rect, theme))
            elif etype == "thought":
                elements_svg.append(_render_thought_bubble(el, geom.safe_rect, theme))
            elif etype == "shout":
                elements_svg.append(_render_shout_bubble(el, geom.safe_rect, theme, seed_idx=idx))
            elif etype == "caption":
                elements_svg.append(_render_caption_box(el, geom.safe_rect, theme))
            elif etype == "sfx":
                elements_svg.append(_render_sfx_text(el, geom.safe_rect, theme))

        # Subtle reading-order number chip at top corner of frame border
        bx = geom.safe_rect[0] - 4.0 if reading_order == "ltr" else geom.safe_rect[2] - 18.0
        by = geom.safe_rect[1] - 6.0
        order_badge = (
            f'<g class="reading-badge" opacity="0.82">'
            f'<rect x="{bx:.1f}" y="{by:.1f}" width="22" height="16" rx="3" fill="{theme["accent"]}" />'
            f'<text x="{bx + 11:.1f}" y="{by + 8.5:.1f}" text-anchor="middle" dominant-baseline="central" '
            f'font-family="ui-monospace, Consolas, monospace" font-size="10" font-weight="800" fill="#FFFFFF">{idx + 1}</text>'
            f"</g>"
        )

        border = (
            f'<polygon points="{pts_str}" fill="none" stroke="{theme["ink"]}" '
            f'stroke-width="{theme["border_width"]}" stroke-linejoin="miter" />'
        )
        panel_groups.append(
            f'<g id="panel-{idx + 1}">'
            f'<g clip-path="url(#clip-panel-{idx})">{artwork}{"".join(elements_svg)}</g>'
            f"{border}{order_badge}</g>"
        )

    # Subtle paper finish + reading order direction indicator in page footer margin
    dir_label = "← READING ORDER: RIGHT-TO-LEFT (MANGA)" if reading_order == "rtl" else "READING ORDER: LEFT-TO-RIGHT →"
    footer_y = canvas_h - 16.0
    page_footer = (
        f'<text x="{canvas_w / 2:.1f}" y="{footer_y:.1f}" text-anchor="middle" '
        f'font-family="ui-monospace, Consolas, monospace" font-size="11" font-weight="700" '
        f'letter-spacing="1.2" fill="{theme["ink"]}" opacity="0.55">{html.escape(dir_label)}</text>'
    )

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {canvas_w:.0f} {canvas_h:.0f}" '
        f'width="100%" height="auto" role="img" aria-label="{html.escape(str(spec.get("title", "Comic Page")))}">'
        f"<defs>{''.join(defs_parts)}</defs>"
        f'<rect x="0" y="0" width="{canvas_w:.0f}" height="{canvas_h:.0f}" fill="{theme["page_bg"]}" />'
        f"{''.join(panel_groups)}"
        f"{page_footer}"
        f"</svg>"
    )
    meta = {
        "title": str(spec.get("title", "Untitled Comic Page")),
        "style": style,
        "layout": layout,
        "reading_order": reading_order,
        "panel_count": str(len(geoms)),
    }
    return svg, canvas_w, canvas_h, meta


def render_comic_html(svg_markup: str, canvas_w: float, canvas_h: float, meta: dict[str, str]) -> str:
    """Wrap the vector SVG page in a crisp gallery HTML viewer."""
    esc = html.escape
    theme = STYLE_THEMES[meta["style"]]
    max_w_px = 760 if meta["layout"] == "webtoon-vertical" else 920

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(meta["title"])} — Open Comic Composer</title>
  <style>
    :root {{
      --outer-bg: {esc(theme["outer_bg"])};
      --accent: {esc(theme["accent"])};
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: radial-gradient(circle at top, #202430 0%, var(--outer-bg) 70%);
      color: #eef2f7;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 20px 16px 40px;
    }}
    .toolbar {{
      width: 100%;
      max-width: {max_w_px}px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
      padding: 12px 16px;
      background: rgba(18, 21, 29, 0.88);
      border: 1px solid rgba(255, 255, 255, 0.12);
      border-radius: 10px;
    }}
    .toolbar h1 {{
      margin: 0;
      font-size: 16px;
      font-weight: 700;
      letter-spacing: 0.01em;
    }}
    .badges {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    .badge {{
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid rgba(255, 255, 255, 0.14);
      color: #dbe4f0;
    }}
    .badge.accent {{
      background: var(--accent);
      border-color: transparent;
      color: #ffffff;
    }}
    .page-frame {{
      width: 100%;
      max-width: {max_w_px}px;
      border-radius: 6px;
      overflow: hidden;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55), 0 0 0 1px rgba(255, 255, 255, 0.10);
      background: {esc(theme["page_bg"])};
    }}
    .page-frame svg {{
      display: block;
      width: 100%;
      height: auto;
    }}
  </style>
</head>
<body>
  <header class="toolbar">
    <h1>{esc(meta["title"])}</h1>
    <div class="badges">
      <span class="badge accent">{esc(meta["style"])}</span>
      <span class="badge">{esc(meta["layout"])}</span>
      <span class="badge">Order: {esc(meta["reading_order"].upper())}</span>
      <span class="badge">{esc(meta["panel_count"])} Panels · {int(canvas_w)}×{int(canvas_h)}</span>
    </div>
  </header>
  <main class="page-frame">
    {svg_markup}
  </main>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sequential Comic & Manga Panel Composer with deterministic vector gutters and SVG lettering."
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--page-spec", type=Path, help="Path to comic page JSON specification.")
    src.add_argument("--sample-page", action="store_true", help="Generate a built-in zero-asset sample comic/manga page.")

    parser.add_argument("--style", choices=STYLES, default=None, help="Visual style (manga, western, webtoon).")
    parser.add_argument("--layout", choices=LAYOUTS, default=None, help="Panel layout preset.")
    parser.add_argument("--reading-order", choices=READING_ORDERS, default=None, help="Override reading order (rtl or ltr).")
    parser.add_argument("--output", type=Path, required=True, help="Output self-contained HTML page path.")
    parser.add_argument("--svg-out", type=Path, help="Optional standalone SVG file output path.")
    parser.add_argument(
        "--embed-images",
        action="store_true",
        help="Base64-embed local PNG/JPG/WebP/SVG panel artwork inside the SVG/HTML output.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    base_dir: Path | None = None

    if args.sample_page:
        style = args.style or "manga"
        layout = args.layout or ("webtoon-vertical" if style == "webtoon" else "5-panel-dramatic")
        spec = build_sample_page_spec(style=style, layout=layout, reading_order=args.reading_order)
    else:
        spec_path = args.page_spec.expanduser().resolve()
        if not spec_path.is_file():
            raise FileNotFoundError(f"Page spec JSON not found: {spec_path}")
        base_dir = spec_path.parent
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        if args.style:
            spec["style"] = args.style
        if args.layout:
            spec["layout"] = args.layout
        if args.reading_order:
            spec["reading_order"] = args.reading_order

    svg_markup, cw, ch, meta = render_comic_svg(spec, base_dir=base_dir, embed_images=args.embed_images)
    html_doc = render_comic_html(svg_markup, canvas_w=cw, canvas_h=ch, meta=meta)

    out_path = args.output.expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_doc, encoding="utf-8")

    svg_written = None
    if args.svg_out:
        svg_path = args.svg_out.expanduser().resolve()
        svg_path.parent.mkdir(parents=True, exist_ok=True)
        svg_xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + svg_markup
        svg_path.write_text(svg_xml, encoding="utf-8")
        svg_written = str(svg_path)

    print(
        json.dumps(
            {
                "status": "ok",
                "title": meta["title"],
                "style": meta["style"],
                "layout": meta["layout"],
                "reading_order": meta["reading_order"],
                "panel_count": int(meta["panel_count"]),
                "canvas": f"{int(cw)}x{int(ch)}",
                "output": str(out_path),
                "svg_out": svg_written,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
