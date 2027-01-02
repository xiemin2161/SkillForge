"""Scoped Dot dispatch overlay. The underlying policy stays intact."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["status", "enable", "disable", "inherit"])
scope = parser.add_mutually_exclusive_group(required=True)
scope.add_argument("--project", type=Path)
scope.add_argument("--global", dest="global_scope", action="store_true")
args = parser.parse_args()
root = Path.home() / ".codex" / "dot-mode"
if root.is_symlink():
    parser.error("拒绝链接配置目录")
global_file = root / "global"
target = global_file
if args.project:
    project = args.project.resolve(strict=True)
    if not project.is_dir():
        parser.error("项目根必须是目录")
    target = root / hashlib.sha256(str(project).encode()).hexdigest()


def read(path):
    if path.is_symlink():
        parser.error("拒绝链接配置文件")
    try:
        value = path.read_text().strip()
    except FileNotFoundError:
        return None
    if value not in ("on", "off"):
        parser.error("Dot 配置异常")
    return value


read(target)
if args.action == "inherit" or (args.global_scope and args.action == "disable"):
    target.unlink(missing_ok=True)
elif args.action in ("enable", "disable"):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=root, mode="w", delete=False) as f:
        f.write("on" if args.action == "enable" else "off")
    Path(f.name).replace(target)
local = read(target) if args.project else None
default = read(global_file)
print(json.dumps(dict(enabled=(local or default) == "on", project_override=local,
                      global_enabled=default == "on")))
