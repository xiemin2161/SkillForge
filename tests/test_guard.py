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
        script = Path(__file__).resolve().parents[1] / "skills/codex-execution-guard/scripts/guard.py"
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
