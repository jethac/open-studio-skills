#!/usr/bin/env python3
"""Unified Local MCP Server for open-studio-skills (Python 3.11+ stdlib only).

Exposes local image generation, Marketing Studio campaign builder, UGC Ad
Factory & Virality Scorer, Brandkit CLI, and seamless PBR texture pipeline tools
plus all installed skills/*/SKILL.md resources over standard Model Context
Protocol (JSON-RPC 2.0):

  - Protocol versions: 2025-03-26, 2024-11-05
  - Transports:
      * --transport stdio (default, newline-delimited JSON-RPC, logs to stderr)
      * --transport http --host 127.0.0.1 --port 8770 (Streamable HTTP POST /mcp + GET /health)
  - Inspection: --list-tools
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPTS_DIR.parent
SKILLS_DIR = REPO_ROOT / "skills"

SUPPORTED_PROTOCOLS = ("2025-03-26", "2024-11-05")
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8770
MAX_HTTP_BODY_BYTES = 16 * 1024 * 1024

LOG = logging.getLogger("open_studio_mcp")


def load_server_meta() -> tuple[str, str]:
    plugin_path = REPO_ROOT / "plugin.json"
    if plugin_path.is_file():
        try:
            data = json.loads(plugin_path.read_text(encoding="utf-8"))
            name = str(data.get("name") or "open-studio-skills")
            version = str(data.get("version") or "0.3.0")
            return name, version
        except Exception:
            pass
    return "open-studio-skills", "0.3.0"


SERVER_NAME, SERVER_VERSION = load_server_meta()


def _parse_frontmatter_description(markdown_text: str) -> str:
    """Extract concise description from SKILL.md YAML frontmatter without external deps."""
    lines = markdown_text.splitlines()
    if not lines or lines[0].strip() != "---":
        for line in lines:
            stripped = line.strip().lstrip("#").strip()
            if stripped:
                return stripped[:240]
        return ""

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return ""

    fm_lines = lines[1:end_idx]
    for i, line in enumerate(fm_lines):
        m = re.match(r"^description\s*:\s*(.*)$", line)
        if not m:
            continue
        val = m.group(1).strip()
        if val in ("|", ">", "|-", ">-"):
            collected: list[str] = []
            for j in range(i + 1, len(fm_lines)):
                sub = fm_lines[j]
                if sub and not sub[0].isspace():
                    break
                collected.append(sub.strip())
            return " ".join(part for part in collected if part)[:300]
        return val.strip("\"'")[:300]
    return ""


def discover_skill_resources() -> list[dict[str, Any]]:
    """Return sorted list of skill://<repo>/<skill-name> resources."""
    resources: list[dict[str, Any]] = []
    if not SKILLS_DIR.is_dir():
        return resources
    for skill_dir in sorted(SKILLS_DIR.iterdir(), key=lambda p: p.name):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        text = skill_md.read_text(encoding="utf-8", errors="replace")
        desc = _parse_frontmatter_description(text) or f"{skill_dir.name} skill documentation"
        resources.append(
            {
                "uri": f"skill://{SERVER_NAME}/{skill_dir.name}",
                "name": skill_dir.name,
                "title": f"{SERVER_NAME}: {skill_dir.name}",
                "description": desc,
                "mimeType": "text/markdown",
                "_path": str(skill_md),
            }
        )
    return resources


def _coerce_args_list(raw_args: Any) -> list[str]:
    """Convert raw CLI args (list[str] or shell-quoted string) into argv tokens."""
    if raw_args is None:
        return []
    if isinstance(raw_args, list):
        return [str(x) for x in raw_args if str(x) != ""]
    if isinstance(raw_args, str):
        return shlex.split(raw_args) if raw_args.strip() else []
    raise ValueError("args must be an array of CLI strings, an option object, or a CLI string")


