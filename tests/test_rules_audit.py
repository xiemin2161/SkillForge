import runpy
import tempfile
import unittest
from pathlib import Path

AUDIT = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                           'skills/mivuo-codex-config-optimize/scripts/audit.py'))


class AuditTests(unittest.TestCase):
    def test_private_readonly(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            p = root/'AGENTS.md'
            q = root/'SKILL.md'
            for path in [p,q]:
                path.write_text('将变更提交给独立验收者核对版本号和邮件授权。\n')
            report = AUDIT['inventory']([p,q])
            self.assertEqual(report['duplicate_lines'], [[[1,1],[2,1]]])
            for key in ['protected','dispatch_review','structure_review']:
                self.assertEqual(report['files'][0][key], [1])
            self.assertNotIn('邮件', str(report))
            self.assertEqual(set(root.iterdir()), {p,q})
            link = root/'CLAUDE.md'
            link.symlink_to(p)
            with self.assertRaises(ValueError):
                AUDIT['inventory']([link])
            with self.assertRaises(ValueError):
                AUDIT['inventory']([root/'auth.json'])

    def test_verify_change(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/'sample'
            p.write_text('v1')
            original = AUDIT['fingerprint'](p)
            p.write_text('v2')
            self.assertNotEqual(original, AUDIT['fingerprint'](p))

    def test_compare(self):
        self.assertEqual(AUDIT['compare'](100,105)['percent'], -5)
        with self.assertRaises(ValueError):
            AUDIT['compare'](0,105)
