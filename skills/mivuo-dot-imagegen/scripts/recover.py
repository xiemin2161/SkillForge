"""Restore only explicitly authorized and hash-matched image members."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument("archive", type=Path)
parser.add_argument("images", nargs="+", help="001.png=SHA256")
args = parser.parse_args()
folder = args.archive.resolve().parent
expected = {}
for item in args.images:
    name, _, digest = item.partition("=")
    if not re.fullmatch(r"[0-9]{3,}\.(png|jpe?g|webp)", name) or name in expected:
        parser.error("无效或重复编号文件名")
    if not re.fullmatch("[a-fA-F0-9]{64}", digest):
        parser.error("需要原始 SHA-256")
    expected[name] = digest.lower()


def checksum(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            result.update(chunk)
    return result.hexdigest()


with zipfile.ZipFile(args.archive) as archive, tempfile.TemporaryDirectory(dir=folder) as temp:
    if sorted(archive.namelist()) != sorted(expected):
        raise SystemExit("ZIP 条目与清单不符")
    pending = []
    for name, digest in expected.items():
        target = folder / name
        if target.is_symlink():
            raise SystemExit(f"拒绝链接 {name}")
        if target.exists():
            if not target.is_file() or checksum(target) != digest:
                raise SystemExit(f"目标冲突 {name}")
            print("已核验", name)
            continue
        staged = Path(temp) / name
        with archive.open(name) as src, staged.open("xb") as dest:
            shutil.copyfileobj(src, dest)
        if checksum(staged) != digest:
            raise SystemExit(f"原图校验失败 {name}")
        pending.append(staged)
    for path in pending:
        os.link(path, folder / path.name)
        print("已恢复", path.name)
