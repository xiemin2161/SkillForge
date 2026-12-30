"""Read-only verification of a numbered Mac image batch."""
import argparse
import hashlib
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path)
parser.add_argument("count", type=int)
parser.add_argument("--size")
args = parser.parse_args()
if args.count < 1 or not args.folder.is_dir():
    parser.error("请指定有效目录和正整数张数")

formats = {"png": "png", "jpg": "jpeg", "jpeg": "jpeg", "webp": "webp"}
seen = {}
errors = []
for number in range(1, args.count + 1):
    stem = f"{number:03d}"
    files = list(args.folder.glob(stem + ".*"))
    if len(files) != 1:
        errors.append(f"{stem} 缺失或同编号多个文件")
        continue
    path = files[0]
    if path.is_symlink() or not path.is_file():
        errors.append(f"{stem} 非普通文件")
        continue
    result = subprocess.run(
        ["sips", "-g", "format", "-g", "pixelWidth", "-g", "pixelHeight", str(path.resolve())],
        capture_output=True, text=True
    )
    info = dict(line.strip().split(": ", 1) for line in result.stdout.splitlines() if ": " in line)
    size = f"{info.get('pixelWidth')}x{info.get('pixelHeight')}"
    expected = formats.get(path.suffix.lower()[1:])
    if result.returncode or not expected or info.get("format") != expected:
        errors.append(f"{stem} 格式异常")
    if not all(v.isdigit() and int(v) > 0 for v in size.split("x")) or (args.size and size != args.size):
        errors.append(f"{stem} 尺寸异常 {size}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest in seen:
        errors.append(f"{stem} 与 {seen[digest]} 完全重复")
    seen[digest] = stem
    print(path.name, size, digest[:12])
if errors:
    raise SystemExit("\n".join(errors))
