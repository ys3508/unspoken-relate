"""Phase 5: care decisions, care lifecycle and belief revision. Synthetic development only.

Default backend: in-memory Relate (UNSPOKEN_TEST_STORE=memory). Erasure and restart-dependent
checks use the file store (`kind`/`in_memory=False`). Every policy here is
`synthetic_development`; no threshold below is clinical.
"""
from __future__ import annotations

import unittest

import _care as C
import _mem as M
import _support as S
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.trace.lineage import lineage
from unspoken.trace.receipt import receipt

URG, REV, COV = C.case_key("URGENT_VERIFY"), C.case_key("REVIEW"), C.case_key("COVERAGE_LOST")
CARE_LABELS = ("DecisionVersion", "CareCase", "Notification", "ConsentGrant", "PlacementVerification",
               "CareAction", "Outcome")


def ok(test, w, *records):
    out = w.offer(*records)
    want = ["corrected" if "supersedes_version" in r else "accepted" for r in records]
    test.assertEqual([o.outcome for o in out], want, [(o.outcome, o.reason) for o in out])
    w.run()


def replayed(env):
    """Engines over `env`, with the revision worker run to completion (journal replay)."""
    from unspoken.care.engine import CareEngine
    from unspoken.care.revision import CareHandler
    from unspoken.memory.engine import MemoryEngine
    from unspoken.memory.revision import MemoryHandler
    from unspoken.observability.engine import Engine
    from unspoken.observability.revision import Reviser
    r, wr = env.engine(), env.engine_write()
    obs = Engine(env.store, r, wr)
    mem = MemoryEngine(env.store, obs, r, wr)
    care = CareEngine(env.store, obs, r, wr, memory=mem)
    Reviser(env.store, obs, r, wr, extensions=[MemoryHandler(env.store, mem, r),
                                              CareHandler(env.store, care, r)]).run(limit=10_000)
    return care, r


def versions(w, label, key="care-a"):
    return [n for n in w.nodes(label) if n.get("request_key") == C.ID + "request:" + key]


class Base(unittest.TestCase):
    def world(self, *a, **kw):
        w = C.world(*a, **kw)
        self.addCleanup(w.close)
        failed = [l for l in w.reviser.log if "failed" in l]
        self.assertEqual(failed, [])
        return w


