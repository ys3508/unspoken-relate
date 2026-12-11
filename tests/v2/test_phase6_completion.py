"""Phase 6 completion in the graph: coverage verification (H5), scoped verified independence,
the evidence request lifecycle and the synthetic-care@0.3 integration. Synthetic only.

Default backend: in-memory Relate (UNSPOKEN_TEST_STORE=memory). Erasure uses the file store.
Pure rules for the same contracts are in test_hypothesis_rules (no graph). These are public
engineering scenarios, not hidden evaluation cases.
"""
from __future__ import annotations

import json
import unittest

import _care as C
import _hyp as H
import _mem as M
import _support as S
from unspoken.governance import privacy

NEW_LABELS = ("CoverageVerification", "IndependenceVerification", "EvidenceRequestEvent", "EvidenceRequest")


def ok(test, w, *records, outcome="accepted"):
    out = w.offer(*records)
    test.assertEqual([o.outcome for o in out], [outcome] * len(records), [(o.outcome, o.reason) for o in out])
    w.run()
    test.assertEqual([l for l in w.reviser.log if "failed" in l], [])


def edges(w, src: str, *types) -> list[tuple[str, str]]:
    return [(t, d) for t in types for _, d in w.env.store.edges_from(w.read, [src], (t,), scope_ids=[H.A])]


def decision(w) -> dict:
    rows = [n for n in w.nodes("DecisionVersion") if n["scope_id"] == H.A]
    d = max(rows, key=lambda n: n["version"])
    return {**d, "actions": json.loads(d["actions"]) if isinstance(d["actions"], str) else d["actions"]}


def nversions(w, label) -> int:
    return len([n for n in w.nodes(label) if n["scope_id"] == H.A])


class Base(unittest.TestCase):
    def world(self, *a, **kw):
        w = H.world(*a, **kw)
        self.addCleanup(w.close)
        self.assertEqual([l for l in w.reviser.log if "failed" in l], [])
        return w


