#!/usr/bin/env python3
"""Check and update installed SkillForge skills using Python's standard library."""

import argparse
import errno
import hashlib
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import sys
import tempfile
from datetime import datetime, timezone
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

REPOSITORY = "xiemin2161/SkillForge"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
DIGEST = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"[0-9a-f]{40}")
PART = re.compile(r"[A-Za-z0-9._-]+")
DEVICE = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", re.I)
MAX_DOWNLOAD = 20 * 1024 * 1024
RETRY_DELAYS = (1, 2, 4)
RETRY_HTTP_STATUS = {429, 502, 503, 504}
RETRY_ERRNO = {
    errno.EAGAIN, errno.EINTR, errno.ECONNABORTED, errno.ECONNREFUSED,
    errno.ECONNRESET, errno.ETIMEDOUT, errno.EPIPE, errno.ENETUNREACH,
    errno.EHOSTUNREACH, socket.EAI_AGAIN,
}


class UpdateError(Exception):
    pass


def version_key(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise UpdateError(f"无效的稳定语义版本号 {value!r}")
    return tuple(int(part) for part in value.split("."))


def valid_name(name):
    if not isinstance(name, str) or not NAME.fullmatch(name) or DEVICE.fullmatch(name):
        raise UpdateError(f"无效技能名称 {name!r}")


def valid_path(value):
    if not isinstance(value, str):
        raise UpdateError("无效文件路径")
    for part in value.split("/"):
        if (not PART.fullmatch(part) or part in (".", "..") or part.endswith(".")
                or part.lower() == ".git" or DEVICE.fullmatch(part)):
            raise UpdateError(f"不安全或不可移植的文件路径 {value!r}")


def validate_files(files):
    if not isinstance(files, dict) or "SKILL.md" not in files:
        raise UpdateError("文件清单缺失 SKILL.md")
    paths = {}
    for path, record in files.items():
        valid_path(path)
        if (not isinstance(record, dict) or set(record) != {"sha256", "executable"}
                or not isinstance(record["sha256"], str) or not DIGEST.fullmatch(record["sha256"])
                or type(record["executable"]) is not bool):
            raise UpdateError(f"无效文件校验信息 {path}")
        parts = path.split("/")
        for index in range(1, len(parts) + 1):
            prefix = "/".join(parts[:index])
            entry = (prefix, index == len(parts))
            if prefix.lower() in paths and paths[prefix.lower()] != entry:
                raise UpdateError(f"文件路径冲突 {path}")
            paths[prefix.lower()] = entry


def validate_manifest(data):
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("skills"), dict):
        raise UpdateError("无法识别版本清单")
    for name, skill in data["skills"].items():
        valid_name(name)
        if not isinstance(skill, dict) or set(skill) != {"version", "versions", "legacy"}:
            raise UpdateError(f"无效技能记录 {name}")
        current = version_key(skill["version"])
        versions = skill["versions"]
        if not isinstance(versions, dict) or skill["version"] not in versions:
            raise UpdateError(f"缺失当前版本 {name}")
        for version, files in versions.items():
            if version_key(version) > current:
                raise UpdateError(f"历史版本高于当前版本 {name}")
            validate_files(files)
        if not isinstance(skill["legacy"], list):
            raise UpdateError(f"无效旧安装记录 {name}")
        for files in skill["legacy"]:
            validate_files(files)
    return data


def parse_json(data):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise UpdateError(f"JSON 重复键 {key}")
            result[key] = value
        return result

    return json.loads(data, object_pairs_hook=unique_keys)


def metadata_version(data, name):
    lines = data.decode("utf-8").splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise UpdateError("SKILL.md 缺少 frontmatter")
    header = lines[1:lines.index("---", 1)]
    names = [line.removeprefix("name:").strip() for line in header if line.startswith("name:")]
    if names != [name]:
        raise UpdateError("SKILL.md 名称不一致")
    versions = []
    in_metadata = False
    for line in header:
        if line and not line[0].isspace():
            in_metadata = line == "metadata:"
        if in_metadata and line.startswith("  version:"):
            versions.append(line.removeprefix("  version:").strip().strip('"\''))
    if len(versions) != 1:
        raise UpdateError("SKILL.md 缺少唯一 metadata.version")
    version_key(versions[0])
    return versions[0]