class Decisions(Base):
    def test_urgent_signal_opens_one_verification_case_and_queues_sandbox_notifications_only(self):
        w = self.world()
        v = C.view(w)
        d = v["decision"]
        self.assertEqual(d["freshness"], "current")
        self.assertEqual(d["action_classes"], ["REVIEW", "URGENT_VERIFY"])
        self.assertEqual((d["policy"], d["policy_status"]), ("synthetic-care@0.1", "synthetic_development"))
        self.assertIn(C.ID + "observation:help-btn-16-00@1", d["actions"]["URGENT_VERIFY"]["basis_ids"])
        urg = v["cases"][URG]
        self.assertEqual((urg["state"], urg["case_scope"], urg["decision_id"]), ("OPEN", ["bathroom"], d["id"]))
        notes = [n for n in v["notifications"].values() if n["case_key"] == URG]
        self.assertTrue(notes)
        # Delivery is a separate lifecycle and nothing leaves the sandbox: every notification is QUEUED.
        self.assertEqual({(n["channel"], n["state"]) for n in notes}, {("sandbox", "QUEUED")})

    def test_unknown_policy_fails_closed_with_no_decision(self):
        w = self.world(policy=("synthetic-care", "9.9"))
        self.assertEqual(versions(w, "DecisionVersion"), [])
        self.assertEqual(versions(w, "CareCase"), [])
        refused = [l for l in w.reviser.log if l.get("refused")]
        self.assertEqual([l["refused"] for l in refused], ["policy_unknown"])

    def test_abstain_is_a_decision_with_reasons_not_a_default(self):
        # No help signal, kitchen normal: the help question is answered not_detected, but the
        # bathroom placement has no verification record, so RECORD is not allowed either.
        w = self.world(signal=False, kitchen={}, sources=("help-bath",))
        d = C.view(w)["decision"]
        self.assertEqual(d["action_classes"], ["ABSTAIN"])
        self.assertTrue(any(r.startswith("placement_unverified:") for r in d["abstain_reasons"]))
        self.assertEqual(d["placement_basis"], "unverified")
        self.assertEqual(versions(w, "CareCase"), [])

    def test_source_reported_placement_is_not_verification_but_an_authorised_inspection_is(self):
        w = self.world(signal=False, kitchen={}, sources=("help-bath",))
        # A verification by an actor without verify_placement changes nothing.
        ok(self, w, C.verification("v-carer", "help-btn-p", "help-btn", "bathroom", verifier="carer-1"))
        self.assertEqual(C.view(w)["decision"]["action_classes"], ["ABSTAIN"])
        # One naming another room changes nothing.
        ok(self, w, C.verification("v-wrong", "help-btn-p", "help-btn", "kitchen"))
        self.assertEqual(C.view(w)["decision"]["action_classes"], ["ABSTAIN"])
        ok(self, w, C.verification("v-ok", "help-btn-p", "help-btn", "bathroom"))
        d = C.view(w)["decision"]
        self.assertEqual((d["action_classes"], d["placement_basis"]), (["RECORD"], "independently_verified"))
        self.assertEqual(d["actions"]["RECORD"]["rules"], ["verified_not_detected"])

    def test_a_fixture_assumption_is_labelled_and_never_called_verified(self):
        w = self.world(signal=False, kitchen={}, sources=("help-bath",))
        ok(self, w, C.verification("v-fx", "help-btn-p", "help-btn", "bathroom",
                                   method="synthetic_fixture_assumption"))
        d = C.view(w)["decision"]
        self.assertEqual((d["action_classes"], d["placement_basis"]), (["RECORD"], "fixture_assumption"))
        self.assertIn("placement_is_synthetic_fixture_assumption", d["limitations"])

    def test_lost_coverage_is_its_own_case_not_a_safety_finding(self):
        w = self.world(signal=False, kitchen={}, help_days=range(1, 16), sources=("help-bath",))
        v = C.view(w)
        self.assertIn("COVERAGE_LOST", v["decision"]["action_classes"])
        self.assertNotIn("RECORD", v["decision"]["action_classes"])
        self.assertEqual(v["cases"][COV]["state"], "OPEN")
        self.assertNotIn(URG, v["cases"])


class PolicyRules(unittest.TestCase):
    """The policy function alone (no store): the placement rule when the coverage basis names
    no placement at all."""

    def test_not_detected_with_no_placement_in_the_basis_is_not_recorded(self):
        from unspoken.care.policy import POLICIES, decide
        x = {"kind": "observation_assessment", "id": "synthetic:p:obs_assessment:x@1", "property": "presence",
             "status": "contradicted", "result": "not_detected", "capability": "verified_available",
             "supporting_ids": [], "contradicting_ids": [], "coverage_basis_ids": ["synthetic:p:coverage:c@1"],
             "uncertainty_reasons": [], "context_ids": [], "spaces": ["kitchen"], "window_end": None}
        out = decide(POLICIES["synthetic-care@0.1"], [x], {})
        self.assertEqual(out["action_classes"], ["ABSTAIN"])
        self.assertEqual(out["placement_basis"], "unverified")
        self.assertIn("placement_unverified:synthetic:p:obs_assessment:x", out["abstain_reasons"])


