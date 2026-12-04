#!/usr/bin/env python3
"""Open Marketing Studio campaign workspace builder (Python 3.11+ stdlib only).

Converts a brand brief JSON, sample brief, or live/offline URL into a complete
multi-format campaign workspace:
  1. campaign_brief.json     - structured brand kit, palette, personas, guardrails
  2. image_prompts.json      - batch manifest compatible with scripts/generate_image.py
  3. video_manifest_9x16.json - 30s 9:16 manifest compatible with open-cinema-skills
  4. ad_copy_matrix.json     - A/B/C copy variants for Meta, TikTok, YouTube Shorts, X
  5. campaign_board.html     - self-contained visual HTML campaign deck
"""

from __future__ import annotations

import argparse
import html
import ipaddress
import json
import math
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

MAX_HTML_BYTES = 2 * 1024 * 1024
HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
WHITESPACE_RE = re.compile(r"\s+")
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "skills" / "marketing-studio" / "templates"

DEFAULT_SAMPLE_BRIEF: dict[str, Any] = {
    "brand": {
        "name": "Kuroha Roasters",
        "tagline": "Precision cold-brew concentrate brewed for 18 hours in Kyoto-style cedar vats.",
        "category": "Specialty Beverage / RTD Coffee",
        "domain": "kuroharoasters.example",
        "voice": {
            "tone": "Crisp, tactile, craft-obsessed, zero-fluff",
            "personality": ["Architectural", "Sensorial", "Direct"],
            "do": [
                "Lead with measurable brew specs (18-hour steep, 2x caffeine clarity, zero added sugar)",
                "Use grounded sensory textures: dark cacao, roasted cedar, chilled amber glass",
                "Keep headlines under 7 words for thumb-stopping mobile legibility",
            ],
            "dont": [
                "Never invent medical, energy-boost clinical, or certified organic claims unless supplied",
                "Avoid generic hype words like 'revolutionary', 'miracle', or 'game-changer'",
                "Never alter bottle silhouette, cap finish, or front-label wordmark",
            ],
        },
    },
    "product": {
        "name": "Kuroha Reserve Cold Brew Concentrate (500ml)",
        "summary": (
            "Small-batch single-origin dark roast steeped 18 hours in filtered soft water and "
            "bottled in UV-shielded amber glass for 12 barista-grade iced coffees per bottle."
        ),
        "price_tier": "$24 / bottle (12 servings)",
        "key_features": [
            "18-hour cold extraction for low acidity and velvet cacao finish",
            "UV-amber apothecary bottle with precision pour collar",
            "12 cafe-strength servings per 500ml bottle (0g added sugar)",
            "Ready in 10 seconds over ice, oat milk, or tonic",
        ],
        "value_props": [
            "Save $48/week vs daily cafe iced lattes without sacrificing crema depth",
            "Smooth dark-chocolate profile with 65% less bitterness than hot-brewed iced coffee",
            "Zero sugar, zero preservatives, shelf-stable until opened",
        ],
        "proof_points": [
            "18-hour slow steep at 4C",
            "12 servings per 500ml bottle ($2.00 per glass)",
            "4.9/5 average across 1,400+ home espresso converts",
        ],
        "offer_cta": "Try the 2-Bottle Starter Kit — Free Pour Spout",
    },
    "palette": {
        "primary": "#1E1A17",
        "secondary": "#8C4A27",
        "accent": "#D98A3C",
        "surface": "#F5EFE6",
        "ink": "#14110F",
        "muted": "#6E6259",
    },
    "target_personas": [
        {
            "name": "The Home Desk Barista",
            "role": "Remote designer / engineer (25-38)",
            "pain_points": [
                "Spends $7+ daily on watered-down cafe iced americanos",
                "Morning espresso cleanup takes too long between meetings",
            ],
            "desired_outcome": "Cafe-grade velvety iced coffee in 10 seconds at home",
            "objection": "Bottled concentrates usually taste metallic or burnt",
            "angle": "18-hour cold steep in UV-amber glass locks in dark cacao sweetness",
        },
        {
            "name": "The Clean-Label Minimalist",
            "role": "Active wellness-focused buyer (24-42)",
            "pain_points": [
                "RTD canned coffees hide syrups, gums, and seed oils",
                "Hot-brewed iced coffee triggers afternoon stomach acidity",
            ],
            "desired_outcome": "Single-ingredient clean energy with zero sugar crash",
            "objection": "Unsweetened black cold brew tastes harsh without syrup",
            "angle": "Soft-water 4C extraction cuts acidity by 65% so it drinks smooth black",
        },
        {
            "name": "The Design-Conscious Host",
            "role": "Aesthetic kitchen curator (28-45)",
            "pain_points": [
                "Plastic grocery jugs clutter the fridge and counter",
            ],
            "desired_outcome": "Counter-worthy amber glass apothecary bottle for weekend brunch",
            "objection": "Looks nice, but is it worth $24?",
            "angle": "12 full pours per bottle ($2/glass) in recyclable UV-amber glass",
        },
    ],
    "compliance_guardrails": [
        "All numeric stats (18-hour steep, 12 servings, $2/glass) must match supplied brief facts only.",
        "No unverified health, weight-loss, or medical claims.",
        "Maintain >= 15% clean negative space on paid-social posters for headline overlays.",
        "Preserve exact product label wordmark and bottle proportions when using --reference edits.",
        "Keep marketplace hero cutout on pure #FFFFFF background at ~85% frame fill with zero badges.",
    ],
}


def normalize_hex(raw: str) -> str | None:
    """Normalize #RGB or #RRGGBB to uppercase #RRGGBB."""
    token = raw.strip()
    if not token.startswith("#"):
        return None
    body = token[1:]
    if len(body) == 3 and all(c in "0123456789abcdefABCDEF" for c in body):
        expanded = "".join(ch * 2 for ch in body)
        return f"#{expanded.upper()}"
    if len(body) == 6 and all(c in "0123456789abcdefABCDEF" for c in body):
        return f"#{body.upper()}"
    return None


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    norm = normalize_hex(hex_color) or "#18181B"
    return (int(norm[1:3], 16), int(norm[3:5], 16), int(norm[5:7], 16))


def color_luminance(hex_color: str) -> float:
    r, g, b = hex_to_rgb(hex_color)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def color_saturation(hex_color: str) -> float:
    r, g, b = [c / 255.0 for c in hex_to_rgb(hex_color)]
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == mn:
        return 0.0
    return (mx - mn) / mx


def clean_text(text: str) -> str:
    return WHITESPACE_RE.sub(" ", html.unescape(text)).strip()


