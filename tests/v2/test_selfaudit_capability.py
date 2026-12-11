"""Phase 7E (monitoring self-audit, C10) and 7F (sensor capability planning).

Self-audit is graph-derived and read-only; gaps are technical or epistemic, never resident risk.
Capability planning is a Pareto comparison with no weighted score; unknown stays unknown.
"""
from __future__ import annotations

import datetime as dt
import unittest

import _mem as M
from test_science_reasoning import reviewed_registry
from unspoken.audit import selfaudit as SA
from unspoken.capability import planning as P

CUT = dt.datetime(2026, 3, 17, tzinfo=dt.timezone.utc)


class SelfAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        recs = M.base(("kitchen", "hall")) + [M.memory_request("mreq")]
        cls.w = M.World(recs, care=True, hypothesis=True, in_memory=True)

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def audit(self, **kw):
        return SA.self_audit(self.w.env.store, self.w.read, M.A, cutoff=CUT, **kw)

    def test_usable_channels_and_observable_properties(self):
        rep = self.audit()
        self.assertEqual(rep["usable_channels"], [M.ID + "channel:hall-pir", M.ID + "channel:kitchen-pir"])
        self.assertEqual(rep["observable"], {"presence": ["hall", "kitchen"]})

    def test_unverified_coverage_is_a_technical_gap_not_resident_risk(self):
        rep = self.audit()
        cov = [g for g in rep["gaps"] if g["class"] == "coverage_unverified"]
        self.assertEqual(len(cov), 2)
        self.assertTrue(all(g["kind"] == "technical" for g in cov))
        self.assertIn("no statement about the resident", rep["statement"])
        self.assertTrue(all(c["coverage_verification"]["last_finding"] is None for c in rep["channels"]))

    def test_sensing_questions_feed_capability_planning(self):
        rep = self.audit()
        q = rep["sensing_questions"]
        self.assertEqual({(x["needs_property"], x["needs_space"]) for x in q}, {("presence", "hall"), ("presence", "kitchen")})
        out = P.plan([cand("k", spaces=("kitchen",))], q)
        self.assertEqual(out["candidates"][0]["unresolved_coverage"],
                         [M.ID + "channel:kitchen-pir:coverage_unverified"])

    def test_the_audit_writes_nothing(self):
        before = self.w.env.hash()
        self.audit()
        self.assertEqual(self.w.env.hash(), before)

    def test_another_household_is_not_audited_through_this_one(self):
        rep = SA.self_audit(self.w.env.store, self.w.read, M.B, cutoff=CUT)
        self.assertEqual(rep["channels"], [])

    def test_registry_boundaries_become_unsupported_claims(self):
        reg = reviewed_registry()
        try:
            rep = self.audit(registry=reg)
        finally:
            reg.close()
        b = rep["unsupported_claims"]["by_scientific_boundary"]
        self.assertTrue(b)
        self.assertTrue(all(x["modality"] == "motion_pir" for x in b))
        self.assertTrue(all(g["kind"] == "epistemic" for g in rep["gaps"] if g["class"] == "structurally_unobservable"))

    def test_pure_classification(self):
        ch = {"id": "c"}
        usable, gaps = SA.classify_channel(ch, placement=None, placement_verified=False, coverage_finding=None,
                                           device_faults=[], window_gaps=[])
        self.assertFalse(usable)
        self.assertEqual({g["class"] for g in gaps}, {"no_active_placement", "coverage_unverified"})
        usable, gaps = SA.classify_channel(ch, placement={"id": "p"}, placement_verified=True,
                                           coverage_finding="coverage_impaired", device_faults=[], window_gaps=[])
        self.assertFalse(usable)
        self.assertEqual([g["class"] for g in gaps], ["coverage_impaired_verified"])
        usable, gaps = SA.classify_channel(ch, placement={"id": "p"}, placement_verified=True,
                                           coverage_finding="coverage_confirmed", device_faults=[], window_gaps=[])
        self.assertEqual((usable, gaps), (True, []))


GAPS = [{"id": "g-hall", "needs_property": "presence", "needs_space": "hall", "addressable": True},
        {"id": "g-bed", "needs_property": "presence", "needs_space": "bedroom", "addressable": True},
        {"id": "g-door", "needs_property": "door_open", "needs_space": None, "addressable": True},
        {"id": "g-h1", "needs_property": "presence", "needs_space": "hall", "addressable": False}]