class Lifecycle(Base):
    def setUp(self):
        self.w = self.world(sources=("help-bath", "kitchen-d16"))

    def case(self, key=URG):
        return C.view(self.w)["cases"][key]

    def test_acknowledgement_is_not_resolution(self):
        ok(self, self.w, C.event("ack", URG, "acknowledge", "carer-1"))
        c = self.case()
        self.assertEqual((c["state"], c["actor_id"], c["obligations"]), ("ACKNOWLEDGED", "carer-1",
                                                                           ["urgent_verification_open"]))

    def test_notification_delivery_and_acknowledgement_never_move_the_case(self):
        note = next(n for n in C.view(self.w)["notifications"].values() if n["case_key"] == URG)
        for i, kind in enumerate(("notification_sent", "notification_delivered", "notification_acknowledged")):
            ok(self, self.w, C.event(f"n{i}", URG, kind, "sandbox", at=f"17:0{i}",
                                     notification_key=note["notification_key"]))
        v = C.view(self.w)
        self.assertEqual(v["notifications"][note["notification_key"]]["state"], "ACKNOWLEDGED")
        self.assertEqual(v["cases"][URG]["state"], "OPEN")

    def test_ordinary_motion_never_resolves_an_urgent_case(self):
        ok(self, self.w, M.det("kitchen-pir", "home-a", 16, 40, "22:00", avail=M.ts(17, "09:00")))
        v = C.view(self.w)
        self.assertIn("RECORD", v["decision"]["action_classes"])
        self.assertEqual(v["cases"][URG]["state"], "OPEN")
        self.assertEqual(v["decision"]["version"], 2)

    def test_a_resident_report_cannot_resolve_urgent_verify(self):
        ok(self, self.w, C.event("sv", URG, "start_verification", "carer-1"),
           C.event("out", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["bathroom"],
                   source_kind="resident_report", outcome="safe_verified"))
        c = self.case()
        self.assertEqual((c["state"], c["applied"], c.get("refusal")),
                         ("VERIFYING", False, "outcome_source_cannot_resolve_class"))

    def test_verification_resolves_only_when_it_covers_the_case_scope(self):
        ok(self, self.w, C.event("sv", URG, "start_verification", "carer-1"),
           C.event("out", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["kitchen"],
                   source_kind="direct_observation", outcome="safe_verified"))
        self.assertEqual(self.case()["state"], "UNRESOLVED")
        self.assertEqual(self.case()["obligations"], ["urgent_verification_outstanding", "escalation_rule_pending"])
        w = self.world(sources=("help-bath",))
        ok(self, w, C.event("sv", URG, "start_verification", "carer-1"),
           C.event("out", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["bathroom"],
                   source_kind="direct_observation", outcome="safe_verified"))
        self.assertEqual(C.view(w)["cases"][URG]["state"], "RESOLVED")

    def test_unauthorised_acts_are_refused_and_recorded(self):
        rev = M.revoke(M.grant("carer-1", ("acknowledge", "verify", "record_outcome"), role="caregiver"),
                       M.ts(17, "10:00"))
        ok(self, self.w, C.event("sys", URG, "acknowledge", "system", at="09:00"),
           C.event("nobody", URG, "acknowledge", "stranger", at="09:30"), rev,
           C.event("late", URG, "acknowledge", "carer-1", at="11:00"),
           C.event("inst", URG, "acknowledge", "inst-1", at="12:00"))
        hist = self.w.care.case_history(self.w.read, URG, C.A)
        refused = [(h["actor_id"], h["refusal"]) for h in hist if h.get("applied") is False]
        self.assertEqual(refused, [("system", "not_authorised:system_cannot_authorise_itself"),
                                   ("stranger", "not_authorised:no_grant_for_actor"),
                                   ("carer-1", "not_authorised:grant_revoked"),
                                   ("inst-1", "not_authorised:operation_not_granted")])
        self.assertEqual(self.case()["state"], "OPEN")

    def test_another_households_grant_does_not_authorise(self):
        # Grants are read per household, so home-b's grant is not even visible to a home-a act.
        ok(self, self.w, M.grant("carer-b", ("acknowledge",), home="home-b", role="caregiver"),
           C.event("b", URG, "acknowledge", "carer-b"))
        c = self.case()
        self.assertEqual((c["state"], c["applied"], c.get("refusal")),
                         ("OPEN", False, "not_authorised:no_grant_for_actor"))

    def test_urgent_verify_cannot_be_cancelled_by_policy(self):
        ok(self, self.w, C.event("cx", URG, "policy_cancel", "clin-1", reason="synthetic-cancel/superseded-review"))
        self.assertEqual((self.case()["state"], self.case().get("refusal")),
                         ("OPEN", "urgent_verify_cannot_be_cancelled_by_policy"))

    def test_history_keeps_every_version(self):
        ok(self, self.w, C.event("ack", URG, "acknowledge", "carer-1"),
           C.event("sv", URG, "start_verification", "carer-1", at="17:30"))
        hist = self.w.care.case_history(self.w.read, URG, C.A)
        self.assertEqual([(h["event"], h["state"]) for h in hist],
                         [("open", "OPEN"), ("acknowledge", "ACKNOWLEDGED"), ("start_verification", "VERIFYING")])


