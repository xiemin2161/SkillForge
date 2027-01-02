"""Pure synthetic classification and public-case documentation regressions."""
import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/mivuo-dot-codex-repair/scripts/classify.py"
API = runpy.run_path(str(SCRIPT))


def perms(**kw):
    return dict(case="effective_permissions", same_scope=True, current_turn_evidence=True,
                saved_full_access=True, policy="allows_saved", gate="sandbox_execution",
                sandbox="workspace-write", approval="on-request", checkpoint_safe=True,
                pending_write=False, new_turn=None) | kw


def fresh(**kw):
    return dict(same_thread=True, new_turn_verified=True, current_turn_evidence=True,
                policy="allows_saved", sandbox="danger-full-access", approval="never",
                ordinary_operation_verified=True) | kw


def sample(result, elapsed=1000, limit=30000):
    return dict(result=result, elapsed_ms=elapsed, limit_ms=limit)


def gui(**kw):
    return dict(case="gui_timeout", same_device=True, first_probe=sample("timeout_reset", 30001),
                inventory_retest=sample("usable", 41000, 45000),
                target_retest=sample("usable", 14000, 60000), target_matches_requested=True,
                retest_session_verified=True, native_read=True, native_send=None, mutation_unknown=False) | kw


class PublicCaseClassificationTests(unittest.TestCase):
    def assert_class(self, data, outcome, step=None):
        output = API["classify"](data)
        self.assertEqual(output["outcome"], outcome)
        if step is not None:
            self.assertEqual(output["next_step"], step)
        for key in ("host_probe_executed", "changes_applied", "root_cause_established",
                    "authorization_granted"):
            self.assertFalse(output[key])
        return output

    def test_mismatch_not_authorization_and_genuine_gate(self):
        self.assert_class(perms(), "effective_mode_mismatch",
                          "user_may_stop_only_current_turn_after_confirmation")
        for gate in ("tool_permission", "high_risk_action"):
            self.assert_class(perms(gate=gate), "respect_actual_approval_or_policy")
        self.assert_class(perms(policy="restricts"), "respect_actual_approval_or_policy")

    def test_stale_or_unknown_scope_not_mismatch(self):
        for key, values in (("same_scope", (None, False)), ("current_turn_evidence", (False, None)),
                            ("saved_full_access", (False, None)), ("policy", ("unknown",)),
                            ("gate", ("other", "unknown"))):
            for value in values:
                self.assert_class(perms(**{key: value}), "insufficient_or_different_layer")
        self.assert_class(perms(sandbox="read-only"), "different_effective_mode")
        self.assert_class(perms(sandbox="danger-full-access", approval="never"),
                          "effective_mode_already_matches")

    def test_unknown_checkpoint_or_pending_write_blocks_repeat(self):
        for data in (perms(checkpoint_safe=False), perms(checkpoint_safe=None),
                     perms(pending_write=True), perms(pending_write=None)):
            self.assert_class(data, "effective_mode_mismatch_in_flight",
                              "preserve_checkpoint_reconcile_no_resubmit")

    def test_same_real_new_turn_only(self):
        self.assert_class(perms(new_turn=fresh()), "same_thread_turn_mode_recovered")
        for ch in ({"same_thread": False}, {"same_thread": None}, {"new_turn_verified": False},
                   {"current_turn_evidence": False}, {"policy": "restricts"}, {"policy": "unknown"},
                   {"sandbox": "workspace-write"}, {"approval": "on-request"},
                   {"ordinary_operation_verified": None}, {"ordinary_operation_verified": False}):
            self.assert_class(perms(new_turn=fresh(**ch)), "new_turn_not_verified")
        self.assert_class(perms(new_turn=fresh(), pending_write=True),
                          "effective_mode_restored_write_state_unresolved")

    def test_gui_native_success_independent_target_scope(self):
        result = self.assert_class(gui(), "gui_read_recovered", "read_only_recovery_not_root_cause")
        self.assertEqual(result["native_read"], "observed_success")
        self.assertEqual(result["native_send"], "not_verified")
        for value in (None, False):
            self.assert_class(gui(target_matches_requested=value), "other_target_only_readable")
            self.assert_class(gui(retest_session_verified=value), "gui_observation_session_unverified")
            self.assert_class(gui(same_device=value), "insufficient_device_binding")
        self.assertEqual(self.assert_class(gui(native_read=False), "gui_read_recovered")["native_read"],
                         "observed_failure")
        self.assert_class(gui(native_send=True), "gui_read_recovered")

    def test_gui_inventory_does_not_equal_window_success(self):
        self.assert_class(gui(target_retest=None), "gui_inventory_only_recovered")
        self.assert_class(gui(target_retest=sample("partial")), "gui_inventory_only_recovered")
        self.assert_class(gui(target_retest=sample("timeout")), "gui_target_still_unavailable",
                          "stop_repeated_calls_consider_supported_recovery")
        self.assert_class(gui(inventory_retest=None, target_retest=None), "gui_timeout_observed")
        self.assert_class(gui(inventory_retest=sample("timeout"), target_retest=sample("transport_closed")),
                          "gui_timeout_unresolved")
        self.assert_class(gui(first_probe=sample("usable")), "gui_failure_not_established")

    def test_possible_unknown_ui_mutation_stops_retry_even_with_read_success(self):
        for unknown in (True, None):
            self.assert_class(gui(mutation_unknown=unknown, native_send=True),
                              "possible_unconfirmed_mutation", "reconcile_real_state_before_retry")

    def test_reject_sensitive_or_schema_extra_fields(self):
        invalid = (perms(secret="not-disclosed"), perms(policy="private-raw-policy"),
                   perms(saved_full_access=1), perms(same_scope="true"), perms(new_turn={"untrusted": True}),
                   gui(first_probe=sample("timeout", 0)), gui(first_probe=sample("timeout", True)),
                   gui(first_probe=sample("timeout", 7.5)), gui(first_probe=sample("timeout", 3600001)),
                   gui(target_retest=sample("not_tested")), gui(target_retest={"result": "usable"}),
                   gui(target_retest=sample("hidden raw error")), gui(native_send=0), {"case": "unknown"})
        for broken in invalid:
            with self.subTest(broken=broken), self.assertRaises(API["InvalidObservation"]):
                API["classify"](broken)

    def test_cli_output_redacted_and_rejects_duplicate_or_oversized_input(self):
        def run(data):
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], input=data, capture_output=True,
                                  text=True, timeout=5, check=False)
        ok = run(json.dumps(gui(native_send=True)))
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(json.loads(ok.stdout)["outcome"], "gui_read_recovered")
        self.assertEqual(ok.stderr, "")
        for raw in (json.dumps(perms(secret="SENSITIVE_TEST_FIXTURE")), '{"case":"effective_permissions","case":"gui_timeout"}',
                    '"' + "SENSITIVE_TEST_FIXTURE" * 1000 + '"', "{broken", ""):
            rejected = run(raw)
            self.assertEqual(rejected.returncode, 2)
            self.assertEqual(json.loads(rejected.stdout), {"error": "invalid_redacted_observation"})
            self.assertEqual(rejected.stderr, "")
            self.assertNotIn("SENSITIVE_TEST_FIXTURE", rejected.stdout)

    def test_reference_examples_are_offline_valid_and_old_probe_remains(self):
        ref = (SCRIPT.parent.parent / "references/turn-and-window.md").read_text()
        inputs = [line for line in ref.splitlines() if line.startswith('{"case":')]
        self.assertEqual(len(inputs), 2)
        self.assertEqual([API["classify"](json.loads(line))["outcome"] for line in inputs],
                         ["effective_mode_mismatch", "gui_read_recovered"])
        for issue in (21839, 63033, 45279, 49662, 64568, 38700):
            self.assertIn(f"https://github.com/openai/codex/issues/{issue}", ref)
        skill = (SCRIPT.parent.parent / "SKILL.md").read_text()
        self.assertIn("version: \"2.0.1\"", skill)
        self.assertIn("讨论", skill)
        self.assertIn("引用", skill)
        self.assertIn("references/turn-and-window.md", skill)
        self.assertIn("scripts/diagnose.py", skill)


    def test_multiple_device_recovery_case_remains_bounded(self):
        ref = (SCRIPT.parent.parent / "references/recovery.md").read_text()
        case = ref.split("另一轮维护中", 1)[1].split("## 确认执行前提", 1)[0]
        for marker in ("10 秒", "HTTP 200", "0.53 秒", "Doctor 全部 4 项",
                       "HTTP 101", "60 秒", "turnId", "写入未验",
                       "不等于十一项写入", "临时预览前台", "重投不确定旧消息"):
            self.assertIn(marker, case)
        for marker in ("大小写冲突先核", "不得复制上一台或硬编码",
                       "不自动授权正常退出或写入", "保留用户既有例外",
                       "NO_PROXY", "no_proxy"):
            self.assertIn(marker, ref)
        for private_data in ("mac" + " studio", "127.0.0." + "1:789" + "7",
                             "xiemin" + "deMac", "jifeng" + "deMac",
                             "PID" + "56198", "PID" + "83347"):
            self.assertNotIn(private_data.casefold(), case.casefold())
        self.assertNotRegex(case, r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


if __name__ == "__main__":
    unittest.main()
