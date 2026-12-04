#!/usr/bin/env python3
"""Vendor-neutral image generation and editing CLI for OpenAI-compatible endpoints.

Uses Python 3.11 standard library only. Configured via environment variables or .env:
  - IMAGE_API_BASE_URL (e.g. https://api.openai.com or https://your-gateway.example/v1)
  - IMAGE_API_KEY
  - IMAGE_MODEL (e.g. gpt-image-1)

Supports:
  - POST /v1/images/generations (text-to-image JSON)
  - POST /v1/images/edits (multipart/form-data when --reference is provided)
  - Single prompt mode (--prompt / --prompt-file, --output, --size, --reference)
  - Batch JSON manifest mode (--manifest)
  - --dry-run to inspect exact resolved endpoint and request payload without network calls
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from typing import Any


DEFAULT_BASE_URL = "https://api.openai.com"
DEFAULT_MODEL = "gpt-image-1"
DEFAULT_SIZE = "1024x1024"


def load_dotenv(start_dir: Path) -> None:
    """Load environment variables from .env in start_dir or repo root if not already set."""
    candidates = [
        start_dir / ".env",
        Path(__file__).resolve().parent.parent / ".env",
    ]
    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved in seen or not resolved.is_file():
            continue
        seen.add(resolved)
        for raw_line in resolved.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
                value = value[1:-1]
            if key:
                os.environ.setdefault(key, value)


def resolve_endpoint(base_url: str, is_edit: bool) -> str:
    """Build /v1/images/generations or /v1/images/edits from IMAGE_API_BASE_URL."""
    base = base_url.rstrip("/")
    suffix = "images/edits" if is_edit else "images/generations"
    if base.endswith("/v1"):
        return f"{base}/{suffix}"
    return f"{base}/v1/{suffix}"


def guess_mime_type(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(str(path))
    if guessed:
        return guessed
    ext = path.suffix.lower()
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    if ext == ".svg":
        return "image/svg+xml"
    return "image/png"


def encode_multipart_form(
    fields: list[tuple[str, str]],
    files: list[tuple[str, Path]],
    boundary: str,
) -> bytes:
    """Encode form fields and image files as multipart/form-data."""
    chunks: list[bytes] = []
    boundary_bytes = boundary.encode("ascii")

    for name, value in fields:
        chunks.append(b"--" + boundary_bytes + b"\r\n")
        chunks.append(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8")
        )
        chunks.append(value.encode("utf-8") + b"\r\n")

    for field_name, file_path in files:
        mime = guess_mime_type(file_path)
        filename = file_path.name.replace('"', "")
        data = file_path.read_bytes()
        chunks.append(b"--" + boundary_bytes + b"\r\n")
        chunks.append(
            (
                f'Content-Disposition: form-data; name="{field_name}"; '
                f'filename="{filename}"\r\n'
                f"Content-Type: {mime}\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(data + b"\r\n")

    chunks.append(b"--" + boundary_bytes + b"--\r\n")
    return b"".join(chunks)


def http_post(
    url: str,
    api_key: str,
    body: bytes,
    content_type: str,
    timeout: int = 180,
    max_retries: int = 4,
) -> dict[str, Any]:
    """POST request with exponential backoff on rate limits and transient errors."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": content_type,
        "Accept": "application/json",
    }

    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                wait_s = min(60, 2 ** attempt)
                print(
                    f"[retry] HTTP {exc.code} from {url}; retrying in {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body}") from exc
        except urllib.error.URLError as exc:
            if attempt < max_retries:
                wait_s = min(60, 2 ** attempt)
                print(
                    f"[retry] Network error ({exc.reason}); retrying in {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"Network error calling {url}: {exc.reason}") from exc

    raise RuntimeError(f"Exhausted retries calling {url}")


def download_bytes(url: str, timeout: int = 180) -> bytes:
    """Download image bytes from a returned URL."""
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def extract_image_bytes(response: dict[str, Any]) -> bytes:
    """Extract raw image bytes from OpenAI-compatible image response JSON."""
    items = response.get("data")
    if not isinstance(items, list) or not items:
        raise RuntimeError(f"Image API response missing 'data' list: {response}")
    first = items[0]
    if not isinstance(first, dict):
        raise RuntimeError(f"Unexpected item in image response: {first}")
    if first.get("b64_json"):
        return base64.b64decode(first["b64_json"])
    if first.get("url"):
        return download_bytes(str(first["url"]))
    raise RuntimeError(f"Image API item contained neither 'b64_json' nor 'url': {first}")


def resolve_job_request(
    job: dict[str, Any],
    base_url: str,
    default_model: str,
) -> dict[str, Any]:
    """Normalize a single generation or edit job into an HTTP request specification."""
    prompt = str(job.get("prompt", "")).strip()
    if not prompt:
        raise RuntimeError("Job requires a non-empty prompt")

    output_raw = str(job.get("output", "")).strip()
    if not output_raw:
        raise RuntimeError("Job requires an output path")
    output_path = Path(output_raw).expanduser().resolve()

    raw_refs = job.get("references")
    if raw_refs is None:
        single_ref = job.get("reference")
        raw_refs = [single_ref] if single_ref else []
    elif isinstance(raw_refs, (str, Path)):
        raw_refs = [raw_refs]
    if not isinstance(raw_refs, list):
        raise RuntimeError("references must be a list of file paths")

    references: list[Path] = []
    for item in raw_refs:
        if not item:
            continue
        ref_path = Path(str(item)).expanduser().resolve()
        if not ref_path.is_file():
            raise RuntimeError(f"Reference image does not exist: {ref_path}")
        references.append(ref_path)

    model = str(job.get("model") or default_model).strip()
    size = str(job.get("size") or DEFAULT_SIZE).strip()
    quality = job.get("quality")
    background = job.get("background")
    response_format = job.get("response_format")
    n = int(job.get("n", 1))

    is_edit = len(references) > 0
    endpoint = resolve_endpoint(base_url, is_edit=is_edit)

    if not is_edit:
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "size": size,
            "n": n,
        }
        if quality:
            payload["quality"] = str(quality)
        if background:
            payload["background"] = str(background)
        if response_format:
            payload["response_format"] = str(response_format)
        return {
            "mode": "generations",
            "method": "POST",
            "endpoint": endpoint,
            "content_type": "application/json",
            "payload": payload,
            "output": str(output_path),
            "overwrite": bool(job.get("overwrite", False)),
        }

    field_name = "image" if len(references) == 1 else "image[]"
    fields: list[tuple[str, str]] = [
        ("model", model),
        ("prompt", prompt),
        ("size", size),
        ("n", str(n)),
    ]
    if quality:
        fields.append(("quality", str(quality)))
    if background:
        fields.append(("background", str(background)))
    if response_format:
        fields.append(("response_format", str(response_format)))

    files = [(field_name, ref) for ref in references]
    return {
        "mode": "edits",
        "method": "POST",
        "endpoint": endpoint,
        "content_type": "multipart/form-data",
        "fields": dict(fields),
        "field_tuples": fields,
        "files": [
            {
                "field": fname,
                "path": str(fpath),
                "mime_type": guess_mime_type(fpath),
                "bytes": fpath.stat().st_size,
            }
            for fname, fpath in files
        ],
        "file_tuples": files,
        "output": str(output_path),
        "overwrite": bool(job.get("overwrite", False)),
    }


