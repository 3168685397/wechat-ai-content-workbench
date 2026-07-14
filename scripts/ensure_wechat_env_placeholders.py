from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"

REQUIRED_KEYS = {
    "WECHAT_APPID": "",
    "WECHAT_APPSECRET": "",
    "WECHAT_API_BASE": "https://api.weixin.qq.com",
    "WECHAT_DRAFT_ONLY": "true",
}


def main():
    if not ENV_PATH.exists():
        ENV_PATH.write_text("", encoding="utf-8")

    text = ENV_PATH.read_text(encoding="utf-8")
    existing_keys = set()
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        existing_keys.add(line.split("=", 1)[0].strip())

    additions = []
    for key, value in REQUIRED_KEYS.items():
        if key not in existing_keys:
            additions.append(f"{key}={value}")

    if additions:
        suffix = "\n\n# 微信公众号 API：只用于写入草稿箱，不自动发布/群发\n" + "\n".join(additions) + "\n"
        ENV_PATH.write_text(text.rstrip() + suffix, encoding="utf-8")

    print("wechat env placeholders ready")
    for key in REQUIRED_KEYS:
        print(f"{key}: {'present' if key in existing_keys else 'added'}")


if __name__ == "__main__":
    main()