def cand(i, prop="presence", spaces=("hall",), **kw):
    return {"id": i, "modality": "motion", "property": prop, "spaces": list(spaces), **kw}


class CapabilityPlanning(unittest.TestCase):
    def test_coverage_is_a_set_of_gaps_never_a_percentage(self):
        out = P.plan([cand("a", spaces=("hall", "bedroom"))], GAPS)
        self.assertEqual(out["candidates"][0]["unresolved_coverage"], ["g-bed", "g-hall"])
        self.assertNotIn("score", str(out).lower().replace("no_weighted_score", ""))

    def test_dominance_needs_every_dimension_known_and_no_worse(self):
        known = dict(feasibility="high", privacy_intrusion="low", cost_band="low", evidence_quality="limited")
        a = cand("a", spaces=("hall", "bedroom"), **known)
        b = cand("b", spaces=("hall",), **known)
        out = P.plan([a, b], GAPS)
        self.assertEqual(out["frontier"], ["a"])
        self.assertEqual(out["candidates"][1]["dominated_by"], [{"by": "a", "better_on": ["unresolved_coverage"]}])

    def test_unknown_stays_unknown_and_blocks_dominance(self):
        a = cand("a", spaces=("hall", "bedroom"), feasibility="high", privacy_intrusion="low", cost_band="low",
                 evidence_quality="limited")
        b = cand("b", spaces=("hall",), feasibility="high", privacy_intrusion="low", cost_band="unknown",
                 evidence_quality="limited")
        out = P.plan([a, b], GAPS)
        self.assertEqual(out["frontier"], ["a", "b"])
        self.assertEqual(out["candidates"][1]["unknown_dimensions"], ["cost_band"])

    def test_disjoint_gap_sets_are_a_trade_off(self):
        k = dict(feasibility="high", privacy_intrusion="low", cost_band="low", evidence_quality="limited")
        # Two gaps against one: more gaps is not better when the sets are disjoint.
        out = P.plan([cand("hall", spaces=("hall", "bedroom"), **k), cand("door", prop="door_open",
                                                                          spaces=("front_door",), **k)], GAPS)
        self.assertEqual(out["frontier"], ["door", "hall"])

    def test_a_gap_without_a_stated_need_makes_coverage_unknown(self):
        out = P.plan([cand("a")], GAPS + [{"id": "g-x", "addressable": True}])
        self.assertIsNone(out["candidates"][0]["unresolved_coverage"])
        self.assertIn("unresolved_coverage", out["candidates"][0]["unknown_dimensions"])

    def test_an_unknown_dimension_makes_candidates_incomparable(self):
        a = {"feasibility": "high", "privacy_intrusion": "low", "cost_band": "low", "evidence_quality": "limited",
             "unresolved_coverage": frozenset()}
        b = {**a, "cost_band": "unknown", "feasibility": "medium"}
        for x, y in ((a, b), (b, a)):
            try:
                got = P.dominates(x, y)
            except Exception as ex:                       # noqa: BLE001 - a failure here is the finding
                self.fail(f"an unknown dimension must give 'not comparable', not {ex!r}")
            self.assertEqual(got, (False, []))

    def test_candidate_order_does_not_change_the_frontier(self):
        k = dict(feasibility="medium", privacy_intrusion="medium", cost_band="medium", evidence_quality="limited")
        cs = [cand("a", spaces=("hall", "bedroom"), **k), cand("b", **k), cand("c", prop="door_open", **k)]
        self.assertEqual(P.plan(cs, GAPS)["frontier"], P.plan(list(reversed(cs)), GAPS)["frontier"])

    def test_capability_records_feed_a_whatif_branch(self):
        recs = P.capability_records(cand("bed", spaces=("bedroom",)), release=M.REL, home="home-a",
                                    valid_from=M.ts(1), cover_from=M.ts(1), cover_to=M.ts(17))
        self.assertEqual([r["entity_type"] for r in recs], ["channel", "placement", "coverage"])
        self.assertEqual(recs[1]["verification_state"], "unverified")


if __name__ == "__main__":
    unittest.main()
