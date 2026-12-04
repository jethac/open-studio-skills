#!/usr/bin/env python3
"""Offline smoke test for open-studio-skills scripts and manifests."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="open_studio_smoke_"))
    try:
        # 1. Verify plugin.json lists existing SKILL.md folders
        plugin = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        for skill_rel in plugin["skills"]:
            skill_md = ROOT / skill_rel / "SKILL.md"
            assert skill_md.exists(), f"Missing SKILL.md: {skill_md}"

        # 2. Create dummy reference image via ffmpeg or minimal valid PNG bytes
        ref_img = work / "ref.png"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x2B4A3E:s=256x256:d=1", "-frames:v", "1", str(ref_img)],
            check=True, capture_output=True,
        )

        # 3. Test generate_image.py dry-run (generations + edits)
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "generate_image.py"),
                "--prompt", "Clean studio bottle shot",
                "--output", str(work / "gen.png"),
                "--dry-run",
            ],
            check=True,
        )
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "generate_image.py"),
                "--prompt", "Place bottle on cedar table",
                "--reference", str(ref_img),
                "--output", str(work / "edit.png"),
                "--dry-run",
            ],
            check=True,
        )

        # 4. Verify brandkit.py CLI boots cleanly
        subprocess.run(
            [sys.executable, str(ROOT / "skills" / "brandkit" / "scripts" / "brandkit.py"), "--help"],
            check=True, capture_output=True,
        )

        # 5. Test Marketing Studio campaign_builder.py (sample-brief offline mode)
        camp_dir = work / "campaign"
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "campaign_builder.py"),
                "--sample-brief",
                "--out", str(camp_dir),
            ],
            check=True,
        )
        for req_file in (
            "campaign_brief.json",
            "image_prompts.json",
            "video_manifest_9x16.json",
            "ad_copy_matrix.json",
            "campaign_board.html",
        ):
            assert (camp_dir / req_file).exists(), f"Missing campaign output: {req_file}"

        # 6. Test UGC Ad Factory & deterministic Hook/Virality Scorer
        ugc_dir = work / "ugc"
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "ugc_ad_planner.py"),
                "plan",
                "--product", "Studio Desk Lamp",
                "--audience", "Video editors",
                "--pain-point", "Harsh overhead glare during night edits",
                "--benefit", "CRI 98 bias lighting with zero screen reflection",
                "--archetype", "pas",
                "--duration", "30",
                "--platform", "tiktok",
                "--out", str(ugc_dir),
            ],
            check=True,
        )
        plan_files = list(ugc_dir.glob("*plan*.json"))
        assert plan_files, f"No UGC plan JSON generated in {ugc_dir}"
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "ugc_ad_planner.py"),
                "score", str(plan_files[0]),
            ],
            check=True,
        )

        # 7. Test v0.3 additions: curated templates, Comic/Manga composer & local MCP server
        subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "campaign_builder.py"), "--list-templates"],
            check=True, capture_output=True,
        )
        tpl_dir = work / "tpl_campaign"
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "campaign_builder.py"),
                "--template", "saas-launch",
                "--out", str(tpl_dir),
            ],
            check=True, capture_output=True,
        )
        assert (tpl_dir / "campaign_board.html").exists(), "Template campaign build failed"

        comic_html = work / "manga.html"
        comic_svg = work / "manga.svg"
        subprocess.run(
            [
                sys.executable, str(ROOT / "scripts" / "comic_composer.py"),
                "--sample-page", "--style", "manga", "--layout", "5-panel-dramatic",
                "--output", str(comic_html), "--svg-out", str(comic_svg),
            ],
            check=True, capture_output=True,
        )
        assert comic_html.exists() and comic_svg.exists(), "Comic composer output missing"

        mcp_tools = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "mcp_server.py"), "--list-tools"],
            check=True, capture_output=True, text=True,
        )
        parsed_tools = json.loads(mcp_tools.stdout)
        tools_list = parsed_tools.get("tools", []) if isinstance(parsed_tools, dict) else parsed_tools
        assert isinstance(tools_list, list) and len(tools_list) >= 6, "MCP server tool catalog missing"

        # 8. Compile-check every Python file across the repo
        py_files = sorted(ROOT.rglob("*.py"))
        for pf in py_files:
            subprocess.run([sys.executable, "-m", "py_compile", str(pf)], check=True)

        print(f"\nOPEN-STUDIO-SKILLS SMOKE TEST PASS ({len(plugin['skills'])} skills, {len(py_files)} Python files verified)")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
