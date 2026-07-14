import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv"}
TEXT_EXTS = {
    ".py",
    ".js",
    ".mjs",
    ".json",
    ".md",
    ".txt",
    ".csv",
    ".yaml",
    ".yml",
    ".example",
    ".gitignore",
}

PATTERNS = [
    ("OpenAI-like secret", re.compile(r"sk-[A-Za-z0-9_-]{20,}")),
    ("GitHub token", re.compile(r"gho_[A-Za-z0-9_]{20,}")),
    ("Local Windows user path", re.compile(r"C:\\Users\\[^\\]+", re.IGNORECASE)),
    ("Serialized access token", re.compile(r'"access_token"\s*:\s*"[^"]{8,}"')),
    ("Serialized media id", re.compile(r'"(?:media_id|draft_media_id|cover_media_id)"\s*:\s*"[^"]{8,}"')),
    ("Filled API key assignment", re.compile(r"^(?:DEEPSEEK_API_KEY|DASHSCOPE_API_KEY|WECHAT_APPSECRET)[ \t]*=[ \t]*[^ \t\r\n]+", re.MULTILINE)),
]


def is_text_file(path):
    if path.name in {".env.example", ".gitignore", "LICENSE"}:
        return True
    return path.suffix.lower() in TEXT_EXTS


def iter_files():
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if is_text_file(path):
            yield path


def main():
    findings = []
    for path in iter_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for label, pattern in PATTERNS:
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(f"{label}: {path.relative_to(ROOT)}:{line}")

    if findings:
        print("Public safety scan failed:")
        for item in findings:
            print(f"- {item}")
        raise SystemExit(1)
    print("Public safety scan passed.")


if __name__ == "__main__":
    main()
