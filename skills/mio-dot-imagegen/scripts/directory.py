"""Resolve one destination per host project, keeping legacy global settings."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile


def absolute(value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        raise ValueError("请使用绝对路径或 ~/ 开头的目录")
    return path.resolve()


def save(config, data):
    config.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=config.parent, mode="w", encoding="utf-8",
                                     delete=False) as stream:
        json.dump(data, stream, ensure_ascii=False)
    temporary = Path(stream.name)
    try:
        os.replace(temporary, config)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["show", "reset", "set", "new", "route", "enable", "disable", "inherit"])
    parser.add_argument("path", nargs="?")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--project", type=absolute)
    scope.add_argument("--global", dest="global_scope", action="store_true")
    parser.add_argument("--rule", help="已核实的项目存储规则所指定的本地目录")
    args = parser.parse_args()
    root = args.project
    base = Path.home() / ".codex"
    if root and not root.is_dir():
        parser.error("项目根目录不可用")
    if args.action in ("route", "enable", "disable", "inherit"):
        if not root and not args.global_scope:
            parser.error("需明确宿主范围")
        if args.path or args.rule:
            parser.error("生图开关不接受目录参数")
        folder = base / "dot-imagegen-modes"
        key = hashlib.sha256(str(root).encode()).hexdigest() if root else "global"
        target = folder / key
        shared = folder / "global"
        if folder.is_symlink() or target.is_symlink() or shared.is_symlink():
            parser.error("开关配置不能是链接")
        if args.action == "inherit":
            target.unlink(missing_ok=True)
        elif args.action != "route":
            save(target, args.action == "enable")
        for source in (target, shared):
            if source.exists():
                enabled = json.loads(source.read_text())
                if not isinstance(enabled, bool):
                    parser.error("生图开关配置无效")
                print("dot-imagegen" if enabled else "default")
                return
        # Optional interoperability with the dispatch mode's persisted settings.
        # With no settings, standalone installation defaults to the usual image entry.
        dispatch = base / "dot-mode"
        if dispatch.is_symlink():
            parser.error("调度开关目录不能是链接")
        enabled = False
        for source in (dispatch / key, dispatch / "global"):
            if source.is_symlink():
                parser.error("调度开关配置不能是链接")
            if source.exists():
                value = source.read_text().strip()
                if value not in ("on", "off"):
                    parser.error("调度开关配置无效")
                enabled = value == "on"
                break
        print("dot-imagegen" if enabled else "default")
        return
    if args.rule and not root:
        parser.error("项目规范需要 --project")
    if (args.action == "set" and not args.path) or (args.path and args.action not in ("set", "new")):
        parser.error("set 必须指定目录，new 可选目录")
    config = base / "dot-imagegen.json"
    if root:
        key = hashlib.sha256(str(root).encode()).hexdigest()
        config = base / "dot-imagegen-projects" / (key + ".json")
    if config.is_symlink() or config.parent.is_symlink():
        parser.error("配置路径不能是链接")
    if args.action == "reset":
        config.unlink(missing_ok=True)
    if args.path:
        path = absolute(args.path)
        if not path.parent.is_dir():
            parser.error("请检查父目录或挂载状态")
        path.mkdir(exist_ok=True)
        if args.action == "set":
            with tempfile.TemporaryDirectory(dir=path):
                pass
            save(config, {"directory": str(path)})
            path = absolute(json.loads(config.read_text())["directory"])
    elif config.exists():
        path = absolute(json.loads(config.read_text())["directory"])
    else:
        if root:
            path = (root / (args.rule or "assets/dot-images")).resolve()
            if not path.is_relative_to(root):
                parser.error("项目外存储请核实授权后使用明确路径或项目专用导入入口")
        else:
            path = Path.home() / "Downloads" / "Dot-Images"
        if args.action == "new":
            path.mkdir(parents=True, exist_ok=True)
    if args.action == "new":
        path = tempfile.mkdtemp(prefix="Dot-Images-", dir=path)
    print(path)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as error:
        raise SystemExit(str(error))
