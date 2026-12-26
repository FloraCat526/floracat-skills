"""非秘密的本机参数与可分发的技能分开存放。"""
import json
import os
from pathlib import Path

CONFIG = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser() / "floracat-news-vertical.json"
_LOCAL = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.is_file() else {}


def setting(key, default=""):
    value = os.environ.get(key, _LOCAL.get(key, default))
    if not isinstance(value, str):
        raise ValueError(f"请将 {key} 配置成字符串。")
    return value.strip()


ASR_HOME = Path(setting("FLORA_ASR_HOME", "~/.cache/floracat-news-vertical")).expanduser()
VOICE_NAME = setting("FLORA_VOICE_NAME")
