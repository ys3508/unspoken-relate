"""Gate 2 closure: the owner directions of 2026-12-10 and the smallest tests for the review
areas the independent Gate 2 review did not execute (docs/v2/review/gate2-closure.md).

Native in-memory Relate unless a property needs files (rebuild, erasure bytes, restart, kill).
Synthetic data only; every policy is synthetic-care (development, not care policy).
"""
import datetime as dt
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _care as C
import _mem as M
import _support as S
from test_care import CARE_LABELS, replayed
from unspoken.care import authority as A
from unspoken.care import lifecycle as LC
from unspoken.care.policy import POLICIES
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.observability import recovery
from unspoken.store.base import Store
from unspoken.trace.lineage import lineage, shared_ancestry


def requeue(test, *a, **kw):
    """`recovery.requeue` answers with a record; raising instead is a failed assertion."""
    try:
        return recovery.requeue(*a, **kw)
    except Exception as e:                      # noqa: BLE001 - any raise breaks the contract
        test.fail(f"requeue raised {type(e).__name__} instead of answering: {e}")

UTC = dt.timezone.utc
URG = C.case_key("URGENT_VERIFY")
P02 = ("synthetic-care", "0.2")
HERE = Path(__file__).parent
OPS = [M.grant("esc-1", ("escalate",), role="caregiver"),
       M.grant("adm-1", ("cancel_administratively",), role="operator"),
       M.grant("ops-1", ("requeue_change",), role="operator")]


def world(**kw):
    kw.setdefault("in_memory", True)
    return C.world(**kw)


def case(w, key=URG):
    return C.view(w)["cases"][key]


def offer(test, w, *records):
    out = w.offer(*records)
    test.assertEqual([o.outcome for o in out], ["accepted"] * len(records), [(o.outcome, o.reason) for o in out])
    w.run()


def unresolve(test, w, **out_kw):
    """Start verification and record an outcome on the kitchen only: the case scope is the bathroom."""
    kw = dict(verification_scope=["kitchen"], source_kind="direct_observation", outcome="safe_verified")
    kw.update(out_kw)
    offer(test, w, C.event("sv", URG, "start_verification", "carer-1"),
          C.event("out", URG, "verified_outcome", "carer-1", at="18:00", **kw))


