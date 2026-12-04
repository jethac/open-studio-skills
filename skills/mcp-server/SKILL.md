---
name: mcp-server
description: |
  Run the zero-dependency local Model Context Protocol (MCP) server for
  open-studio-skills via scripts/mcp_server.py (Python 3.11+ stdlib only).
  Exposes 6 studio production tools (generate_image, campaign_build,
  ugc_ad_plan, ugc_virality_score, brandkit_cli, pbr_texture_pipeline) and
  every skills/*/SKILL.md as skill:// resources over stdio or Streamable HTTP
  (POST /mcp + GET /health).
argument-hint: "[--transport stdio|http --host 127.0.0.1 --port 8770 | --list-tools]"
---

# Unified Local MCP Server (`open-studio-skills`)

Expose the full `open-studio-skills` creative, marketing, UGC, brandkit, and PBR texture toolchain to any MCP-compatible AI client at **$0 overhead** using **Python 3.11+ stdlib only** — zero `pip install mcp` required.

## 1. Quick Start

```bash
# Inspect the full JSON tool catalog and exit
python scripts/mcp_server.py --list-tools

# Start stdio transport (default for desktop/CLI MCP clients; logs strictly to stderr)
python scripts/mcp_server.py --transport stdio

# Start Streamable HTTP transport (use --port 8771 if running alongside open-cinema-skills on 8770)
python scripts/mcp_server.py --transport http --host 127.0.0.1 --port 8770
```

### Protocol & Transport Guarantees

- **MCP Protocol Versions**: Negotiates `2025-03-26` and `2024-11-05` cleanly (`initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`, `resources/list`, `resources/read`).
- **Clean `stdio` Framing**: Reads/writes UTF-8 newline-delimited JSON-RPC 2.0 on stdin/stdout while routing all diagnostics strictly to `stderr`.
- **Safe `http` Binding**: Uses `ThreadingHTTPServer` bound to `127.0.0.1` by default, validates `Host` and `Origin` headers against localhost, and exposes `GET /health` + `POST /mcp`.
- **Dynamic Skill Resources**: Automatically discovers every `skills/*/SKILL.md` and exposes it at `skill://open-studio-skills/<skill-name>` (`text/markdown`).

## 2. Available MCP Tools (6 Tools)

| Tool | Backing Script | Key Parameters & Defaults |
|---|---|---|
| `generate_image` | `scripts/generate_image.py` | `prompt`, `output`, `reference`, `size="1024x1024"`, `dry_run=true` |
| `campaign_build` | `scripts/campaign_builder.py` | `url` / `brief_path` / `sample_brief`, `out_dir`, `offline` |
| `ugc_ad_plan` | `scripts/ugc_ad_planner.py plan` | `product`, `audience`, `pain_point`, `benefit`, `archetype`, `duration`, `platform`, `out_dir` |
| `ugc_virality_score` | `scripts/ugc_ad_planner.py score` | `input_path` or inline `script_text`, `platform` (`tiktok\|reels\|shorts`) |
| `brandkit_cli` | `skills/brandkit/scripts/brandkit.py` | `args` (CLI array, shell string, or `{subcommand, ...}`) |
| `pbr_texture_pipeline` | `skills/pbr-3d-assets/scripts/pipeline.py` | `input_image`, `output_dir`, `trim=0.04`, `dry_run=true` |

## 3. Client Configuration Snippets

Replace `/path/to/open-studio-skills` with your local repository path (forward slashes work across macOS, Linux, and Windows).

### Claude Desktop / Cursor / Antigravity (`mcpServers` JSON)

```json
{
  "mcpServers": {
    "open-studio": {
      "command": "python",
      "args": [
        "/path/to/open-studio-skills/scripts/mcp_server.py",
        "--transport",
        "stdio"
      ]
    }
  }
}
```

### OpenAI Codex CLI (`~/.codex/config.toml`)

```toml
[mcp_servers.open-studio]
command = "python"
args = ["/path/to/open-studio-skills/scripts/mcp_server.py", "--transport", "stdio"]
```

### OpenCode (`opencode.json`)

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "open-studio": {
      "type": "local",
      "command": [
        "python",
        "/path/to/open-studio-skills/scripts/mcp_server.py",
        "--transport",
        "stdio"
      ],
      "enabled": true
    }
  }
}
```
