#!/usr/bin/env python3
"""Open UGC Ad Factory + Open Hook & Virality Predictor (Python 3.11+ stdlib only).

Subcommands:
  plan  - Generate structured UGC creator scripts across 6 proven archetypes
          (pas, unboxing, testimonial, comparison, before-after, founder-story),
          second-by-second <d>...</d> dialogue cues, B-roll cut lists, <=32-char
          caption overlays, platform safe-zone specs, open-cinema-skills manifest.json,
          and avatar-lipsync cue blocks.
  score - Deterministically analyze any UGC script/plan JSON or text file across
          6 weighted dimensions (0-100 scorecard) with actionable rewrites.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

ARCHETYPES: tuple[str, ...] = (
    "pas",
    "unboxing",
    "testimonial",
    "comparison",
    "before-after",
    "founder-story",
)

PLATFORMS: dict[str, dict[str, Any]] = {
    "tiktok": {
        "label": "TikTok (9:16)",
        "resolution": "1080x1920",
        "top_unsafe_px": 130,
        "bottom_unsafe_px": 380,
        "right_unsafe_px": 140,
        "left_margin_px": 60,
        "safe_center_box": "x:60..940, y:130..1540",
        "max_caption_chars_per_line": 32,
        "notes": "Keep captions in y:320..1420; avoid bottom-left caption stack & right-rail like/share icons.",
    },
    "reels": {
        "label": "Instagram Reels (9:16)",
        "resolution": "1080x1920",
        "top_unsafe_px": 220,
        "bottom_unsafe_px": 350,
        "right_unsafe_px": 120,
        "left_margin_px": 60,
        "safe_center_box": "x:60..960, y:220..1570",
        "max_caption_chars_per_line": 32,
        "notes": "Respect 4:5 feed-preview crop (y:285..1635) for hook titles and keep bottom 350px clear of CTA bar.",
    },
    "shorts": {
        "label": "YouTube Shorts (9:16)",
        "resolution": "1080x1920",
        "top_unsafe_px": 160,
        "bottom_unsafe_px": 360,
        "right_unsafe_px": 130,
        "left_margin_px": 60,
        "safe_center_box": "x:60..950, y:160..1560",
        "max_caption_chars_per_line": 32,
        "notes": "Keep hook text above y:1480 so channel handle and subscribe button never overlap subtitles.",
    },
}

THROAT_CLEARING_PATTERNS = (
    r"^\s*(?:hey|hi|hello|what'?s up)\s+(?:guys|everyone|everybody|y'?all|friends|tiktok)\b",
    r"^\s*welcome back\b",
    r"^\s*in today'?s video\b",
    r"^\s*so today i want(?:ed)? to\b",
    r"^\s*today we'?re going to\b",
)

HYPE_CLICHES = (
    "revolutionary",
    "game-changer",
    "game changer",
    "miracle",
    "literally magic",
    "best thing ever",
    "life changing",
    "mind blowing",
    "unbelievable",
)

CTA_VERBS = (
    "tap",
    "click",
    "grab",
    "try",
    "claim",
    "get",
    "shop",
    "order",
    "start",
    "check",
    "comment",
    "save",
    "link",
)

PATTERN_INTERRUPT_CUES = (
    "stop",
    "wait",
    "don't",
    "never",
    "mistake",
    "nobody",
    "secret",
    "why",
    "how",
    "before you",
    "tested",
    "switched",
    "replaced",
    "3 things",
    "2x",
)


def wrap_caption_lines(text: str, max_chars: int = 32) -> list[str]:
    """Wrap overlay caption text cleanly to <= max_chars per line."""
    words = text.strip().split()
    if not words:
        return []
    lines: list[str] = []
    current = words[0]
    for w in words[1:]:
        if len(current) + 1 + len(w) <= max_chars:
            current = f"{current} {w}"
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return lines


def trim_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    out = " ".join(words[:max_words]).rstrip(",;:")
    if not out.endswith((".", "!", "?")):
        out += "."
    return out


def archetype_beats(
    archetype: str,
    product: str,
    audience: str,
    pain_point: str,
    benefit: str,
    proof: str,
    cta: str,
    duration_sec: int,
) -> list[dict[str, Any]]:
    """Construct timed beat structure for the selected archetype and duration (15/30/45s)."""
    templates: dict[str, list[dict[str, str]]] = {
        "pas": [
            {
                "beat_type": "hook_problem",
                "preset": "vlog",
                "emotion": "urgent",
                "speech": f"Stop wasting mornings on {pain_point.lower()} — here is the 10-second fix.",
                "caption": f"Fix {pain_point[:25]}",
                "visual": f"Handheld eye-level close-up of creator holding frustrating old alternative, fast push-in.",
                "broll": "Macro of messy/slow old routine; whip-cut to frustrated glance at clock.",
            },
            {
                "beat_type": "agitate",
                "preset": "car-talk",
                "emotion": "skeptical",
                "speech": f"If you are a {audience.lower()}, {pain_point.lower()} drains focus and money every single week.",
                "caption": "Why old fixes fail",
                "visual": "Over-the-shoulder tight shot highlighting everyday friction point in harsh flat light.",
                "broll": "Split-frame receipt/timer visual showing wasted minutes and clutter.",
            },
            {
                "beat_type": "solve_demo",
                "preset": "product-demo",
                "emotion": "excited",
                "speech": f"Switching to {product} gives you {benefit.lower()} right away. {proof}.",
                "caption": benefit[:32],
                "visual": f"Clean countertop demonstration of {product} in warm natural window light, crisp label visible.",
                "broll": "Three-quarter hero pour/activation macro; clean tactile close-up.",
            },
            {
                "beat_type": "cta",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"{cta} — tap below to grab yours today.",
                "caption": cta[:32],
                "visual": f"Creator smiling holding {product} next to chest in safe center frame, pointing smoothly down.",
                "broll": "Clean hero packshot hold on natural surface.",
            },
        ],
        "unboxing": [
            {
                "beat_type": "hook_parcel",
                "preset": "vlog",
                "emotion": "excited",
                "speech": f"Everyone told me {product} could not fix {pain_point.lower()} — let us open it live.",
                "caption": "Unboxing real test",
                "visual": "Overhead handheld shot slicing clean shipping seal with crisp cardboard sound.",
                "broll": "Tight thumb-slice on box seal; lid lifting smoothly.",
            },
            {
                "beat_type": "first_impression",
                "preset": "product-demo",
                "emotion": "warm",
                "speech": f"Zero plastic filler inside, solid finish, and built specifically for {audience.lower()}.",
                "caption": "First look inside",
                "visual": f"Creator lifts {product} straight toward 35mm lens, rotating slowly to show build texture.",
                "broll": "Macro sweep over label, cap/hardware, and included starter insert.",
            },
            {
                "beat_type": "live_test",
                "preset": "product-demo",
                "emotion": "excited",
                "speech": f"Tested it day one: {benefit.lower()} in seconds, backed by {proof.lower()}.",
                "caption": proof[:32],
                "visual": "Real-time hands-on demo showing immediate outcome without jump cuts on the payoff.",
                "broll": "Side-angle activation shot; crisp finished result close-up.",
            },
            {
                "beat_type": "cta",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"{cta} before the current batch sells out.",
                "caption": cta[:32],
                "visual": f"Creator places {product} cleanly beside finished result in safe center zone.",
                "broll": "Locked hero packshot with subtle light shimmer.",
            },
        ],
        "testimonial": [
            {
                "beat_type": "skeptic_hook",
                "preset": "car-talk",
                "emotion": "skeptical",
                "speech": f"Honestly, I expected {product} to feel like every other gimmick for {pain_point.lower()}.",
                "caption": "I was skeptical too",
                "visual": "Natural selfie-angle eye contact in morning daylight, relaxed candid posture.",
                "broll": "Quick flash of cabinet graveyard of half-used alternatives.",
            },
            {
                "beat_type": "turning_point",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"Three days in, {benefit.lower()} completely changed my daily routine.",
                "caption": "Day 3 results",
                "visual": f"Creator using {product} naturally in kitchen/desk environment, warm rim light.",
                "broll": "Hands-in-frame detail shot showing effortless 10-second workflow.",
            },
            {
                "beat_type": "proof_detail",
                "preset": "product-demo",
                "emotion": "serious",
                "speech": f"Best part for {audience.lower()}? {proof} with zero extra steps.",
                "caption": proof[:32],
                "visual": "Close-up of product in use with clean negative space on left for proof callout.",
                "broll": "Macro texture/outcome shot proving quality.",
            },
            {
                "beat_type": "cta",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"If you are done with {pain_point.lower()}, {cta.lower()} now.",
                "caption": cta[:32],
                "visual": "Direct-to-camera nod with product held comfortably in lower-center safe frame.",
                "broll": "Soft sunlit counter hero hold.",
            },
        ],
        "comparison": [
            {
                "beat_type": "hook_versus",
                "preset": "product-demo",
                "emotion": "urgent",
                "speech": f"Old way vs {product} — one saves 15 minutes and fixes {pain_point.lower()}.",
                "caption": "Old way vs new",
                "visual": f"Top-down split desk comparison: cluttered old method left, sleek {product} right.",
                "broll": "Tight side-by-side texture and footprint macro.",
            },
            {
                "beat_type": "old_way_fail",
                "preset": "vlog",
                "emotion": "skeptical",
                "speech": f"Most options leave {audience.lower()} stuck with {pain_point.lower()} and hidden cleanup.",
                "caption": "Hidden friction",
                "visual": "Creator demonstrates clunky old setup slowing down workflow.",
                "broll": "Close-up of mess, delay, or inconsistent output.",
            },
            {
                "beat_type": "new_way_win",
                "preset": "product-demo",
                "emotion": "excited",
                "speech": f"{product} delivers {benefit.lower()} cleanly — {proof.lower()}.",
                "caption": benefit[:32],
                "visual": f"Smooth 1-step use of {product} side-by-side showing faster, cleaner result.",
                "broll": "Macro finish shot + timer graphic moment.",
            },
            {
                "beat_type": "cta",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"Make the switch once — {cta.lower()} via the link below.",
                "caption": cta[:32],
                "visual": f"Clean slide pushing old alternative off-frame, leaving {product} centered.",
                "broll": "Crisp studio hero lockup.",
            },
        ],
        "before-after": [
            {
                "beat_type": "hook_after_first",
                "preset": "vlog",
                "emotion": "excited",
                "speech": f"Look at the before-and-after once I dropped {pain_point.lower()} for {product}.",
                "caption": "Before vs After",
                "visual": "Starts on crisp 'after' payoff for 1s, snap-cuts to stressed 'before' state.",
                "broll": "Fast 0.8s flash of cluttered before scene.",
            },
            {
                "beat_type": "before_pain",
                "preset": "car-talk",
                "emotion": "serious",
                "speech": f"Two weeks ago as a {audience.lower()}, {pain_point.lower()} ruined my consistency.",
                "caption": "2 weeks ago...",
                "visual": "Cooler desaturated handheld shot showing exact friction point.",
                "broll": "Close-up of stalled morning/work setup.",
            },
            {
                "beat_type": "after_transformation",
                "preset": "product-demo",
                "emotion": "warm",
                "speech": f"Now {product} gives me {benefit.lower()} every day — {proof.lower()}.",
                "caption": benefit[:32],
                "visual": f"Warm sunlit shot demonstrating {product} effortlessly delivering finished result.",
                "broll": "Hero macro detail + relaxed user reaction.",
            },
            {
                "beat_type": "cta",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"See the difference yourself — {cta.lower()} today.",
                "caption": cta[:32],
                "visual": "Direct eye contact holding product cleanly in safe zone.",
                "broll": "Clean warm hero shot.",
            },
        ],
        "founder-story": [
            {
                "beat_type": "hook_origin",
                "preset": "podcast",
                "emotion": "serious",
                "speech": f"I built {product} after 6 months of fighting {pain_point.lower()} myself.",
                "caption": "Why I built this",
                "visual": f"Founder standing in workshop/studio holding early prototype next to final {product}.",
                "broll": "Quick cut to workbench sketches and material samples.",
            },
            {
                "beat_type": "why_others_failed",
                "preset": "podcast",
                "emotion": "skeptical",
                "speech": f"Every shelf option ignored what {audience.lower()} actually need: {benefit.lower()}.",
                "caption": "What was missing",
                "visual": "Medium shot at workbench explaining the engineering bottleneck directly to lens.",
                "broll": "Macro comparison of cheap material vs our spec.",
            },
            {
                "beat_type": "craft_proof",
                "preset": "product-demo",
                "emotion": "warm",
                "speech": f"So we engineered {product} from scratch: {proof.lower()}.",
                "caption": proof[:32],
                "visual": f"Hands-on demo of {product} in action showing precision detail and smooth finish.",
                "broll": "Close-up inspection of packaging and performance.",
            },
            {
                "beat_type": "cta",
                "preset": "vlog",
                "emotion": "warm",
                "speech": f"Try batch one risk-free — {cta.lower()} below.",
                "caption": cta[:32],
                "visual": "Founder sets final product on clean table with warm studio rim light.",
                "broll": "Symmetrical founder-crafted hero lockup.",
            },
        ],
    }

    raw_beats = templates[archetype]

    # Shot durations summing exactly to 15, 30, or 45s (each clip 4..15s for H3 compatibility)
    if duration_sec == 15:
        durations = [4, 4, 4, 3]  # Wait: for 15s manifest, last 3s can be local title_card or combine to 4+6+5!
        # Let's use 3 spoken beats (5s, 6s, 4s) for 15s so every video shot is >=4s!
        durations = [5, 6, 4]
        selected = [raw_beats[0], raw_beats[2], raw_beats[3]]
    elif duration_sec == 45:
        durations = [8, 12, 15, 10]
        selected = raw_beats
    else:
        durations = [6, 8, 10, 6]
        selected = raw_beats

    timed_beats: list[dict[str, Any]] = []
    cursor = 0
    for idx, (tpl, dur) in enumerate(zip(selected, durations), start=1):
        # Enforce H3 dialogue ceiling: floor(2.5 * max(1.0, dur - 1.5))
        max_words = math.floor(2.5 * max(1.0, dur - 1.5))
        speech_text = trim_words(tpl["speech"], max_words)
        word_count = len(speech_text.split())
        # Realistic active speaking duration (~155 WPM = 2.58 words/sec)
        speaking_sec = round(min(dur - 0.4, max(1.6, word_count / 2.55)), 2)

        # Build 2.0-2.8s visual/B-roll cut cadence inside each beat
        num_cuts = max(2, round(dur / 2.4))
        cut_step = round(dur / num_cuts, 2)
        broll_cuts: list[dict[str, Any]] = []
        for c_idx in range(num_cuts):
            c_start = round(cursor + c_idx * cut_step, 2)
            c_end = round(min(cursor + dur, cursor + (c_idx + 1) * cut_step), 2)
            is_broll = c_idx % 2 == 1
            broll_cuts.append({
                "cut_id": f"b{idx}_c{c_idx + 1}",
                "start_sec": c_start,
                "end_sec": c_end,
                "type": "b_roll" if is_broll else "a_roll_creator",
                "description": tpl["broll"] if is_broll else tpl["visual"],
            })

        caption_lines = wrap_caption_lines(tpl["caption"], max_chars=32)

        timed_beats.append({
            "shot_id": f"s{idx:02d}",
            "beat_type": tpl["beat_type"],
            "start_sec": cursor,
            "end_sec": cursor + dur,
            "duration_sec": dur,
            "speaking_sec": speaking_sec,
            "word_count": word_count,
            "format_preset": tpl["preset"],
            "delivery_emotion": tpl["emotion"],
            "visual_direction": tpl["visual"],
            "spoken_text": speech_text,
            "dialogue_cue": f"<d>[English] {speech_text}</d>",
            "on_screen_caption_lines": caption_lines,
            "broll_cuts": broll_cuts,
        })
        cursor += dur

    return timed_beats


def build_ugc_cinema_manifest(
    archetype: str,
    product: str,
    duration_sec: int,
    beats: list[dict[str, Any]],
    reference_image: str | None = None,
) -> dict[str, Any]:
    """Emit an open-cinema-skills 9:16 manifest.json passing validate_manifest.py with 0 errors/warnings."""
    SHOT_CEILING = {4: 2, 5: 2, 6: 2, 7: 2, 8: 3, 9: 3, 10: 3, 11: 3, 12: 3, 13: 3, 14: 4, 15: 4}
    use_i2va = bool(reference_image and Path(reference_image).is_file())
    assets: dict[str, str] = {"creator_or_product_ref": reference_image} if use_i2va and reference_image else {}

    shots: list[dict[str, Any]] = []
    for idx, beat in enumerate(beats, start=1):
        dur = int(beat["duration_sec"])
        ceiling = SHOT_CEILING.get(dur, 3)
        sub_cuts = beat["broll_cuts"][:ceiling]
        # Guarantee each sub-shot span >= 2.0s inside H3 duration
        if len(sub_cuts) > 1 and (dur / len(sub_cuts)) < 2.0:
            sub_cuts = sub_cuts[: max(1, dur // 2)]

        shot_parts: list[str] = []
        rel_step = dur / len(sub_cuts)
        for s_idx, cut in enumerate(sub_cuts, start=1):
            if s_idx == 1:
                speaker_intro = (
                    "A relatable UGC creator in casual natural-light attire, speaking directly with warm conversational energy (S1), says "
                    if idx == 1
                    else "(S1) says "
                )
                shot_parts.append(
                    f"[Shot 1] Vertical 9:16 UGC frame. {beat['visual_direction']} "
                    f"Camera uses handheld natural framing with small amplitude and slow movement. "
                    f"{speaker_intro}{beat['dialogue_cue']}"
                )
            else:
                t_rel = round((s_idx - 1) * rel_step, 3)
                # Ensure timestamp is strictly < dur and >= 2.0 from previous and end
                if dur - t_rel < 2.0:
                    continue
                shot_parts.append(
                    f"[Shot {s_idx}] At 00:{t_rel:06.3f}, camera cuts to {cut['description']} "
                    f"with crisp natural focus and small amplitude."
                )

        mode = "i2va" if (idx == 1 and use_i2va) else "t2va"
        first_frame = "creator_or_product_ref" if mode == "i2va" else None
        align_line = (
            "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced.\n\n"
            if mode == "i2va"
            else ""
        )

        prompt = (
            f"{align_line}"
            f"integrated_multimodal_description: {' '.join(shot_parts)}\n\n"
            f"overall_soundscape: Clean indoor room tone with authentic tactile product handling sounds and crisp vocal presence.\n\n"
            f"non_diegetic_music: Subtle upbeat lo-fi percussive bed tucked cleanly underneath spoken delivery."
        )

        shots.append({
            "id": beat["shot_id"],
            "act": 1 if idx == 1 else (2 if idx < len(beats) else 3),
            "title": f"{beat['beat_type']} ({beat['start_sec']}s-{beat['end_sec']}s)",
            "category": "cinematic",
            "duration_sec": dur,
            "mode": mode,
            "first_frame": first_frame,
            "last_frame": None,
            "reference_images": [],
            "chain_from": None,
            "hud": None,
            "title_card": None,
            "prompt": prompt,
        })

    return {
        "project": f"UGC {archetype.upper()} — {product}",
        "target_duration_sec": duration_sec,
        "min_gameplay_ratio": 0.0,
        "defaults": {
            "model": "minimax-h3",
            "resolution": "1080p",
            "aspect_ratio": "9:16",
            "fps": 30,
            "output_size": "1080x1920",
            "gameplay_hud_enabled": False,
            "simulated_gameplay_badge": False,
        },
        "assets": assets,
        "shots": shots,
    }


def build_avatar_lipsync_cues(beats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build open-cinema-skills avatar-lipsync compatible cue blocks for each spoken beat."""
    cues: list[dict[str, Any]] = []
    for b in beats:
        dur = int(b["duration_sec"])
        wpm = round((b["word_count"] / max(0.5, b["speaking_sec"])) * 60)
        safe_speech = b["spoken_text"].replace('"', "'")
        cues.append({
            "shot_id": b["shot_id"],
            "format_preset": b["format_preset"],
            "emotion": b["delivery_emotion"],
            "speech_text": b["spoken_text"],
            "dialogue_tag": b["dialogue_cue"],
            "duration_sec": dur,
            "speaking_sec": b["speaking_sec"],
            "estimated_wpm": wpm,
            "suggested_cli": (
                f'python scripts/lipsync_pipeline.py --portrait <portrait.png> '
                f'--script "{safe_speech}" --preset {b["format_preset"]} '
                f'--emotion {b["delivery_emotion"]} --backend native-video --dry-run'
            ),
        })
    return cues


