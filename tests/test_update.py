import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import runpy
import shutil
import tempfile
import unittest
from unittest.mock import patch

HELPER_PATH = Path(__file__).resolve().parents[1] / "skills/skillforge-update/scripts/update.py"
H = runpy.run_path(str(HELPER_PATH))


def package(name, version=None, note=""):
    metadata = f'\nmetadata:\n  version: "{version}"' if version else ""
    return {
        "SKILL.md": f"---\nname: {name}\ndescription: test{metadata}\n---\n{note}\n".encode(),
        "README.md": b"Documentation",
    }


def fingerprint(files):
    return {path: {"sha256": hashlib.sha256(data).hexdigest(), "executable": False}
            for path, data in files.items()}


class Source:
    revision = "a" * 40

    def __init__(self):
        self.skills = {}
        self.payloads = {}

    def add(self, name):
        first = package(name, "1.0.0")
        latest = package(name, "1.1.0", "new")
        self.skills[name] = {
            "version": "1.1.0",
            "versions": {"1.0.0": fingerprint(first), "1.1.0": fingerprint(latest)},
            "legacy": [fingerprint(package(name))],
        }
        for path, data in latest.items():
            self.payloads[f"skills/{name}/{path}"] = data

    def read(self, path):
        if path == "manifest.json":
            return json.dumps({"schema": 1, "skills": self.skills}).encode()
        return self.payloads[path]


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve() / "skills"
        self.root.mkdir()
        self.source = Source()
        for name in ("one", "two", "three"):
            self.source.add(name)

    def install(self, name, version, note=""):
        directory = self.root / name
        directory.mkdir()
        for path, data in package(name, version, note).items():
            (directory / path).write_bytes(data)
        return directory

    def run_update(self, apply=True):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            status = H["run_updates"](self.root, self.source, apply)
        return status, output.getvalue()

    def test_check_update_idempotence_and_rollback(self):
        one = self.install("one", "1.0.0")
        before = H["scan_files"](one)
        result, output = self.run_update(False)
        self.assertEqual(result, 0)
        self.assertIn("可更新", output)
        self.assertEqual(H["scan_files"](one), before)
        base = self.root.parent / "skillforge-backups"
        self.assertFalse(base.exists())
        self.assertEqual(self.run_update()[0], 0)
        self.assertEqual(H["scan_files"](one), self.source.skills["one"]["versions"]["1.1.0"])
        backups = list(base.iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual(H["scan_files"](backups[0] / "original"), before)
        self.assertFalse((self.root / "two").exists())
        result, output = self.run_update()
        self.assertEqual(result, 0)
        self.assertIn("已是最新", output)
        self.assertEqual(list(base.iterdir()), backups)
        H["rollback"](self.root, backups[0].name)
        self.assertEqual(H["scan_files"](one), before)
        self.assertEqual(len(list(base.iterdir())), 2)

    def test_legacy_custom_and_corrupt_download_independent(self):
        one = self.install("one", None)
        two = self.install("two", "1.0.0", "local custom")
        three = self.install("three", "1.0.0")
        before_two = H["scan_files"](two)
        before_three = H["scan_files"](three)
        self.source.payloads["skills/three/README.md"] = b"corrupt"
        result, output = self.run_update()
        self.assertEqual(result, 1)
        self.assertIn("legacy -> 1.1.0", output)
        self.assertIn("校验失败", output)
        self.assertEqual(H["scan_files"](one), self.source.skills["one"]["versions"]["1.1.0"])
        self.assertEqual(H["scan_files"](two), before_two)
        self.assertEqual(H["scan_files"](three), before_three)

    def test_known_skill_md_only_legacy_migrates(self):
        one = self.install("one", None)
        (one / "README.md").unlink()
        self.source.skills["one"]["legacy"].append(fingerprint({"SKILL.md": package("one")["SKILL.md"]}))
        before = H["scan_files"](one)
        self.assertEqual(self.run_update()[0], 0)
        self.assertEqual(H["scan_files"](one), self.source.skills["one"]["versions"]["1.1.0"])
        original = next((self.root.parent / "skillforge-backups").iterdir()) / "original"
        self.assertEqual(H["scan_files"](original), before)

    def test_initial_published_skill_md_only_fingerprints(self):
        manifest = json.loads((HELPER_PATH.parents[3] / "manifest.json").read_bytes())
        initial = {
            "codex-config-optimize": "ff00ffc5796fc78e9a3feb9bf10926f237b63da4d64fa2bc9fa7010718f4aab0",
            "conversation-handoff": "7c7f01c8953636332e533aebd8a15dc4dad53591e16738ef1a8088edfa8c1316",
        }
        for name, digest in initial.items():
            self.assertIn({"SKILL.md": {"sha256": digest, "executable": False}},
                          manifest["skills"][name]["legacy"])

    def test_unknown_legacy_and_newer_local_unchanged(self):
        one = self.install("one", None, "unknown old")
        two = self.install("two", "2.0.0")
        before_one = H["scan_files"](one)
        before_two = H["scan_files"](two)
        result, _ = self.run_update()
        self.assertEqual(result, 1)
        self.assertEqual(H["scan_files"](one), before_one)
        self.assertEqual(H["scan_files"](two), before_two)
        self.assertFalse((self.root.parent / "skillforge-backups").exists())

    def test_symlink_and_path_traversal(self):
        one = self.install("one", "1.0.0")
        outside = self.root.parent / "outside"
        outside.write_bytes(b"private")
        (one / "local-link").symlink_to(outside)
        result, output = self.run_update()
        self.assertEqual(result, 1)
        self.assertIn("软链接", output)
        self.assertTrue((one / "local-link").is_symlink())
        self.assertEqual(outside.read_bytes(), b"private")
        malicious = self.source.skills["one"]["versions"]["1.1.0"]
        malicious["../outside"] = copy.deepcopy(malicious["README.md"])
        with self.assertRaises(H["UpdateError"]):
            self.run_update()

    def test_rollback_preserves_later_custom_changes(self):
        one = self.install("one", "1.0.0")
        self.assertEqual(self.run_update()[0], 0)
        backup = next((self.root.parent / "skillforge-backups").iterdir())
        (one / "README.md").write_bytes(b"later local edit")
        with self.assertRaises(H["UpdateError"]):
            H["rollback"](self.root, backup.name)
        self.assertEqual((one / "README.md").read_bytes(), b"later local edit")

    def test_failed_switch_restores_original(self):
        one = self.install("one", "1.0.0")
        before = H["scan_files"](one)
        rename = Path.rename

        def failing_rename(path, target):
            if path.parent.name.startswith("stage-"):
                raise OSError("simulated replacement failure")
            return rename(path, target)

        with patch.object(Path, "rename", failing_rename):
            result, _ = self.run_update()
        self.assertEqual(result, 1)
        self.assertEqual(H["scan_files"](one), before)

    def test_github_commit_pinning(self):
        calls = []

        def fake_fetch(url):
            calls.append(url)
            if url.endswith("/commits/main"):
                return json.dumps({"sha": "b" * 40}).encode()
            return b"test"

        source_type = H["GitHubSource"]
        with patch.dict(source_type.__init__.__globals__, {"fetch": fake_fetch}):
            source = source_type()
            self.assertEqual(source.read("manifest.json"), b"test")
            self.assertEqual(source.read("skills/one/SKILL.md"), b"test")
        self.assertEqual(calls, [
            "https://api.github.com/repos/xiemin2161/SkillForge/commits/main",
            f"https://raw.githubusercontent.com/xiemin2161/SkillForge/{'b' * 40}/manifest.json",
            f"https://raw.githubusercontent.com/xiemin2161/SkillForge/{'b' * 40}/skills/one/SKILL.md",
        ])


if __name__ == "__main__":
    unittest.main()