class CoverageVerification(Base):
    def test_impairment_verifies_the_sensing_limitation_and_cites_the_verification(self):
        w = self.world()
        before = decision(w)
        ok(self, w, H.coverage_ver("cv1", "coverage_impaired", frm=13, to=14))
        h5 = H.fam(H.view(w), "H5")
        vid = H.ID + "coverage_verification:cv1@1"
        self.assertEqual(h5["presence_status"], "independently_verified")
        # Phase 7G: the impairment ([13, 14): day 13) supports measurement impact on that departure
        # day only; days 12, 14, 15 and 16 stay unverified, so the change as a whole is not explained.
        self.assertEqual(h5["relationship_status"], "supported")
        self.assertEqual(h5["relationship_reason"], "verified_impairment_on_some_departure_days")
        sc = h5["relationship_scope"]
        self.assertEqual((sc["kind"], sc["resident_behaviour"], len(sc["departure_days"]), len(sc["impaired_days"]),
                          len(sc["unverified_days"]), sc["confirmed_days"]), ("measurement_impact", "unknown", 5, 1, 4, []))
        self.assertIn(("COVERAGE_VERIFIED_BY", vid), edges(w, h5["id"], "COVERAGE_VERIFIED_BY"))
        self.assertIn(("FACTOR_SUPPORTED_BY", vid), edges(w, h5["id"], "FACTOR_SUPPORTED_BY"))
        self.assertIn(("DEPENDS_ON", vid), edges(w, h5["id"], "DEPENDS_ON"))
        # Other families did not read it: H2 is unchanged.
        self.assertEqual(H.fam(H.view(w), "H2")["version"], 1)
        # Policy 0.1 does not read coverage verifications: the decision is unchanged.
        self.assertEqual(decision(w)["id"], before["id"])

    def test_fixture_or_unauthorised_coverage_findings_verify_nothing(self):
        w = self.world()
        ok(self, w, H.coverage_ver("cv1", "coverage_impaired", method="synthetic_fixture_assumption"),
           H.coverage_ver("cv2", "coverage_impaired", verifier="carer-1"))
        h5 = H.fam(H.view(w), "H5")
        self.assertNotEqual(h5["presence_status"], "independently_verified")
        self.assertEqual(edges(w, h5["id"], "FACTOR_SUPPORTED_BY"), [])

    def test_confirmed_coverage_and_verified_placement_contradict_the_sensing_limitation(self):
        w = self.world()
        ok(self, w, C.verification("pv1", "kitchen-pir-p", "kitchen-pir", "kitchen", at=16))
        h5 = H.fam(H.view(w), "H5")
        self.assertEqual((h5["presence_status"], h5["presence_reason"]),
                         ("unresolved", "placement_verified_coverage_unverified"))
        ok(self, w, H.coverage_ver("cv1"))
        h5 = H.fam(H.view(w), "H5")
        self.assertEqual(h5["presence_status"], "contradicted")

    def test_policy_03_opens_coverage_lost_from_a_verified_impairment_only(self):
        w = self.world(policy=("synthetic-care", "0.3"))
        before = decision(w)
        self.assertNotIn("coverage_verified_impaired", json.dumps(before["actions"]))
        ok(self, w, H.coverage_ver("cv-ok"))            # a confirmation removes nothing and adds nothing
        self.assertEqual(decision(w)["action_classes"], before["action_classes"])
        ok(self, w, H.coverage_ver("cv1", "coverage_impaired", frm=13, to=14))
        d = decision(w)
        vid = H.ID + "coverage_verification:cv1@1"
        self.assertIn("COVERAGE_LOST", d["action_classes"])
        self.assertIn("coverage_verified_impaired", d["actions"]["COVERAGE_LOST"]["rules"])
        self.assertIn(vid, d["actions"]["COVERAGE_LOST"]["basis_ids"])
        self.assertIn(vid, [x for _, x in w.env.store.edges_from(w.read, [d["id"]], ("ACTION_BASIS",), scope_ids=[H.A])])
        self.assertNotIn("URGENT_VERIFY", d["action_classes"])
        # Care read the verification, never a hypothesis.
        deps = [x for _, x in w.env.store.edges_from(w.read, [d["id"]], ("DEPENDS_ON",), scope_ids=[H.A])]
        self.assertFalse([x for x in deps if ":hypothesis:" in x or ":evidence_recommendation:" in x])

    def test_pending_coverage_verification_withholds_hypotheses_and_03_decisions(self):
        w = self.world(policy=("synthetic-care", "0.3"))
        out = w.offer(H.coverage_ver("cv1", "coverage_impaired", frm=13, to=14))
        self.assertEqual(out[0].outcome, "accepted")
        v = H.view(w)
        self.assertTrue(all(h["freshness"] == "pending_revision" for h in v["hypotheses"] if h["family"] == "H5"))
        self.assertNotIn("presence_status", H.fam(v, "H5"))
        care = w.care.read(w.read, H.ID + "request:care-a", H.A)
        self.assertEqual(care["decision"]["freshness"], "pending_revision")
        w.run()
        self.assertEqual(H.fam(H.view(w), "H5")["freshness"], "current")


