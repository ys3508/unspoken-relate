"""Phase 6 in the graph: hypotheses and next best evidence on native Relate. Synthetic only.

Default backend: in-memory Relate (UNSPOKEN_TEST_STORE=memory). Erasure and journal rebuild use
the file store. Pure rule checks live in test_hypothesis_rules (no graph). Scenario ids (HYP-,
NBE-, REV-) are public engineering scenarios from the Phase 6 authorization.
"""
from __future__ import annotations

import unittest

import _hyp as H
import _mem as M
import _support as S
from unspoken.governance import privacy
from unspoken.governance.gateway import AccessDenied
from unspoken.trace.lineage import lineage
from unspoken.trace.receipt import receipt

LABELS = ("Hypothesis", "EvidenceRecommendation")


def ok(test, w, *records):
    out = w.offer(*records)
    want = ["corrected" if "supersedes_version" in r else "accepted" for r in records]
    test.assertEqual([o.outcome for o in out], want, [(o.outcome, o.reason) for o in out])
    w.run()
    test.assertEqual([l for l in w.reviser.log if "failed" in l], [])


def versions(w, label=None) -> dict[str, int]:
    """logical id -> number of versions, for the Phase 6 labels of home-a."""
    out: dict[str, int] = {}
    for lbl in ((label,) if label else LABELS):
        for n in w.nodes(lbl):
            if n["scope_id"] == H.A:
                out[n["logical_id"]] = out.get(n["logical_id"], 0) + 1
    return out


def edges(w, src: str, *types) -> list[tuple[str, str]]:
    return [(t, d) for t in types for _, d in w.env.store.edges_from(w.read, [src], (t,), scope_ids=[H.A])]


def fid(key) -> str:
    return H.ID + f"context:{key}@1"


class Base(unittest.TestCase):
    def world(self, *a, **kw):
        w = H.world(*a, **kw)
        self.addCleanup(w.close)
        self.assertEqual([l for l in w.reviser.log if "failed" in l], [])
        return w


class Graph(Base):
    """Read-only checks on one world."""
    @classmethod
    def setUpClass(cls):
        cls.w = H.world()

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_six_hypotheses_rest_on_the_exact_change_version(self):
        w = self.w
        cr = max((n for n in w.nodes("ChangeRecord") if n["status"] == "observed_pattern_change"),
                 key=lambda n: n["version"])
        hyps = [n for n in w.nodes("Hypothesis") if n["scope_id"] == H.A]
        self.assertEqual(sorted(h["family"] for h in hyps), ["H1", "H2", "H3", "H4", "H5", "H6"])
        for h in hyps:
            self.assertEqual(h["change_id"], cr["id"])
            self.assertIn(("DEPENDS_ON", cr["id"]), edges(w, h["id"], "DEPENDS_ON"))
            self.assertEqual(edges(w, h["id"], "ABOUT_CHANGE"), [("ABOUT_CHANGE", cr["id"])])
            self.assertEqual(h["rule_version"], "hyp/0.1-unvalidated")

    def test_hyp01_ambiguous_change_keeps_every_applicable_family_unresolved(self):
        v = H.view(self.w)
        self.assertEqual({h["freshness"] for h in v["hypotheses"]}, {"current"})
        for h in v["hypotheses"]:
            self.assertEqual((h["presence_status"], h["relationship_status"]), ("unresolved", "unresolved"),
                             h["family"])
        self.assertEqual(H.fam(v, "H3")["applicability"], "undetermined")
        self.assertNotIn("probab", str(v))

    def test_nbe01_recommendation_tests_hypotheses_through_graph_edges(self):
        v = H.view(self.w)
        rec = v["recommendation"]
        self.assertEqual(rec["status"], "recommend")
        tested = {d for _, d in edges(self.w, rec["id"], "TESTS")}
        fam_of = {h["id"]: h["family"] for h in v["hypotheses"]}
        self.assertEqual(sorted(fam_of[t] for t in tested), ["H2", "H3", "H4", "H5"])
        deferred = {d["kind"]: d["reason"] for d in rec["selection"]["deferred"]}
        self.assertEqual(deferred["authorised_functional_observation"],
                         "proportionality_lower_burden_candidates_first")
        self.assertEqual({tuple(sorted(x)) for x in [edges(self.w, rec["id"], "DEPENDS_ON")]},
                         {tuple(sorted(("DEPENDS_ON", h) for h in fam_of))})

    def test_care_decision_and_hypotheses_do_not_feed_each_other(self):
        w = self.w
        hyp_ids = {n["id"] for n in w.nodes("Hypothesis")}
        for d in w.nodes("DecisionVersion"):
            self.assertFalse({x for _, x in edges(w, d["id"], "DEPENDS_ON")} & hyp_ids)
        for h in w.nodes("Hypothesis"):
            lin = lineage(w.env.store, w.read, h["id"], H.A)
            self.assertFalse([i for i, n in lin["nodes"].items() if n["label"] in ("DecisionVersion", "CareCase")])

    def test_receipt_traces_a_hypothesis_to_the_change_and_its_days(self):
        w = self.w
        h = H.fam(H.view(w), "H2")
        rc = receipt(w.env.store, w.read, h["id"], H.A, obs=w.obs, mem=w.memory, journal=w.env.journal)
        self.assertEqual(rc["current_standing"]["fitness"], "current")
        lin = lineage(w.env.store, w.read, h["id"], H.A)
        labels = {n["label"] for n in lin["nodes"].values()}
        self.assertTrue({"ChangeRecord", "Feature", "Observation"} <= labels, labels)