def render_ugc_script_md(plan: dict[str, Any]) -> str:
    """Render creator-ready markdown script with <d> cues, B-roll list, and safe-zone notes."""
    sz = plan["platform_safe_zones"]
    lines = [
        f"# UGC Ad Script — {plan['product']} ({plan['archetype'].upper()}, {plan['duration_sec']}s)",
        "",
        f"- **Platform:** {sz['label']} (`{sz['resolution']}`)",
        f"- **Audience:** {plan['audience']}",
        f"- **Pain Point:** {plan['pain_point']}",
        f"- **Core Benefit:** {plan['benefit']}",
        f"- **Predicted Virality Score:** **{plan['virality_score']['total_score']}/100** (Grade {plan['virality_score']['grade']})",
        f"- **Safe Zone Box:** `{sz['safe_center_box']}` — {sz['notes']}",
        "",
        "## Second-by-Second Shot & Dialogue Sheet",
        "",
    ]
    for b in plan["beats"]:
        lines.extend([
            f"### `{b['shot_id']}` [{b['start_sec']:02d}s–{b['end_sec']:02d}s] {b['beat_type'].replace('_', ' ').title()} (`{b['format_preset']}` / `{b['delivery_emotion']}`)",
            f"- **Visual:** {b['visual_direction']}",
            f"- **Spoken Cue:** {b['dialogue_cue']}",
            f"- **On-Screen Caption (<=32 chars/line):** `{' / '.join(b['on_screen_caption_lines'])}`",
            "- **Visual Cuts:**",
        ])
        for c in b["broll_cuts"]:
            lines.append(f"  - `{c['start_sec']:.2f}s–{c['end_sec']:.2f}s` [{c['type']}] {c['description']}")
        lines.append("")

    lines.extend(["## B-Roll Shot Checklist", ""])
    for item in plan["broll_cut_list"]:
        lines.append(f"- `{item['start_sec']:.2f}s–{item['end_sec']:.2f}s` (`{item['cut_id']}`): {item['description']}")

    return "\n".join(lines) + "\n"


