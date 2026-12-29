"""Local project/thread override. Store a deadline, never change the user's defaults."""
import argparse
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time


def deadline(text, now):
    local = datetime.fromtimestamp(now)
    m = re.fullmatch(
        r'(?:(今天|明天|后天|大后天)|(?:(\d{4})[-年])?(\d{1,2})[-月](\d{1,2})日?)?'
        r'\s*(\d{1,2})[:：点](\d{1,2})分?', text.strip())
    if not m:
        raise ValueError('请指定日期和几点几分，例如明天 09:30')
    day, year, month, date, hour, minute = m.groups()
    target = local.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    if day:
        target += timedelta(days=['今天','明天','后天','大后天'].index(day))
    if month:
        target = target.replace(year=int(year or local.year), month=int(month), day=int(date))
    end = int(target.timestamp())
    if datetime.fromtimestamp(end) != target or target.replace(fold=1).timestamp() != end:
        raise ValueError('该本地时间不存在或重复，请另选时间')
    if end <= now:
        raise ValueError('时间已过，请明确未来日期及时间，不自动顺延')
    return end


def apply(action, root, project, thread, until=None, clock=time.time):
    if not thread.strip() or not project.is_absolute() or not project.is_dir():
        raise ValueError('需要当前宿主的对话标识和项目根目录')
    key = hashlib.sha256((thread+'\0'+str(project.resolve())).encode()).hexdigest()
    folder = root/'temporary-delegation'
    path = folder/(key+'.json')
    if folder.is_symlink() or path.is_symlink():
        raise ValueError('拒绝通过链接访问临时状态')
    now = clock()
    if action == 'stop':
        path.unlink(missing_ok=True)
        return {'active': False}
    if action == 'start':
        end = deadline(until or '', now)
        folder.mkdir(mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False, mode='w') as f:
            tmp = Path(f.name)
            try:
                json.dump({'until': end}, f)
                f.close()
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
    elif action == 'status':
        if not path.exists():
            return {'active': False}
        end = json.loads(path.read_text())['until']
        if type(end) is not int:
            raise ValueError('临时状态无效')
    else:
        raise ValueError('未知操作')
    if now >= end:
        return {'active': False, 'expired': True}
    return dict(active=True, until=datetime.fromtimestamp(end).astimezone().isoformat(),
                dispatch_mode='parallel', preset=4, continuous_work_requested=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=('start','status','stop'))
    cli.add_argument('--project', required=True, type=Path)
    cli.add_argument('--until')
    args = cli.parse_args()
    try:
        home = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
        if not home.is_absolute() or not home.is_dir():
            raise ValueError('无法确认配置根')
        print(json.dumps(apply(args.action, home, args.project,
                               os.environ.get('CODEX_THREAD_ID',''), args.until)))
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as e:
        cli.error(str(e))