class BrandHTMLParser(HTMLParser):
    """Lightweight stdlib HTML parser extracting brand signals, headings, meta, and colors."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str = ""
        self.meta: dict[str, str] = {}
        self.headings: list[str] = []
        self.claims: list[str] = []
        self.color_counts: Counter[str] = Counter()
        self._in_title = False
        self._in_style = False
        self._capture_tag: str | None = None
        self._buf: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag_l in {"script", "noscript", "svg"}:
            self._skip_depth += 1
            return

        if tag_l == "style":
            self._in_style = True
            self._buf = []
            return

        if tag_l == "title":
            self._in_title = True
            self._buf = []
        elif tag_l in {"h1", "h2", "h3", "li", "p"} and self._skip_depth == 0:
            self._capture_tag = tag_l
            self._buf = []

        if tag_l == "meta":
            key = (attr_map.get("property") or attr_map.get("name") or "").strip().lower()
            content = clean_text(attr_map.get("content", ""))
            if key and content:
                self.meta[key] = content
                if key == "theme-color":
                    norm = normalize_hex(content)
                    if norm:
                        self.color_counts[norm] += 5

        style_attr = attr_map.get("style", "")
        if style_attr:
            for match in HEX_COLOR_RE.findall(style_attr):
                norm = normalize_hex(match)
                if norm:
                    self.color_counts[norm] += 1

        for color_attr in ("bgcolor", "color"):
            if color_attr in attr_map:
                norm = normalize_hex(attr_map[color_attr])
                if norm:
                    self.color_counts[norm] += 1

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in {"script", "noscript", "svg"} and self._skip_depth > 0:
            self._skip_depth -= 1
            return

        if tag_l == "style" and self._in_style:
            css_text = "".join(self._buf)
            for match in HEX_COLOR_RE.findall(css_text):
                norm = normalize_hex(match)
                if norm:
                    self.color_counts[norm] += 1
            self._in_style = False
            self._buf = []
            return

        if tag_l == "title" and self._in_title:
            self.title = clean_text("".join(self._buf))
            self._in_title = False
            self._buf = []
            return

        if tag_l == self._capture_tag:
            text = clean_text("".join(self._buf))
            if text:
                if tag_l in {"h1", "h2", "h3"} and len(text) <= 140:
                    if text not in self.headings:
                        self.headings.append(text)
                elif tag_l in {"li", "p"} and 18 <= len(text) <= 180:
                    if text not in self.claims:
                        self.claims.append(text)
            self._capture_tag = None
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_title or self._in_style or (self._capture_tag and self._skip_depth == 0):
            self._buf.append(data)


def tls_context() -> ssl.SSLContext:
    """Create a default TLS context with common CA fallbacks."""
    ctx = ssl.create_default_context()
    if ssl.get_default_verify_paths().cafile:
        return ctx
    for candidate in (
        Path("/etc/ssl/cert.pem"),
        Path("/etc/ssl/certs/ca-certificates.crt"),
        Path("/etc/pki/tls/certs/ca-bundle.crt"),
    ):
        if candidate.is_file():
            ctx.load_verify_locations(cafile=str(candidate))
            break
    return ctx


def validate_public_http_url(raw_url: str) -> urllib.parse.ParseResult:
    """Validate URL scheme and reject private/loopback IP literals or local hostnames."""
    parsed = urllib.parse.urlparse(raw_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Invalid URL (must start with http:// or https://): {raw_url}")
    host = parsed.hostname or ""
    if not host or host.lower() in {"localhost", "127.0.0.1", "::1"} or host.lower().endswith(".local"):
        raise ValueError(f"Refusing non-public host in URL: {host}")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved):
        raise ValueError(f"Refusing private or loopback IP address: {host}")
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        for info in infos:
            addr = info[4][0]
            resolved_ip = ipaddress.ip_address(addr)
            if (
                resolved_ip.is_private
                or resolved_ip.is_loopback
                or resolved_ip.is_link_local
                or resolved_ip.is_reserved
            ):
                raise ValueError(f"Host {host} resolves to non-public IP {addr}")
    except socket.gaierror:
        # Let urlopen raise the clearer network error if DNS fails later
        pass
    return parsed


def fetch_url_html(url: str, timeout: int = 15) -> str:
    """Safely fetch bounded HTML content from an HTTP/HTTPS URL."""
    validate_public_http_url(url)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "OpenStudioCampaignBuilder/1.0 (+https://open-studio-skills.local)",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=tls_context()) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if ctype and "html" not in ctype and "xml" not in ctype and "text" not in ctype:
                raise RuntimeError(f"URL did not return HTML content (Content-Type: {ctype})")
            raw = resp.read(MAX_HTML_BYTES + 1)
            if len(raw) > MAX_HTML_BYTES:
                raw = raw[:MAX_HTML_BYTES]
            charset = resp.headers.get_content_charset() or "utf-8"
            return raw.decode(charset, errors="replace")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code} fetching {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error fetching {url}: {exc.reason}") from exc


def choose_palette_from_hexes(detected: list[str]) -> dict[str, Any]:
    """Build a balanced 6-token palette from detected page hex colors."""
    filtered = [
        h for h in detected
        if h not in {"#000000", "#FFFFFF", "#FFF", "#000"}
    ]
    darks = [h for h in filtered if color_luminance(h) < 0.35]
    lights = [h for h in filtered if color_luminance(h) > 0.78]
    accents = sorted(
        [h for h in filtered if 0.2 <= color_luminance(h) <= 0.8],
        key=color_saturation,
        reverse=True,
    )

    primary = darks[0] if darks else (filtered[0] if filtered else "#181A1F")
    accent = accents[0] if accents else "#E07A38"
    secondary = accents[1] if len(accents) > 1 else (filtered[1] if len(filtered) > 1 else "#3D5A80")
    surface = lights[0] if lights else "#F6F5F1"
    ink = darks[0] if darks else "#111317"
    muted = "#646973"
    return {
        "primary": primary,
        "secondary": secondary,
        "accent": accent,
        "surface": surface,
        "ink": ink,
        "muted": muted,
        "detected_hexes": detected[:12],
    }


def extract_brief_from_html(url: str, raw_html: str) -> dict[str, Any]:
    """Convert parsed HTML signals into a structured campaign brief dictionary."""
    parser = BrandHTMLParser()
    parser.feed(raw_html)
    parser.close()

    parsed_url = urllib.parse.urlparse(url)
    domain = parsed_url.netloc or "brand.example"
    host_stem = domain.removeprefix("www.").split(".")[0].replace("-", " ").replace("_", " ").title()

    brand_name = (
        parser.meta.get("og:site_name")
        or (parser.title.split("|")[0].split("—")[0].split("-")[0].strip() if parser.title else "")
        or host_stem
    )
    og_title = parser.meta.get("og:title") or parser.title or (parser.headings[0] if parser.headings else brand_name)
    description = (
        parser.meta.get("og:description")
        or parser.meta.get("description")
        or (parser.claims[0] if parser.claims else f"{brand_name} flagship product offering.")
    )

    detected_hexes = [hex_code for hex_code, _ in parser.color_counts.most_common(20)]
    palette = choose_palette_from_hexes(detected_hexes)

    features = [h for h in parser.headings[:4] if len(h.split()) >= 2]
    for c in parser.claims:
        if len(features) >= 4:
            break
        if c not in features:
            features.append(c)
    if not features:
        features = [
            f"Built around {brand_name}'s core workflow promise",
            "Clean, fast setup with measurable everyday time savings",
            "Designed for consistent quality without hidden friction",
        ]

    value_props = parser.claims[:3] if parser.claims else features[:3]
    og_image = parser.meta.get("og:image")
    if og_image:
        og_image = urllib.parse.urljoin(url, og_image)

    return {
        "source": {
            "mode": "url",
            "url": url,
            "extracted_meta": {
                "title": parser.title,
                "og_title": parser.meta.get("og:title", ""),
                "og_description": parser.meta.get("og:description", ""),
                "og_image": og_image or "",
                "headings": parser.headings[:8],
                "detected_hex_count": len(detected_hexes),
            },
        },
        "brand": {
            "name": brand_name,
            "tagline": og_title,
            "category": "Direct-to-Consumer / Modern Product",
            "domain": domain,
            "voice": {
                "tone": "Clear, outcome-led, concrete, trustworthy",
                "personality": ["Focused", "Credible", "Modern"],
                "do": [
                    "Anchor every ad hook in concrete outcomes from the landing page",
                    "Keep copy scannable with short lines and specific proof",
                    "Preserve brand hex palette across studio and social formats",
                ],
                "dont": [
                    "Never invent certifications, pricing discounts, or statistics not present on-site",
                    "Avoid vague filler adjectives without product specificity",
                ],
            },
        },
        "product": {
            "name": og_title if len(og_title) <= 64 else brand_name,
            "summary": description,
            "price_tier": "See product page",
            "key_features": features[:4],
            "value_props": value_props[:3],
            "proof_points": parser.claims[3:6] or features[:2],
            "offer_cta": f"Explore {brand_name} Today",
        },
        "palette": palette,
        "target_personas": [
            {
                "name": "The Efficiency Seeker",
                "role": "Primary practical buyer",
                "pain_points": ["Current alternatives add friction and waste time"],
                "desired_outcome": value_props[0] if value_props else description,
                "objection": "Unclear whether it actually outperforms familiar options",
                "angle": "Before/after comparison highlighting immediate workflow relief",
            },
            {
                "name": "The Quality Evaluator",
                "role": "Detail-driven repeat customer",
                "pain_points": ["Tired of fragile or overhyped products"],
                "desired_outcome": features[0] if features else description,
                "objection": "Needs visual proof before clicking through",
                "angle": "Macro product-in-context demonstration + clear social proof",
            },
        ],
        "compliance_guardrails": [
            "Only cite product claims verified in the supplied brief or extracted page copy.",
            "Keep paid-social overlays outside platform UI margins (top 14%, bottom 20%).",
            "Preserve exact product silhouette, finish, and front typography when editing a reference photo.",
        ],
    }


def synthesize_offline_url_brief(url: str) -> dict[str, Any]:
    """Build a deterministic offline brand brief from a URL without network access."""
    parsed = urllib.parse.urlparse(url.strip())
    domain = parsed.netloc or "brand.example"
    slug = domain.removeprefix("www.").split(".")[0].replace("-", " ").replace("_", " ").title() or "Studio Brand"
    brief = json.loads(json.dumps(DEFAULT_SAMPLE_BRIEF))
    brief["source"] = {
        "mode": "url-offline",
        "url": url,
        "extracted_meta": {
            "note": "Offline mode enabled; synthesized deterministic starter brief from URL host.",
        },
    }
    brief["brand"]["name"] = slug
    brief["brand"]["domain"] = domain
    brief["brand"]["tagline"] = f"{slug} — Purpose-built essentials engineered for everyday clarity."
    brief["product"]["name"] = f"{slug} Signature Edition"
    brief["product"]["offer_cta"] = f"Shop {slug} Starter Set"
    return brief


def normalize_brief(raw: dict[str, Any], source_mode: str, source_path: str | None = None) -> dict[str, Any]:
    """Ensure every required section exists with clean defaults on user-provided briefs."""
    base = json.loads(json.dumps(DEFAULT_SAMPLE_BRIEF))
    if "source" in raw:
        base["source"] = raw["source"]
    else:
        base["source"] = {"mode": source_mode, "path": source_path or ""}

    for section in ("brand", "product", "palette"):
        if isinstance(raw.get(section), dict):
            for k, v in raw[section].items():
                if v is not None:
                    base[section][k] = v

    if isinstance(raw.get("target_personas"), list) and raw["target_personas"]:
        base["target_personas"] = raw["target_personas"]
    if isinstance(raw.get("compliance_guardrails"), list) and raw["compliance_guardrails"]:
        base["compliance_guardrails"] = raw["compliance_guardrails"]

    # Ensure detected_hexes list exists on palette
    base["palette"].setdefault(
        "detected_hexes",
        [
            base["palette"].get("primary", "#181A1F"),
            base["palette"].get("secondary", "#3D5A80"),
            base["palette"].get("accent", "#E07A38"),
            base["palette"].get("surface", "#F6F5F1"),
        ],
    )
    return base


class _SafeFormatDict(dict):
    """Fallback dict returning {key} when a template placeholder is missing."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def _safe_format(template_str: str, mapping: dict[str, str]) -> str:
    return template_str.format_map(_SafeFormatDict(mapping))


