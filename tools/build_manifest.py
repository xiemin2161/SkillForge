#!/usr/bin/env python3
"""Build or verify the independent SkillForge release index."""

import argparse
import json
from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
HELPER = runpy.run_path(str(ROOT / "skills/skillforge-update/scripts/update.py"))
UpdateError = HELPER["UpdateError"]
manifest_path = ROOT / "manifest.json"


def build_manifest(previous):
    skills = {}
    for path in sorted((ROOT / "skills").iterdir()):
        HELPER["valid_name"](path.name)
        files = HELPER["scan_files"](path)
        version = HELPER["metadata_version"]((path / "SKILL.md").read_bytes(), path.name)
        old = previous["skills"].get(path.name)
        versions = dict(old["versions"]) if old else {}
        legacy = old["legacy"] if old else []
        if old and HELPER["version_key"](version) < HELPER["version_key"](old["version"]):
            raise UpdateError(f"{path.name} 禁止降低已发布版本")
        if version in versions and versions[version] != files:
            raise UpdateError(f"{path.name} {version} 文件已变化，请提升该技能版本")
        versions[version] = files
        skills[path.name] = {"version": version, "versions": versions, "legacy": legacy}
    removed = set(previous["skills"]) - set(skills)
    if removed:
        raise UpdateError(f"已有发布技能目录缺失：{', '.join(sorted(removed))}")
    return HELPER["validate_manifest"]({"schema": 1, "skills": skills})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="比较清单，禁止写入")
    args = parser.parse_args()
    try:
        previous = (
            HELPER["validate_manifest"](HELPER["parse_json"](manifest_path.read_bytes()))
            if manifest_path.exists() else {"schema": 1, "skills": {}}
        )
        expected = build_manifest(previous)
        data = json.dumps(expected, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        if args.check:
            if not manifest_path.exists() or data != manifest_path.read_text(encoding="utf-8"):
                raise UpdateError("版本清单需要重建")
        else:
            manifest_path.write_text(data, encoding="utf-8")
        print("版本清单校验通过" if args.check else "版本清单已生成")
        return 0
    except (UpdateError, OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
