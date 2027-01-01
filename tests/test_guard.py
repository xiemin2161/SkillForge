import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class GuardTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.config = self.home / "codex-execution-guard.json"

    def invoke(self, *args, ok=True):
        script = Path(__file__).resolve().parents[1] / "skills/mivuo-codex-execution-guard/scripts/guard.py"
        result = subprocess.run([sys.executable, str(script), *args],
                                env=dict(os.environ, CODEX_HOME=str(self.home)),
                                cwd=self.home, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        if ok:
            return json.loads(result.stdout)

    def test_read_only(self):
        self.assertIsNone(self.invoke("show")["level"])
        self.assertGreaterEqual(self.invoke("snapshot")["free_disk_bytes"], 0)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_switch(self):
        for level, name in enumerate(("light", "balanced", "strict"), 1):
            self.invoke("set", str(level))
            self.assertEqual(self.invoke("show")["level"], name)
        self.invoke("set", "4", ok=False)
        self.assertEqual(self.invoke("show")["level"], "strict")

    def test_protect(self):
        self.config.write_text("invalid")
        self.invoke("set", "2", ok=False)
        self.assertEqual(self.config.read_text(), "invalid")
        other = self.home / "other"
        self.config.rename(other)
        self.config.symlink_to(other)
        self.invoke("set", "2", ok=False)
        self.assertTrue(self.config.is_symlink())
        self.assertEqual(other.read_text(), "invalid")

    def scope(self, cwd, *args):
        script = Path(__file__).resolve().parents[1] / "skills/mivuo-codex-execution-guard/scripts/scope.py"
        output = subprocess.check_output([sys.executable, str(script), *args],
                                         env=dict(os.environ, CODEX_HOME=str(self.home)), cwd=cwd)
        return json.loads(output)

    def test_scope(self):
        a, b = (self.home.resolve() / name for name in ("one", "two"))
        (a / "sub").mkdir(parents=True)
        b.mkdir()
        state = {"local-projects": {"a": {"rootPaths": [str(a), str(b), str(a)]}}}
        (self.home / ".codex-global-state.json").write_text(json.dumps(state))
        self.assertEqual(self.scope(a / "sub")["roots"], [str(a)])
        self.assertEqual(self.scope(b, "--root", str(a))["roots"], [str(a)])
        self.assertEqual(self.scope(a, "--root", str(b / "missing"))["roots"], [])
        self.assertEqual(self.scope(self.home, "--projectless")["roots"], [str(a), str(b)])
        (a / "sub/.git").touch()
        self.assertEqual(self.scope(a / "sub")["roots"], [str(a / "sub")])

    def test_unknown_scope(self):
        (self.home / ".codex-global-state.json").write_text("broken")
        # In a project-local temporary directory, a real enclosing .git
        # would change the scenario from unknown to known project. Run the
        # original implementation with synthetic ancestor checks only.
        import runpy
        from unittest.mock import patch
        helper = runpy.run_path(str(Path(__file__).resolve().parents[1] / "skills/mivuo-codex-execution-guard/scripts/scope.py"))
        real = Path.exists
        with patch.object(Path,"exists",lambda path: False if path.name==".git" else real(path)):
            result = helper["resolve_scope"](self.home.resolve(),self.home.resolve(),[],False)
        self.assertEqual(result["mode"], "unknown")
        self.assertEqual(result["roots"], [])
        self.assertTrue(result["warnings"])

    @unittest.skipIf(sys.version_info < (3, 11), "tomllib")
    def test_config_scope(self):
        root = self.home.resolve() / "repo"
        root.mkdir()
        (self.home / "config.toml").write_text(f"[projects.'{root}']\n")
        self.assertEqual(self.scope(self.home, "--projectless")["roots"], [str(root)])
