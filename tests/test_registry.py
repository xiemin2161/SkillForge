import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest

api = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                         'skills/mivuo-codex-config-optimize/scripts/registry.py'))


def record(count, prompt='sample', model='example', cache=0):
    events = [('turn_context', dict(cwd='workspace', model=model, effort='medium')),
              ('response_item', dict(role='user', content=[dict(text=prompt)])),
              ('event_msg', dict(type='token_count', info=dict(last_token_usage=dict(
                  input_tokens=count, cached_input_tokens=cache))))]
    return ''.join(json.dumps(dict(type=k, payload=v))+'\n' for k,v in events)


class RegistryTest(unittest.TestCase):
    def test_comparison(self):
        with tempfile.TemporaryDirectory() as temp:
            a,b = [Path(temp)/n for n in ('a.jsonl','b.jsonl')]
            a.write_text(record(100,cache=20))
            b.write_text(record(90,cache=5))
            result = api['compare'](a,b)
            self.assertEqual(result['saved'],10)
            self.assertEqual(result['after']['uncached_input_tokens'],85)
            self.assertIsNone(result['quota_saved'])
            self.assertNotIn('sample',str(result))
            for text in (record(90,'other'),record(90,model='other'),record(90,cache=100),
                         record(90)*2,''):
                b.write_text(text)
                with self.assertRaises(ValueError):
                    api['compare'](a,b)

    def test_reject_tool(self):
        tool = dict(type='response_item', payload=dict(type='function_call'))
        with self.assertRaises(ValueError):
            api['parse'](io.StringIO(record(80)+json.dumps(tool)))