class Revision(Base):
    def test_late_evidence_revises_only_the_decisions_that_rest_on_it(self):
        w = self.world(signal=False, extra=[C.care_request("care-k", sources=("kitchen-d16",), episode="k-ep")])
        before_a = C.view(w)["decision"]
        before_k = C.view(w, key="care-k")["decision"]
        self.assertNotIn("URGENT_VERIFY", before_a["action_classes"])
        w.offer(C.help_signal(avail=M.ts(17, "09:00")))
        # Between commit and revision: the affected decision is withheld, the other one is not.
        pend = C.view(w)["decision"]
        self.assertEqual((pend["freshness"], pend.get("withheld_values")), ("pending_revision", True))
        self.assertNotIn("action_classes", pend)
        self.assertEqual(C.view(w, key="care-k")["decision"]["freshness"], "current")
        w.run()
        after = C.view(w)["decision"]
        self.assertIn("URGENT_VERIFY", after["action_classes"])
        self.assertEqual(after["version"], before_a["version"] + 1)
        self.assertEqual(C.view(w, key="care-k")["decision"]["id"], before_k["id"])
        # The earlier decision is still readable as it was known, labelled historical.
        old = C.view(w, as_of=M.ts(17))["decision"]
        self.assertEqual((old["id"], old["action_classes"], old["historical"], old["current_freshness"]),
                         (before_a["id"], before_a["action_classes"], True, "superseded"))

    def test_historical_decisions_know_nothing_later(self):
        w = self.world(signal=False)
        w.offer(C.help_signal(avail=M.ts(17, "09:00")))
        w.run()
        for d in versions(w, "DecisionVersion"):
            rows = w.env.store.get(w.read, list(d["input_ids"]), scope_ids=[C.A])
            for r in rows.values():
                self.assertLessEqual(r["cutoff_utc"], d["cutoff_utc"])
                self.assertLessEqual(r["known_by_utc"], d["known_by_utc"])

    def test_a_replayed_duplicate_makes_no_new_decision_or_notification(self):
        w = self.world()
        n_dec, n_note = len(versions(w, "DecisionVersion")), len(versions(w, "Notification"))
        w.offer(C.help_signal())
        w.run()
        self.assertEqual((len(versions(w, "DecisionVersion")), len(versions(w, "Notification"))), (n_dec, n_note))

    def test_new_material_evidence_reopens_a_resolved_case(self):
        w = self.world(sources=("help-bath",))
        ok(self, w, C.event("sv", URG, "start_verification", "carer-1"),
           C.event("out", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["bathroom"],
                   source_kind="direct_observation", outcome="safe_verified"))
        self.assertEqual(C.view(w)["cases"][URG]["state"], "RESOLVED")
        ok(self, w, C.help_signal(hhmm="20:00", i=1, avail=M.ts(17, "21:00")))
        v = C.view(w)
        self.assertEqual((v["cases"][URG]["state"], v["cases"][URG]["event"]), ("REOPENED", "new_material_evidence"))
        self.assertEqual(sum(1 for n in v["notifications"].values() if n["case_key"] == URG), 2)

    def test_a_review_case_is_superseded_when_the_change_no_longer_holds(self):
        w = self.world(sources=("kc",))
        self.assertEqual(C.view(w)["cases"][REV]["state"], "OPEN")
        late = [M.det("kitchen-pir", "home-a", n, 30 + i, f"19:{i:02d}", avail=M.ts(17, "09:00"))
                for n in range(12, 17) for i in range(5)]
        ok(self, w, *late)
        v = C.view(w)
        self.assertNotIn("REVIEW", v["decision"]["action_classes"])
        case = v["cases"][REV]
        self.assertEqual(case["state"], "SUPERSEDED")
        # The successor is the first decision version that stopped recommending REVIEW.
        succ = {d["id"]: d for d in versions(w, "DecisionVersion")}[case["successor"]]
        self.assertNotIn("REVIEW", succ["action_classes"])
        older = [d for d in versions(w, "DecisionVersion") if d["version"] < succ["version"]]
        self.assertIn("REVIEW", max(older, key=lambda d: d["version"])["action_classes"])


