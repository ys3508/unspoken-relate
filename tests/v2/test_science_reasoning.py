"""Phase 7B: scientific evidence reasoning (pure over an in-memory registry).

Applicability classes, the inference boundary engine, reviewed templates and rationale, and the
invariant that science never moves a personal epistemic state.
"""
from __future__ import annotations

import unittest

from test_science_registry import REL, imported, lid
from unspoken.science import governance as G
from unspoken.science import reasoning as SR

KITCHEN = {"status": "observed_pattern_change", "spaces": ["kitchen"], "property": "presence",
           "channel_modalities": ["motion"]}


def reviewed_registry():
    st, _ = imported()
    G.grant_authority(st, release=REL, actor_id="reviewer-1", operations=["review_scientific_claim"],
                      effective_from="2026-01-01")
    return st


def approve(st, subject, uses):
    return G.review(st, subject_id=subject, reviewer_id="reviewer-1", conclusion="approved_for_scope",
                    eligible_uses=list(uses), sections=["synthetic §1"], review_depth="SYNTHETIC_FIXTURE",
                    limitations="synthetic", at="2026-06-01", release=REL)["subject_id"]


class Applicability(unittest.TestCase):
    def setUp(self):
        self.st = reviewed_registry()
        self.addCleanup(self.st.close)

    def test_four_classes(self):
        m = SR.registry_modalities(["motion"])
        self.assertEqual(SR.scenario_applicability(self.st, "S1", modalities=set(), prop="presence")[0], "undetermined")
        self.assertEqual(SR.scenario_applicability(self.st, "S8", modalities=m, prop="presence")[0], "not_applicable")
        self.assertEqual(SR.scenario_applicability(self.st, "S1", modalities=m, prop="presence"),
                         ("partially_applicable",
                          "modality_and_property_match_population_and_configuration_not_established"))
        self.assertEqual(SR.scenario_applicability(self.st, "S1", modalities=m, prop="activity")[1],
                         "modality_matches_property_differs")
        # A reviewed measurement claim (after its reconciliation item is resolved) makes it applicable.
        item = self.st.latest(lid("reconciliation", "SE-R05"))
        G.review(self.st, subject_id=item["id"], reviewer_id="reviewer-1", conclusion="resolved", eligible_uses=[],
                 sections=["§3"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-01",
                 release=REL)
        approve(self.st, self.st.latest(lid("claim", "S1:measurement"))["id"], ["measurement_boundary"])
        self.assertEqual(SR.scenario_applicability(self.st, "S1", modalities=m, prop="presence")[0], "applicable")

    def test_inference_boundary_engine_blocks_named_promotions_only(self):
        m = SR.registry_modalities(["motion"])
        r = SR.inference_check(self.st, modalities=m, prop="presence", promotion="resident_inactivity")
        self.assertFalse(r["allowed"])
        self.assertEqual(r["reason"], "prohibited_by_product_constraint")
        self.assertTrue(r["boundaries"])
        ok = SR.inference_check(self.st, modalities=m, prop="presence", promotion="sensor_event_count_changed")
        self.assertTrue(ok["allowed"])
        self.assertFalse(SR.inference_check(self.st, modalities=set(), prop=None, promotion="anything")["allowed"])
        disp = SR.registry_modalities(["dispenser"])
        self.assertFalse(SR.inference_check(self.st, modalities=disp, prop="dispense_event",
                                            promotion="ingestion")["allowed"])


class ContextForChange(unittest.TestCase):
    def setUp(self):
        self.st = reviewed_registry()
        self.addCleanup(self.st.close)

    def test_unreviewed_science_adds_boundaries_but_no_templates(self):
        ctx = SR.context_for_change(self.st, KITCHEN)
        # Kitchen and a sustained change point at S4 and S9; the fixture registry has neither.
        self.assertEqual([(s["scenario"], s["applicability"], s["reason"]) for s in ctx["scenarios"]],
                         [("S4", "undetermined", "scenario_not_in_registry"),
                          ("S9", "undetermined", "scenario_not_in_registry")])
        self.assertEqual(ctx["blocked_promotions"], [])
        self.assertFalse([f for f in ctx["families"].values() if f["templates"]])
        bath = SR.context_for_change(self.st, {**KITCHEN, "spaces": ["bathroom"]})
        s2 = next(s for s in bath["scenarios"] if s["scenario"] == "S2")
        self.assertEqual(s2["applicability"], "partially_applicable")
        self.assertIn("toileting", bath["blocked_promotions"])
        self.assertTrue(all(b["role"] == "inference_boundary" for b in bath["boundaries"]))

    def test_a_reviewed_template_informs_its_family_with_a_pinned_reference(self):
        ex = next(e for e in self.st.nodes("CandidateExplanation")
                  if e["scenario_key"] == "S2" and e["category"] == "ENVIRONMENTAL")
        v2 = approve(self.st, ex["id"], ["candidate_reasoning"])
        ctx = SR.context_for_change(self.st, {**KITCHEN, "spaces": ["bathroom"]})
        h4 = ctx["families"]["H4"]
        self.assertEqual([t["ref"] for t in h4["templates"]], [v2])
        self.assertEqual([(r["object_id"], r["version"], r["role"]) for r in h4["refs"]], [(v2, 2, "candidate_template")])
        self.assertFalse(ctx["families"]["H1"]["templates"])                    # clinical template not reviewed

    def test_personal_states_unchanged_detects_any_movement(self):
        a = {"presence_status": "unresolved", "relationship_status": "unresolved", "contributions": "[]",
             "requirements": "{}"}
        self.assertEqual(SR.personal_states_unchanged(a, {**a, "requirements": '{"scientific_rationale": []}'}), [])
        self.assertEqual(SR.personal_states_unchanged(a, {**a, "presence_status": "supported"}), ["presence_status"])


if __name__ == "__main__":
    unittest.main()
