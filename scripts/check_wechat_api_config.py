import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settings import load_env


def configured(value):
    return bool((value or "").strip())


def main():
    values = load_env()
    required = ["WECHAT_APPID", "WECHAT_APPSECRET"]
    optional = {
        "WECHAT_API_BASE": values.get("WECHAT_API_BASE", "https://api.weixin.qq.com"),
        "WECHAT_DRAFT_ONLY": values.get("WECHAT_DRAFT_ONLY", "true"),
    }

    print("WeChat API config status")
    for key in required:
        print(f"- {key}: {'configured' if configured(values.get(key, '')) else 'missing'}")
    for key, value in optional.items():
        shown = value if key != "WECHAT_APPSECRET" else "configured"
        print(f"- {key}: {shown}")

    if not all(configured(values.get(key, "")) for key in required):
        raise SystemExit("Missing WECHAT_APPID or WECHAT_APPSECRET in .env")
    if optional["WECHAT_DRAFT_ONLY"].lower() not in {"1", "true", "yes", "on"}:
        raise SystemExit("WECHAT_DRAFT_ONLY must be true. This workflow only writes drafts.")

    print("OK: draft-only API config is ready.")


if __name__ == "__main__":
    main()
