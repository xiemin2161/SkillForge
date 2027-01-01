"""Pure synthetic current-conversation metadata; no real thread, timer, credential, or host reads."""
import copy
import datetime as dt
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills/mivuo-conversation-handoff/scripts/check.py"
spec = importlib.util.spec_from_file_location("handoff_checker", SCRIPT)
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.scope = "demo-dialog"
        self.base = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)

    def iso(self, seconds):
        return (self.base + dt.timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")

    def request(self, *, seconds=1, mode="remind", revision=1, combine="any", thresholds=None, events=None, turns="complete_current_conversation", comps="complete_current_conversation", usage=None, state=None, op=None, paused=False, snooze=None, metadata=True):
        timestamp = self.iso(seconds)
        return {"schema": 1, "scope": self.scope, "now": timestamp,
                "config": {"mode": mode, "revision": revision, "combine": combine, "thresholds": thresholds, "paused": paused, "snooze_until": snooze},
                "metadata": {"scope": self.scope, "observed_at": timestamp, "coverage": {"turns": turns, "compactions": comps}, "events": events or [], "usage": None if usage is None else {"scope": self.scope, "actual_input_tokens": usage[0], "context_window_tokens": usage[1], "observed_at": timestamp}} if metadata else None,
                "state": state, "operation": op or {"kind": "check"}}

    def turn(self, i, *, event=None, scope="main", actor="user", status="completed"):
        return {"id": event or f"event-{i}", "kind": "turn", "scope": scope, "status": status, "logical_turn_id": f"turn-{i}", "initiator": actor}

    def comp(self, i, *, scope="main", status="completed"):
        return {"id": f"compact-{i}", "kind": "compaction", "scope": scope, "status": status}

    def check(self, **kw):
        return H.decide(self.request(**kw))

    def ack(self, prior, **kw):
        return self.check(state=prior["next_state"], op={"kind": "ack", "id": prior["intent_id"], "outcome": kw.pop("outcome", "confirmed")}, **kw)

    def test_disabled_default_and_force(self):
        self.assertEqual(self.check(mode="off", revision=0, usage=(100, 100))["action"], "none")
        with self.assertRaises(ValueError):
            self.check(mode="auto", revision=0)
        self.assertEqual(self.check(mode="off", revision=0, paused=True, metadata=False, op={"kind": "force"})["action"], "handoff")
        forced=self.request(mode="off",revision=0,op={"kind":"force"})
        forced["metadata"]["coverage"]=None
        self.assertEqual(H.decide(forced)["action"],"handoff")

    def test_counts_real_completed_logical_user_only(self):
        a = self.turn(1)
        events = [a, copy.deepcopy(a), self.turn(1, event="retry-1"), self.turn(2, scope="child"), self.turn(3, actor="tool"), self.turn(4, actor="agent"), self.turn(5, actor="system"), self.turn(6, status="started"), self.turn(7, status="failed"), self.turn(8, status="cancelled"), self.turn(9), self.comp(1), self.comp(1), self.comp(2, status="started"), self.comp(3, scope="child")]
        result = self.check(events=events)
        self.assertEqual(result["metrics"], {"turns":2,"compactions":1,"context_percent":None})
        bad = self.turn(1, status="failed")
        with self.assertRaises(ValueError): self.check(events=[a,bad])

    def test_missing_coverage_unknown_and_combo(self):
        e=[self.turn(i) for i in range(35)]
        self.assertEqual(self.check(events=e, turns="unknown")["metrics"]["turns"], None)
        self.assertEqual(self.check(events=e, comps="unknown", combine="all")["action"], "none")
        self.assertEqual(self.check(events=e, comps="unknown", combine="any")["action"], "notify")
        c=[self.comp(i) for i in range(3)]
        self.assertEqual(self.check(events=c, turns="unknown", combine="any")["action"], "notify")

    def test_exact_usage_ratio_and_missing_or_invalid_window(self):
        threshold={"context_percent":{"soft":75,"hard":90}}
        self.assertEqual(self.check(usage=(7499,10000),thresholds=threshold)["action"],"none")
        self.assertEqual(self.check(usage=(3,4),thresholds=threshold)["action"],"notify")
        self.assertEqual(self.check(mode="auto",usage=(9,10),thresholds=threshold)["action"],"handoff")
        self.assertEqual(self.check(usage=None,thresholds=threshold)["metrics"]["context_percent"],None)
        for u in ((1,0),(2,1),(True,100),(1,True)):
            with self.assertRaises(ValueError): self.check(usage=u)

    def test_soft_once_then_hard_auto_exactly_once(self):
        low=self.check(mode="auto",events=[self.comp(i) for i in range(3)])
        self.assertEqual((low["action"],low["level"]),("notify","soft"))
        same=self.check(mode="auto",state=low["next_state"],events=[self.comp(i) for i in range(3)])
        self.assertEqual(same["action"],"review_pending")
        ack=self.ack(low,mode="auto")
        once=self.check(mode="auto",seconds=2,state=ack["next_state"],events=[self.comp(i) for i in range(4)])
        self.assertEqual(once["action"],"none")
        hard=self.check(mode="auto",seconds=3,state=once["next_state"],events=[self.comp(i) for i in range(5)])
        self.assertEqual((hard["action"],hard["level"]),("handoff","hard"))
        end=self.ack(hard,mode="auto")
        self.assertEqual(self.check(mode="auto",seconds=4,state=end["next_state"],op={"kind":"force"})["reason"],"handoff_already_started")

    def test_reminder_mode_never_handoff_and_no_second_reminder(self):
        r=self.check(events=[self.comp(i) for i in range(3)])
        a=self.ack(r)
        z=self.check(seconds=2,events=[self.comp(i) for i in range(5)],state=a["next_state"])
        self.assertEqual(z["action"],"none")
        self.assertEqual(self.check(events=[self.comp(i) for i in range(8)])["action"],"notify")

    def test_pending_not_delivered_or_unknown_cannot_duplicate(self):
        x=self.check(mode="auto",usage=(100,100))
        for outcome in ("unknown","not_delivered"):
            a=self.ack(x,mode="auto",outcome=outcome)
            self.assertEqual(a["action"],"review_pending")
            n=self.check(mode="auto",state=a["next_state"],seconds=3,op={"kind":"force"})
            self.assertEqual(n["intent_id"],x["intent_id"])
        with self.assertRaises(ValueError):
            self.check(mode="auto",state=x["next_state"],op={"kind":"ack","id":"0"*64,"outcome":"confirmed"})

    def test_snooze_pause_close_and_unknown(self):
        self.assertEqual(self.check(mode="auto",usage=(100,100),paused=True)["action"],"none")
        self.assertEqual(self.check(mode="auto",usage=(100,100),snooze=self.iso(10))["reason"],"snoozed")
        self.assertEqual(self.check(mode="auto",seconds=11,usage=(100,100),snooze=self.iso(10))["action"],"handoff")
        self.assertEqual(self.check(mode="auto",metadata=False)["reason"],"metadata_unknown")

    def test_state_scope_same_revision_tamper_and_counter_regression(self):
        q=self.check(events=[self.turn(1),self.turn(2)])
        state=q["next_state"]
        with self.assertRaises(ValueError):self.check(seconds=2,state=state,events=[self.turn(1)])
        with self.assertRaises(ValueError):self.check(seconds=2,state=state,combine="all")
        r=self.request(state=state);r["scope"]="other-dialog"
        with self.assertRaises(ValueError):H.decide(r)
        with self.assertRaises(ValueError):self.check(seconds=1,state=state,events=[self.turn(1),self.turn(2),self.turn(3)])
        unknown=self.check(seconds=2,state=state,turns="unknown")
        same=self.check(seconds=2,state=unknown["next_state"],turns="unknown")
        self.assertEqual(same["metrics"]["turns"],None)
        self.assertEqual(same["next_state"]["counts"]["turns"],2)
        with self.assertRaises(ValueError):self.check(seconds=3,state=same["next_state"],events=[self.turn(1)])

    def test_no_action_on_stale_observation(self):
        x=self.request(mode="auto",usage=(100,100))
        x["now"]=self.iso(1000)
        self.assertEqual(H.decide(x)["reason"],"metadata_stale")
        x["now"]=self.iso(0)
        with self.assertRaises(ValueError):H.decide(x)

    def test_state_canonical_cas_and_new_config_revision(self):
        r=self.check()
        state=r["next_state"]
        self.assertEqual(r["expected_state_sha256"],H.digest(None))
        r2=self.check(seconds=2,revision=2,state=state,mode="auto",usage=(100,100))
        self.assertEqual(r2["expected_state_sha256"],H.digest(state))
        self.assertEqual(r2["action"],"handoff")

    def test_revision_pause_resume_delay_close_preserve_same_policy_notice(self):
        policy={"context_percent":{"soft":75,"hard":90}}
        first=self.check(mode="auto",thresholds=policy,usage=(80,100))
        self.assertEqual(first["action"],"notify")
        seen=self.ack(first,mode="auto",thresholds=policy)
        state=seen["next_state"]
        for rev,mode,paused,snooze in [(2,"auto",True,None),(3,"auto",False,self.iso(20)),(4,"off",False,None),(5,"auto",False,None)]:
            x=self.check(seconds=10+rev,mode=mode,revision=rev,state=state,paused=paused,snooze=snooze,thresholds=policy,usage=(80,100))
            self.assertEqual(x["action"],"none")
            self.assertEqual(x["next_state"]["soft_acked"],seen["next_state"]["soft_acked"])
            state=x["next_state"]
        changed=self.check(seconds=25,revision=6,mode="auto",thresholds={"context_percent":{"soft":70,"hard":95}},state=state,usage=(80,100))
        self.assertEqual(changed["action"],"notify")
        self.assertNotEqual(changed["next_state"]["policy_sha256"],seen["next_state"]["policy_sha256"])

    def test_pending_notice_can_be_retired_for_one_explicit_force_only(self):
        n=self.check(mode="remind",usage=(80,100))
        self.assertEqual(n["action"],"notify")
        unknown=self.ack(n,mode="remind",outcome="unknown")
        q=self.check(mode="remind",seconds=3,state=unknown["next_state"],metadata=False,op={"kind":"force"})
        self.assertEqual(q["action"],"handoff")
        self.assertEqual(q["level"],"force")
        self.assertEqual(q["next_state"]["retired_notify"],n["intent_id"])
        self.assertNotEqual(q["intent_id"],n["intent_id"])
        pending=self.check(mode="remind",seconds=4,state=q["next_state"],metadata=False,op={"kind":"force"})
        self.assertEqual(pending["action"],"review_pending")
        self.assertEqual(pending["intent_id"],q["intent_id"])
        late=self.check(mode="remind",state=pending["next_state"],op={"kind":"ack","id":n["intent_id"],"outcome":"confirmed"})
        self.assertEqual(late["reason"],"retired_notification_no_action")
        self.assertEqual(late["next_state"]["pending"]["id"],q["intent_id"])
        done=self.check(mode="remind",state=late["next_state"],op={"kind":"ack","id":q["intent_id"],"outcome":"confirmed"})
        self.assertEqual(self.check(mode="remind",state=done["next_state"],op={"kind":"force"})["reason"],"handoff_already_started")

    def test_pending_notification_new_control_is_durable_and_revoke_cannot_replay(self):
        # A real pending receipt must survive pause OR close, but the
        # latest accepted control must win even before a receipt arrives.
        for latest in ({"mode":"auto","paused":True}, {"mode":"off","paused":False}):
            with self.subTest(latest=latest):
                first=self.check(mode="auto",usage=(80,100))
                original=copy.deepcopy(first["next_state"]["pending"])
                control={"revision":2,**latest}
                blocked=self.check(seconds=2,state=first["next_state"],usage=(95,100),**control)
                self.assertEqual(blocked["action"],"review_pending")
                self.assertEqual(blocked["expected_state_sha256"],H.digest(first["next_state"]))
                self.assertEqual(blocked["next_state"]["config_revision"],2)
                self.assertEqual(blocked["next_state"]["config_sha256"],H.digest(H.normalize_config(self.request(**control)["config"])))
                self.assertEqual(blocked["next_state"]["pending"],original)
                for op in ({"kind":"check"},{"kind":"force"},{"kind":"ack","id":first["intent_id"],"outcome":"confirmed"}):
                    with self.assertRaisesRegex(ValueError,"stale configuration"):
                        self.check(mode="auto",revision=1,seconds=3,state=blocked["next_state"],usage=(95,100),op=op)
                unknown=self.ack(blocked,seconds=3,outcome="unknown",**control)
                self.assertEqual(unknown["action"],"review_pending")
                self.assertEqual(unknown["next_state"]["pending"],original)
                self.assertEqual(unknown["next_state"]["config_revision"],2)
                failed=self.ack(unknown,seconds=4,outcome="not_delivered",**control)
                self.assertEqual(failed["action"],"review_pending")
                self.assertEqual(failed["next_state"]["pending"],original)
                real=self.ack(failed,seconds=5,**control)
                self.assertEqual(real["reason"],"receipt_recorded")
                self.assertEqual(real["next_state"]["config_revision"],2)
                self.assertEqual(real["next_state"]["config_sha256"],blocked["next_state"]["config_sha256"])
                self.assertIsNone(real["next_state"]["pending"])
                self.assertEqual(real["next_state"]["soft_acked"],first["intent_id"])
                with self.assertRaisesRegex(ValueError,"stale configuration"):
                    self.check(mode="auto",revision=1,seconds=6,state=real["next_state"],usage=(95,100))
                self.assertEqual(self.check(seconds=6,state=real["next_state"],usage=(95,100),**control)["reason"],"disabled_or_paused")
                if latest["mode"]=="auto":
                    with self.assertRaisesRegex(ValueError,"same configuration revision conflict"):
                        self.check(mode="auto",revision=2,seconds=6,state=real["next_state"],usage=(95,100))
                resumed=self.check(mode="auto",revision=3,seconds=7,state=real["next_state"],usage=(80,100))
                self.assertEqual(resumed["action"],"none")

    def test_new_config_seen_first_in_ack_and_pending_handoff(self):
        # Ack paths may be the first valid arrival of a user revocation.
        first=self.check(mode="auto",usage=(80,100))
        for outcome in ("confirmed","unknown","not_delivered"):
            with self.subTest(outcome=outcome):
                new=self.ack(first,mode="off",revision=2,outcome=outcome,seconds=2)
                self.assertEqual(new["next_state"]["config_revision"],2)
                self.assertEqual(new["next_state"]["config_sha256"],H.digest(H.normalize_config(self.request(mode="off",revision=2)["config"])))
                with self.assertRaisesRegex(ValueError,"stale configuration"):
                    self.check(mode="auto",state=new["next_state"],usage=(95,100))
        handoff=self.check(mode="auto",usage=(100,100))
        control=self.check(mode="off",revision=2,seconds=2,state=handoff["next_state"])
        self.assertEqual(control["intent_id"],handoff["intent_id"])
        self.assertEqual(control["next_state"]["pending"],handoff["next_state"]["pending"])
        self.assertEqual(control["next_state"]["config_revision"],2)
        unknown=self.ack(control,mode="off",revision=2,outcome="unknown")
        self.assertEqual(self.check(mode="off",revision=2,state=unknown["next_state"],op={"kind":"force"})["action"],"review_pending")
        late=self.ack(unknown,mode="off",revision=2)
        self.assertEqual(late["next_state"]["handoff_started"],handoff["intent_id"])
        self.assertEqual(late["next_state"]["config_revision"],2)
        end=self.check(mode="off",revision=3,state=late["next_state"])
        self.assertEqual(end["reason"],"handoff_already_started")
        self.assertEqual(end["next_state"]["config_revision"],3)
        self.assertEqual(end["next_state"]["handoff_started"],handoff["intent_id"])

    def test_old_policy_receipt_cannot_mark_new_strategy_or_restore_revocation(self):
        initial=self.check(mode="auto",usage=(80,100))
        new_policy={"context_percent":{"soft":70,"hard":95}}
        changed=self.check(mode="auto",revision=2,thresholds=new_policy,paused=True,seconds=2,state=initial["next_state"])
        self.assertNotEqual(changed["next_state"]["policy_sha256"],initial["next_state"]["policy_sha256"])
        self.assertEqual(changed["next_state"]["pending"],initial["next_state"]["pending"])
        late=self.ack(changed,mode="auto",revision=2,thresholds=new_policy,paused=True)
        self.assertIsNone(late["next_state"]["soft_acked"])
        self.assertEqual(late["next_state"]["config_revision"],2)
        resume=self.check(mode="auto",revision=3,thresholds=new_policy,seconds=3,state=late["next_state"],usage=(80,100))
        self.assertEqual(resume["action"],"notify")
        self.assertNotEqual(resume["intent_id"],initial["intent_id"])
        # A mismatch in the pending's original revision/hash must be rejected.
        for field,val in (("revision",3),("config_sha256","a"*64),("policy_sha256","b"*64)):
            forged=copy.deepcopy(changed["next_state"])
            forged["pending"][field]=val
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,"pending receipt consistency"):
                self.check(mode="auto",revision=2,thresholds=new_policy,paused=True,state=forged)

    def test_retired_late_receipt_does_not_erase_new_control(self):
        first=self.check(mode="remind",usage=(80,100))
        force=self.check(mode="remind",state=first["next_state"],op={"kind":"force"})
        latest=self.check(mode="off",revision=2,state=force["next_state"],op={"kind":"ack","id":first["intent_id"],"outcome":"confirmed"})
        self.assertEqual(latest["reason"],"retired_notification_no_action")
        self.assertEqual(latest["next_state"]["config_revision"],2)
        self.assertEqual(latest["next_state"]["pending"],force["next_state"]["pending"])
        with self.assertRaisesRegex(ValueError,"stale configuration"):
            self.check(mode="remind",state=latest["next_state"],op={"kind":"force"})
        self.assertEqual(self.check(mode="off",revision=2,state=latest["next_state"],op={"kind":"force"})["intent_id"],force["intent_id"])

    def test_untrusted_extra_fields_rejected_and_cli_redacted(self):
        x=self.request()
        x["metadata"]["raw_dialogue"]="fictional redundant content"
        with self.assertRaises(ValueError):H.decide(x)
        z=subprocess.run([sys.executable,"-B",str(SCRIPT)],input=json.dumps(x),text=True,capture_output=True)
        self.assertEqual(z.returncode,2)
        self.assertNotIn("fictional",z.stdout+z.stderr)
        valid=self.request()
        z=subprocess.run([sys.executable,"-B",str(SCRIPT)],input=json.dumps(valid),text=True,capture_output=True)
        self.assertEqual(z.returncode,0)
        self.assertEqual(json.loads(z.stdout),H.decide(valid))


if __name__ == "__main__":
    unittest.main()