# ------------------------------------------------------------------------------- owner directions
class ParkedWorkRecovery(unittest.TestCase):
    """Direction 1: an explicit, authorised, logged, idempotent operator requeue; retryable
    failures only; identity kept; never a blind requeue on restart."""

    def test_a_parked_care_request_is_recovered_only_by_an_authorised_operator(self):
        recs = M.base(kitchen={n: 2 for n in range(12, 17)}) + C.help_channel() + [C.help_signal()]
        recs += [C.obs_request("help-bath", "synthetic_help_signal", "bathroom"), M.memory_request("kc")]
        w = M.World(recs + C.ACTORS + OPS + [C.care_request()], care=False, in_memory=True)
        self.addCleanup(w.close)
        st = w.env.store
        row = next(c for c in st.queue(w.read, "failed") if "care-a" in c["subject_id"])
        self.assertEqual(row["last_error"], "HandlerUnavailable")
        self.assertEqual(recovery.parked(st, w.read)[0]["retry_class"], "handler_unavailable")
        now = dt.datetime(2026, 3, 18, tzinfo=UTC)
        # A caregiver without `requeue_change` is refused, and the refusal is logged.
        got = requeue(self, st, w.read, w.write, row["id"], operator_id="carer-1", reason="restored", now=now)
        self.assertEqual(got, {"requeued": False, "reason": "not_authorised:operation_not_granted"})
        # A failure that is not retryable is never requeued.
        st._b.update_change(row["id"], last_error="ContractError")
        got = requeue(self, st, w.read, w.write, row["id"], operator_id="ops-1", reason="restored", now=now)
        self.assertEqual(got, {"requeued": False, "reason": "not_retryable:ContractError"})
        st._b.update_change(row["id"], last_error="HandlerUnavailable")
        got = requeue(self, st, w.read, w.write, row["id"], operator_id="ops-1", reason="care handler restored",
                               now=now)
        self.assertEqual(got, {"requeued": True, "reason": "handler_unavailable"})
        after = next(c for c in st.queue(w.read) if c["id"] == row["id"])
        self.assertEqual((after["status"], after["kind"], after["subject_id"]), ("pending", row["kind"], row["subject_id"]))
        import json
        log = json.loads(after["requeue_log"])
        self.assertEqual([e["outcome"] for e in log],
                         ["refused:not_authorised:operation_not_granted", "refused:not_retryable:ContractError",
                          "requeued:handler_unavailable"])
        self.assertEqual((log[-1]["operator_id"], log[-1]["reason"]), ("ops-1", "care handler restored"))
        # Idempotent: a second requeue of the same change does nothing.
        again = requeue(self, st, w.read, w.write, row["id"], operator_id="ops-1", reason="again", now=now)
        self.assertEqual(again, {"requeued": False, "reason": "not_parked:pending"})
        self.assertEqual(len(json.loads(next(c for c in st.queue(w.read) if c["id"] == row["id"])["requeue_log"])), 3)
        # A restored worker with the handler now processes it.
        from unspoken.care.engine import CareEngine
        from unspoken.care.revision import CareHandler
        from unspoken.memory.revision import MemoryHandler
        from unspoken.observability.revision import Reviser
        care = CareEngine(st, w.obs, w.read, w.write, memory=w.memory)
        Reviser(st, w.obs, w.read, w.write, extensions=[MemoryHandler(st, w.memory, w.read), CareHandler(st, care, w.read)]
                ).run(limit=10_000)
        self.assertTrue(st.select(w.read, "DecisionVersion", [], scope_ids=None))
        self.assertEqual(next(c for c in st.queue(w.read) if c["id"] == row["id"])["status"], "done")

    def test_restart_does_not_requeue_parked_work(self):
        self.assertEqual(recovery.retry_class("SchemaViolation"), "not_retryable")
        self.assertEqual(recovery.retry_class("AccessDenied"), "not_retryable")
        self.assertEqual(recovery.retry_class(None), "not_retryable")