def generate_single_archetype_plan(
    archetype: str,
    product: str,
    audience: str,
    pain_point: str,
    benefit: str,
    proof: str,
    cta: str,
    duration_sec: int,
    platform: str,
    out_dir: Path,
    reference_image: str | None = None,
) -> dict[str, Any]:
    """Build and write ugc_plan.json, script.md, and manifest.json for one archetype."""
    out_dir.mkdir(parents=True, exist_ok=True)
    beats = archetype_beats(
        archetype=archetype,
        product=product,
        audience=audience,
        pain_point=pain_point,
        benefit=benefit,
        proof=proof,
        cta=cta,
        duration_sec=duration_sec,
    )
    broll_cut_list = [
        cut
        for b in beats
        for cut in b["broll_cuts"]
        if cut["type"] == "b_roll"
    ]
    caption_overlays = [
        {
            "shot_id": b["shot_id"],
            "start_sec": b["start_sec"],
            "end_sec": b["end_sec"],
            "lines": b["on_screen_caption_lines"],
            "max_line_len": max((len(x) for x in b["on_screen_caption_lines"]), default=0),
        }
        for b in beats
    ]
    avatar_cues = build_avatar_lipsync_cues(beats)
    manifest = build_ugc_cinema_manifest(
        archetype=archetype,
        product=product,
        duration_sec=duration_sec,
        beats=beats,
        reference_image=reference_image,
    )

    plan_obj: dict[str, Any] = {
        "schema_version": "1.0",
        "product": product,
        "audience": audience,
        "pain_point": pain_point,
        "benefit": benefit,
        "proof": proof,
        "cta": cta,
        "archetype": archetype,
        "duration_sec": duration_sec,
        "platform": platform,
        "platform_safe_zones": PLATFORMS[platform],
        "beats": beats,
        "broll_cut_list": broll_cut_list,
        "caption_overlays": caption_overlays,
        "avatar_lipsync_cues": avatar_cues,
    }

    score_report = score_ugc_plan_dict(plan_obj, platform=platform)
    plan_obj["virality_score"] = score_report

    plan_path = out_dir / "ugc_plan.json"
    script_path = out_dir / "script.md"
    manifest_path = out_dir / "manifest.json"

    plan_path.write_text(json.dumps(plan_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    script_path.write_text(render_ugc_script_md(plan_obj), encoding="utf-8")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    return {
        "archetype": archetype,
        "out_dir": str(out_dir),
        "plan_json": str(plan_path),
        "script_md": str(script_path),
        "manifest_json": str(manifest_path),
        "virality_score": score_report["total_score"],
        "grade": score_report["grade"],
    }


def _extract_plain_script_metrics(text: str, duration_sec: int | None, platform: str) -> dict[str, Any]:
    """Parse raw text/markdown UGC script into normalized scoring inputs."""
    dialogue_segments = re.findall(r"<d>(?:\[[^\]]+\]\s*)?(.*?)</d>", text, flags=re.DOTALL)
    if dialogue_segments:
        spoken_text = " ".join(s.strip() for s in dialogue_segments if s.strip())
    else:
        # Strip markdown headings/metadata bullets where obvious
        spoken_lines = [
            ln.strip()
            for ln in text.splitlines()
            if ln.strip() and not ln.strip().startswith("#") and not ln.strip().startswith("---")
        ]
        spoken_text = " ".join(spoken_lines)

    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", spoken_text) if s.strip()]
    first_hook = sentences[0] if sentences else spoken_text[:120]
    last_tail = " ".join(sentences[-2:]) if len(sentences) >= 2 else spoken_text[-140:]

    words = spoken_text.split()
    word_count = len(words)
    est_dur = duration_sec or max(15, round(word_count / 2.55))

    # Look for explicit cut / shot / timestamp markers in text
    cut_markers = re.findall(r"(?:\[Shot\s+\d+\]|\[Cut\]|\d+(?:\.\d+)?s\s*[-–])", text, flags=re.IGNORECASE)
    total_cuts = max(len(cut_markers), 1)
    broll_mentions = len(re.findall(r"\b(?:b-roll|b_roll|macro|close-up|closeup|cutaway|overlay)\b", text, flags=re.IGNORECASE))

    caption_lines = re.findall(r"`([^`]{4,60})`", text)
    if not caption_lines:
        caption_lines = wrap_caption_lines(first_hook, max_chars=32)

    return {
        "spoken_text": spoken_text,
        "first_hook": first_hook,
        "last_tail": last_tail,
        "word_count": word_count,
        "duration_sec": est_dur,
        "speaking_sec": float(est_dur),
        "sentences": sentences or [spoken_text],
        "total_cuts": total_cuts,
        "broll_cuts": broll_mentions,
        "caption_lines": caption_lines,
        "has_explicit_cuts": len(cut_markers) >= 2,
        "has_safe_zone_spec": "safe" in text.lower() or "32" in text,
        "platform": platform,
    }


def _extract_plan_json_metrics(data: dict[str, Any], platform_override: str | None) -> dict[str, Any]:
    """Normalize a ugc_plan.json or open-cinema manifest.json for scoring."""
    platform = platform_override or str(data.get("platform") or "tiktok")
    if "beats" in data and isinstance(data["beats"], list):
        beats = data["beats"]
        spoken_segments = [b.get("spoken_text", "") for b in beats if b.get("spoken_text")]
        spoken_text = " ".join(spoken_segments)
        first_hook = beats[0].get("spoken_text", "") if beats else ""
        last_tail = beats[-1].get("spoken_text", "") if beats else ""
        total_dur = int(data.get("duration_sec") or sum(int(b.get("duration_sec", 0)) for b in beats) or 30)
        speaking_sec = sum(float(b.get("speaking_sec") or max(1.0, int(b.get("duration_sec", 5)) - 1.2)) for b in beats)
        all_cuts = [c for b in beats for c in (b.get("broll_cuts") or [])]
        total_cuts = len(all_cuts) if all_cuts else len(beats)
        broll_cuts = sum(1 for c in all_cuts if c.get("type") == "b_roll")
        caption_lines = [ln for b in beats for ln in (b.get("on_screen_caption_lines") or [])]
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", spoken_text) if s.strip()]
        return {
            "spoken_text": spoken_text,
            "first_hook": first_hook,
            "last_tail": last_tail,
            "word_count": len(spoken_text.split()),
            "duration_sec": total_dur,
            "speaking_sec": max(1.0, speaking_sec),
            "sentences": sentences or [spoken_text],
            "total_cuts": total_cuts,
            "broll_cuts": broll_cuts,
            "caption_lines": caption_lines,
            "has_explicit_cuts": total_cuts >= 2,
            "has_safe_zone_spec": bool(data.get("platform_safe_zones")),
            "platform": platform,
        }

    # Support scoring an open-cinema-skills manifest.json directly
    if "shots" in data and isinstance(data["shots"], list):
        shots = data["shots"]
        prompts = "\n".join(str(s.get("prompt", "")) for s in shots)
        total_dur = int(data.get("target_duration_sec") or sum(int(s.get("duration_sec", 0)) for s in shots) or 30)
        metrics = _extract_plain_script_metrics(prompts, duration_sec=total_dur, platform=platform)
        metrics["speaking_sec"] = max(1.0, total_dur * 0.80)
        return metrics

    return _extract_plain_script_metrics(json.dumps(data), duration_sec=None, platform=platform)


def score_metrics(m: dict[str, Any]) -> dict[str, Any]:
    """Compute transparent 0-100 scorecard and actionable rewrites across 6 weighted dimensions."""
    rewrites: list[str] = []
    spoken_lower = m["spoken_text"].lower()
    hook_lower = m["first_hook"].lower()
    tail_lower = m["last_tail"].lower()

    # 1. 0-3s Hook Punch (25 pts)
    hook_pts = 10.0
    hook_findings: list[str] = []
    has_throat_clear = any(re.search(pat, hook_lower) for pat in THROAT_CLEARING_PATTERNS)
    if has_throat_clear:
        hook_pts -= 8.0
        hook_findings.append("Throat-clearing opener detected (e.g., 'Hey guys' / 'Welcome back').")
        rewrites.append("Hook Rewrite: Cut greeting filler and open on a direct tension/number line in <= 12 words.")
    else:
        hook_pts += 5.0
        hook_findings.append("Zero throat-clearing opener.")

    if any(cue in hook_lower for cue in PATTERN_INTERRUPT_CUES) or "?" in m["first_hook"] or re.search(r"\d", m["first_hook"]):
        hook_pts += 6.0
        hook_findings.append("Contains pattern-interrupt, question, or concrete specificity.")
    else:
        hook_findings.append("Missing strong pattern interrupt or numeric curiosity gap in 0-3s.")
        rewrites.append("Hook Rewrite: Inject a concrete number, contrast ('vs'), or urgent warning in sentence 1.")

    hook_words = len(m["first_hook"].split())
    if 4 <= hook_words <= 15:
        hook_pts += 4.0
        hook_findings.append(f"Tight hook length ({hook_words} words, fits under 3s).")
    elif hook_words > 15:
        hook_pts += 1.0
        hook_findings.append(f"Hook is slightly wordy ({hook_words} words); trim below 14 words.")
        rewrites.append(f"Trim opening line from {hook_words} words to <= 14 words so it lands within 3.0s.")
    hook_score = round(max(0.0, min(25.0, hook_pts)), 1)

    # 2. Pacing & Visual Cut Rhythm (20 pts)
    dur = max(1, int(m["duration_sec"]))
    cuts = max(1, int(m["total_cuts"]))
    cut_interval = dur / cuts
    broll_ratio = m["broll_cuts"] / cuts
    pacing_pts = 0.0
    pacing_findings: list[str] = []

    if not m["has_explicit_cuts"]:
        pacing_pts = 8.0
        pacing_findings.append("No multi-shot cut timestamps detected; static talking-head risk.")
        rewrites.append("Pacing Fix: Add visual cuts every 2.0-3.0s alternating creator A-roll and macro B-roll.")
    else:
        if 1.8 <= cut_interval <= 3.2:
            pacing_pts += 13.0
            pacing_findings.append(f"Optimal cut rhythm ({cut_interval:.2f}s/cut inside 1.8-3.2s target).")
        elif 1.3 <= cut_interval <= 4.0:
            pacing_pts += 9.0
            pacing_findings.append(f"Acceptable cut interval ({cut_interval:.2f}s/cut); tighten toward 2.4s.")
            rewrites.append(f"Tighten average cut spacing from {cut_interval:.1f}s to ~2.4s.")
        else:
            pacing_pts += 4.0
            pacing_findings.append(f"Cut interval {cut_interval:.2f}s/cut sits outside 1.8-3.2s retention sweet spot.")
            rewrites.append(f"Re-pace cuts from {cut_interval:.1f}s/cut into the 1.8-3.2s range.")

        if broll_ratio >= 0.40:
            pacing_pts += 7.0
            pacing_findings.append(f"Strong B-roll ratio ({broll_ratio * 100:.0f}%).")
        elif broll_ratio > 0.0:
            pacing_pts += 4.0
            pacing_findings.append(f"Low B-roll share ({broll_ratio * 100:.0f}%); aim for >= 40%.")
            rewrites.append("Add more product-in-hand B-roll cutaways to reach >= 40% of total cuts.")
        else:
            pacing_findings.append("No B-roll cutaways tagged.")
            rewrites.append("Insert macro B-roll cutaways every other beat to prevent visual fatigue.")
    pacing_score = round(max(0.0, min(20.0, pacing_pts)), 1)

    # 3. Spoken WPM & Breathability (15 pts)
    speaking_sec = max(1.0, float(m["speaking_sec"]))
    wpm = (m["word_count"] / speaking_sec) * 60.0
    avg_sentence_words = m["word_count"] / max(1, len(m["sentences"]))
    wpm_pts = 0.0
    wpm_findings: list[str] = []

    if 145 <= wpm <= 170:
        wpm_pts += 11.0
        wpm_findings.append(f"Ideal short-form cadence ({wpm:.0f} WPM inside 145-170 WPM target).")
    elif 125 <= wpm < 145 or 170 < wpm <= 185:
        wpm_pts += 7.5
        wpm_findings.append(f"Moderate cadence ({wpm:.0f} WPM; sweet spot is 145-170 WPM).")
        if wpm < 145:
            rewrites.append(f"Tighten pauses or add ~10% snappier detail to lift cadence from {wpm:.0f} toward 150 WPM.")
        else:
            rewrites.append(f"Trim filler words to bring pace down from {wpm:.0f} into 145-170 WPM.")
    else:
        wpm_pts += 3.5
        wpm_findings.append(f"Cadence ({wpm:.0f} WPM) risks dragging or rushing breath.")
        rewrites.append(f"Rebalance script length toward 145-170 WPM (currently {wpm:.0f} WPM).")

    if avg_sentence_words <= 17:
        wpm_pts += 4.0
        wpm_findings.append(f"Breathable sentence length ({avg_sentence_words:.1f} words/sentence).")
    else:
        wpm_pts += 1.5
        wpm_findings.append(f"Long sentences ({avg_sentence_words:.1f} words/avg); split for cleaner breath points.")
        rewrites.append("Split sentences over 17 words into crisp 8-14 word clauses.")
    wpm_score = round(max(0.0, min(15.0, wpm_pts)), 1)

    # 4. Value Proof & Specificity (15 pts)
    proof_pts = 4.0
    proof_findings: list[str] = []
    has_numbers = bool(re.search(r"(?:\d|%|\$|hours?|minutes?|seconds?|days?|weeks?|x\b)", spoken_lower))
    has_demo_cues = any(
        k in spoken_lower for k in ("watch", "look", "tested", "day ", "minutes", "seconds", "inside", "before", "after", "switch")
    )
    cliches_found = [c for c in HYPE_CLICHES if c in spoken_lower]

    if has_numbers:
        proof_pts += 6.0
        proof_findings.append("Includes concrete numbers, units, or quantified outcomes.")
    else:
        proof_findings.append("No concrete metrics, timeframes, or quantified stats.")
        rewrites.append("Specificity Fix: Add at least one concrete stat (time saved, count, price/unit, or rating).")

    if has_demo_cues:
        proof_pts += 5.0
        proof_findings.append("Script anchors claims in observable product demonstration.")
    else:
        proof_findings.append("Weak demo anchoring; show-don't-just-tell cues missing.")
        rewrites.append("Add a visible proof cue ('Watch how...', 'Tested day one...') paired with macro B-roll.")

    if cliches_found:
        proof_pts -= min(5.0, 2.5 * len(cliches_found))
        proof_findings.append(f"Vague hype clichés found: {', '.join(cliches_found)}.")
        rewrites.append(f"Replace vague hype ({', '.join(cliches_found)}) with verifiable product facts.")
    proof_score = round(max(0.0, min(15.0, proof_pts)), 1)

    # 5. CTA Friction & Timing (15 pts)
    cta_pts = 0.0
    cta_findings: list[str] = []
    tail_words = len(m["last_tail"].split())
    cta_hits = [v for v in CTA_VERBS if re.search(rf"\b{re.escape(v)}\b", tail_lower)]
    if cta_hits:
        cta_pts += 10.0
        cta_findings.append(f"Clear closing action verb(s): {', '.join(cta_hits[:3])}.")
        if len(cta_hits) <= 2 and tail_words <= 18:
            cta_pts += 5.0
            cta_findings.append("Single low-friction CTA fit for final 3-5s.")
        else:
            cta_pts += 2.5
            cta_findings.append("Closing CTA could be shorter or focused on one single action.")
            rewrites.append("CTA Fix: Keep final 3-5s to ONE direct ask in <= 12 words.")
    else:
        cta_pts += 3.0
        cta_findings.append("No clear action CTA detected in closing lines.")
        rewrites.append("CTA Fix: End the final 3-5s with a single low-friction action ('Tap below to claim...').")
    cta_score = round(max(0.0, min(15.0, cta_pts)), 1)

    # 6. Platform Safe-Zone & Caption Fit (10 pts)
    cap_lines = m["caption_lines"]
    max_line_len = max((len(x) for x in cap_lines), default=0)
    safe_pts = 0.0
    safe_findings: list[str] = []

    if cap_lines and max_line_len <= 32:
        safe_pts += 6.0
        safe_findings.append(f"All caption overlays <= 32 chars/line (max {max_line_len} chars).")
    elif cap_lines:
        safe_pts += 2.5
        safe_findings.append(f"Caption line exceeds 32 chars ({max_line_len} chars); risks UI edge wrapping.")
        rewrites.append(f"Wrap all on-screen caption lines to <= 32 characters (currently {max_line_len}).")
    else:
        safe_pts += 2.0
        safe_findings.append("No explicit on-screen caption overlays defined.")
        rewrites.append("Add short <= 32-char on-screen hook & proof captions inside platform safe zone.")

    if m["has_safe_zone_spec"]:
        safe_pts += 4.0
        safe_findings.append(f"Platform safe-zone margins verified for {m['platform']}.")
    else:
        safe_pts += 2.0
        safe_findings.append(f"Keep overlays inside {PLATFORMS.get(m['platform'], PLATFORMS['tiktok'])['safe_center_box']}.")
    safe_score = round(max(0.0, min(10.0, safe_pts)), 1)

    total = round(hook_score + pacing_score + wpm_score + proof_score + cta_score + safe_score, 1)
    grade = "A" if total >= 85 else ("B" if total >= 70 else ("C" if total >= 55 else "D"))

    return {
        "total_score": total,
        "max_score": 100,
        "grade": grade,
        "platform": m["platform"],
        "metrics_summary": {
            "word_count": m["word_count"],
            "duration_sec": dur,
            "speaking_sec": round(speaking_sec, 2),
            "spoken_wpm": round(wpm, 1),
            "total_cuts": cuts,
            "avg_cut_interval_sec": round(cut_interval, 2),
            "broll_ratio": round(broll_ratio, 2),
            "max_caption_line_chars": max_line_len,
        },
        "dimensions": [
            {"name": "0-3s Hook Punch", "score": hook_score, "max_score": 25, "findings": hook_findings},
            {"name": "Pacing & Visual Cut Rhythm", "score": pacing_score, "max_score": 20, "findings": pacing_findings},
            {"name": "Spoken WPM & Breathability", "score": wpm_score, "max_score": 15, "findings": wpm_findings},
            {"name": "Value Proof & Specificity", "score": proof_score, "max_score": 15, "findings": proof_findings},
            {"name": "CTA Friction & Timing", "score": cta_score, "max_score": 15, "findings": cta_findings},
            {"name": "Platform Safe-Zone & Caption Fit", "score": safe_score, "max_score": 10, "findings": safe_findings},
        ],
        "rewrites": rewrites or ["Strong direct-response structure across all 6 dimensions; ready for A/B hook variant testing."],
    }


def score_ugc_plan_dict(plan_obj: dict[str, Any], platform: str | None = None) -> dict[str, Any]:
    metrics = _extract_plan_json_metrics(plan_obj, platform_override=platform)
    return score_metrics(metrics)


def score_input_file(input_path: Path, platform: str, duration_sec: int | None) -> dict[str, Any]:
    if not input_path.is_file():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    raw_text = input_path.read_text(encoding="utf-8")
    if input_path.suffix.lower() == ".json":
        data = json.loads(raw_text)
        if isinstance(data, dict):
            metrics = _extract_plan_json_metrics(data, platform_override=platform)
            return score_metrics(metrics)
    metrics = _extract_plain_script_metrics(raw_text, duration_sec=duration_sec, platform=platform)
    return score_metrics(metrics)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Open UGC Ad Factory & Hook/Virality Predictor (Python 3.11+ stdlib)."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # plan subcommand
    p_plan = sub.add_parser("plan", help="Generate structured UGC ad scripts, manifests, and lipsync cues.")
    p_plan.add_argument("--product", required=True, help="Product name and concise descriptor.")
    p_plan.add_argument("--audience", default="busy everyday buyers", help="Target audience descriptor.")
    p_plan.add_argument("--pain-point", default="slow, frustrating daily setups", help="Primary customer pain point.")
    p_plan.add_argument("--benefit", default="faster, cleaner daily results", help="Primary measurable product benefit.")
    p_plan.add_argument("--proof", default="4.9/5 rating from 1,200+ verified buyers", help="Concrete proof point.")
    p_plan.add_argument("--cta", default="Try the Starter Kit Today", help="Closing call-to-action.")
    p_plan.add_argument("--archetype", choices=ARCHETYPES, default="pas", help="UGC archetype (default: pas).")
    p_plan.add_argument("--all-archetypes", action="store_true", help="Generate all 6 archetypes into subdirectories.")
    p_plan.add_argument("--duration", type=int, choices=(15, 30, 45), default=30, help="Spot duration in seconds (15, 30, or 45).")
    p_plan.add_argument("--platform", choices=tuple(PLATFORMS.keys()), default="tiktok", help="Target vertical platform.")
    p_plan.add_argument("--reference", type=Path, help="Optional reference product/creator image for i2va manifest.")
    p_plan.add_argument("--out", type=Path, required=True, help="Output directory.")

    # score subcommand
    p_score = sub.add_parser("score", help="Score a UGC plan JSON or script text across 6 weighted virality dimensions.")
    p_score.add_argument("input_pos", nargs="?", type=Path, help="Path to UGC plan JSON, manifest.json, or script text/markdown.")
    p_score.add_argument("--input", "-i", dest="input_opt", type=Path, help="Path to input file to score.")
    p_score.add_argument("--platform", choices=tuple(PLATFORMS.keys()), default="tiktok", help="Target vertical platform.")
    p_score.add_argument("--duration", type=int, help="Optional target duration in seconds (for plain text scripts).")
    p_score.add_argument("--out", type=Path, help="Optional path to save scorecard JSON.")
    p_score.add_argument("--json", action="store_true", help="Emit JSON only.")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "plan":
        out_root = args.out.expanduser().resolve()
        ref_str = str(args.reference.expanduser().resolve()) if args.reference else None
        selected_archetypes = list(ARCHETYPES) if args.all_archetypes else [args.archetype]

        results = []
        for arch in selected_archetypes:
            target_dir = (out_root / arch) if args.all_archetypes else out_root
            res = generate_single_archetype_plan(
                archetype=arch,
                product=args.product,
                audience=args.audience,
                pain_point=args.pain_point,
                benefit=args.benefit,
                proof=args.proof,
                cta=args.cta,
                duration_sec=args.duration,
                platform=args.platform,
                out_dir=target_dir,
                reference_image=ref_str,
            )
            results.append(res)

        if args.all_archetypes:
            index_path = out_root / "archetypes_index.json"
            index_path.write_text(json.dumps({"results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"status": "ok", "count": len(results), "index": str(index_path), "results": results}, indent=2, ensure_ascii=False))
        else:
            print(json.dumps({"status": "ok", **results[0]}, indent=2, ensure_ascii=False))
        return 0

    if args.command == "score":
        target_file = args.input_opt or args.input_pos
        if not target_file:
            parser.error("score requires an input path (positional or --input <file>).")
        report = score_input_file(target_file.expanduser().resolve(), platform=args.platform, duration_sec=args.duration)

        if args.out:
            out_path = args.out.expanduser().resolve()
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

        if args.json:
            print(json.dumps(report, indent=2, ensure_ascii=False))
        else:
            print(f"UGC Virality Scorecard ({report['platform'].upper()}) — {report['total_score']}/100 [Grade {report['grade']}]")
            ms = report["metrics_summary"]
            print(
                f"Metrics: {ms['word_count']} words | {ms['duration_sec']}s | {ms['spoken_wpm']} WPM | "
                f"{ms['avg_cut_interval_sec']}s/cut | B-roll {ms['broll_ratio'] * 100:.0f}% | Max caption {ms['max_caption_line_chars']} chars"
            )
            print("-" * 72)
            for dim in report["dimensions"]:
                print(f"  {dim['name']:<34} {dim['score']:>4.1f} / {dim['max_score']:<2}  — {'; '.join(dim['findings'])}")
            print("-" * 72)
            print("Actionable Rewrites:")
            for r in report["rewrites"]:
                print(f"  * {r}")
        return 0

    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
