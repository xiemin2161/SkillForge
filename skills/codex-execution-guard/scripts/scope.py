"""Resolve project boundaries without opening files inside unrelated projects."""
import argparse
import json
import os
from pathlib import Path


def registry(home, warnings):
    state = home / ".codex-global-state.json"
    config = home / "config.toml"
    if state.exists():
        try:
            data = json.loads(state.read_text(encoding="utf-8"))
            for project in data.get("local-projects", {}).values():
                paths = project["rootPaths"]
                if not isinstance(paths, list):
                    raise ValueError
                yield from paths
            yield from data.get("electron-saved-workspace-roots", [])
        except (AttributeError, KeyError, OSError, TypeError, ValueError):
            warnings.append("桌面项目列表不完整")
    if config.exists():
        try:
            import tomllib
            yield from tomllib.loads(config.read_text(encoding="utf-8")).get("projects", {}).keys()
        except (ImportError, AttributeError, OSError, ValueError):
            warnings.append("无法解析 config.toml，请用 Python 3.11+ 或补充宿主项目列表")


def resolve_scope(home, cwd, roots, projectless):
    warnings = []
    explicit = bool(roots) and not projectless
    sources = list(roots)
    if not explicit:
        sources.extend(registry(home, warnings))
    valid = set()
    for raw in sources:
        try:
            if not isinstance(raw, str) or not Path(raw).is_absolute():
                raise ValueError
            path = Path(raw).resolve(strict=True)
            if not path.is_dir() or path in (Path(path.anchor), Path.home(), home.resolve()):
                raise ValueError
            valid.add(path)
        except (OSError, RuntimeError, ValueError):
            if projectless or explicit:
                warnings.append(f"目录不可用或范围过宽，已跳过 {raw}")
    if projectless:
        mode = "all"
    elif explicit:
        mode = "current"
    else:
        mode = "unknown"
        for parent in (cwd, *cwd.parents):
            if parent in valid or (parent / ".git").exists():
                valid = {parent}
                mode = "current"
                break
        if mode == "unknown":
            valid.clear()
            warnings.append("无法判断对话归属，请核对宿主项目上下文")
    if not valid:
        warnings.append("没有可核实的项目根目录")
    return dict(mode=mode, roots=sorted(map(str, valid)), warnings=warnings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", action="append", default=[])
    parser.add_argument("--projectless", action="store_true")
    args = parser.parse_args()
    home = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
    print(json.dumps(resolve_scope(home, Path.cwd(), args.root, args.projectless),
                     ensure_ascii=False))
