from pathlib import Path


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"
ENV_PATH = ROOT / ".env"


def load_env(path=ENV_PATH):
    values = {}
    if not path.exists():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def env_flag(values, key, default=False):
    value = values.get(key, "")
    if value == "":
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def configured(values, key):
    return bool(values.get(key, "").strip())


def safe_status(values):
    return {
        "DEEPSEEK_API_KEY": "configured" if configured(values, "DEEPSEEK_API_KEY") else "missing",
        "DASHSCOPE_API_KEY": "configured" if configured(values, "DASHSCOPE_API_KEY") else "missing",
        "DEEPSEEK_MODEL": values.get("DEEPSEEK_MODEL", ""),
        "DASHSCOPE_VISION_MODEL": values.get("DASHSCOPE_VISION_MODEL", ""),
        "DASHSCOPE_IMAGE_MODEL": values.get("DASHSCOPE_IMAGE_MODEL", ""),
        "DASHSCOPE_WORKSPACE_ID": "configured" if configured(values, "DASHSCOPE_WORKSPACE_ID") else "missing",
        "DASHSCOPE_IMAGE_BASE_URL": "configured" if configured(values, "DASHSCOPE_IMAGE_BASE_URL") else "optional",
        "DASHSCOPE_IMAGE_REGION": values.get("DASHSCOPE_IMAGE_REGION", ""),
        "DASHSCOPE_IMAGE_SIZE_DEFAULT": values.get("DASHSCOPE_IMAGE_SIZE_DEFAULT", ""),
        "ENABLE_DEEPSEEK_ANALYSIS": env_flag(values, "ENABLE_DEEPSEEK_ANALYSIS"),
        "ENABLE_VISION_ANALYSIS": env_flag(values, "ENABLE_VISION_ANALYSIS"),
        "ENABLE_IMAGE_GENERATION": env_flag(values, "ENABLE_IMAGE_GENERATION"),
        "ENABLE_AUTO_WRITING": env_flag(values, "ENABLE_AUTO_WRITING"),
    }
