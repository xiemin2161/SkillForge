import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tools.release_check import ROOT, check


class ReleaseTests(unittest.TestCase):
    def test_real_content_and_bad_fixtures(self):
        check(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('skills', 'automations', 'prompts', 'tools'):
                shutil.copytree(ROOT/name, root/name)
            for name in ('README.md', 'AGENTS.md', 'manifest.json', 'manifest-v2.json', 'manifest-v3.json'):
                shutil.copy2(ROOT/name, root/name)
            check(root)
            f = root/'automations/codex-reset-monitor/README.md'
            original = f.read_text()
            version = original.splitlines()[0].split()[-1]
            for broken in (original.replace(version, '0.0.0', 1),
                           original.replace('## 开发与参考来源', '## 其他'),
                           original.split('## 开发与参考来源')[0] + '## 开发与参考来源\n',
                           original.replace('![', '['), original + '[broken](missing.txt)',
                           original + '/'+ 'Users/'+'sample/private'):
                f.write_text(broken)
                with self.assertRaises(ValueError):
                    check(root)
            f.write_text(original)
            (f.parent/'tutorial.svg').unlink()
            with self.assertRaises(FileNotFoundError):
                check(root)

    def test_presets(self):
        data = json.loads((ROOT/'skills/mivuo-agent-delegation-policy/references/presets.json').read_text())
        self.assertEqual(list(data), ['平衡', '节省', '质量', '满配·自主选模'])
        for name, tiers in data.items():
            self.assertEqual(set(tiers), {'simple','medium','high','exceptional','acceptance'})
            if name == '满配·自主选模':
                self.assertTrue(all(tier == {'mode':'auto'} for tier in tiers.values()))
                continue
            for key in ('exceptional', 'acceptance'):
                self.assertEqual(tiers[key], {'mode':'inherit'})
        self.assertEqual(data['节省']['simple']['reasoning_effort'], 'max')
