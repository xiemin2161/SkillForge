#!/usr/bin/env python3
"""Classify manually attested, redacted observations; never operates a host."""
import json
import sys

MAX_INPUT_BYTES = 8192
SANDBOXES = ("workspace-write", "read-only", "danger-full-access", "other", "unknown")
APPROVALS = ("on-request", "never", "on-failure", "other", "unknown")
GATES = ("sandbox_execution", "tool_permission", "high_risk_action", "other", "unknown")
FAILURES = ("timeout_reset", "timeout", "transport_closed")
PROBES = FAILURES + ("usable", "partial", "not_tested")


class InvalidObservation(ValueError):
    """No raw input is included in errors."""


def require(ok):
    if not ok:
        raise InvalidObservation("invalid redacted observation schema")


def obj(value, names):
    require(type(value) is dict and set(value) == set(names.split()))
    return value


def tri(value):
    require(value is None or type(value) is bool)
    return value


def choice(value, choices):
    require(type(value) is str and value in choices)
    return value


def mode(x):
    choice(x["sandbox"], SANDBOXES)
    choice(x["approval"], APPROVALS)


def classify_permissions(x):
    obj(x, "case same_scope current_turn_evidence saved_full_access policy gate sandbox approval checkpoint_safe pending_write new_turn")
    for key in ("same_scope", "current_turn_evidence", "saved_full_access", "checkpoint_safe", "pending_write"):
        tri(x[key])
    choice(x["policy"], ("allows_saved", "restricts", "unknown"))
    choice(x["gate"], GATES)
    mode(x)
    nxt = x["new_turn"]
    if nxt is not None:
        obj(nxt, "same_thread new_turn_verified current_turn_evidence policy sandbox approval ordinary_operation_verified")
        for key in ("same_thread", "new_turn_verified", "current_turn_evidence", "ordinary_operation_verified"):
            tri(nxt[key])
        choice(nxt["policy"], ("allows_saved", "restricts", "unknown"))
        mode(nxt)
    if x["policy"] == "restricts" or x["gate"] in ("tool_permission", "high_risk_action"):
        return "respect_actual_approval_or_policy", "no_permission_change"
    if not (x["same_scope"] is True and x["current_turn_evidence"] is True
            and x["saved_full_access"] is True and x["policy"] == "allows_saved"
            and x["gate"] == "sandbox_execution"):
        return "insufficient_or_different_layer", "verify_effective_scope_read_only"
    if (x["sandbox"], x["approval"]) == ("danger-full-access", "never"):
        return "effective_mode_already_matches", "diagnose_actual_denial_separately"
    if (x["sandbox"], x["approval"]) != ("workspace-write", "on-request"):
        return "different_effective_mode", "verify_official_policy_and_scope"
    if nxt is not None:
        if (nxt["same_thread"] is True and nxt["new_turn_verified"] is True
                and nxt["current_turn_evidence"] is True and nxt["policy"] == "allows_saved"
                and (nxt["sandbox"], nxt["approval"]) == ("danger-full-access", "never")
                and nxt["ordinary_operation_verified"] is True):
            if x["pending_write"] is not False:
                return "effective_mode_restored_write_state_unresolved", "reconcile_original_operation_only"
            return "same_thread_turn_mode_recovered", "report_limited_actual_recovery"
        return "new_turn_not_verified", "stop_repeated_restarts_check_scope"
    if x["pending_write"] is not False or x["checkpoint_safe"] is not True:
        return "effective_mode_mismatch_in_flight", "preserve_checkpoint_reconcile_no_resubmit"
    return "effective_mode_mismatch", "user_may_stop_only_current_turn_after_confirmation"


def probe(value):
    if value is None:
        return "not_tested"
    obj(value, "result elapsed_ms limit_ms")
    status = choice(value["result"], PROBES)
    for key in ("elapsed_ms", "limit_ms"):
        require(type(value[key]) is int and 0 < value[key] <= 3600000)
    require(status != "not_tested")  # use null when no actual observation
    return status


def classify_gui(x):
    obj(x, "case same_device first_probe inventory_retest target_retest target_matches_requested retest_session_verified native_read native_send mutation_unknown")
    for key in ("same_device", "target_matches_requested", "retest_session_verified", "native_read", "native_send", "mutation_unknown"):
        tri(x[key])
    initial, inventory, target = (probe(x[k]) for k in ("first_probe", "inventory_retest", "target_retest"))
    if x["mutation_unknown"] is not False:
        return "possible_unconfirmed_mutation", "reconcile_real_state_before_retry"
    if x["same_device"] is not True:
        return "insufficient_device_binding", "verify_target_read_only"
    if initial not in FAILURES:
        return "gui_failure_not_established", "report_only_actual_observations"
    if target == "usable" and x["target_matches_requested"] is True and x["retest_session_verified"] is True:
        return "gui_read_recovered", "read_only_recovery_not_root_cause"
    if target == "usable" and x["target_matches_requested"] is not True:
        return "other_target_only_readable", "verify_requested_target_read_only"
    if (target == "usable" or inventory == "usable") and x["retest_session_verified"] is not True:
        return "gui_observation_session_unverified", "verify_actual_new_tool_session"
    if inventory == "usable" and target in FAILURES:
        return "gui_target_still_unavailable", "stop_repeated_calls_consider_supported_recovery"
    if inventory == "usable":
        return "gui_inventory_only_recovered", "single_target_read_only_if_needed"
    if inventory in FAILURES or target in FAILURES:
        return "gui_timeout_unresolved", "stop_repeated_calls_consider_supported_recovery"
    return "gui_timeout_observed", "reset_supported_session_then_bounded_read_only"


def classify(x):
    require(type(x) is dict and x.get("case") in ("effective_permissions", "gui_timeout"))
    case = x["case"]
    outcome, next_step = (classify_permissions(x) if case == "effective_permissions" else classify_gui(x))
    result = {"schema": 1, "case": case, "outcome": outcome, "next_step": next_step,
              "host_probe_executed": False, "changes_applied": False,
              "root_cause_established": False, "authorization_granted": False}
    if case == "gui_timeout":
        for key in ("native_read", "native_send"):
            result[key] = ("observed_success" if x[key] is True else
                           "observed_failure" if x[key] is False else "not_verified")
    return result


def unique_object(pairs):
    values = {}
    for k, v in pairs:
        require(k not in values)
        values[k] = v
    return values


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        require(len(raw) <= MAX_INPUT_BYTES)
        request = json.loads(raw, object_pairs_hook=unique_object)
        result = classify(request)
    except (InvalidObservation, ValueError, TypeError, RecursionError):
        print('{"error":"invalid_redacted_observation"}')
        return 2
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
