"""Read a bounded, line-numbered selection from an authorized local text log."""
import argparse
from collections import deque
from pathlib import Path
import re

ALERT = re.compile(r'error|fatal|exception|fail|warn|panic|traceback|retry|summary|超时|失败|错误|警告|汇总', re.I)


def focus(lines, limit=24, width=220, term=None, start=1):
    if not 2 <= limit <= 200 or not 32 <= width <= 2000 or start < 1:
        raise ValueError('limit 2..200, width 32..2000, start >= 1')
    first, last, tail = [], deque(maxlen=limit//2), deque(maxlen=min(limit, 4))
    count = matches = clipped = 0
    for count, line in enumerate(lines, 1):
        if count < start:
            continue
        line = line.rstrip('\r\n')
        if '\x00' in line:
            raise ValueError('非文本输入')
        cut = len(line) > width
        row = (count, line[:width] + (' …[截断]' if cut else ''), cut)
        tail.append(row)
        if ALERT.search(line) or (term and term.casefold() in line.casefold()):
            matches += 1
            (first if len(first) < limit - limit//2 else last).append(row)
    rows = first + list(last) if matches else list(tail)
    clipped = sum(row[2] for row in rows)
    yield (f'行数={count} 起点={start} 命中={matches} 未展示命中={max(0,matches-len(rows))} '
           f'截断行={clipped}。仅为线索，零命中显示末尾，不能推断成功。')
    for number, text, _ in rows:
        yield f'{number}: {text}'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file', type=Path)
    parser.add_argument('--limit', type=int, default=24)
    parser.add_argument('--width', type=int, default=220)
    parser.add_argument('--term')
    parser.add_argument('--start', type=int, default=1)
    args = parser.parse_args()
    if args.file.is_symlink() or not args.file.is_file():
        parser.error('需要普通文本文件')
    try:
        with args.file.open(encoding='utf-8') as stream:
            for row in focus(stream, args.limit, args.width, args.term, args.start):
                print(row)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