class Reopening(unittest.TestCase):
    """Direction 2: exact evidence versions and the journal position known at closure; a replay
    of known evidence reopens nothing; late-arriving evidence does, even if it was available
    before the closure."""

    def test_rule_on_underlying_evidence_and_the_closure_horizon(self):
        """Phase 7G: a new derived version is not new evidence; its underlying evidence is."""
        t = lambda h: dt.datetime(2026, 3, 17, h, tzinfo=dt.timezone.utc)
        closed = {"basis_ids": ["asm@1"], "known_by_utc": t(12)}
        prior = {"obs:a@1"}
        entered = {"obs:a@1": t(9), "obs:b@1": t(11), "obs:c@1": t(14), "obs:a@2": t(15)}

        def run(underlying):
            basis = [{"id": i} for i in underlying]
            return LC.reopen_assessment(closed, basis, underlying=underlying, prior_underlying=prior, entered=entered)
        # The same assessment version: nothing new.
        self.assertEqual(run({"asm@1": {"obs:a@1"}}), ([], [], None))
        # A recomputed version (new id) resting on the same evidence: nothing new.
        self.assertEqual(run({"asm@2": {"obs:a@1"}}), ([], [], None))
        # Evidence already in the journal before closure but not used: a replay, nothing new.
        self.assertEqual(run({"asm@2": {"obs:a@1", "obs:b@1"}}), ([], [], None))
        # Late-arriving evidence and a correction (new version) entered after closure: reopen.
        self.assertEqual(run({"asm@2": {"obs:a@1", "obs:c@1"}}), (["asm@2"], ["obs:c@1"], LC.REOPEN_RULE_UNDERLYING))
        self.assertEqual(run({"asm@2": {"obs:a@2"}}), (["asm@2"], ["obs:a@2"], LC.REOPEN_RULE_UNDERLYING))
        # Lineage that cannot be traced is not called new evidence; it asks for renewed verification.
        self.assertEqual(run({"asm@2": None}), (["asm@2"], [], LC.REOPEN_RULE_UNKNOWN))
        self.assertEqual(run({"asm@2": {"obs:zz@1"}}), (["asm@2"], [], LC.REOPEN_RULE_UNKNOWN))
        # Without a closure horizon, only the evidence the basis already rested on screens a
        # recomputation: it still reopens nothing.
        self.assertEqual(LC.reopen_assessment({**closed, "known_by_utc": None}, [{"id": "asm@2"}],
                                              underlying={"asm@2": {"obs:a@1"}}, prior_underlying=prior,
                                              entered=entered), ([], [], None))

    def resolved(self):
        w = world(sources=("help-bath",))
        self.addCleanup(w.close)
        offer(self, w, C.event("sv", URG, "start_verification", "carer-1"),
              C.event("out", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["bathroom"],
                      source_kind="direct_observation", outcome="safe_verified"))
        self.assertEqual(case(w)["state"], "RESOLVED")
        return w

    def test_a_replay_of_known_evidence_does_not_reopen(self):
        w = self.resolved()
        self.assertEqual([o.outcome for o in w.offer(C.help_signal())], ["duplicate"])
        w.run()
        self.assertEqual(case(w)["state"], "RESOLVED")

    def test_late_arriving_evidence_available_before_closure_reopens_with_its_rule(self):
        w = self.resolved()
        offer(self, w, C.help_signal(hhmm="16:00", i=1, avail=M.ts(17, "17:30")))   # available before 18:00
        c = case(w)
        self.assertEqual((c["state"], c["event"], c.get("reopen_rule")),
                         ("REOPENED", "new_material_evidence", LC.REOPEN_RULE_UNDERLYING))
        self.assertTrue(c["reopen_evidence_ids"])
        self.assertTrue(set(c["reopen_evidence_ids"]) <= set(c["basis_ids"]))
        # The reopening names the exact new underlying observation, not just a recomputed version.
        self.assertEqual(len(c["reopen_underlying_ids"]), 1)
        self.assertIn(":observation:", c["reopen_underlying_ids"][0])


