import contextlib
import hashlib
import io
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class DotStandaloneTests(unittest.TestCase):
    def test_image_route_without_dispatch_skill(self):
        script = ROOT / "skills/dot-imagegen/scripts/directory.py"
        with tempfile.TemporaryDirectory() as temp, patch.object(Path, "home", return_value=Path(temp)):
            project = Path(temp).resolve()
            def run(action, *scope):
                with patch.object(sys, "argv", [str(script), action, *scope]), contextlib.redirect_stdout(io.StringIO()) as result:
                    runpy.run_path(str(script), run_name="__main__")
                return result.getvalue().strip()

            self.assertEqual(run("route", "--global"), "default")
            self.assertEqual(run("enable", "--global"), "dot-imagegen")
            self.assertEqual(run("route", "--project", str(project)), "dot-imagegen")
            self.assertEqual(run("disable", "--project", str(project)), "default")
            self.assertEqual(run("inherit", "--project", str(project)), "dot-imagegen")
            self.assertEqual(run("inherit", "--global"), "default")
            # Settings from a separately installed dispatch skill remain readable.
            dispatch = project / ".codex/dot-mode"
            dispatch.mkdir(parents=True)
            (dispatch / "global").write_text("on")
            self.assertEqual(run("route", "--project", str(project)), "dot-imagegen")
            key = hashlib.sha256(str(project).encode()).hexdigest()
            (dispatch / key).write_text("off")
            self.assertEqual(run("route", "--project", str(project)), "default")
            self.assertEqual(run("enable", "--project", str(project)), "dot-imagegen")

    def test_each_skill_has_own_runtime_instructions(self):
        for name in ("agent-delegation-policy", "dot-imagegen"):
            skill = ROOT / "skills" / name
            self.assertTrue((skill / "references/dot-runtime.md").is_file())
            instructions = (skill / "SKILL.md").read_text()
            self.assertIn("references/dot-runtime.md", instructions)
            self.assertNotIn("dot-delegate", instructions)