class Revision(Base):
    def test_rev01_routine_report_revises_only_routine_and_the_recommendation(self):
        w = self.world()
        before, decisions = versions(w), len(w.nodes("DecisionVersion"))
        ok(self, w, H.fact("r1", "routine_change"))
        after = versions(w)
        changed = sorted(k for k in after if after[k] != before.get(k))
        v = H.view(w)
        h2 = H.fam(v, "H2")
        self.assertEqual(sorted(changed), sorted([h2["id"].split("@")[0], v["recommendation"]["id"].split("@")[0]]))
        self.assertEqual((h2["version"], h2["presence_status"], h2["relationship_status"]),
                         (2, "supported", "unresolved"))
        self.assertIn(("FACTOR_SUPPORTED_BY", fid("r1")), edges(w, h2["id"], "FACTOR_SUPPORTED_BY"))
        self.assertIn(("DEPENDS_ON", fid("r1")), edges(w, h2["id"], "DEPENDS_ON"))
        self.assertEqual(len(w.nodes("DecisionVersion")), decisions)       # the care action does not change
        self.assertEqual(H.fam(v, "H6")["presence_status"], "unresolved")  # the unknown stays open

    def test_rev02_unrelated_context_writes_nothing(self):
        w = self.world()
        before = versions(w)
        ok(self, w, H.fact("old", "routine_change", frm=1, to=3), H.fact("b1", "routine_change", home="home-b"))
        self.assertEqual(versions(w), before)

    def test_rev03_history_keeps_what_was_known_before_the_report(self):
        w = self.world()
        ok(self, w, H.fact("r1", "routine_change"))
        old = H.fam(H.view(w, as_of=M.ts(17, "06:00")), "H2")
        self.assertEqual((old["version"], old["historical"], old["current_freshness"]), (1, True, "superseded"))
        self.assertEqual(old["presence_status"], "unresolved")
        self.assertNotIn(fid("r1"), old["input_ids"])
        now = H.fam(H.view(w), "H2")
        self.assertIn(fid("r1"), now["input_ids"])

    def test_rev04_pending_context_withholds_current_values(self):
        w = self.world()
        w.offer(H.fact("r1", "routine_change"))
        v = H.view(w)
        h2 = H.fam(v, "H2")
        self.assertEqual((h2["freshness"], h2.get("withheld_values")), ("pending_revision", True))
        self.assertNotIn("presence_status", h2)
        self.assertEqual(v["recommendation"]["freshness"], "pending_revision")
        w.run()
        self.assertEqual(H.fam(H.view(w), "H2")["freshness"], "current")

    def test_rev04_pending_grant_withholds_the_recommendation(self):
        """A grant changes who can be asked: until its change is processed the recommendation is
        not current. Memory knows nothing of grants, so only the hypothesis pending rule sees it."""
        w = self.world()
        w.offer(M.grant("carer-3", ("report_context",), role="caregiver", at=17))
        rec = H.view(w)["recommendation"]
        self.assertEqual((rec["freshness"], rec.get("withheld_values"), rec.get("pending_reason")),
                         ("pending_revision", True, "ConsentGrant_pending"))
        self.assertNotIn("recommended", rec)
        w.run()
        self.assertEqual(H.view(w)["recommendation"]["freshness"], "current")

    def test_hyp06_conflicting_reports_are_kept(self):
        w = self.world()
        ok(self, w, H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", "absent", by="carer-2"))
        h2 = H.fam(H.view(w), "H2")
        self.assertEqual((h2["presence_status"], h2["presence_reason"], h2["conflict"]),
                         ("unresolved", "conflicting_evidence", True))
        self.assertIn(("FACTOR_SUPPORTED_BY", fid("r1")), edges(w, h2["id"], "FACTOR_SUPPORTED_BY"))
        self.assertIn(("FACTOR_CONTRADICTED_BY", fid("r2")), edges(w, h2["id"], "FACTOR_CONTRADICTED_BY"))

    def test_nbe04_same_reporter_twice_is_one_source(self):
        w = self.world()
        ok(self, w, H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-1", frm=12))
        v = H.view(w)
        ind = H.fam(v, "H2")["independence"]
        self.assertEqual((ind["known_distinct_groups"], ind["independence_claimed"]), (1, False))
        self.assertEqual(ind["pairs"][0]["category"], "known_shared_source")
        cands = {(c["kind"], c["actor"]): c for c in v["recommendation"]["candidates"]}
        self.assertEqual((cands[("clarify_routine_change", "carer-1")]["new_source"],
                          cands[("clarify_routine_change", "carer-2")]["new_source"]), (False, True))

    def test_unauthorised_reporter_is_cited_as_context_and_leaves_a_gap(self):
        w = self.world()
        ok(self, w, H.fact("x", "routine_change", by="neighbour-9"))
        v = H.view(w)
        h2 = H.fam(v, "H2")
        self.assertEqual(h2["presence_status"], "unresolved")
        self.assertIn(("CONTEXT_FOR", fid("x")), edges(w, h2["id"], "CONTEXT_FOR"))
        self.assertEqual(edges(w, h2["id"], "FACTOR_SUPPORTED_BY"), [])
        self.assertIn("unverified_context", [g["kind"] for g in h2["gaps"]])
        self.assertIn("clarify_report_provenance", [c["kind"] for c in v["recommendation"]["candidates"]])

    def test_hyp05_verified_functional_observation_supports_only_its_own_scope(self):
        w = self.world()
        decisions = len(w.nodes("DecisionVersion"))
        ok(self, w, H.fact("f1", "functional_observation", by="clin-1", role="clinician",
                           state="independently_verified"))
        h1 = H.fam(H.view(w), "H1")
        self.assertEqual((h1["presence_status"], h1["relationship_status"]), ("independently_verified", "unresolved"))
        self.assertEqual(len(w.nodes("DecisionVersion")), decisions)          # no automatic escalation

    def test_nbe02_new_grant_and_unavailability_change_only_the_recommendation(self):
        w = self.world()
        hyps = versions(w, "Hypothesis")
        ok(self, w, M.grant("carer-3", ("report_context",), role="caregiver", at=17),
           H.fact("na", "evidence_unavailable", "verify_device_coverage", by="inst-1", role="operator"))
        self.assertEqual(versions(w, "Hypothesis"), hyps)
        rec = H.view(w)["recommendation"]
        self.assertGreater(rec["version"], 1)
        self.assertIn(("clarify_routine_change", "carer-3"), [(r["kind"], r["actor"]) for r in rec["recommended"]])
        x = next(x for x in rec["selection"]["excluded"] if x["kind"] == "verify_device_coverage")
        self.assertEqual(x["eligibility"], "requires_external_availability")


class Urgent(Base):
    def test_nbe06_rev06_urgent_case_stays_first_and_open_after_a_benign_explanation(self):
        w = self.world(signal=True)
        rec = H.view(w)["recommendation"]
        self.assertEqual(rec["status"], "urgent_obligation_first")
        self.assertEqual([r["kind"] for r in rec["recommended"]], ["urgent_verification"])
        case = next(c for c in w.nodes("CareCase") if c["action_class"] == "URGENT_VERIFY")
        self.assertEqual(edges(w, rec["id"], "CONSTRAINED_BY"), [("CONSTRAINED_BY", case["id"])])
        ok(self, w, H.fact("r1", "routine_change"), H.fact("v1", "visitor_present", by="carer-2"))
        v = H.view(w)
        self.assertEqual(H.fam(v, "H2")["presence_status"], "supported")
        urgent = [c for c in w.nodes("CareCase") if c["action_class"] == "URGENT_VERIFY"]
        self.assertEqual(max(urgent, key=lambda c: c["version"])["state"], "OPEN")
        self.assertEqual(v["recommendation"]["status"], "urgent_obligation_first")

    def test_a_care_event_reaches_the_recommendation_through_the_new_case_version(self):
        import _care as C
        w = self.world(signal=True)
        ok(self, w, C.event("ack", C.case_key("URGENT_VERIFY"), "acknowledge", "carer-1"))
        rec = H.view(w)["recommendation"]
        case = max((c for c in w.nodes("CareCase") if c["action_class"] == "URGENT_VERIFY"),
                   key=lambda c: c["version"])
        self.assertEqual(case["state"], "ACKNOWLEDGED")
        self.assertEqual(rec["status"], "urgent_obligation_first")
        self.assertEqual(edges(w, rec["id"], "CONSTRAINED_BY"), [("CONSTRAINED_BY", case["id"])])


    def test_an_unresolved_urgent_case_keeps_its_obligation_first(self):
        """Gate 2 direction 3 across layers: an unsuccessful verification does not end the urgent
        obligation, so the recommendation still puts it first; a resolution ends it."""
        import _care as C
        w = self.world(signal=True)
        key = C.case_key("URGENT_VERIFY")
        ok(self, w, C.event("sv", key, "start_verification", "carer-1"),
           C.event("out", key, "verified_outcome", "carer-1", at="18:00", verification_scope=["kitchen"],
                   source_kind="direct_observation", outcome="safe_verified"))
        case = max((c for c in w.nodes("CareCase") if c["action_class"] == "URGENT_VERIFY"),
                   key=lambda c: c["version"])
        self.assertEqual(case["state"], "UNRESOLVED")
        rec = H.view(w)["recommendation"]
        self.assertEqual(rec["status"], "urgent_obligation_first")
        self.assertEqual(edges(w, rec["id"], "CONSTRAINED_BY"), [("CONSTRAINED_BY", case["id"])])


class Governance(Base):
    def test_other_households_cannot_read_hypotheses(self):
        w = self.world()
        g = w.caregiver(M.B, actor="carer-b")
        with self.assertRaises(AccessDenied):
            H.view(w, grant=g)

    def test_withdrawn_consent_refuses_hypothesis_reads(self):
        w = self.world()
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.withdraw_consent(w.env.store, w.env.journal, w.env.gw, admin, H.A)
        with self.assertRaises(AccessDenied) as e:
            w.hyp.read(w.read, "any", H.A)
        self.assertEqual(e.exception.code, "consent_withdrawn")

    def test_erasure_removes_hypotheses_recommendations_and_reported_context(self):
        w = self.world(in_memory=False, extra=[H.fact("secret", "routine_change", value="present")])
        self.assertTrue(versions(w))
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, H.A)
        for label in LABELS + ("ContextFact",):
            self.assertEqual([n["id"] for n in w.nodes(label) if n["scope_id"] == H.A], [], label)
        data = w.env.path.read_bytes() if w.env.path and w.env.path.is_file() else b""
        self.assertNotIn(b"context:secret", data)

    def test_rebuild_from_the_journal_restores_the_same_hypotheses(self):
        from unspoken.care.engine import CareEngine
        from unspoken.care.revision import CareHandler
        from unspoken.hypothesis.engine import HypothesisEngine
        from unspoken.hypothesis.revision import HypothesisHandler
        from unspoken.memory.engine import MemoryEngine
        from unspoken.memory.revision import MemoryHandler
        from unspoken.observability.engine import Engine
        from unspoken.observability.revision import Reviser
        w = self.world(in_memory=False)
        ok(self, w, H.fact("r1", "routine_change"))
        keep = ("family", "applicability", "presence_status", "relationship_status", "gaps", "contributions",
                "version", "status", "recommended", "change_id")

        def sem(store, grant):
            return sorted(tuple((k, repr(n.get(k))) for k in keep) for label in LABELS
                          for n in store.select(grant, label, [], scope_ids=None))
        orig = sem(w.env.store, w.read)
        env = S.Env("relate", tmp=w.env.tmp, name="rebuilt", journal=w.env.journal, gateway=w.env.gw)
        try:
            r, wr = env.engine(), env.engine_write()
            obs = Engine(env.store, r, wr)
            mem = MemoryEngine(env.store, obs, r, wr)
            care = CareEngine(env.store, obs, r, wr, memory=mem)
            hyp = HypothesisEngine(env.store, obs, r, wr, memory=mem)
            Reviser(env.store, obs, r, wr, extensions=[MemoryHandler(env.store, mem, r),
                                                      CareHandler(env.store, care, r),
                                                      HypothesisHandler(env.store, hyp, r)]).run(limit=10_000)
            self.assertEqual(sem(env.store, r), orig)
        finally:
            env.close()


if __name__ == "__main__":
    unittest.main()