class ApproverAuthority(Base):
    """Baseline approval needs a synthetic grant for approve_baseline, for this household,
    effective and not revoked as known when the approval was reported."""

    def candidate(self, w):
        return next(o for o in w.memory_of("kc").values() if o.get("stage") == "candidate")

    def approve(self, w, approver):
        cand = self.candidate(w)
        ok(self, w, M.approval(f"ap-{approver}", cand["id"].split("@")[0], cand["version"], approver=approver))
        return {o.get("stage") for o in w.memory_of("kc").values()}, w.reviser.log[-1]

    def test_an_approver_without_a_grant_is_refused(self):
        w = self.world(actors=False, extra=[M.grant("carer-1", ("acknowledge",), role="caregiver")])
        stages, log = self.approve(w, "clin-1")
        self.assertNotIn("approved", stages)
        self.assertEqual(log.get("refused"), "approver_not_authorised:no_grant_for_actor")
        stages, log = self.approve(w, "carer-1")
        self.assertNotIn("approved", stages)
        self.assertEqual(log.get("refused"), "approver_not_authorised:operation_not_granted")

    def test_a_revoked_grant_no_longer_approves_and_a_granted_one_does(self):
        g = M.grant("clin-2", ("approve_baseline",), key="g-clin-2")
        w = self.world(extra=[g, M.revoke(g, M.ts(16))])
        stages, log = self.approve(w, "clin-2")
        self.assertNotIn("approved", stages)
        self.assertEqual(log.get("refused"), "approver_not_authorised:grant_revoked")
        stages, _ = self.approve(w, "clin-1")
        self.assertIn("approved", stages)
        app = next(o for o in w.memory_of("kc").values() if o.get("stage") == "approved")
        self.assertTrue(app["id"])


class Governance(Base):
    def test_other_households_cannot_read_care_objects(self):
        w = self.world()
        g = w.caregiver(M.B, actor="carer-b")
        with self.assertRaises(AccessDenied):
            C.view(w, grant=g)

    def test_withdrawn_consent_refuses_care_reads(self):
        w = self.world()
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.withdraw_consent(w.env.store, w.env.journal, w.env.gw, admin, C.A)
        with self.assertRaises(AccessDenied) as e:
            C.view(w)
        self.assertEqual(e.exception.code, "consent_withdrawn")

    def test_erasure_removes_every_care_object_of_the_household(self):
        w = self.world(in_memory=False, extra=[C.verification("v-ok", "help-btn-p", "help-btn", "bathroom")])
        ok(self, w, C.event("ack", URG, "acknowledge", "carer-1"))
        self.assertTrue(versions(w, "CareCase"))
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, C.A)
        for label in CARE_LABELS:
            self.assertEqual([n["id"] for n in w.nodes(label) if n["scope_id"] == C.A], [], label)
        data = w.env.path.read_bytes() if w.env.path and w.env.path.is_file() else b""
        self.assertNotIn(b"help-btn-16-00", data)

    def test_rebuild_from_the_journal_restores_the_same_decisions_and_cases(self):
        w = self.world(in_memory=False)
        ok(self, w, C.event("ack", URG, "acknowledge", "carer-1"))
        keep = ("action_classes", "actions", "abstain_reasons", "state", "event", "case_key", "version",
                "notification_key", "applied", "refusal")

        def sem(store, grant):
            return sorted(tuple((k, repr(n.get(k))) for k in keep) for label in ("DecisionVersion", "CareCase",
                                                                                 "Notification")
                          for n in store.select(grant, label, [], scope_ids=None))
        orig = sem(w.env.store, w.read)
        env = S.Env("relate", tmp=w.env.tmp, name="rebuilt", journal=w.env.journal, gateway=w.env.gw)
        try:
            _, r = replayed(env)
            self.assertEqual(sem(env.store, r), orig)
        finally:
            env.close()