class UnresolvedUrgentVerification(unittest.TestCase):
    """Direction 3: an unsuccessful verification leaves the urgent obligation outstanding, with
    its reason; only an authorised follow-up or a policy-named synthetic escalation follows."""

    def test_the_obligation_stays_and_follow_up_and_escalation_are_authorised(self):
        w = world(policy=P02, extra=OPS)
        self.addCleanup(w.close)
        unresolve(self, w)
        c = case(w)
        self.assertEqual((c["state"], c.get("unresolved_reason"), c.get("obligations")),
                         ("UNRESOLVED", "verification_scope_narrower_than_case", ["urgent_verification_outstanding"]))
        offer(self, w, C.event("e0", URG, "escalate", "carer-1", at="18:10"))          # carer-1 may not escalate
        self.assertEqual((case(w)["applied"], case(w).get("refusal")), (False, "not_authorised:operation_not_granted"))
        offer(self, w, C.event("e1", URG, "escalate", "esc-1", at="18:20"))
        c = case(w)
        self.assertEqual((c["state"], c["applied"], c.get("unresolved_reason")), ("UNRESOLVED", True,
                                                                             "verification_scope_narrower_than_case"))
        esc = [n for n in C.view(w)["notifications"].values() if n["case_key"] == URG and n["recipient_role"] == "operator"]
        self.assertEqual([(n["channel"], n["state"]) for n in esc], [("sandbox", "QUEUED")])
        offer(self, w, C.event("f1", URG, "follow_up_verification", "carer-1", at="18:30"),
              C.event("o2", URG, "verified_outcome", "carer-1", at="19:00", verification_scope=["bathroom"],
                      source_kind="direct_observation", outcome="safe_verified"))
        self.assertEqual((case(w)["state"], case(w).get("obligations")), ("RESOLVED", []))

    def test_an_inconclusive_full_scope_outcome_is_unresolved(self):
        w = world(policy=P02)
        self.addCleanup(w.close)
        unresolve(self, w, verification_scope=["bathroom"], outcome="inconclusive")
        self.assertEqual((case(w)["state"], case(w).get("unresolved_reason")), ("UNRESOLVED", "verification_inconclusive"))

    def test_without_an_escalation_rule_escalation_is_refused_and_named_pending(self):
        w = world(extra=OPS)                                       # synthetic-care 0.1
        self.addCleanup(w.close)
        unresolve(self, w)
        self.assertEqual(case(w).get("obligations"), ["urgent_verification_outstanding", "escalation_rule_pending"])
        offer(self, w, C.event("e1", URG, "escalate", "esc-1", at="18:20"))
        self.assertEqual((case(w)["applied"], case(w).get("refusal")), (False, "no_escalation_rule_in_policy"))
        self.assertFalse([n for n in C.view(w)["notifications"].values() if n["recipient_role"] == "operator"])

    def test_follow_up_is_only_for_an_unresolved_urgent_case(self):
        pol = POLICIES["synthetic-care@0.2"]
        ev = {"event": "follow_up_verification"}
        self.assertEqual(LC.apply_care_event("RESOLVED", "URGENT_VERIFY", ev, pol, opened_scope=["x"]),
                         ("RESOLVED", "only_for_unresolved_urgent_verify"))
        self.assertEqual(LC.apply_care_event("UNRESOLVED", "REVIEW", ev, pol, opened_scope=["x"]),
                         ("UNRESOLVED", "only_for_unresolved_urgent_verify"))


