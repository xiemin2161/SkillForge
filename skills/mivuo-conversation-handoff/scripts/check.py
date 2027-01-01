#!/usr/bin/env python3
"""Pure current-dialog handoff decision protocol; stdin JSON only, no host or file access."""
import datetime as dt
import hashlib
import json
import re
import sys

METRICS = ("turns", "compactions", "context_percent")
DEFAULT = {"turns": (30, 45), "compactions": (3, 5), "context_percent": (75, 90)}
KEY = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")
UTC = dt.timezone.utc
MAX_EVENTS = 20000


def exact(data, keys):
    if not isinstance(data, dict) or set(data) != set(keys):
        raise ValueError("invalid shape")
    return data


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid integer")
    return value


def choice(value, options):
    if not isinstance(value, str) or value not in options:
        raise ValueError("invalid choice")
    return value


def token(value):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise ValueError("invalid opaque identifier")
    return value


def stamp(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z", value):
        raise ValueError("invalid UTC timestamp")
    return dt.datetime.fromisoformat(value[:-1] + "+00:00")


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def normalize_config(config):
    exact(config, ("mode", "revision", "combine", "thresholds", "paused", "snooze_until"))
    mode = choice(config["mode"], ("off", "remind", "auto"))
    integer(config["revision"], 0, 1000000)
    if mode != "off" and config["revision"] == 0:
        raise ValueError("explicit user configuration revision required")
    choice(config["combine"], ("any", "all"))
    if type(config["paused"]) is not bool:
        raise ValueError("invalid paused value")
    if config["snooze_until"] is not None:
        stamp(config["snooze_until"])
    ts = config["thresholds"]
    if ts is None:
        ts = {key: {"soft": pair[0], "hard": pair[1]} for key, pair in DEFAULT.items()}
    if not isinstance(ts, dict) or not ts or not set(ts) <= set(METRICS):
        raise ValueError("invalid selected metrics")
    for metric, threshold in ts.items():
        exact(threshold, ("soft", "hard"))
        cap = 100 if metric == "context_percent" else MAX_EVENTS
        lo = integer(threshold["soft"], 1, cap)
        integer(threshold["hard"], lo, cap)
    return {**config, "thresholds": ts}


def evaluate_metadata(metadata, scope):
    exact(metadata, ("scope", "observed_at", "coverage", "events", "usage"))
    if token(metadata["scope"]) != scope:
        raise ValueError("scope mismatch")
    stamp(metadata["observed_at"])
    coverage = exact(metadata["coverage"], ("turns", "compactions"))
    for value in coverage.values():
        choice(value, ("complete_current_conversation", "unknown"))
    events = metadata["events"]
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError("event cap")
    seen = {}
    completed = set()
    compressed = set()
    for event in events:
        if not isinstance(event, dict):
            raise ValueError("invalid event")
        kind = choice(event.get("kind"), ("turn", "compaction"))
        fields = ("id", "kind", "scope", "status") + (("logical_turn_id", "initiator") if kind == "turn" else ())
        exact(event, fields)
        identifier = token(event["id"])
        category = choice(event["scope"], ("main", "child"))
        status = choice(event["status"], ("completed", "started", "failed", "cancelled"))
        if identifier in seen and seen[identifier] != event:
            raise ValueError("conflicting event identity")
        seen[identifier] = event
        if kind == "turn":
            logical = token(event["logical_turn_id"])
            actor = choice(event["initiator"], ("user", "tool", "agent", "system"))
            if category == "main" and actor == "user" and status == "completed":
                completed.add(logical)
        elif category == "main" and status == "completed":
            compressed.add(identifier)
    counts = {
        "turns": len(completed) if coverage["turns"] == "complete_current_conversation" else None,
        "compactions": len(compressed) if coverage["compactions"] == "complete_current_conversation" else None,
        "context_percent": None,
    }
    usage = metadata["usage"]
    if usage is not None:
        exact(usage, ("scope", "actual_input_tokens", "context_window_tokens", "observed_at"))
        if token(usage["scope"]) != scope or stamp(usage["observed_at"]) != stamp(metadata["observed_at"]):
            raise ValueError("usage does not match latest snapshot")
        numerator = integer(usage["actual_input_tokens"], 0, 2**53-1)
        denominator = integer(usage["context_window_tokens"], 1, 2**53-1)
        if numerator > denominator:
            raise ValueError("invalid usage ratio")
        counts["context_percent"] = (numerator, denominator)
    return counts


def compare(metric, value, threshold):
    if value is None:
        return None
    if metric == "context_percent":
        return value[0] * 100 >= threshold * value[1]
    return value >= threshold


def combine(values, op):
    if op == "any":
        return True if True in values else None if None in values else False
    return False if False in values else None if None in values else True


def policy_digest(config):
    return digest({key: config[key] for key in ("mode", "combine", "thresholds")})


def intent_digest(scope, revision, config_hash, policy_hash, action, level):
    # The reservation is bound to the exact control and policy that authorized
    # it, independently of any later authorized control change.
    return digest([scope, revision, config_hash, policy_hash, action, level])


def empty_state(scope):
    return {"schema": 1, "scope": scope, "config_revision": 0, "observed_at": None,
            "counts": None, "last_observed_counts": None, "config_sha256": None, "policy_sha256": None, "soft_acked": None, "hard_acked": None, "pending": None, "handoff_started": None, "retired_notify": None}


def validate_state(state, scope):
    exact(state, empty_state(scope))
    if type(state["schema"]) is not int or state["schema"] != 1 or state["scope"] != scope:
        raise ValueError("state scope")
    integer(state["config_revision"], 0, 1000000)
    if state["observed_at"] is not None:
        stamp(state["observed_at"])
    for name in ("counts", "last_observed_counts"):
        counts = state[name]
        if counts is None:
            continue
        exact(counts, METRICS)
        if state["observed_at"] is None:
            raise ValueError("missing observation")
        for metric in ("turns", "compactions"):
            if counts[metric] is not None:
                integer(counts[metric], 0, MAX_EVENTS)
        ratio = counts["context_percent"]
        if ratio is not None:
            if not isinstance(ratio, list) or len(ratio) != 2:
                raise ValueError("invalid ratio state")
            integer(ratio[1], 1, 2**53-1)
            integer(ratio[0], 0, ratio[1])
    for key in ("config_sha256", "policy_sha256", "soft_acked", "hard_acked", "handoff_started", "retired_notify"):
        if state[key] is not None and (not isinstance(state[key], str) or not re.fullmatch(r"[a-f0-9]{64}", state[key])):
            raise ValueError("invalid receipt id")
    if state["pending"] is not None:
        p = exact(state["pending"], ("id", "action", "level", "revision", "config_sha256", "policy_sha256"))
        for key in ("id", "config_sha256", "policy_sha256"):
            if not isinstance(p[key], str) or not re.fullmatch(r"[a-f0-9]{64}", p[key]):
                raise ValueError("invalid pending receipt hash")
        choice(p["action"], ("notify", "handoff"))
        choice(p["level"], ("soft", "hard", "force"))
        integer(p["revision"], 0, 1000000)
    if (state["observed_at"] is None) != (state["last_observed_counts"] is None) or (state["observed_at"] is None) != (state["counts"] is None):
        raise ValueError("observation state consistency")
    if state["pending"] is not None:
        p = state["pending"]
        if (p["revision"] > state["config_revision"] or state["config_sha256"] is None
                or (p["revision"] == state["config_revision"] and p["config_sha256"] != state["config_sha256"])
                or (p["revision"] == state["config_revision"] and p["action"] == "notify" and p["policy_sha256"] != state["policy_sha256"])
                or p["id"] != intent_digest(scope, p["revision"], p["config_sha256"], p["policy_sha256"], p["action"], p["level"])
                or (p["action"] == "notify" and p["level"] == "force")
                or (p["action"] == "handoff" and p["level"] == "soft")):
            raise ValueError("pending receipt consistency")
    if state["config_revision"] > 0 and state["config_sha256"] is None:
        raise ValueError("missing accepted control hash")
    if state["handoff_started"] is not None and state["pending"] is not None:
        raise ValueError("already handed off")
    return state


def decide(request):
    exact(request, ("schema", "scope", "now", "config", "metadata", "state", "operation"))
    if type(request["schema"]) is not int or request["schema"] != 1:
        raise ValueError("invalid schema")
    scope = token(request["scope"])
    now = stamp(request["now"])
    cfg = normalize_config(request["config"])
    old = request["state"]
    s = validate_state(old, scope) if old is not None else empty_state(scope)
    # Roundtrip so input/output and direct Python calls remain identical.
    s = json.loads(canonical(s))
    expected = digest(old)
    op = request["operation"]
    if not isinstance(op, dict):
        raise ValueError("invalid operation")
    kind = choice(op.get("kind"), ("check", "force", "ack"))
    exact(op, ("kind", "id", "outcome") if kind == "ack" else ("kind",))
    if cfg["revision"] < s["config_revision"]:
        raise ValueError("stale configuration")
    cfg_hash = digest(cfg)
    if cfg["revision"] == s["config_revision"] and s["config_sha256"] is not None and cfg_hash != s["config_sha256"]:
        raise ValueError("same configuration revision conflict")
    # Every valid return, including receipt reconciliation, pending reservation
    # or completed handoff, must advance the latest accepted control in the
    # same CAS state. Old intent fields stay independent and cannot overwrite
    # a user's more recent pause/close or other revocation.
    s["config_revision"] = cfg["revision"]
    s["config_sha256"] = cfg_hash
    policy_hash = policy_digest(cfg)
    if cfg["mode"] != "off" and s["policy_sha256"] != policy_hash:
        s["soft_acked"] = s["hard_acked"] = None
        s["policy_sha256"] = policy_hash

    def mark_notification(pending):
        # Recording an old delivered/retired notification is not permission
        # to mark a different actual policy as already notified.
        if pending["policy_sha256"] == s["policy_sha256"]:
            s[pending["level"] + "_acked"] = pending["id"]

    def result(action, level=None, reason=None, key=None, metrics=None):
        return {"schema": 1, "action": action, "level": level, "reason": reason, "intent_id": key,
                "metrics": metrics, "expected_state_sha256": expected, "next_state": s}
    if kind == "ack":
        pending = s["pending"]
        if op["id"] == s["retired_notify"] and s["retired_notify"] is not None:
            # Late notification receipt cannot disturb the sole handoff.
            choice(op["outcome"], ("confirmed", "unknown", "not_delivered"))
            return result("none", reason="retired_notification_no_action")
        if pending is None or op["id"] != pending["id"]:
            raise ValueError("no matching pending intent")
        outcome = choice(op["outcome"], ("confirmed", "unknown", "not_delivered"))
        if outcome == "unknown":
            return result("review_pending", pending["level"], "delivery_unknown", pending["id"])
        if outcome == "not_delivered":
            # Keep the reservation. Even a known failed submission needs
            # reconciliation / explicit user retry to prevent a second task.
            return result("review_pending", pending["level"], "reconcile_before_retry", pending["id"])
        if pending["action"] == "handoff":
            s["handoff_started"] = pending["id"]
        else:
            mark_notification(pending)
        s["pending"] = None
        return result("none", reason="receipt_recorded")
    if s["handoff_started"]:
        return result("none", reason="handoff_already_started")
    if s["pending"]:
        pending = s["pending"]
        if kind == "force" and pending["action"] == "notify":
            # Unknown notification delivery does not mean any thread was
            # created. Retire only its reservation, never resend notification;
            # the caller must persist this atomically before one handoff.
            s["retired_notify"] = pending["id"]
            mark_notification(pending)
            s["pending"] = None
        else:
            return result("review_pending", pending["level"], "reconcile_pending_intent", pending["id"])
    metrics = None
    if request["metadata"] is not None and kind != "force":
        metadata = request["metadata"]
        counts = evaluate_metadata(metadata, scope)
        mstamp = stamp(metadata["observed_at"])
        if mstamp > now:
            raise ValueError("future observation")
        metrics = json.loads(canonical(counts))
        if s["observed_at"] is not None:
            prior_time = stamp(s["observed_at"])
            if mstamp < prior_time or (mstamp == prior_time and metrics != s["last_observed_counts"]):
                raise ValueError("stale or conflicting observation")
            for metric in ("turns", "compactions"):
                if s["counts"] is not None and s["counts"][metric] is not None and metrics[metric] is not None and metrics[metric] < s["counts"][metric]:
                    raise ValueError("counter regression")
        s["observed_at"] = metadata["observed_at"]
        s["last_observed_counts"] = metrics
        # Preserve known counter high-water during an unavailable observation.
        last = s["counts"] or dict.fromkeys(METRICS)
        s["counts"] = {k: (last[k] if metrics[k] is None and k != "context_percent" else metrics[k]) for k in METRICS}
    if kind == "force":
        action, level = "handoff", "force"
    elif cfg["mode"] == "off" or cfg["paused"]:
        return result("none", reason="disabled_or_paused", metrics=metrics)
    elif cfg["snooze_until"] is not None and now < stamp(cfg["snooze_until"]):
        return result("none", reason="snoozed", metrics=metrics)
    elif metrics is None:
        return result("none", reason="metadata_unknown", metrics=metrics)
    elif (now - mstamp).total_seconds() > 900:
        return result("none", reason="metadata_stale", metrics=metrics)
    else:
        soft = combine([compare(k, counts[k], v["soft"]) for k, v in cfg["thresholds"].items()], cfg["combine"])
        hard = combine([compare(k, counts[k], v["hard"]) for k, v in cfg["thresholds"].items()], cfg["combine"])
        if hard is True and cfg["mode"] == "auto":
            action, level = "handoff", "hard"
        elif hard is True and not s["hard_acked"] and not s["soft_acked"]:
            action, level = "notify", "hard"
        elif soft is True and not s["soft_acked"] and not s["hard_acked"]:
            action, level = "notify", "soft"
        else:
            return result("none", reason="threshold_not_proven_or_already_notified", metrics=metrics)
    key = intent_digest(scope, cfg["revision"], cfg_hash, policy_hash, action, level)
    s["pending"] = {"id": key, "action": action, "level": level, "revision": cfg["revision"],
                    "config_sha256": cfg_hash, "policy_sha256": policy_hash}
    return result(action, level, "threshold_or_explicit_force", key, metrics)


def unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out


def main():
    try:
        raw = sys.stdin.buffer.read(4*1024*1024+1)
        if len(raw) > 4*1024*1024:
            raise ValueError("input cap")
        value = json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))
        print(canonical(decide(value)))
        return 0
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
        print('{"error":"invalid_or_conflicting_metadata"}')
        return 2


if __name__ == "__main__":
    sys.exit(main())
