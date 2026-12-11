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


if __name__ == "__main__":
    unittest.main()
