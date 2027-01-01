import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/mivuo-agent-delegation-policy/scripts"
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))
from effective_mode import effective
from refresh_hook import message
sys.path.remove(str(SCRIPTS))


class EffectiveModeTests(unittest.TestCase):
    def test_existing_thread_reads_each_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            project = root / "project"
            project.mkdir()
            dot = root / "dot-mode"
            dot.mkdir()
            current = lambda: effective(root, project, "existing-thread", clock=lambda: 100)["mode"]
            self.assertEqual(current(), "on-demand")
            (dot / "global").write_text("on")
            self.assertEqual(current(), "dot")
            (dot / hashlib.sha256(str(project).encode()).hexdigest()).write_text("off")
            self.assertEqual(current(), "on-demand")
            (dot / hashlib.sha256(str(project).encode()).hexdigest()).unlink()
            self.assertEqual(current(), "dot")
            temporary = root / "temporary-delegation"
            temporary.mkdir()
            local = temporary / (hashlib.sha256(("existing-thread\0" + str(project)).encode()).hexdigest()+".json")
            local.write_text(json.dumps({"until": 101}))
            self.assertEqual(current(), "parallel")
            local.write_text(json.dumps({"until": 99}))
            self.assertEqual(current(), "dot")
            (temporary / "global.json").write_text(json.dumps({"until": 101}))
            self.assertEqual(current(), "parallel")
            (temporary / "global.json").unlink()
            self.assertEqual(current(), "dot")
            (dot / "global").unlink()
            self.assertEqual(current(), "on-demand")

    def test_hook_context(self):
        for event in ("UserPromptSubmit", "SessionStart", "PreToolUse"):
            result = message(event)["hookSpecificOutput"]
            self.assertEqual(result["hookEventName"], event)
            self.assertIn("effective_mode.py", result["additionalContext"])
            self.assertIn("mode=dot", result["additionalContext"])
        self.assertEqual(message("Stop"), {})
