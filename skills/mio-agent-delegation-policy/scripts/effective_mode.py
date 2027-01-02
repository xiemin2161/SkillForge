"""Read the current delegation mode without changing any preference."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from temporary import apply


def effective(root, project, thread, *, no_project=False, clock=None):
    if no_project != (project is None):
        raise ValueError("必须明确宿主项目或无项目")
    if project is not None:
        if not project.is_absolute() or not project.is_dir():
            raise ValueError("必须提供真实项目根目录")
        project = project.resolve()
    folder = root / "temporary-delegation"
    if folder.exists() or folder.is_symlink():
        options = {} if clock is None else {"clock": clock}
        temporary = apply("status", root, project, thread, no_project=no_project, **options)
        if temporary["active"]:
            return {"mode": "parallel", "source": "temporary-" + temporary["scope"], "preset": 4}
    folder = root / "dot-mode"
    if folder.is_symlink():
        raise ValueError("Dot 配置目录不可为链接")
    key = hashlib.sha256(str(project).encode()).hexdigest() if project else "global"
    for name in dict.fromkeys((key, "global")):
        path = folder / name
        if path.is_symlink():
            raise ValueError("Dot 配置不可为链接")
        try:
            value = path.read_text().strip()
        except FileNotFoundError:
            continue
        if value not in ("on", "off"):
            raise ValueError("Dot 配置无效")
        if value == "on":
            return {"mode": "dot", "source": "global-dot" if name == "global" else "project-dot"}
        break
    path = root / "agent-delegation-policy.json"
    if path.is_symlink():
        raise ValueError("基础调度配置不可为链接")
    try:
        mode = json.loads(path.read_text()).get("dispatch_mode", "on-demand")
    except FileNotFoundError:
        mode = "on-demand"
    if mode not in ("on-demand", "parallel", "delegate-all"):
        raise ValueError("基础调度模式无效")
    return {"mode": mode, "source": "base"}


def main():
    parser = argparse.ArgumentParser()
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--project", type=Path)
    scope.add_argument("--no-project", action="store_true")
    args = parser.parse_args()
    try:
        root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        print(json.dumps(effective(root, args.project, os.environ.get("CODEX_THREAD_ID", ""),
                                   no_project=args.no_project)))
    except (OSError, ValueError, TypeError, AttributeError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