def execute_job(
    spec: dict[str, Any],
    api_key: str,
    dry_run: bool,
    timeout: int,
) -> dict[str, Any]:
    """Execute or dry-run a single resolved image request."""
    output_path = Path(spec["output"])

    if dry_run:
        if spec["mode"] == "generations":
            return {
                "status": "dry_run",
                "mode": spec["mode"],
                "method": spec["method"],
                "endpoint": spec["endpoint"],
                "content_type": spec["content_type"],
                "output": spec["output"],
                "payload": spec["payload"],
            }
        return {
            "status": "dry_run",
            "mode": spec["mode"],
            "method": spec["method"],
            "endpoint": spec["endpoint"],
            "content_type": spec["content_type"],
            "output": spec["output"],
            "fields": spec["fields"],
            "files": spec["files"],
        }

    if output_path.exists() and not spec.get("overwrite", False):
        return {
            "status": "skipped_existing",
            "mode": spec["mode"],
            "output": str(output_path),
            "bytes": output_path.stat().st_size,
        }

    if spec["mode"] == "generations":
        body = json.dumps(spec["payload"]).encode("utf-8")
        content_type = "application/json"
    else:
        boundary = f"----openstudio{uuid.uuid4().hex}"
        body = encode_multipart_form(spec["field_tuples"], spec["file_tuples"], boundary)
        content_type = f"multipart/form-data; boundary={boundary}"

    response = http_post(
        spec["endpoint"],
        api_key=api_key,
        body=body,
        content_type=content_type,
        timeout=timeout,
    )
    image_bytes = extract_image_bytes(response)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(image_bytes)

    return {
        "status": "generated",
        "mode": spec["mode"],
        "endpoint": spec["endpoint"],
        "output": str(output_path),
        "bytes": len(image_bytes),
    }