class AdministrativeCancellation(unittest.TestCase):
    """Direction 5: reviewed, scoped, reasoned, evidenced; never a resolution; automatic urgent
    cancellation stays refused."""

    def test_only_a_listed_reason_with_household_evidence_cancels_and_it_is_not_a_resolution(self):
        w = world(policy=P02, extra=OPS + [M.grant("carer-b", ("acknowledge",), home="home-b", role="caregiver")])
        self.addCleanup(w.close)
        sig = next(n for n in w.nodes("Observation") if "help-btn-16-00" in n["id"])["id"]
        offer(self, w, C.event("x1", URG, "administrative_cancel", "adm-1", reason="looked_fine", evidence_ids=[sig]))
        self.assertEqual(case(w).get("refusal"), "no_admin_cancel_reason_in_policy")
        other = next(n for n in w.nodes("ConsentGrant") if n["scope_id"] == M.B)["id"]     # another household's
        offer(self, w, C.event("x2", URG, "administrative_cancel", "adm-1", at="17:10", reason="test_case",
                               evidence_ids=[other]))
        self.assertEqual(case(w).get("refusal"), "cancel_evidence_not_found")
        offer(self, w, C.event("x3", URG, "administrative_cancel", "carer-1", at="17:20", reason="test_case",
                               evidence_ids=[sig]))
        self.assertEqual(case(w).get("refusal"), "not_authorised:operation_not_granted")
        offer(self, w, C.event("x4", URG, "policy_cancel", "clin-1", at="17:30", reason="synthetic-cancel/superseded-review"))
        self.assertEqual(case(w).get("refusal"), "urgent_verify_cannot_be_cancelled_by_policy")
        # Phase 7G: the urgent signal itself does not establish that the case is a test case.
        offer(self, w, C.event("x5", URG, "administrative_cancel", "adm-1", at="17:40", reason="test_case",
                               evidence_ids=[sig]))
        self.assertEqual(case(w).get("refusal"), "test_case_requires_authorised_test_provenance")
        self.assertEqual(case(w)["state"], "OPEN")
        # Authorised test provenance naming this exact case does.
        offer(self, w, M.r("context_fact", "test-mark", subject_scope={"kind": "household", "key": "home-a"},
                           predicate=LC.TEST_CASE_PREDICATE, value_text=URG, valid_from=M.ts(16),
                           available_at=M.ts(17, "17:45"), availability_basis="fixture",
                           verification_state="source_reported", source_role="operator", reported_by="adm-1"))
        mark = M.ID + "context:test-mark@1"
        offer(self, w, C.event("x5b", URG, "administrative_cancel", "adm-1", at="17:50", reason="test_case",
                               evidence_ids=[mark]))
        c = case(w)
        self.assertEqual((c["state"], c["applied"], c.get("cancel_reason"), c.get("cancel_evidence_ids"), c.get("obligations")),
                         ("CANCELLED_ADMINISTRATIVELY", True, "test_case", [mark], []))
        self.assertNotEqual(c["state"], "RESOLVED")
        offer(self, w, C.event("x6", URG, "verified_outcome", "carer-1", at="18:00", verification_scope=["bathroom"],
                               source_kind="direct_observation", outcome="safe_verified"))
        self.assertEqual((case(w)["state"], case(w).get("refusal")), ("CANCELLED_ADMINISTRATIVELY", "case_closed_permanently"))

    def test_policy_0_1_admits_no_administrative_cancellation(self):
        pol = POLICIES["synthetic-care@0.1"]
        ev = {"event": "administrative_cancel", "reason": "test_case", "evidence_ids": ["e@1"]}
        self.assertEqual(LC.apply_care_event("OPEN", "URGENT_VERIFY", ev, pol, opened_scope=["x"]),
                         ("OPEN", "no_admin_cancel_reason_in_policy"))
        self.assertEqual(POLICIES["synthetic-care@0.1"].table().keys() & {"escalation", "admin_cancel"}, set())

    def test_the_read_schema_lists_every_case_state(self):
        import json
        from unspoken.contracts import enums as E
        root = Path(__file__).parents[2]
        schema = json.loads((root / "schemas/read-0.3-provisional.schema.json").read_text())["$defs"]
        self.assertEqual(sorted(schema["caseState"]["enum"]), sorted(E.CARE_STATES))

    def test_the_contract_requires_a_reason_and_evidence(self):
        w = world(policy=P02, extra=OPS)
        self.addCleanup(w.close)
        out = w.offer(C.event("x1", URG, "administrative_cancel", "adm-1", reason="test_case"))
        self.assertEqual((out[0].outcome, out[0].reason), ("rejected", "missing_key:evidence_ids"))


class PlacementVerificationAuthority(unittest.TestCase):
    """Direction 6: a role title alone is not authority; the grant's operation is."""

    def test_an_installer_role_without_the_operation_does_not_verify(self):
        t = lambda d: dt.datetime(2026, 3, d, tzinfo=UTC)
        pl = {"logical_id": "pl", "channel_id": "ch", "spatial_scope": "bathroom"}
        v = {"id": "v@1", "logical_id": "v", "version": 1, "placement_id": "pl", "channel_id": "ch",
             "spatial_scope": "bathroom", "state": "active", "valid_from_utc": t(1), "available_at_utc": t(2),
             "method": "on_site_inspection", "verifier_id": "inst-9", "scope_id": "H1"}
        g = {"id": "g@1", "logical_id": "g", "version": 1, "actor_id": "inst-9", "actor_role": "installer",
             "scope_id": "H1", "state": "active", "operations": ["acknowledge"], "effective_from_utc": t(1),
             "available_at_utc": t(1)}
        self.assertEqual(A.placement_status(pl, [v], [g], at=t(5), known_at=t(5))[::2],
                         ("unverified", "verifier_not_authorised:operation_not_granted"))
        g2 = {**g, "operations": ["verify_placement"]}
        self.assertEqual(A.placement_status(pl, [v], [g2], at=t(5), known_at=t(5))[0], "independently_verified")