def scan_files(root):
    """Read only real files; any untracked file, empty directory or link prevents replacement."""
    if root.is_symlink() or not root.is_dir():
        raise UpdateError(f"技能路径不是普通目录 {root.name}")
    result = {}

    def walk(directory):
        entries = sorted(directory.iterdir())
        if not entries:
            raise UpdateError(f"存在空目录 {directory.relative_to(root)}")
        for path in entries:
            relative = path.relative_to(root).as_posix()
            valid_path(relative)
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                walk(path)
            elif stat.S_ISREG(info.st_mode):
                with path.open("rb") as handle:
                    digest = hashlib.file_digest(handle, "sha256").hexdigest() if hasattr(
                        hashlib, "file_digest") else hashlib.sha256(handle.read()).hexdigest()
                result[relative] = {
                    "sha256": digest,
                    "executable": bool(info.st_mode & stat.S_IXUSR) if os.name != "nt" else False,
                }
            else:
                raise UpdateError(f"存在软链接或非常规文件 {relative}")

    walk(root)
    validate_files(result)
    return result


def same_files(actual, expected):
    if os.name != "nt":
        return actual == expected
    return {p: r["sha256"] for p, r in actual.items()} == {p: r["sha256"] for p, r in expected.items()}


def fetch(url):
    # GET requests do not modify remote state. Retry only recoverable transport errors.
    for delay in (*RETRY_DELAYS, None):
        try:
            with urlopen(Request(url, headers={"User-Agent": "SkillForge-updater"}), timeout=30) as response:
                if response.geturl() != url:
                    raise UpdateError("GitHub 地址发生重定向")
                data = response.read(MAX_DOWNLOAD + 1)
            if len(data) > MAX_DOWNLOAD:
                raise UpdateError("下载超过文件大小限制")
            return data
        except HTTPError as error:
            retry_after = error.headers.get("Retry-After") if error.headers else None
            error.close()
            if delay is None or error.code not in RETRY_HTTP_STATUS:
                raise
            if retry_after and retry_after.isdecimal():
                if int(retry_after) > 10:
                    raise UpdateError(f"GitHub 要求等待 {retry_after} 秒，请稍后再检查") from error
                delay = max(delay, int(retry_after))
        except (URLError, OSError, IncompleteRead) as error:
            reason = error.reason if isinstance(error, URLError) else error
            transient = isinstance(reason, (TimeoutError, ConnectionError, IncompleteRead)) or (
                isinstance(reason, OSError) and reason.errno in RETRY_ERRNO
            )
            if delay is None or not transient:
                raise UpdateError(f"GitHub 下载失败：{reason}") from error
        sleep(delay)


class GitHubSource:
    def __init__(self):
        data = parse_json(fetch(f"https://api.github.com/repos/{REPOSITORY}/commits/main"))
        self.revision = data.get("sha")
        if not isinstance(self.revision, str) or not COMMIT.fullmatch(self.revision):
            raise UpdateError("无法确定 GitHub main 的 commit")

    def read(self, relative):
        valid_path(relative)
        return fetch(f"https://raw.githubusercontent.com/{REPOSITORY}/{self.revision}/{relative}")


def installed_status(root, name, skill):
    path = root / name
    if not path.exists() and not path.is_symlink():
        return "absent", None, None
    try:
        files = scan_files(path)
        for version, expected in skill["versions"].items():
            if same_files(files, expected):
                status = "current" if version == skill["version"] else "available"
                return status, version, files
        for expected in skill["legacy"]:
            if same_files(files, expected):
                return "available", "legacy", files
        try:
            version = metadata_version((path / "SKILL.md").read_bytes(), name)
        except (UpdateError, UnicodeError):
            version = "未知"
        if version != "未知" and version_key(version) > version_key(skill["version"]):
            return "newer", version, files
        return "conflict", version, files
    except (OSError, UpdateError) as error:
        return "conflict", str(error), None


def stage_files(source, name, skill, stage):
    files = skill["versions"][skill["version"]]
    stage.mkdir()
    for relative, record in files.items():
        data = source.read(f"skills/{name}/{relative}")
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise UpdateError(f"下载文件校验失败 {relative}")
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o755 if record["executable"] else 0o644)
    if not same_files(scan_files(stage), files):
        raise UpdateError("暂存文件清单校验失败")
    if metadata_version((stage / "SKILL.md").read_bytes(), name) != skill["version"]:
        raise UpdateError("下载版本与清单不一致")


def checked_root(value):
    root = Path(value).expanduser().absolute()
    if root.is_symlink() or not root.is_dir():
        raise UpdateError("技能根目录必须是已存在的普通目录")
    return root.resolve()


def backup_base(root):
    base = root.parent / "skillforge-backups"
    base.mkdir(mode=0o700, exist_ok=True)
    if base.is_symlink() or not base.is_dir():
        raise UpdateError("备份位置不是普通目录")
    return base


class UpdateLock:
    def __init__(self, base):
        self.path = base / ".update-lock"

    def __enter__(self):
        try:
            self.path.mkdir(mode=0o700)
        except FileExistsError as error:
            raise UpdateError(f"发现更新锁 {self.path}，先确认没有其他更新进程") from error

    def __exit__(self, *_):
        self.path.rmdir()