def load_templates_index() -> list[dict[str, Any]]:
    """Load the curated template catalog from skills/marketing-studio/templates/index.json."""
    index_path = TEMPLATES_DIR / "index.json"
    if not index_path.is_file():
        raise FileNotFoundError(f"Template index not found: {index_path}")
    data = json.loads(index_path.read_text(encoding="utf-8"))
    templates = data.get("templates")
    if not isinstance(templates, list):
        raise ValueError(f"Invalid template index format in {index_path}")
    return templates


def load_template_data(slug: str) -> dict[str, Any]:
    """Load a curated campaign template JSON by slug."""
    index_entries = load_templates_index()
    valid_slugs = [entry["slug"] for entry in index_entries if "slug" in entry]
    matched = next((entry for entry in index_entries if entry.get("slug") == slug), None)
    if matched is None:
        raise ValueError(f"Unknown template '{slug}'. Available templates: {', '.join(valid_slugs)}")
    tpl_path = TEMPLATES_DIR / matched.get("file", f"{slug}.json")
    if not tpl_path.is_file():
        raise FileNotFoundError(f"Template file missing: {tpl_path}")
    return json.loads(tpl_path.read_text(encoding="utf-8"))


def merge_brief_over_template(
    template_data: dict[str, Any],
    override_brief: dict[str, Any] | None,
    source_mode: str,
    source_path: str | None = None,
) -> dict[str, Any]:
    """Merge optional --brief or --url extracted details cleanly over a curated template."""
    merged = normalize_brief(template_data, source_mode=source_mode, source_path=source_path)

    if override_brief:
        if isinstance(override_brief.get("brand"), dict):
            for k, v in override_brief["brand"].items():
                if v is None:
                    continue
                if k == "voice" and isinstance(v, dict):
                    merged["brand"].setdefault("voice", {})
                    for vk, vv in v.items():
                        if vv:
                            merged["brand"]["voice"][vk] = vv
                elif v != "":
                    merged["brand"][k] = v

        if isinstance(override_brief.get("product"), dict):
            for k, v in override_brief["product"].items():
                if v is not None and v != "" and v != []:
                    merged["product"][k] = v

        if isinstance(override_brief.get("palette"), dict):
            for k, v in override_brief["palette"].items():
                if v is not None and v != "" and v != []:
                    merged["palette"][k] = v

        if isinstance(override_brief.get("target_personas"), list) and override_brief["target_personas"]:
            merged["target_personas"] = override_brief["target_personas"]
        if isinstance(override_brief.get("compliance_guardrails"), list) and override_brief["compliance_guardrails"]:
            merged["compliance_guardrails"] = override_brief["compliance_guardrails"]
        if isinstance(override_brief.get("source"), dict):
            merged["source"] = dict(override_brief["source"])
            merged["source"]["mode"] = source_mode

    merged["source"]["template"] = template_data.get("slug", "")
    merged["source"]["template_vertical"] = template_data.get("vertical", "")
    merged["template_meta"] = {
        "slug": template_data.get("slug", ""),
        "title": template_data.get("title", ""),
        "vertical": template_data.get("vertical", ""),
        "visual_art_direction": template_data.get("visual_art_direction", {}),
        "hook_formulas": template_data.get("hook_formulas", {}),
        "static_ad_recipes": template_data.get("static_ad_recipes", []),
        "video_beat_structure": template_data.get("video_beat_structure", {}),
    }
    return merged


