import runpy
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

module = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            'skills/mivuo-agent-delegation-policy/scripts/temporary.py'))
deadline, apply = module['deadline'], module['apply']


class TemporaryTests(unittest.TestCase):
    now = datetime(2026, 12, 29, 16, 30).timestamp()

    def test_custom_deadline(self):
        for text in ('2027-06-17 13:47', '2027年6月17日13点47分'):
            self.assertEqual(deadline(text, self.now), datetime(2027,6,17,13,47).timestamp())
        with self.assertRaises(ValueError):
            deadline('2027-06-17', self.now)

    def test_dates(self):
        for text in ['明天 09:05','12月30日9点05分','2026-12-30 09:05']:
            self.assertEqual(deadline(text, self.now), datetime(2026,12,30,9,5).timestamp())
        for n, text in enumerate(['今天','明天','后天','大后天']):
            self.assertEqual(datetime.fromtimestamp(deadline(text+' 18:00',self.now)).day,
                             [29,30,31,1][n])
        self.assertEqual(deadline('18:00',self.now), deadline('今天18:00',self.now))
        for text in ['','09:00','12月28日 22:30','明天','24:00','2月30日 20:00','16:30']:
            with self.assertRaises(ValueError):
                deadline(text,self.now)

    def test_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            other = root/'other'
            other.mkdir()
            def run(action, thread='a', project=root, now=self.now, until=None):
                return apply(action,root,project,thread,until,lambda:now)
            with self.assertRaises(ValueError):
                run('start',thread='',until='17:00')
            self.assertFalse(run('status')['active'])
            state=run('start',until='17:00')
            self.assertEqual((state['dispatch_mode'],state['preset']), ('parallel',4))
            self.assertTrue(state['continuous_work_requested'])
            self.assertFalse(run('status',thread='b')['active'])
            self.assertFalse(run('status',project=other)['active'])
            with self.assertRaises(ValueError):
                run('start',until='09:00')
            self.assertTrue(run('status',now=self.now+1799)['active'])
            self.assertFalse(run('status',now=self.now+1800)['active'])
            run('start',until='18:00')
            self.assertTrue(run('status',now=self.now+1800)['active'])
            run('stop')
            self.assertFalse(run('status')['active'])
            self.assertFalse((root/'agent-delegation-policy.json').exists())

    def test_global_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            other = root/'other'
            other.mkdir()
            def run(action='status', project=root, thread='a', until=None, elapsed=0):
                return apply(action, root, project, thread, until,
                             lambda: self.now+elapsed, no_project=project is None)
            self.assertEqual(run('start', None, until='18:00')['scope'], 'global')
            self.assertEqual(run('start', until='17:00')['scope'], 'local')
            self.assertEqual(run(elapsed=1799)['remaining_seconds'], 1)
            for kwargs in [dict(project=other), dict(thread='b'), dict(elapsed=1800),
                           dict(project=None)]:
                self.assertEqual(run(**kwargs)['scope'], 'global')
            self.assertFalse(run(elapsed=5400)['active'])
            self.assertEqual(run('stop')['scope'], 'global')
            self.assertEqual(run('stop')['scope'], 'global')
            run('start', until='19:00')
            self.assertEqual(run(elapsed=5400)['scope'], 'local')
            self.assertFalse(run('stop', None)['active'])
            self.assertEqual(run()['scope'], 'local')
            self.assertFalse(run('stop')['active'])

    def test_explicit_scope_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for project, flag in [(None, False), (root, True)]:
                with self.assertRaises(ValueError):
                    apply('start',root,project,'a','18:00',lambda:self.now,no_project=flag)
            self.assertFalse((root/'temporary-delegation').exists())
            folder = root/'temporary-delegation'
            folder.mkdir()
            (folder/'global.json').symlink_to(root/'missing')
            with self.assertRaises(ValueError):
                apply('start',root,None,'','18:00',lambda:self.now,no_project=True)
