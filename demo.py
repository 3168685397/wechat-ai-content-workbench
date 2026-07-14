import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DEMO_TIMESTAMP = "2026-07-14T08:00:00"


def run(command, extra_env=None):
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(
        [sys.executable, *command],
        cwd=ROOT,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"Command failed: python {' '.join(command)}\n"
            f"STDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
        )
    return completed.stdout.strip()


def main():
    parser = argparse.ArgumentParser(description="Run the portfolio demo workflow.")
    parser.add_argument("--quiet", action="store_true", help="Only print the final JSON summary.")
    args = parser.parse_args()

    outputs = {
        "layout": run(["layout_refiner_v1.py"], {"WORKBENCH_FIXED_TIME": DEMO_TIMESTAMP}),
        "assets": run(["scripts/generate_portfolio_assets.py"]),
    }

    record = json.loads((ROOT / "data" / "latest_daily_article.json").read_text(encoding="utf-8"))
    summary = {
        "status": "demo_ready",
        "article_id": record.get("article_id"),
        "stage": record.get("stage"),
        "preview": record.get("files", {}).get("article_layout_preview"),
        "refined_article": record.get("files", {}).get("article_refined"),
        "visual_plan": record.get("files", {}).get("visual_teaching_plan"),
        "assets": [
            "docs/assets/workflow.svg",
            "docs/assets/demo-preview.svg",
            "docs/assets/quality-loop.svg",
        ],
    }

    if not args.quiet:
        print("Demo workflow completed.")
        print("Open the preview HTML to inspect the refined article layout.")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