def _dict_to_cli_flags(
    mapping: dict[str, Any],
    positional_keys: tuple[str, ...] = (),
) -> list[str]:
    """Convert a structured JSON dict into CLI positional args + --kebab-case flags."""
    argv: list[str] = []
    handled: set[str] = set()

    for pkey in positional_keys:
        if pkey in mapping and mapping[pkey] is not None:
            argv.append(str(mapping[pkey]))
            handled.add(pkey)

    for key, val in mapping.items():
        if key in handled or val is None:
            continue
        flag = "--" + key.replace("_", "-")
        if isinstance(val, bool):
            if val:
                argv.append(flag)
        elif isinstance(val, list):
            for item in val:
                argv.extend([flag, str(item)])
        elif isinstance(val, dict):
            argv.extend([flag, json.dumps(val)])
        else:
            argv.extend([flag, str(val)])
    return argv


def _run_script(
    script_rel: str,
    args: list[str],
    *,
    timeout: int = 300,
    parse_json_stdout: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Run a Python script in this repository and capture structured output."""
    script_path = (REPO_ROOT / script_rel).resolve()
    if not script_path.is_file():
        return True, {
            "ok": False,
            "error": f"Script not found: {script_rel}",
        }

    cmd = [sys.executable, str(script_path), *args]
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    LOG.info("Executing: %s", " ".join(cmd))
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return True, {
            "ok": False,
            "error": f"Command timed out after {timeout}s",
            "command": cmd,
        }
    except OSError as exc:
        return True, {
            "ok": False,
            "error": f"Failed to execute script: {exc}",
            "command": cmd,
        }

    stdout = proc.stdout.strip()
    stderr = proc.stderr.strip()
    parsed: Any = stdout
    if parse_json_stdout and stdout:
        try:
            parsed = json.loads(stdout)
        except json.JSONDecodeError:
            parsed = stdout

    payload: dict[str, Any] = {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "command": [Path(sys.executable).name, script_rel, *args],
        "output": parsed,
    }
    if stderr:
        payload["stderr"] = stderr

    return proc.returncode != 0, payload


def _tool_result(payload: dict[str, Any], is_error: bool) -> dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, indent=2, ensure_ascii=False),
            }
        ],
        "isError": is_error,
    }


def _handle_generate_image(args: dict[str, Any]) -> dict[str, Any]:
    prompt = args.get("prompt")
    if not prompt:
        return _tool_result({"ok": False, "error": "prompt is required"}, True)
    dry_run = True if "dry_run" not in args else bool(args.get("dry_run"))

    output = args.get("output")
    if not output:
        if not dry_run:
            return _tool_result({"ok": False, "error": "output path is required when dry_run=false"}, True)
        output = "outputs/generated.png"

    cli_args = ["--prompt", str(prompt), "--output", str(output)]
    if args.get("size"):
        cli_args.extend(["--size", str(args["size"])])

    reference = args.get("reference")
    if isinstance(reference, list):
        for ref in reference:
            if ref:
                cli_args.extend(["--reference", str(ref)])
    elif reference:
        cli_args.extend(["--reference", str(reference)])

    if args.get("model"):
        cli_args.extend(["--model", str(args["model"])])
    if args.get("quality"):
        cli_args.extend(["--quality", str(args["quality"])])
    if args.get("background"):
        cli_args.extend(["--background", str(args["background"])])
    if args.get("overwrite"):
        cli_args.append("--overwrite")
    if dry_run:
        cli_args.append("--dry-run")

    is_err, payload = _run_script(
        "scripts/generate_image.py",
        cli_args,
        timeout=60 if dry_run else 300,
    )
    return _tool_result(payload, is_err)


def _handle_campaign_build(args: dict[str, Any]) -> dict[str, Any]:
    out_dir = args.get("out_dir")
    if not out_dir:
        return _tool_result({"ok": False, "error": "out_dir is required"}, True)

    cli_args: list[str] = []
    if args.get("sample_brief"):
        cli_args.append("--sample-brief")
    elif args.get("brief_path"):
        cli_args.extend(["--brief", str(args["brief_path"])])
    elif args.get("url"):
        cli_args.extend(["--url", str(args["url"])])
    else:
        return _tool_result(
            {"ok": False, "error": "Provide one of: url, brief_path, or sample_brief=true"},
            True,
        )

    cli_args.extend(["--out", str(out_dir)])
    if args.get("offline"):
        cli_args.append("--offline")
    if args.get("reference"):
        cli_args.extend(["--reference", str(args["reference"])])

    is_err, payload = _run_script("scripts/campaign_builder.py", cli_args, timeout=120)
    payload["out_dir"] = str(out_dir)
    return _tool_result(payload, is_err)


def _handle_ugc_ad_plan(args: dict[str, Any]) -> dict[str, Any]:
    product = args.get("product")
    out_dir = args.get("out_dir")
    if not product:
        return _tool_result({"ok": False, "error": "product is required"}, True)
    if not out_dir:
        return _tool_result({"ok": False, "error": "out_dir is required"}, True)

    cli_args = ["plan", "--product", str(product), "--out", str(out_dir)]
    for key, flag in (
        ("audience", "--audience"),
        ("pain_point", "--pain-point"),
        ("benefit", "--benefit"),
        ("proof", "--proof"),
        ("cta", "--cta"),
        ("archetype", "--archetype"),
        ("duration", "--duration"),
        ("platform", "--platform"),
        ("reference", "--reference"),
    ):
        if args.get(key) is not None and str(args[key]) != "":
            cli_args.extend([flag, str(args[key])])
    if args.get("all_archetypes"):
        cli_args.append("--all-archetypes")

    is_err, payload = _run_script("scripts/ugc_ad_planner.py", cli_args, timeout=60)
    payload["out_dir"] = str(out_dir)
    return _tool_result(payload, is_err)


def _handle_ugc_virality_score(args: dict[str, Any]) -> dict[str, Any]:
    input_path = args.get("input_path")
    script_text = args.get("script_text")
    platform = str(args.get("platform") or "tiktok")

    if not input_path and not script_text:
        return _tool_result(
            {"ok": False, "error": "Provide either input_path or inline script_text"},
            True,
        )

    extra_args = ["--platform", platform, "--json"]
    if args.get("duration") is not None:
        extra_args.extend(["--duration", str(int(args["duration"]))])

    if input_path:
        src = Path(str(input_path))
        if not src.is_file():
            return _tool_result({"ok": False, "error": f"Input file not found: {input_path}"}, True)
        is_err, payload = _run_script(
            "scripts/ugc_ad_planner.py",
            ["score", str(src), *extra_args],
            timeout=60,
            parse_json_stdout=True,
        )
        return _tool_result(payload, is_err)

    with tempfile.TemporaryDirectory(prefix="ugc_score_") as tmp_dir:
        tmp_file = Path(tmp_dir) / "inline_script.txt"
        tmp_file.write_text(str(script_text), encoding="utf-8")
        is_err, payload = _run_script(
            "scripts/ugc_ad_planner.py",
            ["score", str(tmp_file), *extra_args],
            timeout=60,
            parse_json_stdout=True,
        )
        return _tool_result(payload, is_err)


def _handle_brandkit_cli(args: dict[str, Any]) -> dict[str, Any]:
    raw_args = args.get("args")
    if isinstance(raw_args, dict):
        subcmd = raw_args.get("subcommand")
        rest = {k: v for k, v in raw_args.items() if k != "subcommand"}
        cli_args = ([str(subcmd)] if subcmd else []) + _dict_to_cli_flags(rest)
    else:
        cli_args = _coerce_args_list(raw_args)

    if not cli_args:
        return _tool_result(
            {"ok": False, "error": "args is required (e.g. ['state', '--help'] or ['preview', ...])"},
            True,
        )

    is_err, payload = _run_script(
        "skills/brandkit/scripts/brandkit.py",
        cli_args,
        timeout=120,
        parse_json_stdout=True,
    )
    return _tool_result(payload, is_err)


def _handle_pbr_texture_pipeline(args: dict[str, Any]) -> dict[str, Any]:
    input_image = args.get("input_image")
    output_dir = args.get("output_dir")
    if not input_image:
        return _tool_result({"ok": False, "error": "input_image is required"}, True)
    if not output_dir:
        return _tool_result({"ok": False, "error": "output_dir is required"}, True)

    dry_run = True if "dry_run" not in args else bool(args.get("dry_run"))
    trim = 0.04 if args.get("trim") is None else float(args["trim"])

    inp_path = Path(str(input_image))
    out_dir_path = Path(str(output_dir))
    stem = inp_path.stem or "texture"
    prefix_path = out_dir_path / stem

    cli_args = [str(inp_path), "-o", str(prefix_path), "--trim", str(trim)]
    if args.get("ref"):
        cli_args.extend(["--ref", str(args["ref"])])
    if args.get("overlap") is not None:
        cli_args.extend(["--overlap", str(float(args["overlap"]))])
    if args.get("blend"):
        cli_args.extend(["--blend", str(args["blend"])])
    if args.get("no_seam"):
        cli_args.append("--no-seam")

    predicted_outputs = [
        f"{prefix_path}_{suffix}.png"
        for suffix in ("seamless", "basecolor", "normal", "height", "roughness")
    ]

    if dry_run:
        return _tool_result(
            {
                "ok": True,
                "dry_run": True,
                "input_exists": inp_path.is_file(),
                "command": [
                    Path(sys.executable).name,
                    "skills/pbr-3d-assets/scripts/pipeline.py",
                    *cli_args,
                ],
                "predicted_outputs": predicted_outputs,
                "note": "Dry-run preview: pass dry_run=false to execute seamless PBR generation (requires numpy + pillow).",
            },
            False,
        )

    if not inp_path.is_file():
        return _tool_result({"ok": False, "error": f"Input image not found: {input_image}"}, True)

    out_dir_path.mkdir(parents=True, exist_ok=True)
    is_err, payload = _run_script("skills/pbr-3d-assets/scripts/pipeline.py", cli_args, timeout=180)
    payload["outputs"] = [p for p in predicted_outputs if Path(p).is_file()]
    return _tool_result(payload, is_err)


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "generate_image",
        "description": "Generate or edit studio images via an OpenAI-compatible /v1/images API (defaults to dry_run=true for safe zero-network payload inspection).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Text prompt for image generation or edit"},
                "output": {"type": "string", "description": "Output image file path (e.g. outputs/hero.png)"},
                "reference": {
                    "oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}],
                    "description": "Optional reference image path (or list of paths) for /v1/images/edits",
                },
                "size": {"type": "string", "default": "1024x1024", "description": "Target image dimensions (e.g. 1024x1024, 1536x1024, 1024x1536)"},
                "model": {"type": "string", "description": "Optional IMAGE_MODEL override"},
                "quality": {"type": "string", "description": "Optional quality parameter (e.g. high, standard)"},
                "background": {"type": "string", "description": "Optional background parameter (e.g. transparent, opaque)"},
                "overwrite": {"type": "boolean", "default": False, "description": "Overwrite existing output file"},
                "dry_run": {"type": "boolean", "default": True, "description": "Print resolved endpoint and payload without network calls"},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
    },
    {
        "name": "campaign_build",
        "description": "Build a unified brand kit and multi-format ad campaign workspace (campaign_brief.json, image_prompts.json, video_manifest_9x16.json, ad_copy_matrix.json, campaign_board.html).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Public HTTP/HTTPS brand or product landing page URL"},
                "brief_path": {"type": "string", "description": "Path to input brand/product brief JSON"},
                "sample_brief": {"type": "boolean", "default": False, "description": "Use built-in zero-network sample brief for offline testing"},
                "out_dir": {"type": "string", "description": "Output campaign directory"},
                "offline": {"type": "boolean", "default": False, "description": "Disable network requests (synthesizes deterministic brief when paired with url)"},
                "reference": {"type": "string", "description": "Optional product reference image path"},
            },
            "required": ["out_dir"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ugc_ad_plan",
        "description": "Generate structured vertical UGC ad scripts, cut lists, 9:16 video manifests, and lipsync cues across 6 direct-response archetypes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "product": {"type": "string", "description": "Product name and concise descriptor"},
                "audience": {"type": "string", "description": "Target audience descriptor"},
                "pain_point": {"type": "string", "description": "Primary customer pain point"},
                "benefit": {"type": "string", "description": "Primary measurable product benefit"},
                "proof": {"type": "string", "description": "Concrete proof point"},
                "cta": {"type": "string", "description": "Closing call-to-action"},
                "archetype": {
                    "type": "string",
                    "enum": ["pas", "unboxing", "testimonial", "comparison", "before-after", "founder-story"],
                    "default": "pas",
                    "description": "Direct-response UGC archetype",
                },
                "duration": {"type": "integer", "enum": [15, 30, 45], "default": 30, "description": "Target spot duration in seconds"},
                "platform": {"type": "string", "enum": ["tiktok", "reels", "shorts"], "default": "tiktok", "description": "Target vertical platform"},
                "all_archetypes": {"type": "boolean", "default": False, "description": "Generate all 6 archetypes into subdirectories"},
                "reference": {"type": "string", "description": "Optional reference product/creator image"},
                "out_dir": {"type": "string", "description": "Output directory"},
            },
            "required": ["product", "out_dir"],
            "additionalProperties": False,
        },
    },
    {
        "name": "ugc_virality_score",
        "description": "Deterministically score a UGC plan JSON, manifest.json, or inline script text across 6 weighted hook & virality dimensions (0-100).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {"type": "string", "description": "Path to UGC plan JSON, manifest.json, or script text/markdown file"},
                "script_text": {"type": "string", "description": "Inline UGC script text to score when input_path is not provided"},
                "platform": {"type": "string", "enum": ["tiktok", "reels", "shorts"], "default": "tiktok", "description": "Target vertical platform"},
                "duration": {"type": "integer", "description": "Optional target duration in seconds for plain-text scripts"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "brandkit_cli",
        "description": "Invoke deterministic Brandkit CLI operations (state, preview, logo-export, logo-inspect, brandbook-build).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "args": {
                    "oneOf": [
                        {"type": "array", "items": {"type": "string"}},
                        {"type": "object"},
                        {"type": "string"},
                    ],
                    "description": "CLI args list, shell string, or option object with subcommand (e.g. ['state', '--help'])",
                },
            },
            "required": ["args"],
            "additionalProperties": False,
        },
    },
    {
        "name": "pbr_texture_pipeline",
        "description": "Run local seamless tile post-processing (FFT Moisan periodic decomposition + min-cut seam fix + normal/roughness/height PBR map generation).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_image": {"type": "string", "description": "Input square tile image path"},
                "output_dir": {"type": "string", "description": "Output directory for *_seamless.png and PBR maps"},
                "trim": {"type": "number", "default": 0.04, "description": "Border trim fraction (0.04 for AI outputs, 0 for clean tiles)"},
                "ref": {"type": "string", "description": "Optional reference image for histogram palette matching"},
                "overlap": {"type": "number", "default": 0.25, "description": "Seam corridor width"},
                "blend": {"type": "string", "enum": ["cut", "feather"], "default": "cut", "description": "Seam blending strategy"},
                "no_seam": {"type": "boolean", "default": False, "description": "Skip seam fix and generate PBR maps only"},
                "dry_run": {"type": "boolean", "default": True, "description": "Preview resolved command and output paths without executing"},
            },
            "required": ["input_image", "output_dir"],
            "additionalProperties": False,
        },
    },
]

TOOL_HANDLERS = {
    "generate_image": _handle_generate_image,
    "campaign_build": _handle_campaign_build,
    "ugc_ad_plan": _handle_ugc_ad_plan,
    "ugc_virality_score": _handle_ugc_virality_score,
    "brandkit_cli": _handle_brandkit_cli,
    "pbr_texture_pipeline": _handle_pbr_texture_pipeline,
}


def _jsonrpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def _jsonrpc_result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def handle_jsonrpc_message(msg: Any) -> dict[str, Any] | None:
    """Process one JSON-RPC 2.0 request or notification."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        req_id = msg.get("id") if isinstance(msg, dict) else None
        return _jsonrpc_error(req_id, -32600, "Invalid Request")

    method = msg["method"]
    has_id = "id" in msg
    req_id = msg.get("id")
    params = msg.get("params")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return _jsonrpc_error(req_id, -32602, "Invalid params: expected object") if has_id else None

    if not has_id or method.startswith("notifications/"):
        LOG.debug("Received notification: %s", method)
        return None

    if method == "initialize":
        requested = params.get("protocolVersion")
        negotiated = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": negotiated,
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"subscribe": False, "listChanged": False},
                },
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
                "instructions": (
                    f"{SERVER_NAME} local MCP server: zero-cost image generation, Marketing Studio "
                    "URL/brief-to-campaign builder, UGC Ad Factory & Virality Scorer, Brandkit CLI, "
                    "and seamless PBR texture factory."
                ),
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOL_DEFINITIONS})

    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(tool_name, str) or tool_name not in TOOL_HANDLERS:
            return _jsonrpc_error(req_id, -32602, f"Unknown tool: {tool_name!r}")
        if not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Tool arguments must be a JSON object")
        try:
            result = TOOL_HANDLERS[tool_name](arguments)
        except Exception as exc:
            LOG.exception("Unhandled error in tool %s", tool_name)
            result = _tool_result({"ok": False, "error": str(exc)}, True)
        return _jsonrpc_result(req_id, result)

    if method == "resources/list":
        resources = [
            {k: v for k, v in item.items() if not k.startswith("_")}
            for item in discover_skill_resources()
        ]
        return _jsonrpc_result(req_id, {"resources": resources})

    if method == "resources/read":
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri:
            return _jsonrpc_error(req_id, -32602, "Invalid params: uri is required")
        for item in discover_skill_resources():
            if item["uri"] == uri:
                text = Path(item["_path"]).read_text(encoding="utf-8", errors="replace")
                return _jsonrpc_result(
                    req_id,
                    {
                        "contents": [
                            {
                                "uri": uri,
                                "mimeType": "text/markdown",
                                "text": text,
                            }
                        ]
                    },
                )
        return _jsonrpc_error(req_id, -32002, f"Resource not found: {uri}", {"uri": uri})

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def process_payload(payload: Any) -> Any:
    """Handle single JSON-RPC object or batch array; returns None if only notifications."""
    if isinstance(payload, list):
        if not payload:
            return _jsonrpc_error(None, -32600, "Invalid Request: empty batch")
        responses = []
        for item in payload:
            resp = handle_jsonrpc_message(item)
            if resp is not None:
                responses.append(resp)
        return responses if responses else None
    return handle_jsonrpc_message(payload)


