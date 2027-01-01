import json
from pathlib import Path
import runpy
import tempfile
import unittest

skills = Path(__file__).resolve().parents[1] / 'skills'
usage = runpy.run_path(str(skills/'mivuo-codex-config-optimize/scripts/usage.py'))
focus = runpy.run_path(str(skills/'mivuo-codex-execution-guard/scripts/focus.py'))['focus']


class UsageTests(unittest.TestCase):
    def test_preview(self):
        rows = list(focus(['error '*20]*10, limit=4, width=32))
        self.assertIn('未展示命中=6 截断行=4', rows[0])
        self.assertEqual([r.split(':')[0] for r in rows[1:]], ['1','2','9','10'])
        self.assertEqual(len(list(focus(['normal']*10))), 5)

    def test_usage(self):
        def record(hour, kind, **p):
            return json.dumps(dict(timestamp=f'2026-01-01T0{hour}:00:00Z',type=kind,payload=p))
        def sample(hour, total, **kw):
            return record(hour,'event_msg',type='token_count',
                          rate_limits=dict(primary=dict(used_percent=hour)),
                          info=dict(total_token_usage=dict(total_tokens=total),
                                    last_token_usage=dict(input_tokens=10,output_tokens=2,
                                                          reasoning_output_tokens=1,**kw)))
        lines = [record(0,'session_meta',id='a',cwd='private',thread_source='subagent'),
                 sample(0,12),sample(1,12),sample(1,24,cached_input_tokens=8),
                 sample(2,24),sample(2,36),sample(3,48)]
        for tag in ('function_call_output','function_call','function_call_output'):
            lines.append(record(2,'response_item',type=tag,call_id='a',output='中文'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'rollout-test.jsonl').write_text('\n'.join(lines))
            result = usage['summarize'](root,usage['instant']('2026-01-01T01:00:00Z'),
                                         usage['instant']('2026-01-01T03:00:00Z'))
        self.assertNotIn('private', json.dumps(result))
        self.assertEqual(result['groups']['role/child'],dict(requests=2,input=20,output=4,
                         reasoning_subset=2,cached=8,uncached=2,unknown_cache_input=10))
        self.assertEqual(result['latest_limits']['unknown/primary']['used_percent'],2)
        self.assertEqual(result['stats']['tool_text_bytes'],6)