def build_image_prompts(
    brief: dict[str, Any],
    out_dir: Path,
    reference_image: str | None = None,
) -> dict[str, Any]:
    """Build ready-to-run batch manifest for scripts/generate_image.py across 5 deliverables."""
    brand = brief["brand"]
    product = brief["product"]
    palette = brief["palette"]
    brand_name = brand["name"]
    prod_name = product["name"]
    features = product.get("key_features") or [product.get("summary", prod_name)]
    primary = palette.get("primary", "#181A1F")
    secondary = palette.get("secondary", "#3D5A80")
    accent = palette.get("accent", "#E07A38")
    surface = palette.get("surface", "#F6F5F1")

    fidelity_clause = (
        "Preserve the exact product silhouette, proportions, material finish, and front-facing label "
        "typography from the reference image unchanged. "
        if reference_image
        else f"Render {prod_name} with crisp industrial design geometry, authentic materials, and clean unwarped packaging. "
    )
    no_text_clause = "No gibberish text, no fake watermarks, no extra unrequested props."

    assets_dir = out_dir / "assets"
    tpl_meta = brief.get("template_meta") or {}
    art_dir = tpl_meta.get("visual_art_direction") or {}
    art_suffix = ""
    if art_dir:
        parts = [
            art_dir.get("lighting", ""),
            art_dir.get("lens_and_framing", ""),
            art_dir.get("set_design", ""),
        ]
        joined = "; ".join(p for p in parts if p)
        if joined:
            art_suffix = f" Art direction: {joined}."
    recipe_map = {
        r.get("deliverable"): r
        for r in tpl_meta.get("static_ad_recipes", [])
        if isinstance(r, dict) and r.get("deliverable")
    }

    def recipe_note(deliverable_key: str) -> str:
        rec = recipe_map.get(deliverable_key)
        if not rec:
            return ""
        bits = [rec.get("layout", ""), rec.get("art_direction", "")]
        text = " — ".join(b for b in bits if b)
        return f" Template recipe: {text}." if text else ""

    specs: list[dict[str, Any]] = [
        {
            "deliverable": "hero_poster",
            "label": "Hero Campaign Poster (4:5)",
            "aspect_ratio": "4:5",
            "size": "1024x1280",
            "output": str(assets_dir / "01_hero_poster_4x5.png"),
            "prompt": (
                f"Editorial 4:5 commercial hero campaign poster featuring {prod_name} by {brand_name}. "
                f"{fidelity_clause}"
                f"Placed on a tactile architectural plinth in warm matte {surface} tones with subtle {primary} shadow depth "
                f"and {accent} warm rim highlights. Soft directional studio key light from camera-left casting crisp contact shadows. "
                f"Shot on 85mm f/2.8 medium-format lens, generous clean upper-third negative space reserved for headline typography."
                f"{recipe_note('hero_poster')}{art_suffix} "
                f"{no_text_clause}"
            ),
        },
        {
            "deliverable": "paid_social_carousel_1",
            "label": "Paid Social Carousel Slide 1/4 — Hook & Contrast (1:1)",
            "aspect_ratio": "1:1",
            "size": "1024x1024",
            "output": str(assets_dir / "02_carousel_slide_01_hook.png"),
            "prompt": (
                f"Square 1:1 paid-social carousel Slide 1 for {brand_name}: dramatic visual hook introducing {prod_name}. "
                f"{fidelity_clause}"
                f"Hero product positioned off-center lower-right on a rich {primary} architectural slate backdrop with an energized "
                f"{accent} rim-light sweep, leaving clean upper-left breathing room for bold hook copy. "
                f"Shot on 50mm f/2.8 lens, razor-sharp focus, moody high-contrast commercial lighting. {no_text_clause}"
            ),
        },
        {
            "deliverable": "paid_social_carousel_2",
            "label": "Paid Social Carousel Slide 2/4 — Key Feature Macro (1:1)",
            "aspect_ratio": "1:1",
            "size": "1024x1024",
            "output": str(assets_dir / "02_carousel_slide_02_feature.png"),
            "prompt": (
                f"Square 1:1 paid-social carousel Slide 2 highlighting '{features[0]}' for {prod_name}. "
                f"{fidelity_clause}"
                f"Tight macro three-quarter product angle showing tactile surface texture and precision build against a clean {surface} "
                f"backdrop accented with subtle {secondary} geometric prop blocks. Crisp studio softbox lighting, clean left margin for callouts. "
                f"{no_text_clause}"
            ),
        },
        {
            "deliverable": "paid_social_carousel_3",
            "label": "Paid Social Carousel Slide 3/4 — Lifestyle Proof (1:1)",
            "aspect_ratio": "1:1",
            "size": "1024x1024",
            "output": str(assets_dir / "02_carousel_slide_03_proof.png"),
            "prompt": (
                f"Square 1:1 paid-social carousel Slide 3 showing {prod_name} in authentic daily use: '{features[1] if len(features) > 1 else features[0]}'. "
                f"{fidelity_clause}"
                f"Natural morning window light across a sunlit minimalist countertop in {surface} and natural stone, human hands naturally interacting "
                f"with the product without obscuring its label. 50mm f/2.2 shallow depth of field, warm editorial grade. {no_text_clause}"
            ),
        },
        {
            "deliverable": "paid_social_carousel_4",
            "label": "Paid Social Carousel Slide 4/4 — Offer & CTA Lockup (1:1)",
            "aspect_ratio": "1:1",
            "size": "1024x1024",
            "output": str(assets_dir / "02_carousel_slide_04_cta.png"),
            "prompt": (
                f"Square 1:1 paid-social carousel Slide 4 finale for {brand_name} ({product['offer_cta']}). "
                f"{fidelity_clause}"
                f"Clean symmetrical product presentation framed neatly in the lower two-thirds on a smooth {surface} pedestal with warm {accent} "
                f"backlight glow, leaving the top third open and uncluttered for an offer badge and CTA pill. Studio strobe crispness. {no_text_clause}"
            ),
        },
        {
            "deliverable": "product_in_context",
            "label": "Product-in-Context Wide Banner (16:9)",
            "aspect_ratio": "16:9",
            "size": "1792x1024",
            "output": str(assets_dir / "03_product_in_context_16x9.png"),
            "prompt": (
                f"Wide 16:9 commercial lifestyle banner placing {prod_name} by {brand_name} in an aspirational real-world environment. "
                f"{fidelity_clause}"
                f"Product anchored on the right third of a natural wood and brushed stone tabletop with curated supporting props echoing {secondary} "
                f"and {accent} palette accents, leaving the left half calm and softly out-of-focus for web hero typography. "
                f"Golden-hour side light, 35mm cinema lens, rich tonal depth.{recipe_note('product_in_context')}{art_suffix} {no_text_clause}"
            ),
        },
        {
            "deliverable": "story_reels_cover",
            "label": "Story / Reels Vertical Cover (9:16)",
            "aspect_ratio": "9:16",
            "size": "1024x1792",
            "output": str(assets_dir / "04_story_reels_cover_9x16.png"),
            "prompt": (
                f"Vertical 9:16 mobile Story and Reels cover artwork featuring {prod_name} centered in the safe middle 60% zone. "
                f"{fidelity_clause}"
                f"Dynamic low-angle studio composition on a gradient {primary} to {secondary} seamless backdrop with crisp {accent} rim lighting "
                f"and clean negative space in the top 15% and bottom 22% to stay completely clear of Reels/TikTok UI chrome."
                f"{recipe_note('story_reels_cover')}{art_suffix} {no_text_clause}"
            ),
        },
        {
            "deliverable": "marketplace_hero_cutout",
            "label": "Marketplace Hero Cutout (1:1 Pure White)",
            "aspect_ratio": "1:1",
            "size": "1024x1024",
            "output": str(assets_dir / "05_marketplace_hero_cutout.png"),
            "background": "opaque",
            "prompt": (
                f"Compliant e-commerce marketplace main product photograph of {prod_name} by {brand_name}. "
                f"{fidelity_clause}"
                f"Centered upright on a pure #FFFFFF solid white seamless background, filling approximately 85% of the square frame "
                f"with balanced margins on all four sides. Even commercial softbox lighting, crisp edges, subtle natural contact shadow "
                f"directly beneath the base only, zero props, zero badges, zero text overlays, zero watermarks."
            ),
        },
    ]

    jobs: list[dict[str, Any]] = []
    deliverables_summary: list[dict[str, Any]] = []
    for spec in specs:
        job: dict[str, Any] = {
            "output": spec["output"],
            "size": spec["size"],
            "prompt": spec["prompt"],
        }
        if reference_image:
            job["reference"] = reference_image
        if "background" in spec:
            job["background"] = spec["background"]
        jobs.append(job)
        deliverables_summary.append({
            "deliverable": spec["deliverable"],
            "label": spec["label"],
            "aspect_ratio": spec["aspect_ratio"],
            "size": spec["size"],
            "output": spec["output"],
            "prompt": spec["prompt"],
        })

    return {
        "campaign": f"{brand_name} — Visual Asset Batch",
        "generator": "scripts/generate_image.py",
        "usage": f"python scripts/generate_image.py --manifest {out_dir / 'image_prompts.json'} --dry-run",
        "deliverables": deliverables_summary,
        "jobs": jobs,
    }


