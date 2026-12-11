"""Phase 7D: general What-if on in-memory Relate, with the same engines.

Every report is checked for isolation (store, journal, queue, notifications unchanged) and
baseline parity before any counterfactual is believed.
"""
from __future__ import annotations

import unittest

import _mem as M
import _support as S
from unspoken.governance.gateway import ConsentGrant
from unspoken.whatif import branch as B
from unspoken.whatif import engine as W
from unspoken.whatif import compare as C


def world():
    recs = M.base(("kitchen", "hall")) + [M.memory_request("mreq")]
    return M.World(recs, care=True, hypothesis=True, in_memory=True)


class WhatIf(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = world()
        cls.g = cls.w.caregiver(M.A)

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def run_op(self, kind, **params):
        e = self.w.env
        return W.what_if(e.store, e.journal, e.gw, self.g, M.A, B.Operation(kind, params))

    def assert_isolated(self, rep):
        self.assertEqual(sorted(rep["isolation"]), ["journal", "notifications", "queue", "store"])
        self.assertTrue(all(rep["isolation"].values()), rep["isolation"])

    def test_baseline_reaches_the_same_conclusions_as_the_actual_store(self):
        rep = self.run_op("baseline")
        self.assertEqual(rep["status"], "reported", rep.get("differences"))
        self.assertTrue(rep["parity"]["identical"])
        self.assertEqual(rep["baseline_rejected"], [])
        self.assertTrue(rep["comparison"]["identical"])
        self.assert_isolated(rep)
        self.assertIn("not evidence", rep["label"])

    def test_source_ablation_changes_the_branch_and_never_the_actual_store(self):
        before = self.w.env.hash()
        rep = self.run_op("source_ablation", channel_key="hall-pir")
        self.assertEqual(rep["status"], "reported")
        self.assertEqual(rep["result_kind"], "counterfactual")
        self.assertTrue(rep["changes"]["removed"])
        self.assertTrue(all(k[0] in ("channel", "observation", "coverage", "device_status", "placement")
                            for k in rep["changes"]["removed"]))
        self.assertFalse(rep["comparison"]["identical"])
        self.assert_isolated(rep)
        self.assertEqual(self.w.env.hash(), before)

    def test_additive_records_are_marked_hypothetical(self):
        extra = M.det("kitchen-pir", "home-a", 16, 50, "21:30")
        rep = self.run_op("additive", records=[extra])
        self.assertEqual(rep["status"], "reported")
        self.assertEqual([o["whatif_basis"] for o in rep["hypothetical_records"]], ["hypothetical"])
        self.assertEqual(rep["hypothetical_records"][0]["outcome"], "accepted")
        self.assert_isolated(rep)

    def test_an_operation_may_not_add_records_outside_its_kind(self):
        extra = M.det("kitchen-pir", "home-a", 16, 51, "21:31")
        rep = self.run_op("context_variation", records=[extra])
        self.assertEqual(rep["status"], "refused")
        self.assertEqual(rep.get("reason"), "context_variation_cannot_add:observation")
        self.assert_isolated(rep)

    def test_substitution_cannot_change_identity(self):
        rep = self.run_op("substitution", key=["observation", "kitchen-pir-03-00"], fields={"source_key": "x"})
        self.assertEqual(rep["status"], "refused")
        self.assertEqual(rep.get("reason"), "substitution_cannot_change_identity")

    def test_historical_replay_is_a_reconstruction(self):
        n = sum(1 for _ in self.w.env.journal.entries())
        rep = self.run_op("horizon_replay", seq=n // 2)
        self.assertEqual((rep["status"], rep["result_kind"]), ("reported", "reconstructed_replay"))
        self.assertEqual(rep["changes"], {"horizon_seq": n // 2})
        self.assertFalse(rep["comparison"]["identical"])     # half the journal knows less
        self.assert_isolated(rep)

    def test_unauthorised_requester_is_refused_before_anything_is_built(self):
        other = self.w.caregiver(M.B, actor="carer-b")
        e = self.w.env
        rep = W.what_if(e.store, e.journal, e.gw, other, M.A, B.Operation("baseline"))
        self.assertEqual(rep["status"], "refused")
        self.assertTrue(rep["reason"].startswith("not_authorised:"))
        self.assertNotIn("comparison", rep)

    def test_the_actual_store_refuses_a_hypothetical_record(self):
        rec = {**M.det("kitchen-pir", "home-a", 16, 52, "21:32"), "origin": "WHAT_IF"}
        before = self.w.env.hash()
        out = self.w.offer(rec)[0]
        self.assertNotEqual(out.outcome, "accepted")
        self.assertEqual(out.reason, "mode_mismatch")
        self.assertEqual(self.w.env.hash(), before)


class Metamorphic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = world()
        cls.g = cls.w.caregiver(M.A)

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def op(self, kind, **params):
        e = self.w.env
        return W.what_if(e.store, e.journal, e.gw, self.g, M.A, B.Operation(kind, params))

    def test_removing_nothing_changes_nothing(self):
        rep = self.op("scoped_removal", keys=[])
        self.assertEqual(rep["changes"]["removed"], [])
        self.assertTrue(rep["comparison"]["identical"])

    def test_the_same_operation_gives_the_same_comparison(self):
        a = self.op("source_ablation", channel_key="hall-pir")
        b = self.op("source_ablation", channel_key="hall-pir")
        self.assertEqual(a["comparison"], b["comparison"])

    def test_removing_a_whole_channel_by_source_or_by_modality_agrees(self):
        # hall-pir and kitchen-pir are both motion: ablating the modality removes both, so the
        # ablation by source of both channels must give the same comparison.
        by_mod = self.op("modality_ablation", modality="motion")
        e = self.w.env
        both = sorted(k for k in by_mod["changes"]["removed"])
        by_keys = self.op("scoped_removal", keys=[[k[0], k[1]] for k in both])
        self.assertEqual(by_mod["comparison"], by_keys["comparison"])


class Parity(unittest.TestCase):
    def test_a_store_whose_revision_lags_is_not_branched(self):
        """The actual store has accepted evidence its engines have not yet revised; a rebuilt
        baseline would revise it, so the two disagree and no counterfactual is reported."""
        w = world()
        try:
            g = w.caregiver(M.A)
            w.offer(*[M.det("kitchen-pir", "home-a", 15, 60 + i, f"22:{i:02d}") for i in range(12)])
            e = w.env
            rep = W.what_if(e.store, e.journal, e.gw, g, M.A, B.Operation("source_ablation", {"channel_key": "hall-pir"}))
            self.assertEqual(rep["status"], "parity_failed")
            self.assertNotIn("comparison", rep)
            self.assertFalse(rep["differences"]["identical"])
            self.assertTrue(all(rep["isolation"].values()))
        finally:
            w.close()


class IsolationGuard(unittest.TestCase):
    def test_a_changed_fingerprint_fails_the_report(self):
        w = world()
        try:
            e = w.env
            before = W.fingerprint(e.store, e.journal, e.gw)
            w.offer(M.det("kitchen-pir", "home-a", 16, 53, "21:33"))
            rep = W._finish({"status": "reported"}, before, e.store, e.journal, e.gw, None)
            self.assertEqual(rep["status"], "isolation_violated")
            self.assertEqual(sorted(rep["isolation"]), ["journal", "notifications", "queue", "store"])
            self.assertFalse(rep["isolation"]["journal"])
        finally:
            w.close()

    def test_a_whatif_store_cannot_be_a_file(self):
        import tempfile
        from pathlib import Path
        from unspoken.governance.gateway import Gateway
        from unspoken.store.base import Store, StoreError
        with tempfile.TemporaryDirectory() as d, self.assertRaises(StoreError):
            Store.open("relate", Path(d) / "w.rl", gateway=Gateway(clock=lambda: S.T0), mode="WHAT_IF",
                       store_id="w")


class Withdrawn(unittest.TestCase):
    def test_withdrawn_household_is_not_reconstructed(self):
        w = world()
        try:
            g = w.caregiver(M.A)
            w.env.gw.withdraw_consent(M.A)
            e = w.env
            rep = W.what_if(e.store, e.journal, e.gw, g, M.A, B.Operation("baseline"))
            self.assertEqual(rep["status"], "refused")
        finally:
            w.close()


class Pure(unittest.TestCase):
    def test_projection_diff_reports_each_side(self):
        a = {"X|1": {"s": "a"}, "X|2": {"s": "b"}}
        b = {"X|1": {"s": "a2"}, "X|3": {"s": "c"}}
        d = C.diff(a, b)
        self.assertEqual((d["only_actual"], d["only_hypothetical"]), (["X|2"], ["X|3"]))
        self.assertEqual(d["changed"]["X|1"]["s"], {"actual": "a", "hypothetical": "a2"})
        self.assertFalse(d["identical"])
        self.assertTrue(C.diff(a, a)["identical"])

    def test_a_later_cutoff_alone_is_not_a_semantic_change(self):
        a = {"X|1": {"s": "a", "cutoff_utc": "t1"}}
        d = C.diff(a, {"X|1": {"s": "a", "cutoff_utc": "t2"}})
        self.assertEqual((d["identical"], d["semantically_identical"], d["changed_knowledge_time_only"]),
                         (False, True, ["X|1"]))
        d = C.diff(a, {"X|1": {"s": "b", "cutoff_utc": "t2"}})
        self.assertEqual((d["semantically_identical"], d["changed_knowledge_time_only"]), (False, []))

    def test_modality_ablation_needs_a_channel_of_that_modality(self):
        with self.assertRaises(B.WhatIfRefused):
            B.apply(B.Operation("modality_ablation", {"modality": "radar"}), [], {"c": "motion"})


if __name__ == "__main__":
    unittest.main()