def run_stdio() -> int:
    """Run newline-delimited JSON-RPC 2.0 over stdin/stdout."""
    LOG.info("Starting %s MCP stdio transport", SERVER_NAME)
    stdin_buf = sys.stdin.buffer
    stdout_buf = sys.stdout.buffer

    while True:
        raw_line = stdin_buf.readline()
        if not raw_line:
            break
        line = raw_line.decode("utf-8", errors="replace").strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            resp: Any = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
        else:
            resp = process_payload(payload)

        if resp is not None:
            encoded = (json.dumps(resp, ensure_ascii=False) + "\n").encode("utf-8")
            stdout_buf.write(encoded)
            stdout_buf.flush()

    LOG.info("EOF on stdin; exiting stdio transport")
    return 0


def _is_localhost_host(host_header: str) -> bool:
    if not host_header:
        return True
    parsed = urlparse(f"http://{host_header}")
    hostname = (parsed.hostname or "").lower()
    return hostname in ("127.0.0.1", "localhost", "::1")


def _allowed_cors_origin(origin: str | None) -> str | None:
    if not origin:
        return None
    parsed = urlparse(origin)
    if parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in ("127.0.0.1", "localhost", "::1"):
        return origin
    return None


def make_http_handler(session_id: str) -> type[BaseHTTPRequestHandler]:
    class MCPHTTPHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: Any) -> None:
            LOG.info("HTTP %s - %s", self.address_string(), fmt % args)

        def _send_cors_headers(self) -> bool:
            origin = self.headers.get("Origin")
            if origin:
                allowed = _allowed_cors_origin(origin)
                if not allowed:
                    return False
                self.send_header("Access-Control-Allow-Origin", allowed)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version",
            )
            return True

        def _write_json(self, status: int, body: Any) -> None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Mcp-Session-Id", session_id)
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self) -> None:
            origin = self.headers.get("Origin")
            if origin and not _allowed_cors_origin(origin):
                self.send_error(HTTPStatus.FORBIDDEN, "Origin not allowed")
                return
            self.send_response(HTTPStatus.NO_CONTENT)
            self._send_cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            if not _is_localhost_host(self.headers.get("Host", "")):
                self.send_error(HTTPStatus.FORBIDDEN, "Invalid Host header")
                return
            path = urlparse(self.path).path
            if path == "/health":
                self._write_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "server": SERVER_NAME,
                        "version": SERVER_VERSION,
                        "protocolVersions": list(SUPPORTED_PROTOCOLS),
                        "tools": len(TOOL_DEFINITIONS),
                        "resources": len(discover_skill_resources()),
                    },
                )
                return
            if path == "/mcp":
                self._write_json(
                    HTTPStatus.METHOD_NOT_ALLOWED,
                    {"error": "Use POST /mcp for JSON-RPC requests"},
                )
                return
            self._write_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {path}"})

        def do_POST(self) -> None:
            if not _is_localhost_host(self.headers.get("Host", "")):
                self.send_error(HTTPStatus.FORBIDDEN, "Invalid Host header")
                return
            origin = self.headers.get("Origin")
            if origin and not _allowed_cors_origin(origin):
                self.send_error(HTTPStatus.FORBIDDEN, "Origin not allowed")
                return
            path = urlparse(self.path).path
            if path != "/mcp":
                self._write_json(HTTPStatus.NOT_FOUND, {"error": f"Not found: {path}"})
                return

            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                self._write_json(HTTPStatus.BAD_REQUEST, _jsonrpc_error(None, -32700, "Invalid Content-Length"))
                return
            if length < 0 or length > MAX_HTTP_BODY_BYTES:
                self._write_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, _jsonrpc_error(None, -32600, "Payload too large"))
                return

            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._write_json(HTTPStatus.BAD_REQUEST, _jsonrpc_error(None, -32700, f"Parse error: {exc}"))
                return

            resp = process_payload(payload)
            if resp is None:
                self.send_response(HTTPStatus.ACCEPTED)
                self._send_cors_headers()
                self.send_header("Mcp-Session-Id", session_id)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return

            self._write_json(HTTPStatus.OK, resp)

    return MCPHTTPHandler