def _trim_words(text: str, max_words: int) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text
    trimmed = " ".join(words[:max_words]).rstrip(",;:")
    if not trimmed.endswith((".", "!", "?")):
        trimmed += "."
    return trimmed


def build_video_manifest_9x16(
    brief: dict[str, Any],
    reference_image: str | None = None,
) -> dict[str, Any]:
    """Build a 30s 1080x1920 vertical manifest 100% valid against open-cinema-skills."""
    brand = brief["brand"]
    product = brief["product"]
    palette = brief["palette"]
    brand_name = brand["name"]
    prod_name = product["name"]
    features = product.get("key_features") or [product.get("summary", prod_name)]
    value_props = product.get("value_props") or features
    accent = palette.get("accent", "#E07A38")
    primary_bg = "0x" + (palette.get("primary", "#14110F").lstrip("#") or "14110F")

    use_i2va = bool(reference_image and Path(reference_image).is_file())
    shot_mode = "i2va" if use_i2va else "t2va"
    first_frame_key = "product_ref" if use_i2va else None
    assets: dict[str, str] = {"product_ref": reference_image} if use_i2va and reference_image else {}

    def align_prefix() -> str:
        if use_i2va:
            return (
                "For the target video, at 0.00 seconds into the target video, "
                "<Picture 1> (from [Shot 1]) is fully referenced.\n\n"
            )
        return ""

    # Word ceilings enforced by open-cinema-skills/scripts/validate_manifest.py:
    # floor(2.5 * max(1.0, dur - 1.5)) -> 8s: 16 words, 10s: 21 words
    tpl_meta = brief.get("template_meta") or {}
    beat_struct = tpl_meta.get("video_beat_structure") or {}
    beat_map = {
        b.get("id"): b
        for b in beat_struct.get("beats", [])
        if isinstance(b, dict) and b.get("id")
    }
    proof_points = product.get("proof_points") or features
    fmt_ctx = {
        "brand_name": brand_name,
        "product_name": prod_name,
        "key_feature_0": features[0],
        "proof_point_0": proof_points[0],
        "offer_cta": product.get("offer_cta", f"Shop {brand_name}"),
    }

    raw_hook = (
        _safe_format(beat_map["s01"]["line_template"], fmt_ctx)
        if "s01" in beat_map and beat_map["s01"].get("line_template")
        else f"Still settling for watered-down routines? Meet {prod_name} from {brand_name}."
    )
    raw_demo = (
        _safe_format(beat_map["s02"]["line_template"], fmt_ctx)
        if "s02" in beat_map and beat_map["s02"].get("line_template")
        else f"Watch how {features[0]} delivers {value_props[0]} in seconds."
    )
    raw_proof = (
        _safe_format(beat_map["s03"]["line_template"], fmt_ctx)
        if "s03" in beat_map and beat_map["s03"].get("line_template")
        else f"Cleaner finish, zero guesswork, built for daily results with {brand_name}."
    )

    hook_line = _trim_words(raw_hook, 15)
    demo_line = _trim_words(raw_demo, 19)
    proof_line = _trim_words(raw_proof, 15)

    bpm = beat_struct.get("pacing_bpm", 118)
    music_dir = beat_struct.get(
        "music_direction",
        f"Punchy minimal percussion pulse at {bpm} BPM",
    )
    s01_vis = beat_map.get("s01", {}).get(
        "visual_direction",
        "Vertical 9:16 commercial close-up of a cluttered, frustrating everyday setup under cool overcast light",
    )
    s01_snd = beat_map.get("s01", {}).get(
        "soundscape",
        "Subtle room tone transitions cleanly into a crisp tactile snap as the product appears.",
    )
    s02_vis = beat_map.get("s02", {}).get(
        "visual_direction",
        "3 rhythmic close-ups highlighting precision mechanism and tactile finish",
    )
    s02_snd = beat_map.get("s02", {}).get(
        "soundscape",
        "Crisp material handling and soft ambient studio stillness.",
    )
    s03_vis = beat_map.get("s03", {}).get(
        "visual_direction",
        "Sunlit 9:16 lifestyle medium shot as a satisfied user lifts product into frame",
    )
    s03_snd = beat_map.get("s03", {}).get(
        "soundscape",
        "Soft natural room ambiance and relaxed breath.",
    )

    shots: list[dict[str, Any]] = [
        {
            "id": "s01",
            "act": 1,
            "title": "0-8s Scroll-Stopping Hook & Problem Contrast",
            "category": "cinematic",
            "duration_sec": 8,
            "mode": shot_mode,
            "first_frame": first_frame_key,
            "last_frame": None,
            "reference_images": [],
            "chain_from": None,
            "hud": None,
            "title_card": None,
            "prompt": (
                f"{align_prefix()}"
                f"integrated_multimodal_description: [Shot 1] {s01_vis}; "
                f"the camera executes a fast push-in with small amplitude as a crisp creative director in casual studio attire, "
                f"speaking in a warm, energetic voice (S1), says <d>[English] {hook_line}</d> "
                f"[Shot 2] At 00:03.200, the frame snaps cleanly to {prod_name} resting on a sculpted plinth lit with warm {accent} rim glow, "
                f"camera locked steady with crisp label legibility.\n\n"
                f"overall_soundscape: {s01_snd}\n\n"
                f"non_diegetic_music: {music_dir} ({bpm} BPM) enters softly under the hook and tightens on the reveal cut."
            ),
        },
        {
            "id": "s02",
            "act": 2,
            "title": "8-18s Product Demo & Key Mechanism",
            "category": "cinematic",
            "duration_sec": 10,
            "mode": "t2va",
            "first_frame": None,
            "last_frame": None,
            "reference_images": [],
            "chain_from": None,
            "hud": None,
            "title_card": None,
            "prompt": (
                f"integrated_multimodal_description: [Shot 1] Macro 9:16 overhead shot demonstrating {prod_name} ({s02_vis}); "
                f"natural daylight catches authentic material texture while (S1) says in an off-screen voiceover "
                f"<d>[English] {demo_line}</d> The on-screen hands operate smoothly without any character lips visible. "
                f"[Shot 2] At 00:03.500, camera cuts to a tight three-quarter product glide with slow tracking and small amplitude highlighting precision details. "
                f"[Shot 3] At 00:07.000, rapid side-angle payoff shows the finished result settling cleanly into frame.\n\n"
                f"overall_soundscape: {s02_snd}\n\n"
                f"non_diegetic_music: {music_dir} builds steady forward momentum across all three demo beats."
            ),
        },
        {
            "id": "s03",
            "act": 3,
            "title": "18-26s Lifestyle Payoff & Social Proof",
            "category": "cinematic",
            "duration_sec": 8,
            "mode": "t2va",
            "first_frame": None,
            "last_frame": None,
            "reference_images": [],
            "chain_from": None,
            "hud": None,
            "title_card": None,
            "prompt": (
                f"integrated_multimodal_description: [Shot 1] {s03_vis} as a satisfied user "
                f"lifts {prod_name} into frame with natural smile and relaxed posture, (S1) saying <d>[English] {proof_line}</d> "
                f"[Shot 2] At 00:04.200, camera glides with slow orbit and small amplitude around the hero product framed cleanly in the center safe zone "
                f"with warm {accent} practical backlight.\n\n"
                f"overall_soundscape: {s03_snd}\n\n"
                f"non_diegetic_music: Uplifting melodic chord swell resolves cleanly into an expectant final bar."
            ),
        },
        {
            "id": "s04",
            "act": 3,
            "title": "26-30s Brand CTA End-Card",
            "category": "title_card",
            "duration_sec": 4,
            "mode": "local",
            "first_frame": None,
            "last_frame": None,
            "reference_images": [],
            "chain_from": None,
            "hud": None,
            "title_card": {
                "headline": brand_name.upper(),
                "subtitle": product["offer_cta"],
                "bg_color": primary_bg,
            },
            "prompt": "",
        },
    ]

    return {
        "project": f"{brand_name} — 30s Vertical Commercial",
        "target_duration_sec": 30,
        "min_gameplay_ratio": 0.0,
        "defaults": {
            "model": "minimax-h3",
            "resolution": "1080p",
            "aspect_ratio": "9:16",
            "fps": 24,
            "output_size": "1080x1920",
            "gameplay_hud_enabled": False,
            "simulated_gameplay_badge": False,
        },
        "assets": assets,
        "shots": shots,
    }