class Trace(Base):
    def test_a_decision_receipt_names_exact_input_versions_and_its_policy(self):
        w = self.world()
        d = C.view(w)["decision"]
        rc = receipt(w.env.store, w.read, d["id"], C.A, obs=w.obs, mem=w.memory, journal=w.env.journal)
        self.assertEqual(rc["conclusion"]["policy_version"], "0.1")
        self.assertEqual(rc["current_standing"]["fitness"], "current")
        lin = lineage(w.env.store, w.read, d["id"], C.A)
        roles = {i: set(n["roles"]) for i, n in lin["nodes"].items()}
        assessment = [i for i in d["input_ids"] if ":obs_assessment:" in i][0]
        self.assertIn("derived_input", roles[assessment])          # via ACTION_BASIS, exact version
        self.assertIn("direct_support", roles[C.ID + "observation:help-btn-16-00@1"])

    def test_a_case_receipt_reaches_the_event_and_cites_the_grant_without_following_it(self):
        w = self.world()
        ok(self, w, C.event("ack", URG, "acknowledge", "carer-1"))
        c = C.view(w)["cases"][URG]
        lin = lineage(w.env.store, w.read, c["id"], C.A)
        roles = {i: set(n["roles"]) for i, n in lin["nodes"].items()}
        self.assertIn("reported_event", roles[C.ID + "care_event:ack@1"])
        self.assertIn("authority", roles[c["grant_id"]])
        self.assertIn(c["decision_id"], roles)
        self.assertIn(C.ID + "observation:help-btn-16-00@1", roles)

    def test_a_pending_decision_receipt_is_not_current(self):
        w = self.world(signal=False)
        d = C.view(w)["decision"]
        w.offer(C.help_signal(avail=M.ts(17, "09:00")))
        rc = receipt(w.env.store, w.read, d["id"], C.A, obs=w.obs, mem=w.memory, journal=w.env.journal)
        self.assertEqual(rc["current_standing"]["fitness"], "pending_revision")


class Parity(unittest.TestCase):
    def test_relate_and_sqlite_decide_the_same(self):
        """The SQLite comparator is built only by journal replay, then runs the same engines."""
        def sem(v):
            return (v["decision"]["action_classes"], v["decision"]["actions"], v["decision"]["abstain_reasons"],
                    {k: (c["state"], c["case_scope"], c["event"]) for k, c in v["cases"].items()},
                    sorted((n["case_key"], n["recipient_role"], n["state"]) for n in v["notifications"].values()))
        w = C.world()
        try:
            ok(self, w, C.event("ack", URG, "acknowledge", "carer-1"),
               C.help_signal(hhmm="20:00", i=1, avail=M.ts(17, "21:00")))
            ctl = S.Env("sqlite", tmp=w.env.tmp, name="ctl", journal=w.env.journal, gateway=w.env.gw)
            try:
                ctl.replay()
                care, r = replayed(ctl)
                self.assertEqual(sem(care.read(r, C.ID + "request:care-a", C.A)), sem(C.view(w)))
            finally:
                ctl.store.close()
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()
