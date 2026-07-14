import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from settings import env_flag, load_env

DEFAULT_PROMPTS_DIR = ROOT / "drafts" / "A005-50plus-skirt" / "imgs" / "prompts"
DEFAULT_OUTPUT_DIR = ROOT / "drafts" / "A005-50plus-skirt" / "imgs"


def parse_frontmatter(text):
    if not text.startswith("---"):
        return {}, text
    match = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n(.*)$", text, re.S)
    if not match:
        return {}, text
    meta_text, body = match.groups()
    meta = {}
    for raw_line in meta_text.splitlines():
        line = raw_line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, body.strip()


def size_for_aspect(aspect, fallback):
    normalized = (aspect or "").strip()
    mapping = {
        "2.35:1": "1792*768",
        "16:9": "1536*864",
        "4:3": "1408*1056",
        "3:4": "1056*1408",
        "1:1": "1280*1280",
    }
    return mapping.get(normalized, fallback or "2K")


def build_base_url(values):
    explicit = values.get("DASHSCOPE_IMAGE_BASE_URL", "").strip().rstrip("/")
    if explicit:
        return explicit

    workspace_id = values.get("DASHSCOPE_WORKSPACE_ID", "").strip()
    region = values.get("DASHSCOPE_IMAGE_REGION", "cn-beijing").strip() or "cn-beijing"
    if not workspace_id:
        raise RuntimeError(
            "DASHSCOPE_WORKSPACE_ID is missing. Fill it in .env or set DASHSCOPE_IMAGE_BASE_URL."
        )
    return f"https://{workspace_id}.{region}.maas.aliyuncs.com/api/v1"


def request_json(method, url, api_key, payload=None, extra_headers=None, timeout=60):
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(url=url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {error.code}: {body}") from error


def create_task(base_url, api_key, model, prompt, size):
    payload = {
        "model": model,
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"text": prompt},
                    ],
                }
            ]
        },
        "parameters": {
            "size": size,
            "n": 1,
            "watermark": False,
        },
    }
    url = f"{base_url}/services/aigc/image-generation/generation"
    response = request_json(
        "POST",
        url,
        api_key,
        payload,
        extra_headers={"X-DashScope-Async": "enable"},
    )
    task_id = response.get("output", {}).get("task_id")
    if not task_id:
        raise RuntimeError(f"No task_id returned: {json.dumps(response, ensure_ascii=False)}")
    return task_id


def wait_for_result(base_url, api_key, task_id, poll_seconds=5, timeout_seconds=600):
    deadline = time.time() + timeout_seconds
    url = f"{base_url}/tasks/{task_id}"
    while time.time() < deadline:
        response = request_json("GET", url, api_key, payload=None)
        output = response.get("output", {})
        status = output.get("task_status", "")
        if status == "SUCCEEDED":
            return response
        if status == "FAILED":
            raise RuntimeError(f"Task failed: {json.dumps(response, ensure_ascii=False)}")
        time.sleep(poll_seconds)
    raise TimeoutError(f"Task timeout: {task_id}")


def extract_image_url(response):
    output = response.get("output", {})
    for choice in output.get("choices", []):
        message = choice.get("message", {})
        for item in message.get("content", []):
            if item.get("type") == "image" and item.get("image"):
                return item["image"]
    for result in output.get("results", []):
        if result.get("url"):
            return result["url"]
    raise RuntimeError(f"No image URL found: {json.dumps(response, ensure_ascii=False)}")


def download_image(image_url, output_path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(image_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        output_path.write_bytes(response.read())


def prompt_items(prompts_dir, output_dir, default_size):
    for prompt_path in sorted(prompts_dir.glob("*.md")):
        text = prompt_path.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(text)
        target = meta.get("target_output", "")
        if target:
            output_path = (prompt_path.parent / target).resolve()
        else:
            output_path = (output_dir / f"{prompt_path.stem}.png").resolve()
        if meta.get("regenerate", "").strip().lower() == "false" or meta.get("role", "") == "keep_existing":
            continue
        yield {
            "prompt_path": prompt_path.resolve(),
            "output_path": output_path,
            "aspect": meta.get("aspect", ""),
            "size": size_for_aspect(meta.get("aspect", ""), default_size),
            "prompt": body,
        }


def main():
    parser = argparse.ArgumentParser(description="Generate article images with DashScope Wan2.7.")
    parser.add_argument("--prompts-dir", default=str(DEFAULT_PROMPTS_DIR))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--dry-run", action="store_true", help="Print planned tasks without API calls.")
    parser.add_argument("--yes", action="store_true", help="Required for real API calls.")
    parser.add_argument("--limit", type=int, default=0, help="Generate only the first N prompt files.")
    parser.add_argument("--skip-existing", action="store_true", help="Skip prompts whose output file exists.")
    args = parser.parse_args()

    prompts_dir = Path(args.prompts_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    values = load_env()

    model = values.get("DASHSCOPE_IMAGE_MODEL", "wan2.7-image-pro").strip()
    api_key = values.get("DASHSCOPE_API_KEY", "").strip()
    default_size = values.get("DASHSCOPE_IMAGE_SIZE_DEFAULT", "2K").strip()

    items = list(prompt_items(prompts_dir, output_dir, default_size))
    if args.skip_existing:
        items = [item for item in items if not item["output_path"].exists()]
    if args.limit:
        items = items[: args.limit]

    safe_plan = [
        {
            "prompt_file": str(item["prompt_path"]),
            "output_file": str(item["output_path"]),
            "aspect": item["aspect"],
            "size": item["size"],
        }
        for item in items
    ]

    if args.dry_run:
        print(json.dumps({
            "mode": "dry_run",
            "model": model,
            "api_key": "configured" if api_key else "missing",
            "workspace": "configured" if values.get("DASHSCOPE_WORKSPACE_ID", "").strip() else "missing",
            "image_base_url": "configured" if values.get("DASHSCOPE_IMAGE_BASE_URL", "").strip() else "auto",
            "enable_image_generation": env_flag(values, "ENABLE_IMAGE_GENERATION"),
            "tasks": safe_plan,
        }, ensure_ascii=False, indent=2))
        return

    if not args.yes:
        raise SystemExit("Refusing to call paid API without --yes.")
    if not env_flag(values, "ENABLE_IMAGE_GENERATION"):
        raise SystemExit("ENABLE_IMAGE_GENERATION is false. Set it to true after configuration check.")
    if not api_key:
        raise SystemExit("DASHSCOPE_API_KEY is missing.")

    base_url = build_base_url(values)
    results = []
    for item in items:
        print(f"Creating task: {item['prompt_path'].name} size={item['size']}")
        task_id = create_task(base_url, api_key, model, item["prompt"], item["size"])
        response = wait_for_result(base_url, api_key, task_id)
        image_url = extract_image_url(response)
        download_image(image_url, item["output_path"])
        results.append({
            "prompt_file": str(item["prompt_path"]),
            "output_file": str(item["output_path"]),
            "task_id": task_id,
        })
        print(f"Saved: {item['output_path']}")

    print(json.dumps({"generated": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