class FunctionalEvidenceInCare(Base):
    def test_policy_03_review_from_authorised_verified_functional_observation_only(self):
        f_ok = H.fact("f1", "functional_observation", by="clin-1", role="clinician", state="independently_verified")
        w = self.world(policy=("synthetic-care", "0.3"))
        ok(self, w, H.fact("f0", "functional_observation", by="clin-1", role="clinician"))      # unverified
        self.assertNotIn("authorised_functional_observation", json.dumps(decision(w)["actions"]))
        ok(self, w, H.fact("fx", "functional_observation", by="carer-2", role="clinician",
                           state="independently_verified"))                                     # no grant operation
        self.assertNotIn("authorised_functional_observation", json.dumps(decision(w)["actions"]))
        ok(self, w, f_ok)
        d = decision(w)
        self.assertIn("authorised_functional_observation", d["actions"]["REVIEW"]["rules"])
        self.assertIn(H.ID + "context:f1@1", d["actions"]["REVIEW"]["basis_ids"])
        self.assertNotIn("URGENT_VERIFY", d["action_classes"])
        h1 = H.fam(H.view(w), "H1")
        self.assertEqual((h1["presence_status"], h1["relationship_status"]), ("independently_verified", "unresolved"))

    def test_policy_01_ignores_functional_observations(self):
        w = self.world()
        before = decision(w)
        ok(self, w, H.fact("f1", "functional_observation", by="clin-1", role="clinician",
                           state="independently_verified"))
        self.assertEqual(decision(w)["id"], before["id"])

    def test_benign_explanation_and_functional_evidence_leave_an_urgent_case_open(self):
        w = self.world(policy=("synthetic-care", "0.3"), signal=True)
        ok(self, w, H.fact("r1", "routine_change", state="independently_verified"),
           H.fact("x", "explains_observed_change", "H2", state="independently_verified"),
           H.fact("f1", "functional_observation", by="clin-1", role="clinician", state="independently_verified"))
        cases = {}
        for c in w.nodes("CareCase"):
            if c["scope_id"] == H.A and (c["case_key"] not in cases or c["version"] > cases[c["case_key"]]["version"]):
                cases[c["case_key"]] = c
        urgent = [c for c in cases.values() if c["action_class"] == "URGENT_VERIFY"]
        self.assertEqual([c["state"] for c in urgent], ["OPEN"])
        rec = H.view(w)["recommendation"]
        self.assertEqual(rec["status"], "urgent_obligation_first")


