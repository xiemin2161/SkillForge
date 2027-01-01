"""Create a local device challenge and validate one Dot thread's binding."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import uuid


def machine():
    if sys.platform != "darwin":
        raise ValueError("当前绑定流程已针对 macOS 验证，其他宿主须另行确认真实设备信息")
    return {
        "computer_name": subprocess.check_output(
            ["scutil", "--get", "ComputerName"], text=True
        ).strip(),
        "local_hostname": subprocess.check_output(
            ["scutil", "--get", "LocalHostName"], text=True
        ).strip(),
    }


def private_dir(path):
    if path.is_symlink():
        raise ValueError("绑定目录不可使用符号链接")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not path.is_dir():
        raise ValueError("绑定目录无效")
    return path


def safe_file(path):
    if path.is_symlink():
        raise ValueError("绑定文件不可使用符号链接")
    return path


def write_once(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False)


def prepare(root, identity):
    batch = uuid.uuid4().hex
    folder = private_dir(root / batch)
    challenge = folder / "challenge.txt"
    with challenge.open("xb") as stream:
        stream.write(secrets.token_bytes(32).hex().encode() + b"\n")
    record = dict(batch=batch, **identity, challenge_path=str(challenge),
                  sha256=hashlib.sha256(challenge.read_bytes()).hexdigest())
    write_once(folder / "source.json", record)
    return record


def match(source, identity, receipt):
    for key in ("computer_name", "local_hostname"):
        if source[key] != identity[key] or source[key] != receipt[key]:
            raise ValueError("设备身份不匹配")
    if source["batch"] != receipt["batch"] or source["sha256"] != receipt["sha256"]:
        raise ValueError("批号或探针摘要不匹配")
    for key in ("thread_id", "environment_id"):
        if not isinstance(receipt[key], str) or not receipt[key].strip():
            raise ValueError("缺少真实线程或设备环境标识")
    return {key: receipt[key] for key in ("batch", "thread_id", "environment_id",
                                         "computer_name", "local_hostname", "sha256")}


def validate(root, batch, receipt, identity, *, bind):
    if uuid.UUID(batch).hex != batch:
        raise ValueError("无效批号")
    folder = root / batch
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("批号不存在")
    source = json.loads(safe_file(folder / "source.json").read_text())
    challenge = safe_file(folder / "challenge.txt")
    if source["sha256"] != hashlib.sha256(challenge.read_bytes()).hexdigest():
        raise ValueError("本机探针已变化")
    record = match(source, identity, receipt)
    target = safe_file(folder / "binding.json")
    if bind:
        index = private_dir(root / "threads")
        claim = index / hashlib.sha256(record["thread_id"].encode()).hexdigest()
        try:
            write_once(claim, {"batch": batch})
        except FileExistsError:
            if json.loads(safe_file(claim).read_text())["batch"] != batch:
                raise ValueError("线程已被其他批次绑定")
        try:
            write_once(target, record)
        except FileExistsError:
            if json.loads(target.read_text()) != record:
                raise ValueError("不得重新绑定现有批次")
    elif json.loads(target.read_text()) != record:
        raise ValueError("线程或设备环境发生变化")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "bind", "verify"))
    parser.add_argument("batch", nargs="?")
    parser.add_argument("receipt", nargs="?", type=Path)
    args = parser.parse_args()
    try:
        root = private_dir(Path.home() / ".codex" / "dot-device-runs")
        identity = machine()
        if args.action == "prepare":
            if args.batch or args.receipt:
                parser.error("prepare 不接受批号或回执")
            result = prepare(root, identity)
        else:
            if not args.batch or not args.receipt:
                parser.error("需要本机批号和回执 JSON 文件")
            receipt = json.loads(args.receipt.read_text())
            result = validate(root, args.batch, receipt, identity, bind=args.action == "bind")
        print(json.dumps(result, ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
