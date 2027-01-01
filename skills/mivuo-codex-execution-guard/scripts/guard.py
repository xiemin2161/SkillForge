"""Local settings and read-only resource snapshot. Python 3.10+."""
import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

LEVELS = {"1": "light", "2": "balanced", "3": "strict"}


def settings(path, level=None):
    if path.is_symlink():
        raise ValueError("拒绝使用符号链接配置")
    data = {"version": 1, "level": None}
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if (not isinstance(data, dict) or data.get("version") != 1
                or data.get("level") not in LEVELS.values()):
            raise ValueError("配置无效或版本不兼容，保留原文件")
    if level is not None:
        data["level"] = LEVELS[level]
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            staged = Path(tmp) / "settings.json"
            staged.write_text(json.dumps(data) + "\n", encoding="utf-8")
            staged.chmod(0o600)
            staged.replace(path)
        return settings(path)
    return data


def snapshot():
    return {"free_disk_bytes": shutil.disk_usage(".").free,
            "cpu_count": os.cpu_count(),
            "load_1m": os.getloadavg()[0] if hasattr(os, "getloadavg") else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["show", "set", "snapshot"])
    parser.add_argument("level", nargs="?", choices=LEVELS)
    args = parser.parse_args()
    if (args.action == "set") != (args.level is not None):
        parser.error("仅 set 须指定档位 1、2 或 3")
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    try:
        print(json.dumps(snapshot() if args.action == "snapshot" else
                         settings(home / "codex-execution-guard.json", args.level)))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