class Independence(Base):
    def test_scoped_verification_upgrades_only_no_known_overlap(self):
        w = self.world(H.PHASE6_GRANTS)
        ok(self, w, H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-2"))
        pairs = H.fam(H.view(w), "H2")["independence"]["pairs"]
        self.assertEqual([p["category"] for p in pairs], ["no_known_overlap"])
        ok(self, w, H.independence_ver("iv1"))
        h2 = H.fam(H.view(w), "H2")
        p = h2["independence"]["pairs"][0]
        vid = H.ID + "independence_verification:iv1@1"
        self.assertEqual((p["category"], p["verification_id"]), ("verified_independent", vid))
        self.assertTrue(h2["independence"]["independence_claimed"])
        self.assertIn(("INDEPENDENCE_VERIFIED_BY", vid), edges(w, h2["id"], "INDEPENDENCE_VERIFIED_BY"))
        self.assertIn(("DEPENDS_ON", vid), edges(w, h2["id"], "DEPENDS_ON"))

    def test_verification_by_an_unauthorised_actor_or_a_fixture_claims_nothing(self):
        w = self.world(H.PHASE6_GRANTS)
        ok(self, w, H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-2"),
           H.independence_ver("iv1", verifier="carer-1"), H.independence_ver("iv2", method="synthetic_fixture_assumption"))
        h2 = H.fam(H.view(w), "H2")
        self.assertEqual([p["category"] for p in h2["independence"]["pairs"]], ["no_known_overlap"])
        self.assertFalse(h2["independence"]["independence_claimed"])

    def test_same_reporter_stays_a_shared_source_whatever_is_verified(self):
        w = self.world(H.PHASE6_GRANTS)
        ok(self, w, H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-1"),
           H.independence_ver("iv1"))
        h2 = H.fam(H.view(w), "H2")
        self.assertEqual([p["category"] for p in h2["independence"]["pairs"]], ["known_shared_source"])


class EvidenceRequests(Base):
    def rec(self, w):
        return H.view(w)["recommendation"]

    def test_lifecycle_from_recommendation_to_exact_fulfilment_without_becoming_evidence(self):
        w = self.world(H.PHASE6_GRANTS)
        rec = self.rec(w)
        kinds = [c["kind"] for c in rec["candidates"] if c.get("eligibility") == "executable_now"]
        self.assertIn("verify_device_coverage", kinds)
        hyp_before = nversions(w, "Hypothesis")
        ok(self, w, H.evreq("e1", "rq-1", "request", "carer-3", recommendation_id=[rec["id"]],
                            candidate_kind="verify_device_coverage", change_key=H.view(w)["change_key"], family="H5"))
        ok(self, w, H.evreq("e2", "rq-1", "accept", "inst-2", at="18:10"))
        self.assertEqual(nversions(w, "Hypothesis"), hyp_before)          # a request is not evidence
        ok(self, w, H.coverage_ver("cv1", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"))
        cv = H.ID + "coverage_verification:cv1@1"
        ok(self, w, H.evreq("e3", "rq-1", "fulfil", "inst-2", at="18:30", evidence_ids=[cv]))
        reqs = w.hyp.evidence_requests(w.read, H.view(w)["change_key"], H.A)
        self.assertEqual(len(reqs), 1)
        r = reqs[0]
        self.assertEqual((r["state"], r["fulfilled_by"], r["is_evidence"]), ("FULFILLED", [cv], False))
        # Phase 7G contract: the qualified assessment and its outcome; the view validates.
        self.assertEqual([(a["id"], a["qualified"]) for a in r["evidence_assessment"]], [(cv, True)])
        self.assertEqual(len(r["outcomes"]), 1)
        self.assertIsInstance(r["requested_at"], str)
        from jsonschema import Draft202012Validator
        schema = json.loads((S.ROOT / "schemas/read-0.3-provisional.schema.json").read_text())
        sub = {"$schema": schema["$schema"], "$defs": schema["$defs"], "$ref": "#/$defs/evidenceRequest"}
        self.assertEqual([e.message for e in Draft202012Validator(sub).iter_errors(r)], [])
        self.assertEqual([h["state"] for h in r["history"]], ["REQUESTED", "ACCEPTED", "FULFILLED"])
        self.assertIn(("FULFILLED_BY", cv), edges(w, r["id"], "FULFILLED_BY"))
        self.assertIn(("FOR_RECOMMENDATION", rec["id"]), edges(w, r["id"], "FOR_RECOMMENDATION"))
        # The hypotheses moved because of the verification itself, and never cite the request.
        h5 = H.fam(H.view(w), "H5")
        self.assertEqual(h5["presence_status"], "independently_verified")
        self.assertFalse([d for _, d in edges(w, h5["id"], "DEPENDS_ON") if ":evidence_request:" in d])
        # Its receipt cites the exact recommendation acted on (since revised) and the supplied
        # evidence without following them: the request record itself stays fit for current use.
        from unspoken.trace.receipt import receipt
        rc = receipt(w.env.store, w.read, r["id"], H.A, mem=w.memory)
        self.assertEqual(rc["current_standing"]["fitness"], "current")
        self.assertEqual(sorted(rc["evidence"]["contributions"]), ["acted_on", "fulfilment", "reported_event"])
        self.assertEqual([x["id"] for x in rc["evidence"]["contributions"]["fulfilment"]], [cv])
        self.assertNotEqual(H.view(w)["recommendation"]["id"], rec["id"])      # the acted-on version was revised

    def test_refused_events_are_kept_and_change_nothing(self):
        w = self.world(H.PHASE6_GRANTS)
        rec, key = self.rec(w), H.view(w)["change_key"]
        # Unauthorised opener: no request exists; the journalled event is the record.
        ok(self, w, H.evreq("e0", "rq-1", "request", "carer-2", recommendation_id=[rec["id"]],
                            candidate_kind="verify_device_coverage", change_key=key))
        self.assertEqual(w.hyp.evidence_requests(w.read, key, H.A), [])
        self.assertEqual(len([n for n in w.nodes("EvidenceRequestEvent") if n["scope_id"] == H.A]), 1)
        # Ambient data is never executable, so it cannot be requested.
        ok(self, w, H.evreq("e1", "rq-2", "request", "carer-3", recommendation_id=[rec["id"]],
                            candidate_kind="additional_ambient_observation", change_key=key))
        self.assertEqual(w.hyp.evidence_requests(w.read, key, H.A), [])
        ok(self, w, H.evreq("e2", "rq-3", "request", "carer-3", recommendation_id=[rec["id"]],
                            candidate_kind="verify_device_coverage", change_key=key))
        # Fulfilment before acceptance, and with a hypothesis as "evidence": refused, versioned.
        hyp = H.fam(H.view(w), "H5")["id"]
        ok(self, w, H.evreq("e3", "rq-3", "fulfil", "inst-2", at="18:10", evidence_ids=[hyp]))
        ok(self, w, H.evreq("e4", "rq-3", "accept", "inst-2", at="18:20"))
        ok(self, w, H.evreq("e5", "rq-3", "fulfil", "inst-2", at="18:30", evidence_ids=[hyp]))
        r = w.hyp.evidence_requests(w.read, key, H.A)[0]
        self.assertEqual(r["state"], "ACCEPTED")
        self.assertEqual([(h["state"], h["applied"], h.get("refusal")) for h in r["history"]],
                         [("REQUESTED", True, None), ("REQUESTED", False, "transition_not_allowed:REQUESTED->fulfil"),
                          ("ACCEPTED", True, None),
                          ("ACCEPTED", False, "evidence_does_not_fulfil:not_acquired_evidence")])

    def test_foreign_evidence_is_indistinguishable_from_missing_and_motion_cannot_fulfil(self):
        """Phase 7G: scoped reads. Another household's observation, a nonexistent id and an
        ordinary motion observation of this household all fail to fulfil a coverage request;
        the first two with the same refusal, and nothing about home-b is recorded."""
        w = self.world(H.PHASE6_GRANTS)
        rec, key = self.rec(w), H.view(w)["change_key"]
        ok(self, w, H.evreq("e1", "rq-1", "request", "carer-3", recommendation_id=[rec["id"]],
                            candidate_kind="verify_device_coverage", change_key=key))
        ok(self, w, H.evreq("e2", "rq-1", "accept", "inst-2", at="18:10"))
        ok(self, w, H.fact("fb", "routine_change", home="home-b", by=None, role="operator", hhmm="18:05"))
        foreign = H.ID + "context:fb@1"
        self.assertEqual(w.nodes("ContextFact")[0]["id"], foreign)         # it exists, in home-b
        own = next(n["id"] for n in w.nodes("Observation") if n.get("scope_id") == H.A)
        ok(self, w, H.evreq("e3", "rq-1", "fulfil", "inst-2", at="18:20", evidence_ids=[foreign]))
        ok(self, w, H.evreq("e4", "rq-1", "fulfil", "inst-2", at="18:30",
                            evidence_ids=[H.ID + "observation:does-not-exist@1"]))
        ok(self, w, H.evreq("e5", "rq-1", "fulfil", "inst-2", at="18:40", evidence_ids=[own]))
        r = w.hyp.evidence_requests(w.read, key, H.A)[0]
        hist = [(h["state"], h["applied"], h.get("refusal")) for h in r["history"]]
        self.assertEqual(hist[2:], [("ACCEPTED", False, "evidence_not_found_in_scope"),
                                    ("ACCEPTED", False, "evidence_not_found_in_scope"),
                                    ("ACCEPTED", False,
                                     "evidence_does_not_fulfil:wrong_evidence_type:CoverageVerification")])
        self.assertNotIn("home-b", json.dumps(r, default=str))
        self.assertEqual(r["state"], "ACCEPTED")
        for h in w.nodes("EvidenceRequest"):
            self.assertFalse([d for _, d in edges(w, h["id"], "FULFILLED_BY") if d == foreign])

    def test_queued_request_event_reads_pending(self):
        w = self.world(H.PHASE6_GRANTS)
        rec, key = self.rec(w), H.view(w)["change_key"]
        ok(self, w, H.evreq("e1", "rq-1", "request", "carer-3", recommendation_id=[rec["id"]],
                            candidate_kind="verify_device_coverage", change_key=key))
        self.assertEqual(w.offer(H.evreq("e2", "rq-1", "accept", "inst-2", at="18:10"))[0].outcome, "accepted")
        r = w.hyp.evidence_requests(w.read, key, H.A)[0]
        self.assertEqual((r["freshness"], r.get("withheld_values")), ("pending_revision", True))
        self.assertNotIn("state", r)
        w.run()
        self.assertEqual(w.hyp.evidence_requests(w.read, key, H.A)[0]["state"], "ACCEPTED")


class Governance(Base):
    def test_a_verification_naming_another_households_channel_is_quarantined(self):
        w = self.world([M.grant("inst-1", ("verify_coverage",), home="home-b", role="installer")])
        before = {n["id"] for n in w.nodes("Hypothesis")}
        out = w.offer(H.coverage_ver("cvb", "coverage_impaired", home="home-b", ch="kitchen-pir", space="kitchen"))
        self.assertEqual([(o.outcome, o.reason) for o in out], [("quarantined", "conflicting_mapping")])
        w.run()
        self.assertEqual({n["id"] for n in w.nodes("Hypothesis")}, before)
        self.assertEqual(w.nodes("CoverageVerification"), [])

    def test_erasure_removes_the_new_labels(self):
        w = self.world(H.PHASE6_GRANTS, in_memory=False)
        rec, key = H.view(w)["recommendation"], H.view(w)["change_key"]
        ok(self, w, H.coverage_ver("cv1", "coverage_impaired", frm=13, to=14),
           H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-2"),
           H.independence_ver("iv1"))
        ok(self, w, H.evreq("e1", "rq-1", "request", "carer-3", recommendation_id=[rec["id"]],
                            candidate_kind="verify_device_coverage", change_key=key))
        for label in NEW_LABELS:
            self.assertTrue([n for n in w.nodes(label) if n["scope_id"] == H.A], label)
        admin = w.env.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(w.env.store, w.env.journal, w.env.gw, admin, H.A)
        for label in NEW_LABELS:
            self.assertEqual([n["id"] for n in w.nodes(label) if n["scope_id"] == H.A], [], label)
        data = w.env.path.read_bytes() if w.env.path and w.env.path.is_file() else b""
        self.assertNotIn(b"coverage_verification:cv1", data)
        self.assertNotIn(b"evidence_request:", data)


if __name__ == "__main__":
    unittest.main()


class CoveragePolicyRule(unittest.TestCase):
    """synthetic-care@0.3 on an observation assessment, through the pure policy function: an
    authorised impairment opens COVERAGE_LOST and a not_detected under it is not RECORDed, even
    with an independently verified placement. Policy 0.2 ignores the same input."""

    X = {"kind": "observation_assessment", "id": "synthetic:p:obs_assessment:x@1", "property": "presence",
         "status": "contradicted", "result": "not_detected", "capability": "verified_available",
         "supporting_ids": [], "contradicting_ids": [], "coverage_basis_ids": ["synthetic:p:placement:k@1"],
         "uncertainty_reasons": [], "context_ids": [], "spaces": ["kitchen"], "window_end": None,
         "coverage_impaired_ids": ["synthetic:p:coverage_verification:cv@1"]}
    PL = {"synthetic:p:placement:k@1": "independently_verified"}

    def test_impairment_opens_coverage_lost_and_blocks_record(self):
        from unspoken.care.policy import POLICIES, decide
        out = decide(POLICIES["synthetic-care@0.3"], [dict(self.X)], self.PL)
        self.assertEqual(out["action_classes"], ["ABSTAIN", "COVERAGE_LOST"])     # never RECORD
        self.assertEqual(out["actions"]["COVERAGE_LOST"]["rules"], ["coverage_verified_impaired"])
        self.assertIn("synthetic:p:coverage_verification:cv@1", out["actions"]["COVERAGE_LOST"]["basis_ids"])
        self.assertIn("coverage_verified_impaired:synthetic:p:obs_assessment:x", out["abstain_reasons"])

    def test_policy_without_the_rule_records_the_same_input(self):
        from unspoken.care.policy import POLICIES, decide
        out = decide(POLICIES["synthetic-care@0.2"], [dict(self.X)], self.PL)
        self.assertEqual(out["action_classes"], ["RECORD"])