# ------------------------------------------------------------------- review areas not executed
class ReviewGaps(unittest.TestCase):
    """Smallest assertions for areas G2 left unexecuted (T01, T04, C07, C09, C10)."""

    @classmethod
    def setUpClass(cls):
        cls.w = world()

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_c07_an_expired_grant_does_not_authorise(self):
        t = lambda d: dt.datetime(2026, 3, d, tzinfo=UTC)
        g = {"id": "g@1", "logical_id": "g", "version": 1, "actor_id": "clin-2", "scope_id": "H1", "state": "active",
             "operations": ["approve_baseline"], "effective_from_utc": t(1), "effective_to_utc": t(4),
             "available_at_utc": t(1)}
        self.assertEqual(A.authorise([g], actor_id="clin-2", operation="approve_baseline", scope_id="H1", at=t(5),
                                     known_at=t(5)), (None, "grant_not_effective"))

    def test_c09_decision_names_policy_hash_and_breaks_no_horizon(self):
        w = self.w
        dec = max(w.nodes("DecisionVersion"), key=lambda n: n["version"])
        self.assertEqual(dec["policy_hash"], POLICIES["synthetic-care@0.1"].hash)
        lin = lineage(w.env.store, w.read, dec["id"], C.A)
        self.assertEqual(lin["horizon_breaches"], [])
        derived = [i for i, n in lin["nodes"].items() if "derived_input" in n.get("roles", [])]
        self.assertTrue(derived and all("@" in i for i in derived))           # exact versions, not logical ids

    def test_t04_other_household_lineage_and_ancestry_are_refused_without_disclosure(self):
        w = self.w
        dec = max(w.nodes("DecisionVersion"), key=lambda n: n["version"])
        gb = w.caregiver(M.B, actor="carer-b")
        for call in (lambda: lineage(w.env.store, gb, dec["id"], C.A),
                     lambda: shared_ancestry(w.env.store, gb, [dec["id"]], C.A)):
            with self.assertRaises(AccessDenied) as e:
                call()
            self.assertEqual(e.exception.code, "scope_not_granted")
            text = str(e.exception) + repr(e.exception.args)
            self.assertNotIn("help-btn", text)
            self.assertNotIn(dec["id"], text)


class ReviewGapsRevision(unittest.TestCase):
    """T01 exact versions after a correction; C10 which changes revise a decision."""

    def test_t01_an_old_decision_keeps_the_exact_earlier_input_version(self):
        w = world()
        self.addCleanup(w.close)
        old = max(w.nodes("DecisionVersion"), key=lambda n: n["version"])
        sig = {**C.help_signal(), "result": "not_detected", "available_at": M.ts(17, "18:00"), "supersedes_version": 1}
        self.assertEqual(w.env.ingestor.correct(sig).outcome, "corrected")
        w.run()
        new = max(w.nodes("DecisionVersion"), key=lambda n: n["version"])
        self.assertGreater(new["version"], old["version"])
        old_nodes = lineage(w.env.store, w.read, old["id"], C.A)["nodes"]
        new_nodes = lineage(w.env.store, w.read, new["id"], C.A)["nodes"]
        o1 = [i for i in old_nodes if "help-btn-16-00@" in i]
        self.assertEqual([i.rsplit("@", 1)[1] for i in o1], ["1"])
        self.assertIn("2", [i.rsplit("@", 1)[1] for i in new_nodes if "help-btn-16-00@" in i])

    def test_c10_care_events_and_new_grants_do_not_revise_the_decision(self):
        w = world()
        self.addCleanup(w.close)
        before = max(w.nodes("DecisionVersion"), key=lambda n: n["version"])["id"]
        offer(self, w, C.event("ack", URG, "acknowledge", "carer-1"), M.grant("carer-7", ("acknowledge",), role="caregiver",
                                                                              at=17))
        self.assertEqual(max(w.nodes("DecisionVersion"), key=lambda n: n["version"])["id"], before)
        offer(self, w, M.det("kitchen-pir", "home-a", 16, 71, "22:00", avail=M.ts(17, "19:00")))
        self.assertNotEqual(max(w.nodes("DecisionVersion"), key=lambda n: n["version"])["id"], before)