def load_manifest(manifest_path: Path) -> list[dict[str, Any]]:
    """Load jobs from a batch JSON manifest file."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        jobs = data
    elif isinstance(data, dict):
        jobs = data.get("jobs") or data.get("items")
        if not isinstance(jobs, list):
            raise RuntimeError("Manifest object must contain a 'jobs' or 'items' array")
    else:
        raise RuntimeError("Manifest JSON must be an array or an object with 'jobs'")
    for idx, item in enumerate(jobs):
        if not isinstance(item, dict):
            raise RuntimeError(f"Manifest entry #{idx} must be a JSON object")
    return jobs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate or edit images via an OpenAI-compatible API."
    )
    parser.add_argument("--prompt", help="Text prompt for single-image mode.")
    parser.add_argument(
        "--prompt-file",
        type=Path,
        help="Read the prompt text from a UTF-8 file (avoids shell escaping).",
    )
    parser.add_argument("--output", help="Output image file path for single-image mode.")
    parser.add_argument(
        "--size",
        default=DEFAULT_SIZE,
        help=f"Target image size, e.g. 1024x1024, 1536x1024, 1024x1536 (default: {DEFAULT_SIZE}).",
    )
    parser.add_argument(
        "--reference",
        action="append",
        default=[],
        help="Optional reference image path for /v1/images/edits (repeat for multiple references).",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        help="Batch JSON manifest path containing jobs with prompt/output/size/reference.",
    )
    parser.add_argument("--model", help="Override IMAGE_MODEL for this invocation.")
    parser.add_argument("--quality", help="Optional provider quality parameter (e.g. high, standard).")
    parser.add_argument("--background", help="Optional background parameter (e.g. transparent, opaque).")
    parser.add_argument(
        "--response-format",
        help="Optional OpenAI response_format (e.g. b64_json or url).",
    )
    parser.add_argument(
        "--n",
        type=int,
        default=1,
        help="Number of images requested per prompt (default: 1; saves first image).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output files instead of skipping them.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=180,
        help="HTTP request timeout in seconds (default: 180).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print resolved endpoint and request payload without making network calls.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    load_dotenv(Path.cwd())

    base_url = os.environ.get("IMAGE_API_BASE_URL", "").strip()
    api_key = os.environ.get("IMAGE_API_KEY", "").strip()
    default_model = (args.model or os.environ.get("IMAGE_MODEL", "")).strip()

    if args.dry_run:
        base_url = base_url or DEFAULT_BASE_URL
        default_model = default_model or DEFAULT_MODEL
    else:
        missing = []
        if not base_url:
            missing.append("IMAGE_API_BASE_URL")
        if not api_key:
            missing.append("IMAGE_API_KEY")
        if not default_model:
            missing.append("IMAGE_MODEL (or --model)")
        if missing:
            raise RuntimeError(
                "Missing required configuration: "
                + ", ".join(missing)
                + ". Set them in environment variables or .env."
            )

    if args.manifest:
        if args.prompt or args.prompt_file or args.output or args.reference:
            raise RuntimeError("--manifest cannot be combined with single-image flags")
        jobs = load_manifest(args.manifest.resolve())
        for job in jobs:
            if args.overwrite and "overwrite" not in job:
                job["overwrite"] = True
            if args.model and "model" not in job:
                job["model"] = args.model
            if args.quality and "quality" not in job:
                job["quality"] = args.quality
            if args.background and "background" not in job:
                job["background"] = args.background
            if args.response_format and "response_format" not in job:
                job["response_format"] = args.response_format
    else:
        prompt = args.prompt
        if args.prompt_file:
            prompt = args.prompt_file.resolve().read_text(encoding="utf-8").strip()
        if not prompt or not args.output:
            raise RuntimeError(
                "Single-image mode requires --prompt (or --prompt-file) and --output, "
                "or pass --manifest <json>."
            )
        jobs = [
            {
                "prompt": prompt,
                "output": args.output,
                "size": args.size,
                "references": args.reference,
                "model": default_model,
                "quality": args.quality,
                "background": args.background,
                "response_format": args.response_format,
                "n": args.n,
                "overwrite": args.overwrite,
            }
        ]

    results = []
    for job in jobs:
        spec = resolve_job_request(job, base_url=base_url, default_model=default_model)
        results.append(
            execute_job(
                spec,
                api_key=api_key,
                dry_run=args.dry_run,
                timeout=args.timeout,
            )
        )

    output_obj = results[0] if len(results) == 1 and not args.manifest else {"results": results}
    print(json.dumps(output_obj, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
