"""Phase 7A/7C: scientific knowledge registry and governance (spec SCI-A01…A10).

In-memory Relate for everything except persistence (file Relate, one test). Synthetic fixtures
only (`fixtures/science`). The optional owner-source check runs only where the owner's local
files exist; it reads them, writes nothing and is not part of the public suite's evidence.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import _support as S
from unspoken.science import governance as G
from unspoken.science import importer as I
from unspoken.science import model as M
from unspoken.science import registry as R
from unspoken.science.store import RegistryError, RegistryStore

FX = S.ROOT / "fixtures/science"
REL = "synthetic-sci-1"


def sources():
    return [I.fixture_source("m1", FX / "synthetic_matrix_v1.csv", "historical matrix", 3, "matrix", "provenance_only"),
            I.fixture_source("m2", FX / "synthetic_matrix_final.csv", "latest matrix", 2, "matrix", "candidate_knowledge_after_review"),
            I.fixture_source("report", FX / "synthetic_report.md", "narrative", 3, "report", "provenance_only",
                     (FX / "synthetic_report_copy.md",)),
            I.fixture_source("spec", FX / "synthetic_spec.md", "specification", 1, "spec", "product_constraints")]


def imported(path=None):
    st = RegistryStore(path)
    rep = I.import_registry(st, release=REL, sources=sources(), matrices=["m1", "m2"], spec_key="spec")
    return st, rep


def lid(kind, key):
    return M.logical_id(REL, kind, key)


class Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.st, cls.rep = imported()

    @classmethod
    def tearDownClass(cls):
        cls.st.close()

    def test_every_cell_is_kept_verbatim_with_checksums_and_accounted_for(self):
        """SCI-A01."""
        import csv
        rows = list(csv.DictReader((FX / "synthetic_matrix_final.csv").open()))
        self.assertEqual(self.rep["cells"], {"m1": 45, "m2": 45})
        self.assertEqual(self.rep["accounted_cells"], 45)
        self.assertEqual(set(self.rep["dispositions"]) - {"normalized", "retained_raw", "flagged_for_review"}, set())
        cells = {(c["row_key"], c["column"]): c for c in self.st.nodes("SourceCell") if c["version"] == 2}
        for r in rows:
            for col, text in r.items():
                c = cells[(r["scenario_id"], col)]
                self.assertEqual((c["text"], c["sha256"]), (text, I.sha256(text.encode())))
        art = {a["filename"]: a for a in self.st.nodes("SourceArtifact")}
        self.assertEqual(art["synthetic_matrix_final.csv"]["sha256"],
                         I.sha256((FX / "synthetic_matrix_final.csv").read_bytes()))

    def test_the_final_matrix_supersedes_the_earlier_and_the_correction_is_explicit(self):
        corrected = lid("cell", "scenario_matrix:S1:measurement_evidence")
        self.assertEqual(self.rep["corrected_cells"], [corrected + "@2"])
        sup = [(s, d) for t, s, d in self.st.edges([corrected + "@2"], ["SUPERSEDES"])]
        self.assertEqual(sup, [(corrected + "@2", corrected + "@1")])
        old = self.st.get([corrected + "@1"])[corrected + "@1"]
        self.assertEqual(old["text"], "synthetic measurement statement S1 (v1)")       # nothing overwritten

    def test_identical_copies_register_once_and_a_differing_alias_is_refused(self):
        rep = next(a for a in self.rep["artifacts"] if a["key"] == "report")
        self.assertEqual((rep["aliases"], rep["headings"][:2]),
                         (["synthetic_report_copy.md"], ["# Synthetic report (fixture)", "## Section A"]))
        bad = sources()
        bad[2] = I.fixture_source("report", FX / "synthetic_report.md", "x", 3, "report", "p",
                          (FX / "synthetic_spec.md",))
        with self.assertRaises(ValueError):
            I.import_registry(RegistryStore(None), release="x", sources=bad, matrices=["m1", "m2"])

    def test_claims_are_atomic_by_layer_and_grades_stay_verbatim(self):
        """SCI-A02: one claim per layer; compound grade flagged; legacy N not turned into evidence against."""
        c = {(n["scenario_key"], n["layer"]): n for n in self.st.nodes("ScientificClaim")}
        self.assertEqual(len(c), 9)
        self.assertEqual(c[("S1", "MEASUREMENT")]["source_grade_raw"], "B/C (synthetic)")
        self.assertTrue(c[("S1", "MEASUREMENT")]["compound_grade"])
        self.assertTrue(c[("S2", "ASSOCIATION")]["compound_grade"])
        self.assertEqual(c[("S2", "MEASUREMENT")]["source_grade"], "N-EA")      # kept, not converted
        self.assertEqual(c[("S2", "MEASUREMENT")]["evidence_direction"], "UNKNOWN")
        self.assertIn("se_r06_symptom_utility_not_sensor_validation", c[("S2", "MEASUREMENT")]["flags"])
        self.assertEqual(c[("S1", "DECISION")]["search_status"], "NOT_FOUND")    # "none found" context
        self.assertEqual(c[("S8", "DECISION")]["search_status"], "NOT_REVIEWED")  # N without that context
        self.assertIn("legacy_N_ambiguous", c[("S8", "DECISION")]["flags"])
        for n in c.values():
            self.assertEqual((n["reviewed_strength"], n["policy_eligible"]), ("UNASSESSED", False))
            self.assertFalse({k for k in n if "weight" in k or "score" in k})
        self.assertEqual(self.rep["unresolved_citation_keys"], ["S2:alt_explanations:[@900]"])

    def test_references_are_candidates_never_support(self):
        """SCI-A03."""
        self.assertFalse(self.st.edges(None, ["SUPPORTED_BY_STUDY", "CHALLENGED_BY_STUDY"]))
        studies = self.st.nodes("Study")
        self.assertEqual(sorted(s["identifier"] for s in studies),
                         ["doi:10.0000/synthetic.s1.1", "doi:10.0000/synthetic.s2.1", "doi:10.0000/synthetic.s8.1",
                          "doi:10.0000/synthetic.shared"])
        self.assertTrue(all(s["citation_status"] == "candidate_reference_unverified" for s in studies))
        claim = lid("claim", "S1:association") + "@1"
        ctx = R.explain_scientific_context(self.st, claim)
        self.assertFalse(ctx["candidate_references_are_support"])
        self.assertIn("doi:10.0000/synthetic.shared", ctx["candidate_references"])
        self.assertEqual({c["column"] for c in ctx["source_cells"]},
                         {"association_evidence", "evidence_grade", "review_depth"})

    def test_policy_proposals_are_disabled_and_nothing_imported_is_policy_eligible(self):
        """SCI-A05."""
        props = self.st.nodes("PolicyProposal")
        self.assertEqual({(p["status"], p["policy_eligible"]) for p in props}, {("disabled", False)})
        self.assertTrue(all(p["absolute_language"] == ["only when"] for p in props))
        self.assertTrue(all(p["review_status"] == "NEEDS_RECONCILIATION" for p in props))
        self.assertFalse([n for n in self.st.nodes() if n.get("policy_eligible") is True])
        # A write that tries to set it (as an importer would) is refused by the store.
        n = dict(self.st.nodes("ScientificClaim")[0])
        n.pop("label"), n.pop("release_seq")
        n.update(id=n["logical_id"] + "@99", version=99, policy_eligible=True)
        with self.assertRaises(RegistryError) as e:
            self.st.write([("ScientificClaim", n)])
        self.assertIn("policy_eligible_without_scope_approval", str(e.exception))
        self.assertEqual(self.rep["policy_proposals_disabled"], 3)

    def test_reconciliation_items_are_unresolved_and_explanations_always_include_unknown(self):
        items = self.st.nodes("ReconciliationItem")
        self.assertEqual((len(items), {i["status"] for i in items}), (12, {"UNRESOLVED"}))
        for s in ("S1", "S2", "S8"):
            ex = R.get_candidate_explanations(self.st, s)
            self.assertEqual([e["category"] for e in ex], ["OTHER_OR_UNKNOWN"])      # nothing reviewed yet
            allx = R.get_candidate_explanations(self.st, s, include_unreviewed=True)
            self.assertEqual({e["category"] for e in allx},
                             {"CLINICAL", "ENVIRONMENTAL", "SOCIAL", "SENSOR_SYSTEM", "OTHER_OR_UNKNOWN"})
            self.assertFalse([e for e in allx if e["usable"] and e["category"] != "OTHER_OR_UNKNOWN"])

    def test_boundaries_carry_applicability_and_product_constraints_are_enforced(self):
        """SCI-A09: a measurement boundary is not current coverage; it only restricts."""
        b = R.get_boundaries(self.st, modality="medication_dispenser", prop="dispense_event", scenario="S8")
        pc = [x for x in b if x["boundary_kind"] == "product_constraint"]
        self.assertEqual([(x["applicability"], x["enforced"]) for x in pc], [("applicable", True)])
        self.assertIn("ingestion", pc[0]["prohibited_promotions"])
        self.assertEqual(pc[0]["measurement_boundary"], "STRUCTURALLY_UNOBSERVABLE")
        src = [x for x in b if x["boundary_kind"] != "product_constraint"]
        self.assertTrue(src and all(not x["enforced"] for x in src))
        other = R.get_boundaries(self.st, modality="motion_pir", prop="presence", scenario="S8")
        self.assertEqual({x["applicability"] for x in other if x["boundary_kind"] == "product_constraint"},
                         {"not_applicable"})
        self.assertEqual({x["applicability"] for x in R.get_boundaries(self.st, scenario="S1")
                          if x["boundary_kind"] == "product_constraint"}, {"undetermined"})

    def test_no_personal_identifier_or_household_label_exists_in_the_registry(self):
        """SCI-A04/A08: the registry is generic knowledge; it holds no household objects."""
        text = json.dumps(self.st.nodes(), default=str)
        for marker in ("household:", "home-a", "resident:", "person:", "participant_id"):
            self.assertNotIn(marker, text)
        self.assertFalse({n["label"] for n in self.st.nodes()} & {"Observation", "Hypothesis", "CareCase",
                                                                  "PolicyVersion"})


class Governance(unittest.TestCase):
    def setUp(self):
        self.st, _ = imported()
        self.addCleanup(self.st.close)
        G.grant_authority(self.st, release=REL, actor_id="reviewer-1", operations=["review_scientific_claim"],
                          effective_from="2026-01-01")
        G.grant_authority(self.st, release=REL, actor_id="approver-1", operations=["approve_policy_scope"],
                          effective_from="2026-01-01")
        G.grant_authority(self.st, release=REL, actor_id="dual-1",
                          operations=["review_scientific_claim", "approve_policy_scope"], effective_from="2026-01-01")
        G.grant_authority(self.st, release=REL, actor_id="editor-1", operations=["record_correction"],
                          effective_from="2026-01-01")
        self.s8a = lid("claim", "S8:association") + "@1"
        self.fx = self.st

    def review(self, subject, who="reviewer-1", conclusion="approved_for_scope",
               uses=("candidate_reasoning", "policy_consideration")):
        return G.review(self.st, subject_id=subject, reviewer_id=who, conclusion=conclusion, eligible_uses=list(uses),
                        sections=["synthetic section 2"], review_depth="SYNTHETIC_FIXTURE",
                        limitations="synthetic review", at="2026-06-01", release=REL)

    def test_only_an_authority_reviews_and_a_review_never_grants_policy_eligibility(self):
        with self.assertRaises(G.Refused) as e:
            self.review(self.s8a, who="approver-1")
        self.assertEqual(e.exception.code, "reviewer_not_authorised")
        out = self.review(self.s8a)
        n = self.st.get([out["subject_id"]])[out["subject_id"]]
        self.assertEqual((n["version"], n["review_status"], n["policy_eligible"]),
                         (2, "REVIEWED_APPROVED_FOR_SCOPE", False))
        self.assertEqual(n["eligible_uses"], ["candidate_reasoning", "policy_consideration"])
        with self.assertRaises(G.Refused) as e:                       # only the current version
            self.review(self.s8a)
        self.assertEqual(e.exception.code, "subject_version_not_current")

    def test_unresolved_reconciliation_blocks_approval_until_resolved(self):
        s1 = lid("claim", "S1:decision") + "@1"
        with self.assertRaises(G.Refused) as e:
            self.review(s1)
        self.assertTrue(e.exception.code.startswith("unresolved_reconciliation:SE-R05"))
        item = self.st.latest(lid("reconciliation", "SE-R05"))
        self.review(item["id"], conclusion="resolved", uses=())
        self.assertEqual(self.st.latest(item["logical_id"])["status"], "RESOLVED_BY_REVIEW")
        with self.assertRaises(G.Refused):
            self.review(s1, conclusion="resolved")                     # claims are not "resolved"
        self.assertEqual(self.review(s1)["review_status"], "REVIEWED_APPROVED_FOR_SCOPE")
        prop = lid("policy_proposal", "S1") + "@1"
        with self.assertRaises(G.Refused) as e:
            self.review(prop)
        self.assertTrue(e.exception.code.startswith(("unresolved_reconciliation", "policy_proposals_are_never")))

    def test_policy_scope_needs_a_separate_approver_and_activates_nothing(self):
        # R29: the mechanics need content that is not a synthetic fixture. This registry imports the
        # same files declared as ordinary sources of unknown depth: a stand-in used only to exercise
        # the approval rules, reviewed at depth UNKNOWN (nobody claims to have read anything).
        st = RegistryStore(None)
        self.addCleanup(st.close)
        I.import_registry(st, release=REL, matrices=["m1", "m2"], spec_key="spec", sources=[
            I.Source(s.key, s.path, s.role, s.precedence, s.artifact_kind, s.allowed_purpose, "UNKNOWN", s.aliases)
            for s in sources()])
        for actor, ops in (("reviewer-1", ["review_scientific_claim"]), ("approver-1", ["approve_policy_scope"]),
                           ("dual-1", ["review_scientific_claim", "approve_policy_scope"])):
            G.grant_authority(st, release=REL, actor_id=actor, operations=ops, effective_from="2026-01-01")
        self.st = st
        self.assertEqual(G.source_origin(st, self.s8a), "real_source")
        # R29 adoption: a stand-in non-fixture release may be applied in a research mode; the
        # fixture release may not, and is applied only in the synthetic modes.
        self.assertIsNone(G.adoption_admissible(st, "RESEARCH_REPLAY"))
        self.assertEqual(G.release_origin(self.fx), "synthetic_fixture")
        self.assertEqual(G.adoption_admissible(self.fx, "RESEARCH_REPLAY"),
                         "synthetic_fixture_release_outside_synthetic_mode")
        for mode in ("SYNTHETIC_LAB", "WHAT_IF"):
            self.assertIsNone(G.adoption_admissible(self.fx, mode))
        with self.assertRaises(G.Refused) as e:                       # a fixture depth on non-fixture content
            self.review(self.s8a, who="dual-1")
        self.assertEqual(e.exception.code, "synthetic_fixture_depth_on_real_source_content")
        v2 = G.review(st, subject_id=self.s8a, reviewer_id="dual-1", conclusion="approved_for_scope",
                      eligible_uses=["candidate_reasoning", "policy_consideration"], sections=["synthetic section 2"],
                      review_depth="UNKNOWN", limitations="stand-in", at="2026-06-01", release=REL)["subject_id"]
        with self.assertRaises(G.Refused) as e:
            G.approve_policy_scope(self.st, subject_id=v2, approver_id="dual-1", scope="synthetic", at="2026-06-02",
                                   release=REL)
        self.assertEqual(e.exception.code, "approver_must_differ_from_reviewer")
        with self.assertRaises(G.Refused) as e:
            G.approve_policy_scope(self.st, subject_id=v2, approver_id="reviewer-1", scope="synthetic",
                                   at="2026-06-02", release=REL)
        self.assertEqual(e.exception.code, "approver_not_authorised")
        out = G.approve_policy_scope(self.st, subject_id=v2, approver_id="approver-1", scope="synthetic",
                                     at="2026-06-02", release=REL)
        self.assertEqual((out["policy_eligible"], out["activates_policy"]), (True, False))
        self.assertFalse([n for n in self.st.nodes() if n["label"] == "PolicyVersion"])
        # A claim reviewed without policy_consideration cannot be approved.
        s8m = G.review(st, subject_id=lid("claim", "S8:measurement") + "@1", reviewer_id="reviewer-1",
                       conclusion="approved_for_scope", eligible_uses=["measurement_boundary"], sections=["s"],
                       review_depth="UNKNOWN", limitations="stand-in", at="2026-06-01", release=REL)["subject_id"]
        with self.assertRaises(G.Refused) as e:
            G.approve_policy_scope(self.st, subject_id=s8m, approver_id="approver-1", scope="s", at="2026-06-02",
                                   release=REL)
        self.assertEqual(e.exception.code, "claim_not_reviewed_for_policy_consideration")

    def test_synthetic_fixture_review_has_governance_consequences(self):
        """R29: SYNTHETIC_FIXTURE is enforced, not only a label."""
        self.assertEqual(G.source_origin(self.st, self.s8a), "synthetic_fixture")
        arts = self.st.nodes("SourceArtifact")
        self.assertTrue(arts and all(a["synthetic_fixture"] and a["review_depth"] == "SYNTHETIC_FIXTURE" for a in arts))
        # Fixture content cannot be recorded as if a real source had been read.
        for depth in ("ABSTRACT", "FULL_TEXT_DIRECT", "FULL_TEXT_EXTRACT_VIA_AUDIT"):
            with self.assertRaises(G.Refused) as e:
                G.review(self.st, subject_id=self.s8a, reviewer_id="reviewer-1", conclusion="approved_for_scope",
                         eligible_uses=["candidate_reasoning"], sections=["s"], review_depth=depth,
                         limitations="x", at="2026-06-01", release=REL)
            self.assertEqual(e.exception.code, "synthetic_fixture_content_takes_only_synthetic_fixture_depth")
        # A fixture review may approve for candidate reasoning, and says so on the review and refs.
        out = self.review(self.s8a, who="dual-1")
        rv = self.st.get([out["review_id"]])[out["review_id"]]
        self.assertEqual((rv["review_depth"], rv["source_origin"]), ("SYNTHETIC_FIXTURE", "synthetic_fixture"))
        ref = R.ref(self.st, self.st.get([out["subject_id"]])[out["subject_id"]], "test")
        self.assertEqual((ref["review_depth"], ref["synthetic_fixture_review"]), ("SYNTHETIC_FIXTURE", True))
        # It never supports policy-scope approval, whoever approves.
        with self.assertRaises(G.Refused) as e:
            G.approve_policy_scope(self.st, subject_id=out["subject_id"], approver_id="approver-1", scope="synthetic",
                                   at="2026-06-02", release=REL)
        self.assertEqual(e.exception.code, "synthetic_fixture_review_is_not_policy_grade")
        self.assertIs(self.st.latest(lid("claim", "S8:association"))["policy_eligible"], False)
        # The importer refuses a fixture depth on a source not declared a fixture, and the reverse.
        bad = [I.Source("m1", FX / "synthetic_matrix_v1.csv", "x", 3, "matrix", "p", "SYNTHETIC_FIXTURE")]
        with self.assertRaises(ValueError):
            I.import_registry(RegistryStore(None), release="x", sources=bad, matrices=["m1"])
        bad = [I.Source("m1", FX / "synthetic_matrix_v1.csv", "x", 3, "matrix", "p", "ABSTRACT", synthetic_fixture=True)]
        with self.assertRaises(ValueError):
            I.import_registry(RegistryStore(None), release="x", sources=bad, matrices=["m1"])

    def test_correction_is_a_new_version_clears_review_and_flags_only_affected_references(self):
        """SCI-A07: history kept; selective stale-review requirement."""
        v2 = self.review(self.s8a)["subject_id"]
        other = self.st.latest(lid("claim", "S8:measurement"))
        refs = [R.ref(self.st, self.st.get([v2])[v2], "scientific_context"), R.ref(self.st, other, "scientific_context")]
        with self.assertRaises(G.Refused):
            G.record_correction(self.st, subject_id=v2, actor_id="reviewer-1", reason="x", at="2026-07-01",
                                release=REL, changes={"text": "y"})
        with self.assertRaises(G.Refused) as e:
            G.record_correction(self.st, subject_id=v2, actor_id="editor-1", reason="x", at="2026-07-01",
                                release=REL, changes={"policy_eligible": True})
        self.assertTrue(e.exception.code.startswith("correction_cannot_set"))
        out = G.record_correction(self.st, subject_id=v2, actor_id="editor-1", reason="synthetic erratum",
                                  at="2026-07-01", release=REL, changes={"text": "synthetic corrected statement"})
        v3 = self.st.get([out["subject_id"]])[out["subject_id"]]
        self.assertEqual((v3["version"], v3["review_status"], v3.get("eligible_uses"), v3["policy_eligible"]),
                         (3, "NEEDS_RECONCILIATION", None, False))
        self.assertEqual(self.st.get([v2])[v2]["text"], "synthetic association statement S8")   # history readable
        hit = R.affected_by_science_revision(self.st, refs)
        self.assertEqual([(h["ref"]["object_id"], h["current_id"], h["action"]) for h in hit],
                         [(v2, v3["id"], "stale_review_required")])
        ctx = R.explain_scientific_context(self.st, v2)
        self.assertEqual((ctx["is_current"], [v["version"] for v in ctx["versions"]]), (False, [1, 2, 3]))
        self.assertEqual(len(ctx["source_cells"]), 3)                      # provenance carried to every version


class Persistence(unittest.TestCase):
    """SCI-A10: provenance survives restart; a release is pinned and read-only."""

    def test_release_reopens_read_only_with_the_same_hash_and_tampering_is_refused(self):
        d = Path(tempfile.mkdtemp(prefix="sci-reg-"))
        self.addCleanup(shutil.rmtree, d, True)
        st, _ = imported(d / "registry.rl")
        man = st.release(REL, d / "manifest.json")
        claim = lid("claim", "S8:association") + "@1"
        before = R.explain_scientific_context(st, claim)
        st.close()
        ro = RegistryStore.open_release(d / "registry.rl", d / "manifest.json")
        self.assertEqual(R.explain_scientific_context(ro, claim), before)
        self.assertEqual(R.ref(ro, ro.get([claim])[claim], "scientific_context")["registry_hash"], man["registry_hash"])
        with self.assertRaises(RegistryError):
            ro.write([])
        ro.close()
        rw = RegistryStore(d / "registry.rl")
        G.grant_authority(rw, release=REL, actor_id="late", operations=["review_scientific_claim"],
                          effective_from="2026-01-01")
        rw.close()
        with self.assertRaises(RegistryError):
            RegistryStore.open_release(d / "registry.rl", d / "manifest.json")


# The owner's sources are local, untracked files. Point UNSPOKEN_OWNER_DOCS at the checkout's `docs/`
# directory that holds them to run this check; otherwise it is skipped.
_DOCS = Path(os.environ.get("UNSPOKEN_OWNER_DOCS", S.ROOT / "docs"))
OWNER = _DOCS / "research" / "biomni"
SPEC = _DOCS / "v2_update" / "scientific-evidence-integration-spec.md"


@unittest.skipUnless(OWNER.exists() and SPEC.exists(), "owner sources are local only")
class OwnerSources(unittest.TestCase):
    def test_owner_matrix_imports_all_150_cells_with_nothing_approved(self):
        src, mats = I.biomni_sources(OWNER, SPEC)
        st = RegistryStore(None)
        self.addCleanup(st.close)
        rep = I.import_registry(st, release="owner-check", sources=src, matrices=mats, spec_key="specification")
        self.assertEqual((rep["cells"]["scenario_matrix_final"], rep["accounted_cells"], rep["claims"]), (150, 150, 30))
        self.assertEqual(rep["reconciliation_unresolved"], 12)
        self.assertEqual(rep["policy_proposals_disabled"], 10)
        self.assertFalse([n for n in st.nodes() if n.get("policy_eligible") is True])
        self.assertFalse([n for n in st.nodes() if n["review_status"].startswith("REVIEWED")])


if __name__ == "__main__":
    unittest.main()
