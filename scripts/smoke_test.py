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

        # 7. Compile-check every Python file across the repo
        py_files = sorted(ROOT.rglob("*.py"))
        for pf in py_files:
            subprocess.run([sys.executable, "-m", "py_compile", str(pf)], check=True)

        print(f"\nOPEN-STUDIO-SKILLS SMOKE TEST PASS ({len(plugin['skills'])} skills, {len(py_files)} Python files verified)")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