@S.file_store
class ReviewGapsFiles(unittest.TestCase):
    """C13 refused acts across a journal rebuild; E1 erasure of every care label with data;
    X01 a store of the previous schema is refused by name; F1 a kill inside a care pass."""

    def test_c13_a_refused_act_is_the_same_after_rebuild(self):
        w = C.world(in_memory=False)
        self.addCleanup(w.close)
        offer(self, w, C.event("bad", URG, "acknowledge", "stranger"))
        keep = ("state", "event", "applied", "refusal", "case_key", "version")
        sem = lambda st, g: sorted(tuple((k, repr(n.get(k))) for k in keep)
                                   for n in st.select(g, "CareCase", [], scope_ids=None))
        orig = sem(w.env.store, w.read)
        self.assertIn((("state", "'OPEN'"), ("event", "'acknowledge'"), ("applied", "False"),
                       ("refusal", "'not_authorised:no_grant_for_actor'")),
                      [tuple(x for x in row if x[0] in ("state", "event", "applied", "refusal")) for row in orig])
        env = S.Env("relate", tmp=w.env.tmp, name="rebuilt", journal=w.env.journal, gateway=w.env.gw)
        try:
            _, r = replayed(env)
            self.assertEqual(sem(env.store, r), orig)
        finally:
            env.close()

    def test_e1_erasure_removes_every_care_label_that_held_data(self):
        w = C.world(in_memory=False, policy=P02, extra=OPS + [C.verification("v-ok", "help-btn-p", "help-btn", "bathroom")])
        self.addCleanup(w.close)
        unresolve(self, w)
        labels = CARE_LABELS + ("MonitorRequest",)
        for label in labels:
            self.assertTrue([n for n in w.nodes(label) if n["scope_id"] == C.A], label + " empty before erasure")
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, C.A)
        for label in labels:
            self.assertEqual([n["id"] for n in w.nodes(label) if n["scope_id"] == C.A], [], label)
        data = w.env.path.read_bytes()
        self.assertNotIn(b"help-btn-16-00", data)
        self.assertNotIn(b"help-btn-16-00", w.env.journal.path.read_bytes())

    def test_x01_a_previous_schema_store_is_refused_by_name(self):
        env = S.Env()
        try:
            env.store._b.set_meta("schema", "unspoken-graph/4")
            env.store.checkpoint()
            env.store.close()
            with self.assertRaises(Exception) as e:
                Store.open("relate", env.path, gateway=env.gw, mode="SYNTHETIC_LAB", store_id="main")
            self.assertIn("unspoken-graph/4", str(e.exception))
        finally:
            env.store = type("Closed", (), {"close": lambda self: None})()
            env.close()

    def test_f1_a_kill_inside_a_care_pass_is_recovered_once(self):
        tmp = Path(tempfile.mkdtemp(prefix="unspoken-care-kill-"))
        try:
            rc = subprocess.run([sys.executable, str(HERE / "_care_child.py"), str(tmp)], cwd=HERE,
                                capture_output=True, timeout=600).returncode
            self.assertEqual(rc, 9)
            env = S.Env(tmp=tmp)
            try:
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
                self.assertGreaterEqual(env.store.recovered_changes, 1)
                decs = lambda: env.store.select(r, "DecisionVersion", [], scope_ids=None)
                before = len(decs())
                self.assertEqual(care.read(r, C.ID + "request:care-a", C.A)["decision"]["freshness"], "pending_revision")
                rev = Reviser(env.store, obs, r, wr, extensions=[MemoryHandler(env.store, mem, r),
                                                                 CareHandler(env.store, care, r)])
                rev.run(limit=10_000)
                self.assertEqual(len(decs()), before + 1)
                self.assertEqual(care.read(r, C.ID + "request:care-a", C.A)["decision"]["freshness"], "current")
                self.assertEqual(rev.run(limit=10_000), 0)
            finally:
                env.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
