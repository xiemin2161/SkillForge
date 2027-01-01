"""Local Codex usage by time range. No session text in output."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path


def instant(value):
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('需要时区')
    return t.astimezone(timezone.utc)


def summarize(root, start, end):
    groups = defaultdict(Counter)
    stats = Counter()
    latest = {}
    projects = {}
    seen = set()
    for path in sorted(root.rglob('rollout-*.jsonl')):
        if path.is_symlink() or path.stat().st_mtime < start.timestamp():
            continue
        sid = None
        calls = set()
        model = effort = role = project = 'unknown'
        with path.open('rb') as stream:
            for line in stream:
                if not any(tag in line for tag in (b'session_meta', b'turn_context', b'token_count', b'tool_call', b'function_call')):
                    continue
                try:
                    event = json.loads(line)
                    kind, p = event['type'], event['payload']
                    t = instant(event['timestamp'])
                    if not isinstance(p, dict):
                        raise ValueError
                except (ValueError, KeyError, TypeError, AttributeError):
                    stats['invalid'] += 1
                    continue
                if kind == 'session_meta' and not sid:
                    sid = p.get('id') or str(path)
                    source = p.get('thread_source') or p.get('source')
                    role = 'child' if p.get('parent_thread_id') or 'subagent' in str(source) or source == 'agent_created_thread' else ('main' if source else 'unknown')
                    if p.get('cwd'):
                        project = projects.setdefault(p['cwd'], str(len(projects)+1))
                if not sid or t >= end:
                    continue
                if kind == 'turn_context':
                    model, effort = p.get('model','unknown'), p.get('effort','unknown')
                tag = p.get('type')
                if kind == 'response_item':
                    cid = p.get('call_id')
                    if cid and tag in ('function_call','custom_tool_call'):
                        calls.add(cid)
                    elif cid in calls and tag in ('function_call_output','custom_tool_call_output'):
                        calls.remove(cid)
                        if t >= start and (sid,cid) not in seen:
                            seen.add((sid,cid))
                            out = p.get('output')
                            parts = [out] if isinstance(out,str) else out if isinstance(out,list) else []
                            size = sum(len(x.encode()) for x in (v if isinstance(v,str) else v.get('text') if isinstance(v,dict) else None for v in parts) if isinstance(x,str))
                            stats['tool_text_bytes'] += size
                            stats['large_returns_16KiB'] += int(size >= 16384)
                if kind != 'event_msg' or tag != 'token_count':
                    continue
                limits = p.get('rate_limits') or {}
                if t >= start:
                    for lane in ('primary','secondary'):
                        sample = limits.get(lane) or {}
                        key = str(limits.get('limit_id') or 'unknown')+'/'+lane
                        if sample.get('used_percent') is not None and t.isoformat() > latest.get(key,{}).get('at',''):
                            latest[key] = dict(at=t.isoformat(), **{k:sample.get(k) for k in ('used_percent','resets_at','window_minutes')})
                info = p.get('info') or {}
                total = (info.get('total_token_usage') or {}).get('total_tokens')
                u = info.get('last_token_usage') or {}
                if not isinstance(total,int) or not all(isinstance(u.get(k),int) and u[k]>=0 for k in ('input_tokens','output_tokens')):
                    if t >= start:
                        stats['unusable'] += 1
                    continue
                if (sid,total) in seen:
                    continue
                seen.add((sid,total))
                if t < start:
                    continue
                n, c = u['input_tokens'], u.get('cached_input_tokens')
                row = Counter(requests=1,input=n,output=u['output_tokens'])
                if isinstance(c,int) and 0 <= c <= n:
                    row.update(cached=c,uncached=n-c)
                else:
                    row['unknown_cache_input'] = n
                r = u.get('reasoning_output_tokens')
                if isinstance(r,int) and 0 <= r <= u['output_tokens']:
                    row['reasoning_subset'] = r
                else:
                    row['unknown_reasoning_requests'] = 1
                for key in ('all', f'model/{model}', f'effort/{effort}', 'role/'+role, 'project/'+project,
                            'input/'+('150k+' if n>=150000 else '80k-150k' if n>=80000 else '<80k')):
                    groups[key].update(row)
    return dict(start=start.isoformat(),end=end.isoformat(),groups=groups,stats=stats,latest_limits=latest)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--sessions-dir', type=Path, default=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')/'sessions')
    period = cli.add_mutually_exclusive_group()
    period.add_argument('--hours',type=int,default=24)
    period.add_argument('--since',type=instant)
    cli.add_argument('--until',type=instant)
    args = cli.parse_args()
    end = args.until or datetime.now(timezone.utc)
    start = args.since or end-timedelta(hours=args.hours)
    if start >= end or not args.sessions_dir.is_dir():
        cli.error('请核对时间段和会话目录')
    print(json.dumps(summarize(args.sessions_dir,start,end),ensure_ascii=False))
