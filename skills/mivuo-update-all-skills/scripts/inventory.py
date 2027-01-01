#!/usr/bin/env python3
"""只读发现技能入口，保留逻辑位置、真实路径和嵌套关系。"""
import argparse
import json
import os
from pathlib import Path
import re
from collections import Counter

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".pytest_cache"}


def configured_roots():
    home = Path.home()
    codex = Path(os.environ.get("CODEX_HOME") or home / ".codex").expanduser()
    return [
        ("active", codex / "skills"),
        ("active", home / ".agents" / "skills"),
        ("archived", codex / "local-capabilities" / "codex-skills"),
        ("archived", codex / "local-capabilities" / "dot-agents-skills"),
        ("plugin-cache", codex / "plugins" / "cache"),
        ("manager-library", home / ".config" / "magpie" / "library" / "skills"),
    ]


def metadata(entry):
    # 只读取头部名称及版本，不打印描述、正文或运行技能。
    info = {"name": entry.parent.name, "version": None}
    with entry.open(encoding="utf-8", errors="replace") as source:
        if source.readline().strip() != "---":
            return info
        in_metadata = False
        metadata_indent = None
        for line in source:
            if line.strip() == "---":
                break
            if line and not line[0].isspace():
                in_metadata = bool(re.match(r"^metadata:\s*$", line))
                metadata_indent = None
                match = re.match(r"^(name|version):\s*(.*?)\s*$", line)
                if match and match[2]:
                    info[match[1]] = match[2].strip("'\"")
                continue
            if in_metadata and line.strip():
                indent = len(line) - len(line.lstrip())
                if metadata_indent is None:
                    metadata_indent = indent
                match = re.match(r"^\s+version:\s*(.*?)\s*$", line)
                if indent == metadata_indent and match and match[1] and not info["version"]:
                    info["version"] = match[1].strip("'\"")
    return info


def inventory(roots):
    entries, problems, skipped_links = {}, [], []
    visited_roots = []

    def add(directory, kind, root):
        kind = "system" if kind == "active" and ".system" in directory.relative_to(root).parts else kind
        source = directory / "SKILL.md"
        try:
            physical = source.resolve(strict=True)
            if not physical.is_file():
                return
            # 去重只按真实路径，不把同名不同副本当成一项。
            key = str(physical)
            if key not in entries:
                entries[key] = {"physical_path": key, **metadata(physical), "locations": []}
            owner = None
            for parent in directory.parents:
                if parent == root or not parent.is_relative_to(root):
                    break
                if (parent / "SKILL.md").is_file():
                    owner = str(parent)
            location = {
                "path": str(directory), "root": str(root), "kind": kind,
                "link": os.readlink(directory) if directory.is_symlink() else None,
                "entry_link": os.readlink(source) if source.is_symlink() else None,
                "parent_skill": owner,
            }
            if location not in entries[key]["locations"]:
                entries[key]["locations"].append(location)
        except (OSError, RuntimeError) as exc:
            problems.append({"path": str(source), "error": str(exc)})

    for kind, root in roots:
        root = Path(root).expanduser().absolute()
        visited_roots.append({"kind": kind, "path": str(root), "exists": root.is_dir()})
        if not root.is_dir():
            continue

        def walk_error(exc):
            problems.append({"path": str(root), "error": str(exc)})

        for current, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
            directory = Path(current)
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            if "SKILL.md" in files:
                add(directory, kind, root)
            for name in list(dirs):
                child = directory / name
                if child.is_symlink():
                    # 发现入口但不递归穿过未知软链；其实际管理根单独清点。
                    has_entry = (child / "SKILL.md").is_file()
                    if has_entry:
                        add(child, kind, root)
                    try:
                        target = str(child.resolve(strict=True))
                        skipped_links.append({
                            "path": str(child), "target": target,
                            "entry_discovered": has_entry, "reason": "linked subtree not traversed",
                        })
                    except (OSError, RuntimeError) as exc:
                        problems.append({"path": str(child), "error": str(exc)})
                    dirs.remove(name)
            for name in files:
                candidate = directory / name
                if candidate.is_symlink() and not candidate.exists():
                    problems.append({"path": str(candidate), "error": "broken symlink"})

    records = sorted(entries.values(), key=lambda item: item["physical_path"])
    locations = [location for item in records for location in item["locations"]]
    return {
        "roots": visited_roots,
        "summary": {
            "physical_entries": len(records),
            "logical_entries": len(locations),
            "logical_by_kind": dict(sorted(Counter(loc["kind"] for loc in locations).items())),
            "nested_locations": sum(loc["parent_skill"] is not None for loc in locations),
            "aliased_entries": sum(len(item["locations"]) > 1 for item in records),
        },
        "problems": problems,
        "skipped_links": skipped_links,
        "entries": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", action="append", metavar="KIND=PATH",
                        help="额外扫描经核实的技能根；可重复指定")
    args = parser.parse_args()
    roots = configured_roots()
    for item in args.root or []:
        kind, equal, path = item.partition("=")
        if not equal or not kind or not path:
            parser.error("--root 格式必须为 KIND=PATH")
        roots.append((kind, Path(path)))
    print(json.dumps(inventory(roots), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