def run_http(host: str, port: int) -> int:
    session_id = uuid.uuid4().hex
    handler_cls = make_http_handler(session_id)
    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer((host, port), handler_cls)
    actual_host, actual_port = server.server_address[:2]
    LOG.info("Listening on http://%s:%d (POST /mcp, GET /health)", actual_host, actual_port)

    def _shutdown_handler(signum: int, frame: Any) -> None:
        raise KeyboardInterrupt

    try:
        signal.signal(signal.SIGTERM, _shutdown_handler)
    except Exception:
        pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOG.info("Shutting down HTTP MCP server")
    finally:
        server.server_close()
    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=f"Unified Local MCP Server for {SERVER_NAME} (Python 3.11+ stdlib only)."
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="MCP transport mode (default: stdio)",
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"HTTP bind host (default: {DEFAULT_HOST})",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"HTTP bind port (default: {DEFAULT_PORT})",
    )
    parser.add_argument(
        "--list-tools",
        action="store_true",
        help="Print the JSON tool catalog and exit",
    )
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="WARNING",
        help="Stderr logging level (default: WARNING)",
    )
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    logging.basicConfig(
        stream=sys.stderr,
        level=getattr(logging, args.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    if args.list_tools:
        catalog = {
            "server": SERVER_NAME,
            "version": SERVER_VERSION,
            "protocolVersions": list(SUPPORTED_PROTOCOLS),
            "tools": TOOL_DEFINITIONS,
            "resourceCount": len(discover_skill_resources()),
        }
        print(json.dumps(catalog, indent=2, ensure_ascii=False))
        return 0

    if args.transport == "http":
        return run_http(args.host, args.port)
    return run_stdio()


if __name__ == "__main__":
    sys.exit(main())