def replace_skill(root, name, stage, before, after, base, old_version, new_version):
    """Move the complete original directory aside, then move a verified staging directory in."""
    destination = root / name
    if not same_files(scan_files(destination), before):
        raise UpdateError("本机安装在下载期间发生变化，已保留")
    backup = base / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{name}-{uuid4().hex}"
    backup.mkdir(mode=0o700)
    record = {
        "skills_dir": str(root), "name": name, "before": before, "after": after,
        "old_version": old_version, "new_version": new_version,
    }
    (backup / "record.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    original = backup / "original"
    destination.rename(original)
    try:
        if not same_files(scan_files(original), before):
            raise UpdateError("移动后发现本机内容已变化")
        if destination.exists() or destination.is_symlink():
            raise UpdateError("安装目标被其他操作重新创建")
        stage.rename(destination)
        if not same_files(scan_files(destination), after):
            raise UpdateError("安装后校验失败")
    except BaseException:
        # Preserve any failed replacement outside the scanned skill directory.
        if not stage.exists() and (destination.exists() or destination.is_symlink()):
            destination.rename(backup / "failed-replacement")
        if not destination.exists() and not destination.is_symlink():
            original.rename(destination)
        else:
            print(f"保留原件备份，请核对目标与备份 {backup}", file=sys.stderr)
        raise
    return backup.name


def run_updates(root, source, apply, selected=()):
    manifest = validate_manifest(parse_json(source.read("manifest.json")))
    print(f"来源 commit {source.revision}")
    names = sorted(manifest["skills"])
    if selected:
        for name in selected:
            if name not in manifest["skills"]:
                raise UpdateError(f"清单中没有技能 {name}")
        names = sorted(set(selected))
    failures = 0
    for name in names:
        skill = manifest["skills"][name]
        status, local, before = installed_status(root, name, skill)
        remote = skill["version"]
        if status == "absent":
            continue
        if status == "current":
            print(f"{name} {remote} 已是最新")
        elif status == "newer":
            print(f"{name} 本机 {local} 高于远端 {remote}，已保留")
        elif status == "conflict":
            failures += 1
            print(f"{name} 本机有自定义、链接或未知旧版（{local}），保留原件")
        elif not apply:
            print(f"{name} {local} -> {remote} 可更新")
        else:
            try:
                base = backup_base(root)
                with UpdateLock(base), tempfile.TemporaryDirectory(prefix="stage-", dir=base) as temporary:
                    stage = Path(temporary) / name
                    stage_files(source, name, skill, stage)
                    backup = replace_skill(root, name, stage, before, skill["versions"][remote],
                                           base, local, remote)
                print(f"{name} {local} -> {remote} 更新完成，备份 {backup}")
            except (OSError, UpdateError, UnicodeError) as error:
                failures += 1
                print(f"{name} 更新失败，已保留原件或原件备份：{error}", file=sys.stderr)
    return 1 if failures else 0


def rollback(root, backup_id):
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-z0-9-]+-[0-9a-f]{32}", backup_id):
        raise UpdateError("无效备份 ID")
    base = backup_base(root)
    with UpdateLock(base):
        backup = base / backup_id
        if backup.is_symlink() or not backup.is_dir():
            raise UpdateError("备份不存在或不是普通目录")
        record_path = backup / "record.json"
        if record_path.is_symlink() or not record_path.is_file():
            raise UpdateError("备份记录缺失")
        record = parse_json(record_path.read_bytes())
        name = record["name"]
        valid_name(name)
        if record["skills_dir"] != str(root):
            raise UpdateError("备份属于其他技能根目录")
        for key in ("before", "after"):
            validate_files(record[key])
        original = backup / "original"
        if not same_files(scan_files(original), record["before"]):
            raise UpdateError("原始备份内容已变化")
        with tempfile.TemporaryDirectory(prefix="stage-", dir=base) as temporary:
            stage = Path(temporary) / name
            shutil.copytree(original, stage, symlinks=True)
            if not same_files(scan_files(stage), record["before"]):
                raise UpdateError("恢复文件校验失败")
            new_backup = replace_skill(root, name, stage, record["after"], record["before"],
                                       base, record["new_version"], record["old_version"])
        print(f"{name} 已恢复至 {record['old_version']}，回滚前版本备份 {new_backup}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", required=True, help="当前宿主使用的技能目录")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "update"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--skill", action="append", default=[], help="仅检查或更新指定的已安装技能")
    restore = subparsers.add_parser("rollback")
    restore.add_argument("backup_id")
    args = parser.parse_args()
    try:
        root = checked_root(args.skills_dir)
        if args.command == "rollback":
            rollback(root, args.backup_id)
            return 0
        return run_updates(root, GitHubSource(), args.command == "update", args.skill)
    except (OSError, UpdateError, ValueError, KeyError) as error:
        print(f"操作失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
