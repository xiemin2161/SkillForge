"""Isolated tests for the repair skill's bounded, redacted diagnostic helper."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
API = runpy.run_path(str(ROOT / "skills/mivuo-dot-codex-repair/scripts/diagnose.py"))
GLOBALS = API["diagnose"].__globals__


class RepairDiagnosticTests(unittest.TestCase):
    def test_inventory_is_redacted_and_non_mutating(self):
        env = {"HTTP_PROXY": "http://hidden:private@proxy.example.test:9999",
               "http_proxy": "http://other.example.test:9999",
               "HTTPS_PROXY": "http://proxy.example.test:9999",
               "NO_PROXY": "hidden.example.test", "NODE_USE_ENV_PROXY": "1",
               "OPENAI_API_KEY": "fixture-secret", "NODE_OPTIONS": "fixture-preload"}
        before = dict(env)
        info = API["inventory"](env)
        self.assertEqual(env, before)
        self.assertTrue(info["shell_proxy_env"]["HTTP_PROXY"]["case_values_differ"])
        self.assertTrue(info["shell_env_proxy_enabled"])
        self.assertEqual(info["scope"], "diagnostic_process_only_not_desktop")
        out = json.dumps(info)
        for secret in ("hidden", "private", "9999", "proxy.example.test", "fixture-secret", "fixture-preload"):
            self.assertNotIn(secret, out)

    def test_default_does_not_run_network_or_node(self):
        args = API["parse_args"]([])
        with patch.dict(GLOBALS["os"].environ, {"NO_PROXY": "hidden.example.test"}, clear=True), \
             patch.dict(GLOBALS, {"get_version": lambda *a: self.fail("started node"),
                                  "listener": lambda *a: self.fail("opened socket"),
                                  "probe": lambda *a: self.fail("started network probe")}):
            result = API["diagnose"](args)
        self.assertEqual(result["network_probes"], {})
        self.assertFalse(result["network_probe_requested"])
        self.assertEqual(result["authenticated_application_recovery"], "not_tested")

    def test_isolated_child_environment(self):
        original = {"PATH": "dangerous", "NODE_OPTIONS": "preload",
                    "HTTPS_PROXY": "http://with-secret.example.test",
                    "NO_PROXY": "*.example.test", "OPENAI_API_KEY": "secret",
                    "NODE_TLS_REJECT_UNAUTHORIZED": "0", "SystemRoot": "example-windows"}
        direct = API["isolated_env"](original)
        self.assertEqual(direct, {"SystemRoot": "example-windows"})
        proxied = API["isolated_env"](original, 8411)
        self.assertEqual(proxied["HTTP_PROXY"], "http://127.0.0.1:8411")
        self.assertEqual(proxied["HTTPS_PROXY"], proxied["https_proxy"])
        self.assertEqual(proxied["NO_PROXY"], proxied["no_proxy"])
        self.assertEqual(proxied["NODE_USE_ENV_PROXY"], "1")
        for key in ("NODE_OPTIONS", "PATH", "OPENAI_API_KEY", "NODE_TLS_REJECT_UNAUTHORIZED"):
            self.assertNotIn(key, proxied)
        self.assertNotIn("with-secret", json.dumps(proxied))

    def test_probe_requires_explicit_scope(self):
        for args in (["--proxy-port", "8411"], ["--compare-default"], ["--probe"],
                     ["--timeout", "9999"], ["--node", "relative"], ["--verified-node"]):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                API["parse_args"](args)
            self.assertEqual(ctx.exception.code, 2)

    def test_node_path_and_independent_verification_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            node = root / ("node.exe" if os.name == "nt" else "node")
            node.write_text("fixture; never execute")
            node.chmod(0o700)
            other = root / "not-node"
            other.write_text("fixture")
            other.chmod(0o700)
            paths = [other, root / "missing" / "node"]
            # A real link is tested wherever the temporary filesystem permits creation.
            link = root / ("node" if os.name == "nt" else "node.exe")
            linked_parent = root / "linked-parent"
            try:
                link.symlink_to(node)
                paths.append(link)
                linked_parent.symlink_to(root, target_is_directory=True)
                paths.append(linked_parent / node.name)
            except OSError:
                if os.name != "nt":
                    raise
            self.assertTrue(API["node_file_allowed"](node))
            for path in paths:
                with self.subTest(path=path):
                    self.assertFalse(API["node_file_allowed"](path))
            with patch.object(GLOBALS["os"], "access", return_value=False):
                self.assertFalse(API["node_file_allowed"](node))
            approved = API["parse_args"](["--node", str(node), "--verified-node"])
            self.assertTrue(approved.verified_node)
            rejected = [["--node", str(node)]] + [["--node", str(x), "--verified-node"] for x in paths]
            for args in rejected:
                with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
                    API["parse_args"](args)
                self.assertEqual(ctx.exception.code, 2)
            with patch.object(GLOBALS["subprocess"], "run") as run:
                for path in paths:
                    self.assertIsNone(API["get_version"](path))
                    self.assertEqual(API["probe"](path, "proxy", 8, 8411), {"result": "node_path_invalid"})
                run.assert_not_called()
            approved.verified_node = False
            with patch.dict(GLOBALS, {"get_version": lambda *a: self.fail("unattested node executed")}):
                self.assertEqual(API["diagnose"](approved)["node_validation"], "rejected")

    def test_agent_version_gates(self):
        for version in ("22.21.0", "24.5.0", "24.24.0", "26.1.0"):
            self.assertTrue(API["agent_supported"](version))
        for version in ("22.20.0", "23.9.0", "24.4.9", "bad", None):
            self.assertFalse(API["agent_supported"](version))

    def test_probe_result_is_bounded_and_filters_untrusted_fields(self):
        out = {"result": "http_response", "code": None, "http_status": 401,
               "tls_verified": True, "ms": 900}
        fake = subprocess.CompletedProcess([], 0, stdout=json.dumps(out), stderr="secret stderr")
        with patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True}), \
             patch.object(GLOBALS["subprocess"], "run", return_value=fake) as run:
            result = API["probe"](Path("/example/node"), "proxy", 8, 8411)
        kwargs = run.call_args.kwargs
        self.assertEqual(kwargs["timeout"], 11)
        self.assertEqual(kwargs["env"]["HTTPS_PROXY"], "http://127.0.0.1:8411")
        self.assertIn("codex-cloud-backend.chatgpt.com", run.call_args.args[0][2])
        self.assertNotIn("stderr", json.dumps(result))
        self.assertEqual(result["http_status"], 401)
        self.assertTrue(result["tls_verified"])

        invalid = (
            {**out, "result": "upgrade", "http_status": 200},
            {**out, "http_status": 101},
            {**out, "http_status": 200, "code": "ETIMEDOUT"},
            {**out, "result": "error", "http_status": 200, "code": "ETIMEDOUT"},
            {**out, "tls_verified": "yes"},
            {**out, "result": "timeout", "http_status": None, "tls_verified": None, "code": "ECONNREFUSED"},
            {**out, "result": "error", "http_status": None, "tls_verified": None, "code": None},
            {**out, "result": "error", "http_status": None, "tls_verified": None, "code": "ETIMEDOUT", "ms": 99999},
            {**out, "raw": "sensitive"},
            {k: v for k, v in out.items() if k != "code"},
        )
        for raw in invalid:
            with self.subTest(raw=raw), patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True}), \
                 patch.object(GLOBALS["subprocess"], "run", return_value=subprocess.CompletedProcess([], 0, stdout=json.dumps(raw))):
                self.assertEqual(API["probe"](Path("/example/node"), "proxy", 8, 8411), {"result": "invalid_probe_result"})

    def test_failure_is_redacted_and_timeout_bounded(self):
        fake = subprocess.CompletedProcess([], 0, stdout=json.dumps({
            "result": "error", "http_status": None, "tls_verified": None, "ms": 8, "code": "private raw error"}))
        with patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True}), \
             patch.object(GLOBALS["subprocess"], "run", return_value=fake):
            result = API["probe"](Path("/example/node"), "proxy", 8, 8411)
            self.assertEqual(result["code"], "other")
            self.assertNotIn("private", json.dumps(result))
        with patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True}), \
             patch.object(GLOBALS["subprocess"], "run", side_effect=subprocess.TimeoutExpired(["fixture"], 11)):
            self.assertEqual(API["probe"](Path("/example/node"), "proxy", 8, 8411),
                             {"result": "timeout", "code": "subprocess_deadline"})

    def test_only_approved_comparison_and_no_false_recovery(self):
        args = argparse.Namespace(node=Path("/example/node"), verified_node=True,
                                  probe=True, proxy_port=8411, timeout=8, compare_default=False)
        calls = []
        def fake_probe(*a):
            calls.append(a[1])
            return {"result": "http_response", "http_status": 401, "tls_verified": True, "ms": 25}
        with patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True, "get_version": lambda *a: "24.24.0",
                                 "listener": lambda *a: True, "probe": fake_probe}):
            r = API["diagnose"](args)
            self.assertEqual(calls, ["proxy"])
            self.assertEqual(r["authenticated_application_recovery"], "not_tested")
            self.assertEqual(r["node_validation"], "path_checked_origin_attested_not_auto_verified")
            args.compare_default = True
            r = API["diagnose"](args)
            self.assertEqual(calls, ["proxy", "proxy", "default"])
        with patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True, "get_version": lambda *a: "24.4.0",
                                 "listener": lambda *a: self.fail("unsupported runtime opened socket"),
                                 "probe": fake_probe}):
            self.assertEqual(API["diagnose"](args)["network_probes"]["proxy"]["result"], "node_version_not_verified_supported")
        with patch.dict(GLOBALS, {"node_file_allowed": lambda *a: True, "get_version": lambda *a: "24.24.0",
                                 "listener": lambda *a: False, "probe": lambda *a: self.fail("unavailable proxy attempted network")}):
            self.assertEqual(API["diagnose"](args)["network_probes"]["proxy"]["result"], "loopback_listener_unreachable")


if __name__ == "__main__":
    unittest.main()
