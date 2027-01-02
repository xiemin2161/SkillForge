#!/usr/bin/env python3
"""Check and update installed SkillForge skills using Python's standard library."""

import argparse
import ctypes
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
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

REPOSITORY = "xiemin2161/mio-skillforge"
PREFIX = "mio-"
PREVIOUS_PREFIX = "mivuo-"
CANONICAL_MANIFEST = "manifest-v3.json"
OFFICIAL_LEGACY = frozenset(("agent-delegation-policy","codex-config-optimize","codex-execution-guard","conversation-handoff","dot-codex-repair","dot-imagegen","dot-project-manager","dot-video","project-acceptance","review-prevention","skillforge-update","update-all-skills"))
OFFICIAL_NEW = frozenset(("dot-device-connect",))
OFFICIAL_BASES = OFFICIAL_LEGACY | OFFICIAL_NEW
NEW_PROJECT_VERSION = (2,1,0)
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


def file_identity(info):
    return (info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)


def digested_file(path,info):
    fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0))
    with os.fdopen(fd,"rb") as handle:
        before=os.fstat(handle.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or file_identity(before)!=file_identity(info):
            raise UpdateError("文件身份变化或链接")
        digest=hashlib.file_digest(handle,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else hashlib.sha256(handle.read()).hexdigest()
        if file_identity(os.fstat(handle.fileno()))!=file_identity(before) or file_identity(path.lstat())!=file_identity(before):
            raise UpdateError("文件在读取期间被替换或修改")
    return digest


def scan_files(root):
    """Read only exact real files; untracked/empty/linked or raced tree fails."""
    if root.is_symlink() or not root.is_dir():
        raise UpdateError(f"技能路径不是普通目录 {root.name}")
    result={}
    def walk(directory):
        before=directory.lstat()
        if not stat.S_ISDIR(before.st_mode):raise UpdateError("目录身份异常")
        entries=sorted(directory.iterdir())
        if not entries:raise UpdateError(f"存在空目录 {directory.relative_to(root)}")
        for path in entries:
            relative=path.relative_to(root).as_posix();valid_path(relative)
            info=path.lstat()
            if stat.S_ISDIR(info.st_mode):walk(path)
            elif stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                digest=digested_file(path,info)
                result[relative]={"sha256":digest,"executable":bool(info.st_mode&stat.S_IXUSR) if os.name!="nt" else False}
            else:raise UpdateError(f"存在软链接或非常规文件 {relative}")
        if file_identity(directory.lstat())!=file_identity(before):raise UpdateError("目录在读取期间被替换")
    walk(root);validate_files(result);return result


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
    canonical=root.resolve()
    if canonical!=root:
        raise UpdateError("技能根含上级链接，请核实并明确指定宿主真正的绝对根")
    return canonical


def backup_base(root):
    base = root.parent / "skillforge-backups"
    base.mkdir(mode=0o700, exist_ok=True)
    if base.is_symlink() or not base.is_dir():
        raise UpdateError("备份位置不是普通目录")
    info=base.lstat()
    if os.name=="posix" and (info.st_uid!=os.geteuid() or info.st_mode & 0o077):
        raise UpdateError("备份目录必须由当前用户拥有且不向其他用户开放")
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


def run_v1_updates(root, source, apply, selected=(), manifest=None):
    if manifest is None:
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


def rollback_v1(root, backup_id):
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


def validate_v2(data):
    if not isinstance(data, dict) or set(data) != {"schema", "project_version", "skills", "aliases"} or data.get("schema") != 2:
        raise UpdateError("无法识别历史 Mivuo 版本清单")
    version_key(data["project_version"])
    if not isinstance(data["aliases"], dict) or not isinstance(data["skills"], dict):
        raise UpdateError("新版清单字段非法")
    if set(data["aliases"]) != OFFICIAL_LEGACY or set(data["skills"]) != {PREVIOUS_PREFIX + x for x in OFFICIAL_LEGACY}:
        raise UpdateError("新版仅接受当前官方一对一技能ID")
    validate_manifest({"schema": 1, "skills": data["skills"]})
    for old, alias in data["aliases"].items():
        if not isinstance(alias, dict) or set(alias) != {"name", "versions", "legacy"} or alias["name"] != PREVIOUS_PREFIX + old:
            raise UpdateError("别名映射非法")
        versions, legacy = alias["versions"], alias["legacy"]
        if not isinstance(versions, dict) or not versions or not isinstance(legacy,list):
            raise UpdateError("旧版记录非法")
        current = version_key(data["skills"][alias["name"]]["version"])
        for v, files in versions.items():
            if version_key(v) >= current:
                raise UpdateError("迁移目标不能比旧官方版更旧或同版")
            validate_files(files)
        for files in legacy:
            validate_files(files)
        # Canonical versions are independent in their own published identity.
        if set(versions) & set(data["skills"][alias["name"]]["versions"]):
            raise UpdateError("两个名称的版本记录不得含混")
    return data


def exact_status(path, versions, legacy, current=None):
    if not path.exists() and not path.is_symlink():
        return "absent", None, None
    try:
        files = scan_files(path)
        for version, expected in versions.items():
            if same_files(files, expected):
                return ("current" if current == version else "known"),version,files
        for expected in legacy:
            if same_files(files, expected):
                return "known","legacy",files
        return "conflict","本机定制、未知来源或未发布版本",files
    except (UpdateError,OSError) as error:
        return "conflict",str(error),None


def _alias_payload(old, name, official_legacy, current_files, historical=False):
    """A migrated root gets only fixed old script forwarding, never SKILL.md.
    New installations do not create this directory. Only scripts present in a
    trusted historical published package are eligible; never forward unknown paths.
    """
    base = old.removeprefix(PREVIOUS_PREFIX)
    if base not in OFFICIAL_LEGACY or (historical and (old!=base or name!=PREVIOUS_PREFIX+base)) or (not historical and (old not in (base,PREVIOUS_PREFIX+base) or name!=PREFIX+base)):
        raise UpdateError("异常别名")
    old_scripts = {k for files in list(official_legacy["versions"].values()) + official_legacy["legacy"]
                   for k in files if k.startswith("scripts/") and k.endswith(".py") and len(k.split("/"))==2}
    present = sorted(k for k in old_scripts if k in current_files)
    result={}
    script_hashes={k:v["sha256"] for k,v in sorted(current_files.items()) if k.startswith("scripts/") and k.endswith(".py")}
    for relative in present:
        digest=current_files[relative]["sha256"]
        script = (
            "#!/usr/bin/env python3\n"
            "# Mivuo official renamed-skill compatibility; not a skill.\n"
            "import hashlib, stat, sys\n"
            "from pathlib import Path\n"
            "p = Path(__file__).absolute()\n"
            "def real_dir(d): return d.is_dir() and not d.is_symlink()\n"
            "def real_file(f):\n"
            "    try:\n"
            "        i=f.lstat(); return stat.S_ISREG(i.st_mode) and i.st_nlink==1\n"
            "    except OSError: return False\n"
            f"root = p.parent.parent.parent\n"
            f"canonical = root / {name!r}\n"
            f"target = canonical / {relative!r}\n"
            f"expected = {script_hashes!r}\n"
            "if (not all(real_dir(d) for d in (root,p.parent.parent,p.parent,canonical,target.parent)) or\n"
            "        not real_file(p) or not real_file(target)):\n"
            "    sys.exit('Mivuo 旧脚本别名目标未通过完整性验证，请核实更新或回滚')\n"
            "actual = set()\n"
            "for item in (canonical / 'scripts').rglob('*'):\n"
            "    if item.is_symlink() or not (item.is_dir() or real_file(item)): sys.exit('Mivuo 旧脚本目标含未知链接')\n"
            "    if item.is_dir(): continue\n"
            "    rel=item.relative_to(canonical).as_posix(); actual.add(rel)\n"
            "    if rel not in expected or hashlib.sha256(item.read_bytes()).hexdigest()!=expected[rel]: sys.exit('Mivuo 旧脚本目标存在未经核实的内容')\n"
            "if actual != set(expected): sys.exit('Mivuo 旧脚本依赖缺失')\n"
            "raw = target.read_bytes()\n"
            f"if hashlib.sha256(raw).hexdigest() != {digest!r}: sys.exit('Mivuo 旧脚本目标指纹不一致')\n"
            "sys.dont_write_bytecode=True\n"
            "sys.argv[0] = str(target); sys.path[0] = str(target.parent)\n"
            "exec(compile(raw, str(target), 'exec'), {'__file__': str(target), '__name__': '__main__', '__package__': None, '__spec__': None})\n"
        )
        if not historical: script=script.replace("Mivuo","MIO")
        result[relative]=(script.encode("utf-8"),current_files[relative]["executable"])
    return result


def scan_alias(path):
    if path.is_symlink() or not path.is_dir() or (path/"SKILL.md").exists() or (path/"SKILL.md").is_symlink():
        raise UpdateError("兼容路径不是普通非技能目录")
    found={}
    def walk(directory):
        for p in sorted(directory.iterdir()):
            info=p.lstat()
            rel=p.relative_to(path).as_posix()
            valid_path(rel)
            if stat.S_ISDIR(info.st_mode):
                if not any(p.iterdir()):
                    raise UpdateError("兼容路径存在空目录")
                walk(p)
            elif stat.S_ISREG(info.st_mode) and info.st_nlink==1:
                found[rel]={"sha256":digested_file(p,info),"executable":bool(info.st_mode & stat.S_IXUSR) if os.name!="nt" else False}
            else:
                raise UpdateError("兼容路径存在链接或特殊文件")
    walk(path)
    if not found:
        raise UpdateError("空兼容路径")
    return found


def alias_expected(payload):
    return {path:{"sha256":hashlib.sha256(raw).hexdigest(),"executable":executable} for path,(raw,executable) in payload.items()}


def write_alias(path,payload):
    path.mkdir()
    for rel,(raw,executable) in payload.items():
        f=path/rel
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(raw)
        f.chmod(0o755 if executable else 0o644)


def absent(p):
    return not p.exists() and not p.is_symlink()


def safe_match(p, expected, alias=False):
    if expected is None:
        return absent(p)
    try:
        return same_files(scan_alias(p) if alias else scan_files(p),expected)
    except (OSError,UpdateError):
        return False


def matches(root, names, expected):
    return all(safe_match(root/name, info["files"], info["kind"]=="alias") for name,info in ((n,expected[n]) for n in names))


def scanning_ids(state):
    return {name for name,info in state.items() if info["kind"]=="skill" and info["files"] is not None}


def id_change(before,after):
    return scanning_ids(before)!=scanning_ids(after)


def txrecord(root, base, old, new, before, after, operation, invariant=None, binding=None):
    backup=base/f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{new}-{uuid4().hex}"
    backup.mkdir(mode=0o700)
    record={"schema":4,"skills_dir":str(root),"name":new,"legacy_name":old,
            "before":before,"after":after,"operation":operation,"state":"prepared"}
    if invariant is not None:
        record["schema"]=5;record["host_invariant"]=invariant
    elif binding is not None:
        record["schema"]=6;record["binding_invariant"]=binding
    path=backup/"record.json"
    write_record(path,record)
    return backup,record


def write_record(path,record):
    temp=path.with_suffix(".tmp")
    if not absent(temp):
        raise UpdateError("交易记录临时路径已有内容")
    with temp.open("x",encoding="utf-8") as f:
        json.dump(record,f,ensure_ascii=False,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
    temp.replace(path)
    if os.name=="posix":
        fd=os.open(path.parent,os.O_RDONLY|getattr(os,"O_DIRECTORY",0))
        try:os.fsync(fd)
        finally:os.close(fd)


def all_names(old):
    if old in OFFICIAL_NEW:
        return (PREFIX+old,)  # a real first-generation identity, no historical aliases
    if old not in OFFICIAL_LEGACY:
        raise UpdateError("未知技能身份")
    return old,PREVIOUS_PREFIX+old,PREFIX+old


def reserved_names(old):
    # Similar custom names are collision guards only, never recognized as
    # historical official aliases for canonical-only additions.
    return (old,PREVIOUS_PREFIX+old,PREFIX+old) if old in OFFICIAL_NEW else all_names(old)


def canonical_names(project_version):
    return {PREFIX+b for b in (OFFICIAL_BASES if version_key(project_version)>=NEW_PROJECT_VERSION else OFFICIAL_LEGACY)}


def canonical_only_collision(root,b):
    if b not in OFFICIAL_NEW:return False
    wanted={n.casefold() for n in reserved_names(b)}
    return any(p.name.casefold() in wanted and p.name!=PREFIX+b for p in root.iterdir())


def check_state(record):
    keys={"schema","skills_dir","name","legacy_name","before","after","operation","state"}
    if not isinstance(record,dict) or record.get("schema") not in (2,3,4,5,6) or set(record)!=(keys|({"host_invariant"} if record.get("schema") in (3,5) else {"binding_invariant"} if record.get("schema")==6 else set())):
        raise UpdateError("无效迁移交易记录")
    old,new=record["legacy_name"],record["name"]
    names=all_names(old)
    historical=record["schema"] in (2,3)
    if old in OFFICIAL_NEW and record["schema"]!=6:
        raise UpdateError("新技能没有历史或改名交易")
    if new!=(names[1] if historical else names[-1]):
        raise UpdateError("交易技能不匹配")
    expected={old,new} if historical else set(names)
    if record["state"] not in ("prepared","verified","committed","finalized","restored") or record["operation"] not in ("migration","update","rollback"):
        raise UpdateError("无效交易状态")
    if record["schema"] in (3,5):
        inv=record["host_invariant"]
        if record["operation"] not in ("migration","rollback") or not isinstance(inv,dict) or set(inv)!={"audit_sha256","shutdown_observation","expiry"} or not isinstance(inv["audit_sha256"],str) or not DIGEST.fullmatch(inv["audit_sha256"]):
            raise UpdateError("无效宿主不变量摘要")
        x=inv["shutdown_observation"]
        if not isinstance(x,dict) or set(x)!={"method","writers","binding_set_sha256"} or x["method"]!="codex-closed-ps" or type(x["writers"]) is not int or x["writers"]!=0 or not isinstance(x["binding_set_sha256"],str) or not DIGEST.fullmatch(x["binding_set_sha256"]):
            raise UpdateError("无效宿主停扫摘要")
        if not isinstance(inv["expiry"],(int,float)) or isinstance(inv["expiry"],bool):raise UpdateError("无效宿主窗口期限")
    if record["schema"]==6:
        inv=record["binding_invariant"]
        if not isinstance(inv,dict) or set(inv)!={"audit_sha256"} or not isinstance(inv["audit_sha256"],str) or not DIGEST.fullmatch(inv["audit_sha256"]):raise UpdateError("同名绑定交易审计摘要非法")
    if record["schema"] in (2,4) and record["state"] in ("verified","finalized"):raise UpdateError("旧交易未支持提交验证阶段")
    for stage in ("before","after"):
        m=record[stage]
        if not isinstance(m,dict) or set(m)!=expected:raise UpdateError("交易目录不匹配")
        if len(scanning_ids(m))>1:raise UpdateError("交易包含两个可扫描技能")
        for n,x in m.items():
            if not isinstance(x,dict) or set(x)!={"kind","files"} or x["kind"] not in ("skill","alias"):raise UpdateError("无效交易目录")
            if x["kind"]=="alias" and n==new:raise UpdateError("新版名称不能是旧脚本别名")
            if x["files"] is not None:
                if x["kind"]=="skill":
                    validate_files(x["files"])
                else:
                    if not x["files"] or any(not (k.startswith("scripts/") and k.endswith(".py") and len(k.split("/"))==2) for k in x["files"]):raise UpdateError("非法别名交易记录")
                    validate_files({"SKILL.md":{"sha256":"0"*64,"executable":False},**x["files"]})
    if old in OFFICIAL_NEW and any(scanning_ids(record[k])!={new} for k in ("before","after")):
        raise UpdateError("新技能仅允许真实已有原生身份的同名版本事务")
    if record["schema"] in (3,5) and not id_change(record["before"],record["after"]):raise UpdateError("同名事务不应带宿主改名摘要")
    if record["schema"] in (4,6) and id_change(record["before"],record["after"]):raise UpdateError("本记录缺少三代迁移守卫")
    return old,new


def require_no_pending(root,base,old,new):
    all_ids=all_names(old);old_v1=[]
    for entry in base.iterdir():
        if not any(re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-"+re.escape(n)+r"-[0-9a-f]{32}",entry.name) for n in all_ids):
            continue
        rp=entry/"record.json"
        if entry.is_symlink() or not entry.is_dir() or rp.is_symlink() or not rp.is_file() or rp.lstat().st_nlink!=1:
            raise UpdateError("存在异常迁移备份，请先核实")
        record=parse_json(read_audit_file(rp))
        if record.get("skills_dir")!=str(root):raise UpdateError("备份根不匹配")
        if record.get("schema") in (2,3,4,5,6):
            base_id,actual=check_state(record)
            if base_id!=old or actual not in all_ids:raise UpdateError("存在不匹配的迁移备份，请先核实")
            if record["state"] in ("prepared","verified") or (record["schema"] in (3,5,6) and record["state"]=="committed"):
                raise UpdateError("发现未完成迁移："+entry.name+"，请先核对并 recover")
        elif old in OFFICIAL_LEGACY and set(record)=={"skills_dir","name","before","after","old_version","new_version"} and record["name"] in all_ids:
            validate_files(record["before"]);validate_files(record["after"])
            # Original v1 must actually retain the complete original backup;
            # its after-layout need not stay at that name forever. Require
            # positive continuity through a later exact v1 original backup,
            # finalized official v2/v3 transition, or still visible after.
            if not safe_match(entry/"original",record["before"]):
                raise UpdateError("历史旧版原件缺失或变化："+entry.name)
            old_v1.append((entry,record))
        else:raise UpdateError("未知历史备份协议，保留原件")
    # For old records lacking a durable commit marker, do not accept mere
    # backup presence. Resolve a strictly later exact chain. A finalized
    # v2/v3 may close the chain only if its before-state retained that
    # actual skill and its complete backup is still physically identical.
    for entry,record in old_v1:
        n=record["name"];after=record["after"]
        if safe_match(root/n,after):continue
        proven=False
        for later,r in old_v1:
            if later.name[:16]>entry.name[:16] and r["name"]==n and r["before"]==after and safe_match(later/"original",after):
                proven=True;break
        if proven:continue
        for later in base.iterdir():
            if later.name[:16]<=entry.name[:16] or not any(re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-"+re.escape(k)+r"-[0-9a-f]{32}",later.name) for k in all_ids):continue
            rp=later/"record.json"
            if not rp.is_file() or rp.is_symlink() or later.is_symlink():continue
            r=parse_json(read_audit_file(rp))
            if r.get("schema") not in (2,3,4,5,6):continue
            check_state(r)
            final="finalized" if r["schema"] in (3,5,6) else "committed"
            if r["state"]==final and r["before"].get(n)=={"kind":"skill","files":after} and safe_match(later/n,after):
                proven=True;break
        if not proven:raise UpdateError("历史旧版备份无可验证完成状态，请先核实："+entry.name)

def exclusive_rename(a,b):
    if not absent(b):
        raise UpdateError("目标目录已经存在，拒绝覆盖")
    if os.name=="nt":
        os.rename(a,b)  # Windows rename fails if destination already exists.
        return
    libc=ctypes.CDLL(None,use_errno=True)
    if sys.platform=="darwin" and hasattr(libc,"renamex_np"):
        rename=libc.renamex_np;rename.argtypes=(ctypes.c_char_p,ctypes.c_char_p,ctypes.c_uint);rename.restype=ctypes.c_int
        result=rename(os.fsencode(a),os.fsencode(b),4)  # RENAME_EXCL
    elif sys.platform.startswith("linux") and hasattr(libc,"renameat2"):
        rename=libc.renameat2;rename.argtypes=(ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint);rename.restype=ctypes.c_int
        result=rename(-100,os.fsencode(a),-100,os.fsencode(b),1)  # AT_FDCWD, RENAME_NOREPLACE
    else:
        raise UpdateError("该宿主未支持不覆盖原子换名，保留原件")
    if result!=0:
        err=ctypes.get_errno();raise OSError(err,os.strerror(err),str(a),str(b))


def transaction(root,base,old,new,before,after,stages,operation,host_guard=None):
    require_no_pending(root,base,old,new)
    names=tuple(before)
    if set(names)!=set(all_names(old)) or set(after)!=set(names) or new!=PREFIX+old:
        raise UpdateError("交易须包含该技能全部真实身份路径")
    if old in OFFICIAL_NEW and any(scanning_ids(state)!={new} for state in (before,after)):
        raise UpdateError("新技能不能伪造历史身份迁移")
    changing=id_change(before,after)
    if changing and host_guard is None:
        raise UpdateError("涉及技能注册ID变化的事务缺少已冻结真实宿主审计")
    if not changing and not isinstance(host_guard,HostVersionGuard):
        raise UpdateError("同名事务缺少新鲜宿主绑定守卫")
    if changing and not isinstance(host_guard,HostMigrationGuard):
        raise UpdateError("改名事务需要真实停扫守卫")
    if changing and operation not in ("migration","rollback"):
        raise UpdateError("异常注册ID变化")
    def guard():
        if canonical_only_collision(root,old) or any(p.name.casefold() in {n.casefold() for n in names} and p.name not in names for p in root.iterdir()):
            raise UpdateError("三代技能目录出现大小写冲突")
        current_scanning_state(root,old,new,before,after)
        if host_guard is not None:
            host_guard.verify()
    guard()
    if not matches(root,names,before):
        raise UpdateError("本机目录在下载期间改变，已保留")
    backup,record=txrecord(root,base,old,new,before,after,operation,host_guard.summary if changing else None,{"audit_sha256":host_guard.signature} if not changing else None)
    moved=[];installed=[]
    try:
        # The prepared journal is durable before the first move. A race
        # after this write cannot bypass the same invariant.
        guard()
        for n in names:
            if before[n]["files"] is not None:
                if not absent(backup/n): raise UpdateError("备份路径冲突")
                guard()
                if not safe_match(root/n,before[n]["files"],before[n]["kind"]=="alias"):
                    raise UpdateError("待移出目录身份已变")
                exclusive_rename(root/n,backup/n); moved.append(n)
                guard()
                if not safe_match(backup/n,before[n]["files"],before[n]["kind"]=="alias"):
                    raise UpdateError("移出后原件变化")
        for n in (new,*(x for x in names if x!=new)):
            if after[n]["files"] is not None:
                if not absent(root/n):raise UpdateError("安装目标被其他操作创建")
                guard()
                if changing and after[n]["kind"]=="skill" and current_scanning_state(root,old,new,before,after)-{n}:
                    raise UpdateError("另一原生注册出现，拒绝安装第二个技能")
                if not safe_match(stages[n],after[n]["files"],after[n]["kind"]=="alias"):
                    raise UpdateError("暂存内容在换入前已变")
                exclusive_rename(stages[n],root/n);installed.append(n)
                guard()
                if not safe_match(root/n,after[n]["files"],after[n]["kind"]=="alias"):
                    raise UpdateError("安装完整性核验失败")
        if not matches(root,names,after):
            raise UpdateError("安装最终核验失败")
        guard()
        if host_guard is not None:
            # Crash after installing but before final confirmation leaves
            # a recoverable, noncommitted journal; same-ID updates stop.
            record["state"]="verified";write_record(backup/"record.json",record)
            guard()
        record["state"]="committed";write_record(backup/"record.json",record)
        guard()
        if host_guard is not None:
            # "committed" is provisional through verified binding readback for schema3 until the independent
            # post-commit observation is durable. A crash at the first
            # commit write cannot bypass recovery; finalize only after it.
            record["state"]="finalized";write_record(backup/"record.json",record)
            guard()
        return backup.name
    except BaseException:
        # Do not treat a failed forward guard as permission for an inverse
        # registration. The same restoration implementation handles this
        # exception and explicit crash recovery. A changed binding or loss
        # of the observed stop window protects the currently installed ID.
        if changing:
            record["state"]="prepared";write_record(backup/"record.json",record)
            try:
                restore_before(root,backup,record,host_guard)
            except (OSError,UpdateError,ValueError):
                report_pending(root,backup,record)
        else:
            record["state"]="prepared";write_record(backup/"record.json",record)
            try:restore_before(root,backup,record,host_guard)
            except (OSError,UpdateError,ValueError):report_pending(root,backup,record)
        raise


MAX_AUDIT_AGE=300
HOST_AUDIT_TOP={"schema","host","skills_dir","root_identity","checked_at","config_sha256","binding_files","bindings","projectwide_coverage"}

def read_audit_file(path,max_size=2*1024*1024):
    path=Path(path)
    if path.is_symlink() or path.resolve()!=path.absolute():raise UpdateError("审计来源含链接")
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>max_size:
        raise UpdateError("审计来源不是有界普通文件")
    fd=os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_BINARY",0))
    with os.fdopen(fd,"rb") as obj:
        if file_identity(os.fstat(obj.fileno()))!=file_identity(info):raise UpdateError("审计来源身份变化")
        raw=obj.read(max_size+1)
        if len(raw)>max_size or file_identity(os.fstat(obj.fileno()))!=file_identity(info) or file_identity(path.lstat())!=file_identity(info):
            raise UpdateError("审计来源读取期间变化")
    return raw


def config_observations(root):
    # Only a host-confirmed Codex root plus its own known config.toml.
    # It is never printed or modified. TOML unsupported/unrecognized is unknown.
    path=root.parent/"config.toml"
    if absent(path):
        return None,{},set()
    raw=read_audit_file(path)
    try:
        import tomllib
    except ImportError as error:
        raise UpdateError("宿主配置审计需要 Python 3.11+，不能推断禁用状态") from error
    try:data=tomllib.loads(raw.decode("utf-8"))
    except (ValueError,UnicodeError) as error:raise UpdateError("无法核实宿主技能配置，原件保留") from error
    spec=data.get("skills",{})
    if not isinstance(spec,dict):
        raise UpdateError("无法解释实际宿主技能配置")
    if set(spec)-{"config"}:
        raise UpdateError("未知宿主技能配置形式；保持原件")
    configs=spec.get("config",[])
    if not isinstance(configs,list):
        raise UpdateError("无法解释宿主技能绑定列表")
    protected=set()
    for entry in configs:
        if not isinstance(entry,dict) or not isinstance(entry.get("path"),str) or not isinstance(entry.get("enabled"),bool):
            raise UpdateError("宿主绑定项不完整")
        raw_path=entry["path"]
        p=Path(raw_path).expanduser()
        if not p.is_absolute():
            raise UpdateError("宿主技能绑定路径不是可核实际绝对路径")
        try:
            resolved=p.resolve(strict=False)
        except (OSError,RuntimeError) as error:
            raise UpdateError("宿主技能绑定路径无法规范化") from error
        def folded(q):
            import unicodedata
            return tuple(unicodedata.normalize("NFC",x).casefold() for x in q.parts)
        def matches_old(q,base):
            a,b=folded(q),folded(base)
            return len(a)>=len(b) and a[:len(b)]==b
        # If existing, verify real file/ancestor identity in addition to
        # conservative NFC/casefold comparison. Covers case-insensitive
        # macOS/Windows and alternate paths which resolve to the actual old
        # directory, not merely its displayed spelling.
        for old in OFFICIAL_BASES:
            for identity in reserved_names(old):
                base=root/identity;entry_path=base/"SKILL.md"
                matched=matches_old(p,base) or matches_old(resolved,base)
                if not matched:
                    for candidate in (p,resolved,*resolved.parents):
                        for target in (base,entry_path):
                            try:
                                if candidate.exists() and target.exists() and candidate.samefile(target):matched=True
                            except OSError as error:
                                raise UpdateError("真实宿主绑定文件身份无法核实") from error
                if matched:protected.add(old)
    # Other project-specific config sources must be checked by host, not guessed by this script.
    return hashlib.sha256(raw).hexdigest(),data,protected


def approved_sources(root,provided=()):
    mandatory={root.parent/"AGENTS.md",root.parent/"config.toml"}
    summary=root.parent/"skillforge-binding-summary.json"
    allowed=mandatory|{summary}
    supplied={Path(p) for p in provided}
    if not supplied.issubset(allowed):
        raise UpdateError("拒绝未登记的宿主绑定来源")
    # Mandatory + sole optional fixed source; inspect only path metadata
    # for all approved names, before any binding file content is opened.
    paths=mandatory|{summary}
    for p in paths:
        if not p.is_absolute() or p.parent!=root.parent or p.resolve(strict=False)!=p:
            raise UpdateError("宿主绑定来源身份不符")
        if not absent(p):
            info=p.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or (os.name=="posix" and info.st_uid!=os.geteuid()):
                raise UpdateError("宿主绑定来源非同属主普通文件")
            if p==summary and os.name=="posix" and info.st_mode&0o077:
                raise UpdateError("绑定摘要必须是当前用户私有文件")
    return paths


def binding_digest(path):
    if absent(path):return None
    return hashlib.sha256(read_audit_file(path)).hexdigest()


def binding_observations(root,paths):
    # Caller validates the entire allowlist before the first byte read.
    config=root.parent/"config.toml";agents=root.parent/"AGENTS.md"
    summary=root.parent/"skillforge-binding-summary.json"
    config_sha,_,protected=config_observations(root)
    files={str(config):config_sha}
    uncertain=set()
    if absent(agents):files[str(agents)]=None
    else:
        raw=read_audit_file(agents);files[str(agents)]=hashlib.sha256(raw).hexdigest()
        body=raw.decode("utf-8",errors="strict")
        for old in OFFICIAL_BASES:
            if re.search(r"(?<![a-z0-9-])(?:"+re.escape(PREFIX)+r"|"+re.escape(PREVIOUS_PREFIX)+r")?"+re.escape(old)+r"(?![a-z0-9-])",body,re.I):
                protected.add(old)
    if absent(summary):files[str(summary)]=None
    else:
        raw=read_audit_file(summary,32*1024);files[str(summary)]=hashlib.sha256(raw).hexdigest()
        obj=parse_json(raw);info=root.lstat()
        if type(obj) is not dict or set(obj)!={"schema","host","root_identity","bindings"} or obj["schema"]!=1 or obj["host"]!="codex" or obj["root_identity"]!={"device":info.st_dev,"inode":info.st_ino}:
            raise UpdateError("无法核实专用宿主绑定摘要")
        rows=obj["bindings"]
        if type(rows) is not dict or set(rows)!=OFFICIAL_BASES or any(not isinstance(v,str) or v not in ("safe","protected","unknown") for v in rows.values()):
            raise UpdateError("专用绑定摘要不是最小字段合同")
        protected.update(n for n,v in rows.items() if v=="protected")
        uncertain.update(n for n,v in rows.items() if v=="unknown")
    # Recheck exact identities and bytes; config is consumed once and again
    # only to establish same-source consistency, never printed or exported.
    if approved_sources(root)!=paths:raise UpdateError("绑定来源身份变动")
    if any(binding_digest(Path(n))!=v for n,v in files.items()):
        raise UpdateError("绑定来源读取期间变化")
    return config_sha,files,protected,uncertain


def validated_host_audit(root,path,now=None):
    if path is None:
        raise UpdateError("缺少当前宿主只读技能/禁用/自定义绑定审计；保留原件")
    if not isinstance(path,Path):path=Path(path)
    # A receipt is allowed only as a named, private, ordinary audit document
    # outside native skills and never one of the actual binding sources.
    if path.is_symlink() or not path.is_absolute() or path.resolve(strict=False)!=path or path.is_relative_to(root) or path in approved_sources(root) or path.suffix!=".json":
        raise UpdateError("宿主审计路径不合规")
    info=path.lstat()
    if os.name=="posix" and (info.st_uid!=os.geteuid() or info.st_mode&0o077):raise UpdateError("宿主审计须为当前用户独有的私有文件")
    raw=read_audit_file(path,128*1024)
    value=parse_json(raw)
    if not isinstance(value,dict) or set(value)!=HOST_AUDIT_TOP or value.get("schema")!=3 or value.get("host")!="codex":
        raise UpdateError("未知或无法验证的宿主审计类型")
    if value["skills_dir"]!=str(root) or root.resolve()!=root:raise UpdateError("宿主审计属于另一技能根")
    info=root.lstat()
    if value["root_identity"]!={"device":info.st_dev,"inode":info.st_ino}:raise UpdateError("技能根身份已改变")
    ts=value["checked_at"]
    if not isinstance(ts,(int,float)) or isinstance(ts,bool) or not (0 <= (time.time() if now is None else now)-ts <= MAX_AUDIT_AGE):raise UpdateError("宿主审计已过期或未来时间")
    if value["projectwide_coverage"] is not True:raise UpdateError("宿主来源盘点不完整，保留原件")
    rows=value["bindings"]
    if not isinstance(rows,dict) or set(rows)!=OFFICIAL_BASES or any(v not in ("safe","protected","unknown") for v in rows.values()):raise UpdateError("宿主逐技能绑定审计不完整")
    files=value["binding_files"]
    if not isinstance(files,dict) or any(not isinstance(n,str) for n in files):
        raise UpdateError("缺少宿主绑定来源指纹")
    # An attacker/user cannot make the parser open arbitrary JSON/TOML/MD
    # just by listing it in the receipt. Reject *all* names first.
    paths=approved_sources(root,files)
    if set(files)!={str(p) for p in paths} or any(v is not None and (not isinstance(v,str) or not DIGEST.fullmatch(v)) for v in files.values()):
        raise UpdateError("审计来源明细与固定合同不一致")
    config_sha,current,protected,uncertain=binding_observations(root,paths)
    if value["config_sha256"]!=config_sha or files!=current:raise UpdateError("宿主绑定来源已变化；需重新审计")
    if any(rows[n]=="safe" for n in protected|uncertain):raise UpdateError("实际宿主绑定与安全审计矛盾，需保留并重新盘点")
    return rows,hashlib.sha256(raw).hexdigest()


def make_host_audit(root,evidence_paths,safe_ids,protected_ids,host_complete=False):
    # Only complete, real host-side inspection can authorize a safe row.
    supplied=set(safe_ids)|set(protected_ids)
    if any(n not in OFFICIAL_BASES for n in supplied) or set(safe_ids)&set(protected_ids):raise UpdateError("审计选择有未知或冲突旧ID")
    if type(host_complete) is not bool or safe_ids and not host_complete:raise UpdateError("未确认完整实际宿主绑定盘点，不可标记安全")
    paths=approved_sources(root,evidence_paths)
    config_sha,files,protected,uncertain=binding_observations(root,paths)
    rows={old:"unknown" for old in OFFICIAL_BASES}
    for n in safe_ids:rows[n]="safe"
    for n in protected_ids:rows[n]="protected"
    for n in uncertain:
        if rows[n]=="safe":rows[n]="unknown"
    for n in protected:rows[n]="protected"
    f=root.lstat()
    return {"schema":3,"host":"codex","skills_dir":str(root),"root_identity":{"device":f.st_dev,"inode":f.st_ino},
            "checked_at":time.time(),"config_sha256":config_sha,"binding_files":files,"bindings":rows,
            "projectwide_coverage":host_complete}


def write_host_audit(root,output,evidence_paths,safe_ids,protected_ids,host_complete):
    # Only explicitly requested local output, never auto-created by update.
    output=Path(output).absolute()
    if output.resolve(strict=False)!=output or not output.parent.is_dir() or output.is_relative_to(root) or output in approved_sources(root) or output.suffix!=".json":
        raise UpdateError("审计输出应位于已授权独立本地目录且不是技能树或链接")
    result=make_host_audit(root,evidence_paths,safe_ids,protected_ids,host_complete)
    fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    print("已保存本机只读审计摘要（不输出私人绑定或配置）；只有实际核验安全项可迁移")


# Explicit supported closure window. Script never stops a user process.
# A bare self-authored JSON proof is not sufficient: the current OS process
# table must independently show that known native hosts are not running.
# This is a bounded, conservative tool for macOS only, not a universal lock
# on arbitrary external writers. Any other host or unsupported writer stays old.
KNOWN_HOST_WRITER_NAMES=frozenset(("chatgpt","codex","codex-app","codex-shell","mivuo agent tools","mivuo-agent-tools","mio agent tools","mio-agent-tools","agent-tools","agentstoolbox","ego-browser","magpie","agents-anywhere","agent-anywhere"))
def process_name(value):
    leaf=Path(value.strip()).name
    return leaf.casefold()

def process_observation():
    if sys.platform!="darwin" or os.name!="posix":
        raise UpdateError("本版本旧名迁移仅支持已验证 macOS关闭宿主窗口；其它宿主保持旧名")
    # comm, not full command args; omit all actual process names from output.
    try:
        result=subprocess.run(["/bin/ps","-axo","pid=,comm="],capture_output=True,text=True,timeout=8,check=True)
    except (OSError,subprocess.SubprocessError) as error:
        raise UpdateError("无法可靠观察宿主进程，保持旧名") from error
    own=os.getpid()
    observed=0;seen=0
    for line in result.stdout.splitlines():
        if not line.strip():continue
        row=line.strip().split(None,1)
        if len(row)!=2 or not row[0].isdigit():raise UpdateError("无法可靠观察宿主进程，保持旧名")
        pid=int(row[0]);comm=row[1].strip()
        if not comm:raise UpdateError("进程观测不完整")
        seen+=1
        if pid==own:continue
        low=comm.casefold()
        leaf=process_name(comm)
        # Actual bundle paths also cover named helpers and daemon processes.
        if leaf in KNOWN_HOST_WRITER_NAMES or any(x in low for x in ("/chatgpt.app/","/codex.app/","/mivuo agent tools.app/","/mivuo-agent-tools.app/","/mio agent tools.app/","/mio-agent-tools.app/","/magpie.app/","/agents-anywhere.app/")) or leaf.startswith(("codex-","chatgpt ","mivuo agent tools","mio agent tools")):
            observed+=1
    if passed_zero(seen,observed):
        return 0
    raise UpdateError("宿主/技能工具箱进程仍运行或观测为空。请关闭已核宿主和全部绑定写者，再使用宿主外独立窗口迁移，不能无感改名")

def passed_zero(seen,writers):
    return seen>0 and writers==0

def shutdown_invariant(root,old,audit,shutdown_confirmed):
    if not shutdown_confirmed:
        raise UpdateError("缺少真实宿主停扫/关闭窗口确认；请使用宿主外独立窗口并明确 --host-shutdown-confirmed")
    rows,signature=validated_host_audit(root,audit)
    if rows[old]!="safe":
        raise UpdateError("当前旧/新任一技能注册为禁用/固定绑定或不明确；保留原件")
    raw=read_audit_file(Path(audit))
    if hashlib.sha256(raw).hexdigest()!=signature:
        raise UpdateError("审计在停扫核验期间改变")
    value=parse_json(raw)
    # This private summary only stores digest of evidence set, not filenames
    # or user binding/config content, plus a short expiry for audit validity.
    writers=process_observation()
    if type(writers) is not int or writers!=0:raise UpdateError("宿主停扫未通过系统进程观测")
    evidence={k:value[k] for k in ("config_sha256","binding_files","bindings","root_identity")}
    set_hash=hashlib.sha256(json.dumps(evidence,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"audit_sha256":signature,"shutdown_observation":{"method":"codex-closed-ps","writers":writers,"binding_set_sha256":set_hash},
            "expiry":value["checked_at"]+MAX_AUDIT_AGE}


class HostMigrationGuard:
    def __init__(self,root,old,audit,shutdown_confirmed):
        self.root=root;self.old=old;self.audit=audit;self.shutdown_confirmed=shutdown_confirmed
        self.summary=shutdown_invariant(root,old,audit,shutdown_confirmed)
    def verify(self):
        if shutdown_invariant(self.root,self.old,self.audit,self.shutdown_confirmed)!=self.summary:
            raise UpdateError("宿主冻结窗口/审计内容已变化；中止，只有当前有效逆向核验才恢复")


class HostVersionGuard:
    """Same-ID operation: current binding proof, no shutdown/process gate."""
    def __init__(self,root,old,audit):
        self.root=root;self.old=old;self.audit=audit
        self.signature=migration_allowed(root,old,audit)
    def verify(self):
        if migration_allowed(self.root,self.old,self.audit)!=self.signature:
            raise UpdateError("同名更新/回滚宿主绑定审计已变化")


def migration_allowed(root,old,audit):
    rows,signature=validated_host_audit(root,audit)
    if rows[old]!="safe":
        raise UpdateError("当前旧/新任一技能注册为禁用/固定绑定或不明确；保留原件")
    return signature


def backup_record(root,base,backup_id):
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-z0-9-]+-[0-9a-f]{32}",backup_id):
        raise UpdateError("无效备份 ID")
    backup=base/backup_id
    record_path=backup/"record.json"
    if backup.is_symlink() or not backup.is_dir() or record_path.is_symlink() or not record_path.is_file():
        raise UpdateError("备份记录缺失或不是普通路径")
    if record_path.lstat().st_nlink!=1:raise UpdateError("备份记录存在链接")
    record=parse_json(record_path.read_bytes())
    if record.get("skills_dir")!=str(root):
        raise UpdateError("备份属于其他技能根目录")
    return backup,record


def rollback(root,backup_id,host_audit=None,shutdown_confirmed=False):
    base=backup_base(root)
    backup,record=backup_record(root,base,backup_id)
    if record.get("schema") not in (4,5,6):
        raise UpdateError("历史备份保留；须用对应旧版正式更新器并独立核验三代注册均不冲突，禁止新版盲执行")
    with UpdateLock(base),tempfile.TemporaryDirectory(prefix="stage-",dir=base) as temporary:
        backup,record=backup_record(root,base,backup_id)
        old,new=check_state(record)
        if not (record["state"]=="finalized" if record["schema"] in (5,6) else record["state"]=="committed"):
            raise UpdateError("仅已完成交易可回滚；中断交易请核对后 recover")
        before,after=record["before"],record["after"]
        host_guard=HostMigrationGuard(root,old,host_audit,shutdown_confirmed) if id_change(after,before) else HostVersionGuard(root,old,host_audit)
        stages={}
        for n,info in before.items():
            if info["files"] is not None:
                if not safe_match(backup/n,info["files"],info["kind"]=="alias"):raise UpdateError("原始备份内容已变化")
                q=Path(temporary)/n;shutil.copytree(backup/n,q,symlinks=True);stages[n]=q
                if not safe_match(q,info["files"],info["kind"]=="alias"):raise UpdateError("恢复暂存校验失败")
        if host_guard is not None:host_guard.verify()
        ident=transaction(root,base,old,new,after,before,stages,"rollback",host_guard)
    print(f"{new} 回滚完成，回滚前原件备份 {ident}")

def current_scanning_state(root,old,new,before,after):
    # Read only exact states. A partially installed or unrecognized file is
    # never classified as a known registration path.
    if canonical_only_collision(root,old):raise UpdateError("新技能存在同名或相似自定义路径，保留原件")
    current=set()
    for n in before:
        p=root/n
        if absent(p):continue
        for info in (before[n],after[n]):
            if safe_match(p,info["files"],info["kind"]=="alias") and info["files"] is not None:
                if info["kind"]=="skill":current.add(n)
                break
        else:raise UpdateError("恢复范围有未知文件，请保留现场")
    if len(current)>1:raise UpdateError("恢复范围意外存在双注册，需先核实，保留两边证据")
    return current


def report_pending(root,backup,record):
    # Report only known official names, never user binding contents. An
    # unknown path is evidence to leave in place, not a registration claim.
    old,new=record["legacy_name"],record["name"]
    try:visible=",".join(sorted(current_scanning_state(root,old,new,record["before"],record["after"]))) or "无"
    except (OSError,UpdateError,ValueError):visible="未知"
    print(f"待核事务 {backup.name}；当前原生注册 {visible}；原件及精确备份保留，未修改用户绑定，须重新核验后 recover",file=sys.stderr)


def restore_before(root,backup,record,host_guard):
    """Only real inverse path for ID-changing exceptions and recovery.

    A failed observation cannot authorize another rename, even an inverse.
    Keep each completed exact move and its private counterpart, allowing a
    subsequent freshly audited recovery to resume. Never install an original
    registration alongside the other. No user config or scanner is changed.
    """
    old,new=record["legacy_name"],record["name"]
    before,after=record["before"],record["after"]
    names=tuple(before)
    if canonical_only_collision(root,old):raise UpdateError("新技能存在相似自定义路径")
    if matches(root,names,before):
        # No file/registration movement. A stale/new binding cannot prevent
        # recording that the original layout already remains in place.
        record["state"]="restored";write_record(backup/"record.json",record)
        return
    changing=id_change(before,after)
    if host_guard is None:
        raise UpdateError("恢复需要当前真实绑定核验")
    if changing and not isinstance(host_guard,HostMigrationGuard):raise UpdateError("恢复原注册需要当前双向绑定与真实停扫核验")
    def guard():
        current_scanning_state(root,old,new,before,after)
        if host_guard is not None:host_guard.verify()
    for n in names:
        cur=root/n;bal=backup/n;b=before[n];a=after[n]
        before_here=safe_match(cur,b["files"],b["kind"]=="alias")
        original_ok=b["files"] is not None and safe_match(bal,b["files"],b["kind"]=="alias")
        after_here=a["files"] is not None and safe_match(cur,a["files"],a["kind"]=="alias")
        if not before_here and not absent(cur) and not after_here:
            raise UpdateError("恢复范围有未知文件，请保留现场")
        if b["files"] is not None and not before_here and not original_ok:
            raise UpdateError("原件备份缺失或变化")
    guard()
    record["state"]="prepared";write_record(backup/"record.json",record)
    try:
        guard()
        # Remove all mismatching known pieces before restoring any original.
        # If the stop window is lost after a move, stop at that precise
        # partial layout rather than perform an unaudited compensating move.
        for n in (new,*(x for x in names if x!=new)):
            cur=root/n;b=before[n];a=after[n]
            if not safe_match(cur,b["files"],b["kind"]=="alias") and not absent(cur):
                preserved=backup/("recovered-"+n)
                if not absent(preserved):raise UpdateError("恢复备份路径冲突")
                guard()
                if not safe_match(cur,a["files"],a["kind"]=="alias"):raise UpdateError("待恢复目录身份已经变化")
                exclusive_rename(cur,preserved)
                if not safe_match(preserved,a["files"],a["kind"]=="alias"):raise UpdateError("移出文件已经变化，保留备份")
                guard()
        for n in names:
            cur=root/n;b=before[n]
            if not safe_match(cur,b["files"],b["kind"]=="alias") and b["files"] is not None and absent(cur):
                guard()
                if not safe_match(backup/n,b["files"],b["kind"]=="alias"):raise UpdateError("原件备份已变化")
                # Recheck the actual registration set at the inverse install
                # edge, including an unexpected newly-scanned counterpart.
                if b["kind"]=="skill" and current_scanning_state(root,old,new,before,after)-{n}:
                    raise UpdateError("另一原生技能已出现，不恢复第二个注册")
                exclusive_rename(backup/n,cur)
                if not safe_match(cur,b["files"],b["kind"]=="alias"):raise UpdateError("恢复原件身份已经变化")
                guard()
        if not matches(root,names,before):raise UpdateError("恢复后核验失败")
        guard();record["state"]="restored";write_record(backup/"record.json",record);guard()
    except BaseException:
        # Crucially, no unguarded compensation here. Each move is a durable
        # exact piece; a fresh independent observation is required to resume
        # after a changed binding or process window, including the reverse
        # install edge. A crash before the marker still leaves recoverable
        # files and a private prepared journal.
        if record["state"]!="prepared":
            record["state"]="prepared";write_record(backup/"record.json",record)
        raise


def recover(root,backup_id,host_audit=None,shutdown_confirmed=False):
    base=backup_base(root)
    with UpdateLock(base):
        backup,record=backup_record(root,base,backup_id);old,new=check_state(record)
        if record.get("schema") not in (4,5,6):raise UpdateError("历史备份保留；必须以独立核验的原正式版本恢复，禁止新版盲动")
        if record["state"] not in ("prepared","verified") and not (record.get("schema") in (5,6) and record["state"]=="committed"):
            raise UpdateError("只恢复未完成交易；已完成使用明确回滚")
        before,after=record["before"],record["after"]
        try:
            host_guard=None
            if not matches(root,tuple(before),before):
                current_scanning_state(root,old,new,before,after)
                host_guard=HostMigrationGuard(root,old,host_audit,shutdown_confirmed) if id_change(before,after) else HostVersionGuard(root,old,host_audit)
            restore_before(root,backup,record,host_guard)
        except (OSError,UpdateError,ValueError):
            report_pending(root,backup,record)
            raise
    print(f"{new} 未完成迁移已恢复原件；核实新会话再重试")


def validate_v3(data):
    """Three fixed identities, two immutable historical registries."""
    if type(data) is not dict or set(data)!={"schema","project_version","skills","aliases","history"} or data["schema"]!=3:
        raise UpdateError("无法识别 MIO 正式版本清单")
    if version_key(data["project_version"])<(2,0,0):raise UpdateError("MIO 项目版本不能早于2.0.0")
    history=data["history"]
    if history!={"manifest.json":"819a71eef6a649f78a99e9c46968c76741a69b954ea05595c5992f20e49cf59e","manifest-v2.json":"f4c6f2cbaaf25ff1be699b44d8de06aaf367c82d57bd82e5d33a4b714d404703"}:
        raise UpdateError("原两代历史指纹不符")
    aliases=data["aliases"];skills=data["skills"]
    if type(aliases) is not dict or set(aliases)!={n for b in OFFICIAL_LEGACY for n in all_names(b)[:2]} or type(skills) is not dict or set(skills)!=canonical_names(data["project_version"]):
        raise UpdateError("MIO 项目版本的正式身份或24个历史映射不符")
    validate_manifest({"schema":1,"skills":skills})
    for b in OFFICIAL_LEGACY:
        old,prev,new=all_names(b);current=skills[new]
        if version_key(current["version"])<(3,0,0) or current["legacy"]:
            raise UpdateError("MIO 新身份版本或历史记录异常")
        seen=set(current["versions"])
        for n in (old,prev):
            a=aliases[n]
            if type(a) is not dict or set(a)!={"name","versions","legacy"} or a["name"]!=new or type(a["versions"]) is not dict or not a["versions"] or type(a["legacy"]) is not list:
                raise UpdateError("旧身份迁移映射无效")
            if seen & set(a["versions"]):raise UpdateError("三代版本身份含混")
            seen.update(a["versions"])
            for v,files in a["versions"].items():
                if version_key(v)>=version_key(current["version"]):raise UpdateError("禁止版本倒退")
                validate_files(files)
            for files in a["legacy"]:validate_files(files)
    for b in OFFICIAL_NEW:
        current=skills.get(PREFIX+b)
        if current is not None and (current["legacy"] or "1.0.0" not in current["versions"] or any(version_key(v)<(1,0,0) for v in current["versions"])):
            raise UpdateError("新技能不得伪造未发布旧版")
    return data


def read_index(source):
    # No fallback to old IDs or floating main; actual original bytes are pinned.
    v=validate_v3(parse_json(source.read(CANONICAL_MANIFEST)))
    histories={}
    for rel,h in v["history"].items():
        raw=source.read(rel)
        if hashlib.sha256(raw).hexdigest()!=h:raise UpdateError("原发布历史在下载时改变")
        histories[rel]=parse_json(raw)
    v1=validate_manifest(histories["manifest.json"]);v2=validate_v2(histories["manifest-v2.json"])
    if set(v1["skills"])!=OFFICIAL_LEGACY:raise UpdateError("历史官方范围异常")
    for b in OFFICIAL_LEGACY:
        old,prev,new=all_names(b)
        for n,rec in ((old,v1["skills"][old]),(prev,v2["skills"][prev])):
            if v["aliases"][n]!={"name":new,"versions":rec["versions"],"legacy":rec["legacy"]}:
                raise UpdateError("历史映射与原精确清单不符")
    return v


def package_state(root,b,manifest):
    names=all_names(b);new=names[-1]
    if canonical_only_collision(root,b):return "conflict",None,None
    if b in OFFICIAL_NEW:
        r=manifest["skills"][new]
        state,_,fp=exact_status(root/new,r["versions"],r["legacy"],r["version"])
        if state not in ("known","current"):return state,None,None
        return ("update" if state=="known" else "current"),new,{new:{"kind":"skill","files":fp}}
    old,prev,new=names
    for p in root.iterdir():
        if p.name.casefold() in {x.casefold() for x in names} and p.name not in names:
            return "conflict",None,None
    r=manifest["skills"][new]; aliases=manifest["aliases"]
    records={old:aliases[old],prev:aliases[prev],new:r}
    statuses={n:exact_status(root/n,rec["versions"],rec["legacy"],r["version"] if n==new else None) for n,rec in records.items()}
    installed=[n for n in names if statuses[n][0] in ("known","current")]
    if not installed:
        return ("absent",None,None) if all(statuses[n][0]=="absent" for n in names) else ("conflict",None,None)
    if len(installed)!=1:return "conflict",None,None
    active=installed[0];av=statuses[active][1];fp=statuses[active][2]
    if active in (prev,new) and av not in records[active]["versions"]:return "conflict",None,None
    before={n:{"kind":"skill","files":None} for n in names}
    before[active]={"kind":"skill","files":fp}
    for n in names:
        if n==active or statuses[n][0]=="absent":continue
        # Only exact old official thin alias to actual source version.
        if active==prev and n==old:
            payload=_alias_payload(old,prev,aliases[old],fp,historical=True)
        elif active==new and n in (old,prev):
            payload=_alias_payload(n,new,aliases[n],fp)
        else:return "conflict",None,None
        expected=alias_expected(payload)
        if not expected or not safe_match(root/n,expected,True):return "conflict",None,None
        before[n]={"kind":"alias","files":expected}
    return ("current" if active==new and av==r["version"] else "update" if active==new else "migration"),active,before


def run_updates(root,source,apply,selected=(),protected=(),host_audit=None,shutdown_confirmed=False):
    manifest=read_index(source)
    def base_id(n):
        b=n.removeprefix(PREFIX).removeprefix(PREVIOUS_PREFIX)
        if b not in OFFICIAL_BASES or n not in all_names(b):raise UpdateError("未知技能 "+n)
        if PREFIX+b not in manifest["skills"]:raise UpdateError("此版本尚未正式发布该技能")
        return b
    wanted={base_id(n) for n in selected} if selected else {n.removeprefix(PREFIX) for n in manifest["skills"]}
    protected_ids={base_id(n) for n in protected}
    print(f"来源 commit {source.revision}")
    failures=0
    for b in sorted(wanted,key=lambda n:(n=="skillforge-update",n)):
        names=all_names(b);new=names[-1];r=manifest["skills"][new]
        try:
            state,active,before=package_state(root,b,manifest)
            hint=root.parent/"skillforge-backups"
            if not absent(hint):
                if hint.is_symlink() or not hint.is_dir():raise UpdateError("备份路径异常")
                require_no_pending(root,hint,b,new)
            if state=="absent":continue
            if state=="conflict":raise UpdateError("存在自定义、未知来源、链接或双注册，保留原件")
            if state=="current":
                print(f"{new} {r['version']} 已是最新");continue
            if b in protected_ids:raise UpdateError("明确受保护技能，保持原件")
            if not apply:
                if state=="migration":
                    try:migration_allowed(root,b,host_audit)
                    except (OSError,UpdateError,ValueError):print(f"{active} -> {new} 有新版，待三代宿主绑定审计");continue
                    print(f"{active} -> {new} 有新版，仍待真实关闭/授权迁移")
                else:
                    try:migration_allowed(root,b,host_audit)
                    except (OSError,UpdateError,ValueError):print(f"{new} 有新版，待当前绑定审计");continue
                    print(f"{new} 有新版，可同名更新（不要求关闭窗口）")
                continue
            guard=HostMigrationGuard(root,b,host_audit,shutdown_confirmed) if state=="migration" else HostVersionGuard(root,b,host_audit)
            base=backup_base(root)
            with UpdateLock(base),tempfile.TemporaryDirectory(prefix="stage-",dir=base) as temp:
                if package_state(root,b,manifest)!=(state,active,before):raise UpdateError("目录状态已变化")
                stages={};stage=Path(temp)/new
                stage_files(source,new,r,stage);stages[new]=stage
                files=r["versions"][r["version"]]
                after={n:{"kind":"skill","files":None} for n in all_names(b)}
                after[new]={"kind":"skill","files":files}
                # Forward only script directories formerly present; never create
                # an extra native ID or arbitrary old aliases on clean installs.
                for n in names[:-1]:
                    if before[n]["files"] is None:continue
                    payload=_alias_payload(n,new,manifest["aliases"][n],files)
                    if payload:
                        stages[n]=Path(temp)/n;write_alias(stages[n],payload)
                        after[n]={"kind":"alias","files":alias_expected(payload)}
                if guard is not None:guard.verify()
                ident=transaction(root,base,b,new,before,after,stages,state,guard)
            print(f"{active} -> {new} {r['version']} 完成，备份 {ident}")
        except (OSError,UpdateError,UnicodeError,ValueError,KeyError) as err:
            failures+=1;print(f"{b} 保留/失败：{err}",file=sys.stderr)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", required=True, help="当前宿主使用的技能目录")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("check", "update"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--skill", action="append", default=[], help="仅检查或更新指定的已安装技能")
        sub.add_argument("--protect-skill", action="append", default=[], help="宿主已禁用或固定绑定尚未获安全等价迁移确认的技能；保护原安装")
        sub.add_argument("--host-audit", type=Path, help="同一宿主根当前只读绑定审计JSON；同名更新及改名均需")
        sub.add_argument("--host-shutdown-confirmed",action="store_true",help="用户已明确关闭全部宿主和绑定写者；必须由宿主外独立窗口执行，仍需系统实时验证")
    audit = subparsers.add_parser("host-audit")
    audit.add_argument("--output",required=True,type=Path)
    audit.add_argument("--binding-file",action="append",default=[],type=Path)
    audit.add_argument("--safe-skill",action="append",default=[])
    audit.add_argument("--protect-skill",action="append",default=[])
    audit.add_argument("--verified-complete-host-sources",action="store_true")
    restore = subparsers.add_parser("rollback")
    restore.add_argument("backup_id")
    interrupted=subparsers.add_parser("recover")
    interrupted.add_argument("backup_id")
    for command in (restore,interrupted):
        command.add_argument("--host-audit",type=Path,help="同名/改名回滚均需新鲜绑定审计；改名另需真实停扫")
        command.add_argument("--host-shutdown-confirmed",action="store_true",help="真实关闭窗口；不代表允许重新启用")
    args = parser.parse_args()
    try:
        root = checked_root(args.skills_dir)
        if args.command=="host-audit":
            write_host_audit(root,args.output,args.binding_file,args.safe_skill,args.protect_skill,args.verified_complete_host_sources)
            return 0
        if args.command == "rollback":
            rollback(root,args.backup_id,args.host_audit,args.host_shutdown_confirmed)
            return 0
        if args.command == "recover":
            recover(root,args.backup_id,args.host_audit,args.host_shutdown_confirmed)
            return 0
        return run_updates(root, GitHubSource(), args.command == "update", args.skill,args.protect_skill,args.host_audit,args.host_shutdown_confirmed)
    except (OSError, UpdateError, ValueError, KeyError) as error:
        print(f"操作失败：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
