"""Compare explicit, single-turn Codex JSONL records locally. Never print message bodies."""
import argparse
import hashlib
import json
from pathlib import Path


def signature(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).digest()


def sample(path):
    if path.is_symlink() or not path.is_file() or path.suffix != '.jsonl':
        raise ValueError('需要普通 JSONL 文件')
    with path.open(encoding='utf-8') as stream:
        return parse(stream)


def parse(stream):
    contexts, messages, tools, usage = [], [], [], None
    for line in stream:
        event = json.loads(line)
        data = event.get('payload', {})
        if event.get('type') == 'turn_context':
            keys = ('model', 'effort', 'cwd', 'approval_policy', 'sandbox_policy')
            contexts.append({k: data.get(k) for k in keys})
        if event.get('type') == 'response_item':
            if data.get('role') in ('developer', 'user'):
                if data.get('tools'):
                    tools.append(signature(data['tools']))
                if data.get('content'):
                    messages.append((data['role'], signature(data['content'])))
            if str(data.get('type','')).endswith('_call'):
                raise ValueError('样本包含工具调用，请使用无工具单轮样本')
        if data.get('type') == 'token_count':
            current = (data.get('info') or {}).get('last_token_usage')
            if current:
                if usage is not None and current != usage:
                    raise ValueError('多个用量记录，无法归为一次请求')
                usage = current
    if (len(contexts) != 1 or not contexts[0]['model'] or not contexts[0]['cwd']
            or not messages or messages[-1][0] != 'user' or not usage):
        raise ValueError('需要单轮上下文、用户输入及真实用量')
    return contexts[0], messages, tools, usage


def compare(before, after):
    if before.samefile(after):
        raise ValueError('请选择两个不同文件')
    a, m, t, u = sample(before)
    b, n, s, v = sample(after)
    if a != b or m[-1] != n[-1]:
        raise ValueError('模型、强度、目录、权限或测试输入不一致')
    def metrics(usage):
        result = {key: usage.get(key) for key in (
            'input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens')}
        total, cache = result['input_tokens'], result['cached_input_tokens']
        if type(total) is not int or total <= 0 or (cache is not None and
                (type(cache) is not int or not 0 <= cache <= total)):
            raise ValueError('输入或缓存计数无效')
        result['uncached_input_tokens'] = total - cache if cache is not None else None
        return result
    old, new = metrics(u), metrics(v)
    delta = old['input_tokens'] - new['input_tokens']
    return dict(before=old, after=new, saved=delta,
                input_percent=round(100*delta/old['input_tokens'], 2),
                context_changed=m[:-1] != n[:-1],
                tools_changed=t != s if t and s else None, quota_saved=None)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(compare(args.before, args.after)))
    except (ValueError, OSError, AttributeError, TypeError) as exc:
        parser.error(str(exc) if type(exc) is ValueError else '无法读取或识别记录')
