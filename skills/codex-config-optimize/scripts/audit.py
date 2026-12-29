"""Read-only probes for explicitly scoped Markdown, backups and request metrics."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

PROTECTED = re.compile(r'授权|权限|邮件|凭据|独立验收|删除|部署|安全|approval|permission|secret', re.I)
DISPATCH = re.compile(r'安排独立验收|提交给独立验收者|另由独立角色|必须.{0,12}派发|独立于执行者|always delegate', re.I)
STRUCTURE = re.compile(r'必须存在|文件名|版本号|目录结构|格式校验|schema|checksum', re.I)


def inventory(paths):
    result = []
    lines = {}
    names = {}
    for index, path in enumerate(paths, 1):
        if path.name not in ('SKILL.md', 'AGENTS.md', 'AGENTS.override.md', 'CLAUDE.md'):
            raise ValueError('只接受指定的指令文件')
        if path.is_symlink() or not path.is_file() or path.resolve() != path.absolute():
            raise ValueError(f'输入 {index} 需先核实链接并提供实际文件路径')
        data = path.read_bytes()
        report = dict(id=index, bytes=len(data), protected=[], dispatch_review=[], structure_review=[])
        result.append(report)
        if path.name == 'SKILL.md':
            names.setdefault(path.parent.name, []).append(index)
        for number, line in enumerate(data.decode('utf-8').splitlines(), 1):
            for key, rule in [('protected', PROTECTED), ('dispatch_review', DISPATCH),
                              ('structure_review', STRUCTURE)]:
                if rule.search(line):
                    report[key].append(number)
            line = line.strip()
            if len(line) >= 14:
                lines.setdefault(line, []).append([index, number])
    return dict(files=result, duplicate_lines=[v for v in lines.values() if len(v)>1],
                same_directory_names=[v for v in names.values() if len(v)>1])


def fingerprint(path):
    mode = path.lstat().st_mode
    if stat.S_ISLNK(mode):
        value = os.readlink(path)
    elif stat.S_ISDIR(mode):
        value = [(child.name, fingerprint(child)) for child in sorted(path.iterdir())]
    elif stat.S_ISREG(mode):
        digest = hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b''):
                digest.update(chunk)
        value = digest.hexdigest()
    else:
        raise ValueError('拒绝特殊文件')
    return mode, value


def compare(before, after):
    if before <= 0 or after < 0:
        raise ValueError('输入 token 数无效')
    return dict(input_saved=before-after, percent=round((before-after)*100/before, 2))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='action', required=True)
    sub.add_parser('scan').add_argument('files', type=Path, nargs='+')
    sub.add_parser('verify').add_argument('pair', type=Path, nargs=2)
    sub.add_parser('usage').add_argument('counts', type=int, nargs=2)
    a = p.parse_args()
    if a.action == 'scan':
        print(json.dumps(inventory(a.files)))
    elif a.action == 'usage':
        print(json.dumps(compare(*a.counts)))
    elif fingerprint(a.pair[0]) != fingerprint(a.pair[1]):
        p.error('文件类型、权限、内容或链接不一致')
    else:
        print('OK')