def build_ad_copy_matrix(brief: dict[str, Any]) -> dict[str, Any]:
    """Generate A/B/C headline, primary text, and CTA variants across Meta, TikTok, Shorts, X."""
    brand_name = brief["brand"]["name"]
    prod_name = brief["product"]["name"]
    summary = brief["product"]["summary"]
    features = brief["product"].get("key_features") or [summary]
    value_props = brief["product"].get("value_props") or features
    proof = brief["product"].get("proof_points") or features
    offer_cta = brief["product"].get("offer_cta") or f"Shop {brand_name}"
    personas = brief.get("target_personas") or []
    pain = personas[0]["pain_points"][0] if personas and personas[0].get("pain_points") else "daily friction and compromise"

    hook_formulas = (brief.get("template_meta") or {}).get("hook_formulas") or {}
    fmt_ctx = {
        "brand_name": brand_name,
        "product_name": prod_name,
        "proof_point": proof[0],
        "key_feature_short": features[0].split(" with ")[0][:48],
    }

    pain_hook = (
        _safe_format(hook_formulas["pain_hook"], fmt_ctx)
        if hook_formulas.get("pain_hook")
        else f"Tired of {pain.lower().rstrip('.')}?"
    )
    proof_hook = (
        _safe_format(hook_formulas["outcome_proof"], fmt_ctx)
        if hook_formulas.get("outcome_proof")
        else f"{proof[0]}. Zero guesswork."
    )
    curiosity_hook = (
        _safe_format(hook_formulas["curiosity_offer"], fmt_ctx)
        if hook_formulas.get("curiosity_offer")
        else f"Why buyers are switching to {brand_name} this week."
    )

    variants = {
        "A_pain_hook": {
            "angle": "Pain-Point Contrast",
            "hook_core": pain_hook,
            "body_core": f"{prod_name} solves it with {features[0].lower().rstrip('.')}. {value_props[0]}",
            "headline": f"Upgrade With {brand_name}",
            "cta": "Shop Now",
        },
        "B_outcome_proof": {
            "angle": "Outcome & Concrete Proof",
            "hook_core": proof_hook,
            "body_core": f"{summary} Built with {features[0].lower().rstrip('.')}.",
            "headline": f"{brand_name}: Built For Results",
            "cta": "Learn More",
        },
        "C_curiosity_offer": {
            "angle": "Curiosity + Direct Offer",
            "hook_core": curiosity_hook,
            "body_core": f"{value_props[0]} {offer_cta}.",
            "headline": offer_cta[:40],
            "cta": "Claim Offer",
        },
    }

    platforms: dict[str, dict[str, Any]] = {
        "meta": {},
        "tiktok": {},
        "youtube_shorts": {},
        "x": {},
    }

    for vkey, v in variants.items():
        platforms["meta"][vkey] = {
            "angle": v["angle"],
            "primary_text": f"{v['hook_core']}\n\n{v['body_core']}\n\n-> {offer_cta}",
            "headline": v["headline"][:40],
            "description": features[0][:90],
            "cta_button": v["cta"],
        }
        platforms["tiktok"][vkey] = {
            "angle": v["angle"],
            "on_screen_hook_overlay": v["hook_core"][:32],
            "spoken_opening": v["hook_core"],
            "caption": f"{v['hook_core']} {features[0][:65]} #{brand_name.replace(' ', '')} #FoundOnTikTok"[:150],
            "cta_button": v["cta"],
        }
        platforms["youtube_shorts"][vkey] = {
            "angle": v["angle"],
            "title": f"{v['headline']} | {brand_name}"[:60],
            "description": f"{v['body_core']}\n\n{offer_cta}",
            "pinned_comment_cta": f"Ready to try {prod_name}? {offer_cta}",
            "cta_button": v["cta"],
        }
        platforms["x"][vkey] = {
            "angle": v["angle"],
            "post_text": f"{v['hook_core']} {v['body_core']} {offer_cta}"[:275],
            "card_headline": v["headline"][:50],
            "cta_button": v["cta"],
        }

    return {
        "brand": brand_name,
        "product": prod_name,
        "offer_cta": offer_cta,
        "platforms": platforms,
    }


