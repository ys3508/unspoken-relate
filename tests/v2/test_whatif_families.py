"""Phase 7D: every What-if operation family on the full Phase 6/7 household (hypotheses, NBE, care).

Each family is checked for what it actually does to the engines' conclusions, not only for being
accepted: the comparison must change where, and only where, the operation says. Every report is
checked for isolation. Family 10 (capability) is also in `test_selfaudit_capability`; the
additive, source-ablation, substitution and horizon-replay families also in `test_whatif`.
"""
from __future__ import annotations

import unittest

import _hyp as H
import _mem as M
from unspoken.capability import planning as P
from unspoken.governance import privacy
from unspoken.whatif import branch as B
from unspoken.whatif import engine as W


def changed(rep, label, field=None):
    """{logical id: (actual, hypothetical)} of `field` (or all fields) in changed objects of `label`."""
    out = {}
    for k, f in rep["comparison"]["changed"].items():
        if k.split("|")[0] == label and (field is None or field in f):
            out[k] = f if field is None else (f[field]["actual"], f[field]["hypothetical"])
    return out


class Families(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = H.world([H.fact("r1", "routine_change")] + list(H.PHASE6_GRANTS))
        cls.g = cls.w.caregiver(H.A)

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def op(self, kind, **params):
        e = self.w.env
        rep = W.what_if(e.store, e.journal, e.gw, self.g, H.A, B.Operation(kind, params))
        if rep["status"] == "reported":
            self.assertEqual(sorted(rep["isolation"]), ["journal", "notifications", "queue", "store"])
            self.assertTrue(all(rep["isolation"].values()), rep["isolation"])
            self.assertTrue(all(r["whatif_basis"] == "hypothetical" for r in rep["hypothetical_records"]))
        return rep

    def test_2_evidence_removal_of_exact_records(self):
        keys = [["observation", f"kitchen-pir-14-{i:02d}"] for i in range(2)]
        rep = self.op("scoped_removal", keys=keys)
        self.assertEqual(rep["changes"]["removed"], sorted(k + [None] for k in keys))
        feats = changed(rep, "Feature", "values")
        self.assertEqual(len(feats), 1)                       # only the day whose records went
        self.assertNotEqual(*next(iter(feats.values())))

    def test_7_coverage_variation_changes_the_sensing_explanation_only(self):
        rep = self.op("coverage_variation", records=[H.coverage_ver("wi-imp", "coverage_impaired", frm=12, to=17)])
        h = changed(rep, "Hypothesis", "presence_status")
        self.assertEqual(sorted(v for v in h.values()), [("unresolved", "independently_verified")])
        self.assertEqual(self.op("coverage_variation", records=[M.det("kitchen-pir", "home-a", 16, 60, "21:00")]
                                 ).get("reason"), "coverage_variation_cannot_add:observation")

    def test_8_context_variation_adds_and_removes_household_context(self):
        add = self.op("context_variation", records=[H.fact("r9", "visitor_present", by="carer-1")])
        self.assertEqual(add["changes"]["added"], [["context_fact", "r9", None]])
        self.assertTrue(add["comparison"]["only_hypothetical"] or add["comparison"]["changed"])
        rm = self.op("context_variation", remove=[["context_fact", "r1"]])
        self.assertEqual(rm["changes"]["removed"], [["context_fact", "r1", None]])
        h2 = changed(rm, "Hypothesis", "presence_status")
        # Without the only report, H2's factor is unresolved, never "not supported": absence of a
        # report is not evidence of absence.
        self.assertEqual(list(h2.values()), [("supported", "unresolved")])
        self.assertEqual(self.op("context_variation", records=[H.coverage_ver("x")]).get("reason"),
                         "context_variation_cannot_add:coverage_verification")

    def test_9_evidence_request_outcome_simulation(self):
        rec = H.view(self.w)["recommendation"]
        ck = H.view(self.w)["change_key"]
        recs = [H.evreq("we1", "wrq", "request", "carer-3", recommendation_id=[rec["id"]],
                        candidate_kind="verify_device_coverage", change_key=ck, family="H5"),
                H.evreq("we2", "wrq", "accept", "inst-2", at="18:10"),
                H.coverage_ver("wcv", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"),
                H.evreq("we3", "wrq", "fulfil", "inst-2", at="18:30",
                        evidence_ids=[H.ID + "coverage_verification:wcv@1"])]
        rep = self.op("request_outcome", records=recs)
        self.assertEqual(rep["status"], "reported", rep.get("reason"))
        only = [k for k in rep["comparison"]["only_hypothetical"] if k.startswith("EvidenceRequest|")]
        self.assertEqual(len(only), 1)
        self.assertTrue(changed(rep, "Hypothesis"))           # H5 revised in the branch
        self.assertFalse(self.w.hyp.evidence_requests(self.w.read, ck, H.A))   # and never in the actual store
        self.assertEqual(self.op("request_outcome", records=[M.det("kitchen-pir", "home-a", 16, 61, "21:00")]
                                 ).get("reason"), "request_outcome_cannot_add:observation")

    def test_10_capability_adds_a_sensor_but_never_its_data(self):
        cand = {"id": "bedroom-pir", "modality": "motion", "property": "presence", "spaces": ["bedroom"],
                "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "low"}
        recs = P.capability_records(cand, release=M.REL, home="home-a", valid_from=M.ts(17, "20:00"),
                                    cover_from=M.ts(17, "20:00"), cover_to=M.ts(18))
        rep = self.op("capability", records=recs)
        self.assertEqual(sorted(k[0] for k in rep["changes"]["added"]), ["channel", "coverage", "placement"])
        bad = self.op("capability", records=recs + [M.det("whatif-bedroom-pir", "home-a", 17, 0, "21:00")])
        self.assertEqual((bad["status"], bad.get("reason")), ("refused", "capability_cannot_add:observation"))


def ten_families(w) -> dict[str, dict]:
    """One valid operation of each approved family on the Families household."""
    n = sum(1 for _ in w.env.journal.entries())
    cand = {"id": "bedroom-pir", "modality": "motion", "property": "presence", "spaces": ["bedroom"],
            "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "low"}
    return {
        "additive": {"records": [M.det("kitchen-pir", "home-a", 16, 50, "21:30")]},
        "scoped_removal": {"keys": [["observation", f"kitchen-pir-14-{i:02d}"] for i in range(2)]},
        "substitution": {"key": ["context_fact", "r1"], "fields": {"value_text": "absent"}},
        "source_ablation": {"channel_key": "help-btn"},
        "modality_ablation": {"modality": "synthetic_help_signal"},
        "horizon_replay": {"seq": n // 2},
        "coverage_variation": {"records": [H.coverage_ver("wi-imp", "coverage_impaired", frm=12, to=17)]},
        "context_variation": {"records": [H.fact("wi-r2", "routine_change", by="carer-1")]},
        "request_outcome": {"records": [H.coverage_ver("wi-c", "coverage_confirmed", frm=12, to=17)]},
        "capability": {"records": P.capability_records(cand, release=M.REL, home="home-a",
                                                       valid_from=M.ts(17, "20:00"), cover_from=M.ts(17, "20:00"),
                                                       cover_to=M.ts(18))},
    }


class EveryFamily(unittest.TestCase):
    """R33: the same guarantees, checked on every one of the ten families in one household: the
    requester's authorisation applies, the baseline branch reproduces the actual store before any
    operation, the actual store, journal, queue and notifications are byte-for-byte unchanged
    (fingerprinted here, independently of the report's own check), every added record is labelled
    hypothetical, and the operation changes some conclusion (a family that changed nothing would
    prove nothing). Family-specific semantics are in `Families` and `test_whatif`."""

    @classmethod
    def setUpClass(cls):
        cls.w = H.world([H.fact("r1", "routine_change")] + list(H.PHASE6_GRANTS))

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_every_family_is_authorised_parity_checked_isolated_and_labelled(self):
        e, g = self.w.env, self.w.caregiver(H.A)
        other = self.w.caregiver(M.B, actor="carer-b")
        ops = ten_families(self.w)
        self.assertEqual(sorted(ops), sorted(k for k in B.KINDS if k != "baseline"))
        for kind, params in ops.items():
            with self.subTest(family=kind):
                before = W.fingerprint(e.store, e.journal, e.gw)
                refused = W.what_if(e.store, e.journal, e.gw, other, H.A, B.Operation(kind, params))
                self.assertEqual((refused["status"], refused.get("reason")),
                                 ("refused", "not_authorised:scope_not_granted"))
                rep = W.what_if(e.store, e.journal, e.gw, g, H.A, B.Operation(kind, params))
                self.assertEqual(rep["status"], "reported", rep.get("reason"))
                self.assertTrue(rep["parity"]["identical"])
                self.assertTrue(all(rep["isolation"].values()), rep["isolation"])
                self.assertEqual(W.fingerprint(e.store, e.journal, e.gw), before)
                self.assertTrue(rep["hypothetical_records"] or kind in ("scoped_removal", "source_ablation",
                                                                        "modality_ablation", "horizon_replay"))
                self.assertTrue(all(r["whatif_basis"] in ("hypothetical", "hypothetical_substitution")
                                    for r in rep["hypothetical_records"]))
                self.assertEqual(rep["branch_rejected"], [])
                self.assertIn("hypothetical", rep["label"])
                self.assertIs(rep["comparison"]["semantically_identical"], False)

    def test_a_record_the_branch_refuses_fails_the_report(self):
        """An operation the branch cannot carry out is refused, not reported as something else:
        an invalid substitution would otherwise leave the branch without the record at all."""
        e = self.w.env
        rep = W.what_if(e.store, e.journal, e.gw, self.w.caregiver(H.A), H.A,
                        B.Operation("substitution", {"key": ["context_fact", "r1"], "fields": {"value": "x"}}))
        self.assertEqual(rep["status"], "refused")
        self.assertTrue(rep["reason"].startswith("branch_record_not_accepted:hypothetical_substitution:rejected:"),
                        rep["reason"])
        self.assertNotIn("comparison", rep)
        self.assertTrue(rep["branch_rejected"])
        self.assertTrue(all(rep["isolation"].values()))

    def run_op(self, kind, params):
        e = self.w.env
        before = W.fingerprint(e.store, e.journal, e.gw)
        rep = W.what_if(e.store, e.journal, e.gw, self.w.caregiver(H.A), H.A, B.Operation(kind, params))
        self.assertEqual(W.fingerprint(e.store, e.journal, e.gw), before)       # never mutates actual state
        self.assertTrue(all(rep["isolation"].values()), rep["isolation"])
        return rep

    def test_a_quarantined_record_refuses_the_report_with_its_own_reason(self):
        early = {**M.det("kitchen-pir", "home-a", 16, 51, "21:40"), "available_at": M.ts(16, "21:00")}
        rep = self.run_op("additive", {"records": [early]})
        self.assertEqual((rep["status"], rep["reason"]),
                         ("refused", "branch_record_not_accepted:hypothetical:quarantined:available_before_event"))
        self.assertNotIn("comparison", rep)

    def test_partial_execution_is_never_reported(self):
        good = M.det("kitchen-pir", "home-a", 16, 52, "21:45")
        bad = {**M.det("kitchen-pir", "home-a", 16, 53, "21:50"), "available_at": M.ts(16, "21:00")}
        rep = self.run_op("additive", {"records": [good, bad]})
        self.assertEqual(rep["status"], "refused")
        self.assertEqual(rep["refused_records"], 1)
        self.assertNotIn("comparison", rep)
        self.assertEqual([o["outcome"] for o in rep["hypothetical_records"]], ["accepted", "quarantined"])

    def test_a_duplicate_is_neither_a_rejection_nor_an_effect(self):
        rec = M.det("kitchen-pir", "home-a", 16, 54, "21:55")
        rep = self.run_op("additive", {"records": [rec, dict(rec)]})
        self.assertEqual(rep["status"], "reported", rep.get("reason"))
        self.assertEqual(rep["branch_rejected"], [])
        self.assertEqual([o["outcome"] for o in rep["hypothetical_duplicates"]], ["duplicate"])
        self.assertEqual([o["outcome"] for o in rep["hypothetical_records"]], ["accepted", "duplicate"])

    def test_an_erased_household_is_never_reconstructed(self):
        w = H.world([H.fact("r1", "routine_change")] + list(H.PHASE6_GRANTS))
        self.addCleanup(w.close)
        e = w.env
        g = w.caregiver(H.A)
        admin = e.grant("system_engine", "admin", kinds=())
        privacy.erase_scope(e.store, e.journal, e.gw, admin, H.A)
        erased = {x.logical_id for x in e.journal.entries() if x.outcome == "erased"}
        self.assertTrue(erased)
        for kind, params in ten_families(w).items():
            with self.subTest(family=kind):
                rep = W.what_if(e.store, e.journal, e.gw, g, H.A, B.Operation(kind, params))
                manifest = rep.get("actual_records") or rep.get("branch_records") or []
                self.assertFalse({r.get("logical_id") for r in manifest} & erased)
                self.assertFalse(rep.get("comparison") and rep["comparison"]["only_hypothetical"]
                                 and any(k.split("|", 1)[1].startswith(tuple(erased))
                                         for k in rep["comparison"]["only_hypothetical"]))


if __name__ == "__main__":
    unittest.main()
