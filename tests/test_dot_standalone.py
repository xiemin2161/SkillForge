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
        script = ROOT / "skills/mivuo-dot-imagegen/scripts/directory.py"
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
            skill = ROOT / "skills" / ("mivuo-"+name)
            self.assertTrue((skill / "references/dot-runtime.md").is_file())
            instructions = (skill / "SKILL.md").read_text()
            self.assertIn("references/dot-runtime.md", instructions)
            self.assertNotIn("dot-delegate", instructions)

class CanonicalRouteCompatibility(unittest.TestCase):
    def test_new_installation_route_document_matches_original_machine_tokens(self):
        import tempfile,os,subprocess
        install=(ROOT/"tools/INSTALLATION.md").read_text()
        for old in ("dot-imagegen","dot-video"):
            script=ROOT/"skills"/("mivuo-"+old)/"scripts/directory.py"
            with tempfile.TemporaryDirectory() as home:
                env=dict(os.environ,CODEX_HOME=home,PYTHONDONTWRITEBYTECODE="1")
                subprocess.run([sys.executable,"-B",str(script),"enable","--global"],env=env,check=True,capture_output=True)
                result=subprocess.check_output([sys.executable,"-B",str(script),"route","--global"],env=env,text=True).strip()
            self.assertEqual(result,old)
            self.assertIn("脚本机器码仍返回 "+old+" 时",install)
            self.assertIn("新版技能ID mivuo-"+old,install)