def render_campaign_board_html(
    brief: dict[str, Any],
    image_prompts: dict[str, Any],
    video_manifest: dict[str, Any],
    ad_copy: dict[str, Any],
) -> str:
    """Render a self-contained sleek dark editorial HTML campaign board."""
    esc = html.escape
    brand = brief["brand"]
    product = brief["product"]
    palette = brief["palette"]

    primary = palette.get("primary", "#181A1F")
    secondary = palette.get("secondary", "#3D5A80")
    accent = palette.get("accent", "#E07A38")
    surface = palette.get("surface", "#F6F5F1")
    ink = palette.get("ink", "#111317")
    muted = palette.get("muted", "#6E6259")

    swatch_items = [
        ("Primary", primary),
        ("Secondary", secondary),
        ("Accent", accent),
        ("Surface", surface),
        ("Ink", ink),
        ("Muted", muted),
    ]
    swatches_html = "".join(
        f"""
        <div class="swatch">
          <div class="swatch-chip" style="background:{esc(hx)};"></div>
          <div class="swatch-meta">
            <span class="swatch-name">{esc(name)}</span>
            <code>{esc(hx)}</code>
          </div>
        </div>
        """
        for name, hx in swatch_items
    )

    personas_html = "".join(
        f"""
        <div class="card">
          <div class="pill">{esc(p.get("role", "Buyer"))}</div>
          <h3>{esc(p.get("name", "Persona"))}</h3>
          <p class="muted"><strong>Pain:</strong> {esc("; ".join(p.get("pain_points", [])))}</p>
          <p><strong>Outcome:</strong> {esc(p.get("desired_outcome", ""))}</p>
          <p class="muted"><strong>Objection:</strong> {esc(p.get("objection", ""))}</p>
          <p class="accent-text"><strong>Winning Angle:</strong> {esc(p.get("angle", ""))}</p>
        </div>
        """
        for p in brief.get("target_personas", [])
    )

    copy_rows = []
    for plat, variants in ad_copy["platforms"].items():
        for vkey, fields in variants.items():
            headline = fields.get("headline") or fields.get("title") or fields.get("on_screen_hook_overlay") or fields.get("card_headline") or ""
            body = fields.get("primary_text") or fields.get("caption") or fields.get("description") or fields.get("post_text") or ""
            cta = fields.get("cta_button", "")
            copy_rows.append(
                f"""
                <tr>
                  <td><span class="plat-badge">{esc(plat.replace("_", " ").upper())}</span></td>
                  <td><code>{esc(vkey)}</code></td>
                  <td><strong>{esc(headline)}</strong></td>
                  <td>{esc(body)}</td>
                  <td><span class="cta-pill">{esc(cta)}</span></td>
                </tr>
                """
            )
    copy_table_html = "".join(copy_rows)

    deliverables_html = "".join(
        f"""
        <div class="card">
          <div class="card-top">
            <span class="pill">{esc(d["aspect_ratio"])} · {esc(d["size"])}</span>
            <code>{esc(Path(d["output"]).name)}</code>
          </div>
          <h3>{esc(d["label"])}</h3>
          <p class="prompt-box">{esc(d["prompt"])}</p>
        </div>
        """
        for d in image_prompts["deliverables"]
    )

    beats_html = []
    t_cursor = 0
    for s in video_manifest["shots"]:
        dur = int(s["duration_sec"])
        t_end = t_cursor + dur
        if s["category"] == "title_card":
            tc = s.get("title_card") or {}
            body = f"End-Card: <strong>{esc(tc.get('headline', ''))}</strong> — {esc(tc.get('subtitle', ''))}"
        else:
            body = esc(s.get("prompt", "")).replace("\n", "<br>")
        beats_html.append(
            f"""
            <div class="beat-row">
              <div class="beat-time">
                <span class="mono">{t_cursor:02d}s–{t_end:02d}s</span>
                <span class="pill">{esc(s["id"])} · {esc(s["mode"])}</span>
              </div>
              <div class="beat-content">
                <h4>{esc(s["title"])} ({dur}s)</h4>
                <div class="prompt-box">{body}</div>
              </div>
            </div>
            """
        )
        t_cursor = t_end

    guardrails_html = "".join(f"<li>{esc(g)}</li>" for g in brief.get("compliance_guardrails", []))
    tpl_meta = brief.get("template_meta") or {}
    tpl_badge_html = (
        f'<span class="pill">Template: {esc(tpl_meta["slug"])}</span>'
        if tpl_meta.get("slug")
        else ""
    )
    art_dir = tpl_meta.get("visual_art_direction") or {}
    art_section_html = ""
    if art_dir:
        art_cards = "".join(
            f'<div class="card"><h3>{esc(k.replace("_", " ").title())}</h3><p class="muted">{esc(str(v))}</p></div>'
            for k, v in art_dir.items()
            if v
        )
        art_section_html = f'<h2>7. Template Art Direction ({esc(tpl_meta.get("vertical", "Curated"))})</h2><div class="grid">{art_cards}</div>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(brand["name"])} — Campaign Board</title>
  <style>
    :root {{
      --bg: #0c0e12;
      --panel: #141821;
      --panel-2: #1a202c;
      --border: #273042;
      --text: #eef1f6;
      --muted: #9aa4b5;
      --accent: {esc(accent)};
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    .wrap {{ max-width: 1280px; margin: 0 auto; padding: 32px 24px 64px; }}
    header {{
      display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end;
      gap: 16px; border-bottom: 1px solid var(--border); padding-bottom: 24px; margin-bottom: 32px;
    }}
    h1 {{ margin: 0 0 6px; font-size: 28px; letter-spacing: -0.02em; }}
    h2 {{ margin: 40px 0 16px; font-size: 18px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }}
    h3 {{ margin: 8px 0; font-size: 16px; }}
    h4 {{ margin: 0 0 8px; font-size: 15px; }}
    .tagline {{ color: var(--muted); margin: 0; max-width: 720px; }}
    .meta-badges {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .pill {{
      display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 12px;
      background: var(--panel-2); border: 1px solid var(--border); color: var(--text);
    }}
    .accent-pill {{ background: var(--accent); color: #111; border-color: transparent; font-weight: 600; }}
    .swatches {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 12px; }}
    .swatch {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
      overflow: hidden;
    }}
    .swatch-chip {{ height: 64px; border-bottom: 1px solid var(--border); }}
    .swatch-meta {{ padding: 10px 12px; display: flex; justify-content: space-between; align-items: center; font-size: 13px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }}
    .card {{
      background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
      padding: 18px;
    }}
    .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }}
    .muted {{ color: var(--muted); font-size: 14px; }}
    .accent-text {{ color: var(--accent); font-size: 14px; }}
    .prompt-box {{
      background: #0e1118; border: 1px solid var(--border); border-radius: 8px;
      padding: 12px; font-size: 13px; color: #d5dce8; overflow-wrap: anywhere;
    }}
    table {{ width: 100%; border-collapse: collapse; background: var(--panel); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }}
    th, td {{ text-align: left; padding: 12px 14px; border-bottom: 1px solid var(--border); vertical-align: top; font-size: 13px; }}
    th {{ background: var(--panel-2); color: var(--muted); font-weight: 600; text-transform: uppercase; font-size: 11px; letter-spacing: 0.06em; }}
    .plat-badge {{ font-weight: 700; font-size: 11px; letter-spacing: 0.05em; color: var(--accent); }}
    .cta-pill {{ display: inline-block; padding: 4px 10px; border-radius: 6px; background: var(--panel-2); border: 1px solid var(--border); white-space: nowrap; }}
    .beat-list {{ display: flex; flex-direction: column; gap: 12px; }}
    .beat-row {{
      display: grid; grid-template-columns: 160px 1fr; gap: 16px;
      background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 16px;
    }}
    .beat-time {{ display: flex; flex-direction: column; gap: 8px; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 16px; font-weight: 700; color: var(--accent); }}
    ul.guardrails {{ background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 18px 24px 18px 36px; margin: 0; }}
    ul.guardrails li {{ margin-bottom: 6px; font-size: 14px; color: #d5dce8; }}
    @media (max-width: 720px) {{
      .beat-row {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <div class="meta-badges" style="margin-bottom:10px;">
          <span class="pill accent-pill">Open Marketing Studio</span>
          <span class="pill">{esc(brand.get("category", "Campaign"))}</span>
          <span class="pill">Source: {esc(brief.get("source", {}).get("mode", "brief"))}</span>
          {tpl_badge_html}
        </div>
        <h1>{esc(brand["name"])} — {esc(product["name"])}</h1>
        <p class="tagline">{esc(brand.get("tagline", ""))}</p>
      </div>
      <div class="meta-badges">
        <span class="pill">CTA: {esc(product.get("offer_cta", ""))}</span>
        <span class="pill">Video: 30s 9:16 (1080x1920)</span>
      </div>
    </header>

    <h2>1. Brand Palette</h2>
    <div class="swatches">{swatches_html}</div>

    <h2>2. Target Personas &amp; Angles</h2>
    <div class="grid">{personas_html}</div>

    <h2>3. Ad Copy Matrix (A/B/C × 4 Platforms)</h2>
    <div style="overflow-x:auto;">
      <table>
        <thead>
          <tr><th>Platform</th><th>Variant</th><th>Headline / Hook</th><th>Primary Copy</th><th>CTA</th></tr>
        </thead>
        <tbody>{copy_table_html}</tbody>
      </table>
    </div>

    <h2>4. Static Asset Briefs ({len(image_prompts["jobs"])} Prompts Ready for generate_image.py)</h2>
    <div class="grid">{deliverables_html}</div>

    <h2>5. 30s Vertical Video Beat Sheet (open-cinema-skills manifest)</h2>
    <div class="beat-list">{"".join(beats_html)}</div>

    <h2>6. Compliance &amp; Brand Guardrails</h2>
    <ul class="guardrails">{guardrails_html}</ul>
    {art_section_html}
  </div>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build a unified brand kit and multi-format ad campaign workspace."
    )
    parser.add_argument(
        "--list-templates",
        action="store_true",
        help="List all curated vertical marketing templates and exit.",
    )
    parser.add_argument(
        "--template",
        help="Curated vertical template slug (use alone or merge with --brief / --url).",
    )
    source_group = parser.add_mutually_exclusive_group(required=False)
    source_group.add_argument("--brief", type=Path, help="Path to input brand/product brief JSON.")
    source_group.add_argument("--url", help="Public HTTP/HTTPS brand or product landing page URL.")
    source_group.add_argument(
        "--sample-brief",
        action="store_true",
        help="Use the built-in zero-network sample brief for offline testing.",
    )
    parser.add_argument("--out", type=Path, help="Output campaign directory.")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Disable all network requests (synthesizes deterministic starter brief when paired with --url).",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        help="Optional product reference image path wired into image_prompts.json and video_manifest_9x16.json.",
    )
    parser.add_argument("--timeout", type=int, default=15, help="URL fetch timeout in seconds (default: 15).")
    parser.add_argument("--json", action="store_true", help="Print JSON output when listing templates.")
    args = parser.parse_args()

    if not args.list_templates:
        if not args.out:
            parser.error("--out is required unless --list-templates is specified.")
        if not (args.template or args.brief or args.url or args.sample_brief):
            parser.error("Provide one of --template, --brief, --url, or --sample-brief (or --list-templates).")
    return args


def print_templates_catalog(as_json: bool = False) -> None:
    templates = load_templates_index()
    if as_json:
        print(json.dumps({"count": len(templates), "templates": templates}, indent=2, ensure_ascii=False))
        return
    print(f"Open Marketing Studio — {len(templates)} Curated Vertical Templates:\n")
    for idx, tpl in enumerate(templates, start=1):
        slug = tpl.get("slug", "")
        vertical = tpl.get("vertical", "")
        summary = tpl.get("summary", "")
        print(f"  {idx:2d}. {slug:<20} [{vertical}]")
        print(f"      {summary}")
    print("\nUsage:")
    print("  python scripts/campaign_builder.py --template <slug> --out outputs/campaign")
    print("  python scripts/campaign_builder.py --template <slug> --brief my_brief.json --out outputs/campaign")


def main() -> int:
    args = parse_args()
    if args.list_templates:
        print_templates_catalog(as_json=args.json)
        return 0

    out_dir = args.out.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "assets").mkdir(parents=True, exist_ok=True)

    template_data = load_template_data(args.template) if args.template else None
    override_brief: dict[str, Any] | None = None
    source_mode = "template"
    source_path: str | None = None

    if args.sample_brief:
        override_brief = json.loads(json.dumps(DEFAULT_SAMPLE_BRIEF))
        source_mode = "template+sample-brief" if template_data else "sample-brief"
    elif args.brief:
        brief_path = args.brief.expanduser().resolve()
        if not brief_path.is_file():
            raise FileNotFoundError(f"Brief JSON not found: {brief_path}")
        override_brief = json.loads(brief_path.read_text(encoding="utf-8"))
        source_mode = "template+brief" if template_data else "brief"
        source_path = str(brief_path)
    elif args.url:
        if args.offline:
            override_brief = synthesize_offline_url_brief(args.url)
            source_mode = "template+url-offline" if template_data else "url-offline"
        else:
            raw_html = fetch_url_html(args.url, timeout=args.timeout)
            override_brief = extract_brief_from_html(args.url, raw_html)
            source_mode = "template+url" if template_data else "url"

    if template_data is not None:
        brief = merge_brief_over_template(
            template_data,
            override_brief=override_brief,
            source_mode=source_mode,
            source_path=source_path,
        )
    elif override_brief is not None:
        brief = normalize_brief(override_brief, source_mode=source_mode, source_path=source_path)
    else:
        brief = normalize_brief(DEFAULT_SAMPLE_BRIEF, source_mode="sample-brief")

    ref_str = str(args.reference.expanduser().resolve()) if args.reference else None

    image_prompts = build_image_prompts(brief, out_dir=out_dir, reference_image=ref_str)
    video_manifest = build_video_manifest_9x16(brief, reference_image=ref_str)
    ad_copy_matrix = build_ad_copy_matrix(brief)
    campaign_board_html = render_campaign_board_html(brief, image_prompts, video_manifest, ad_copy_matrix)

    files_written = {
        "campaign_brief": out_dir / "campaign_brief.json",
        "image_prompts": out_dir / "image_prompts.json",
        "video_manifest_9x16": out_dir / "video_manifest_9x16.json",
        "ad_copy_matrix": out_dir / "ad_copy_matrix.json",
        "campaign_board": out_dir / "campaign_board.html",
    }

    files_written["campaign_brief"].write_text(json.dumps(brief, indent=2, ensure_ascii=False), encoding="utf-8")
    files_written["image_prompts"].write_text(json.dumps(image_prompts, indent=2, ensure_ascii=False), encoding="utf-8")
    files_written["video_manifest_9x16"].write_text(json.dumps(video_manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    files_written["ad_copy_matrix"].write_text(json.dumps(ad_copy_matrix, indent=2, ensure_ascii=False), encoding="utf-8")
    files_written["campaign_board"].write_text(campaign_board_html, encoding="utf-8")

    summary = {
        "status": "ok",
        "brand": brief["brand"]["name"],
        "product": brief["product"]["name"],
        "source_mode": brief["source"]["mode"],
        "template": args.template or None,
        "out_dir": str(out_dir),
        "image_jobs": len(image_prompts["jobs"]),
        "video_duration_sec": video_manifest["target_duration_sec"],
        "files": {k: str(v) for k, v in files_written.items()},
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
