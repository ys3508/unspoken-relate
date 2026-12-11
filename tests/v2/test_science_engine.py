"""Phase 7B/7C in the engines: a household adopts a pinned scientific registry release.

The engine example: science adds a rationale to an H5 requirement and cites exact registry ids,
while every personal epistemic state stays unchanged. TRACE shows the scientific context as a
role that does not contribute; historical receipts stay pinned; retiring the adoption revises
only what it changed. Synthetic registry only (fixtures/science, with S8 rows re-keyed to S9 so
the scenario of a sustained household change is present).
"""
from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import _hyp as H
import _mem as M
import _support as S
from unspoken.science import governance as G
from unspoken.science import importer as I
from unspoken.science import reasoning as SR
from unspoken.science.store import RegistryStore
from unspoken.trace.receipt import receipt

FX = S.ROOT / "fixtures/science"
REL = "synthetic-sci-s9"


def registry(path=None):
    """The synthetic fixture with its S8 rows re-keyed to S9 (motion, sustained change).
    In memory, or in a file store at `path` (the judge artifact)."""
    d = Path(tempfile.mkdtemp(prefix="sci-fx-"))
    try:
        for f in FX.iterdir():
            text = f.read_text(encoding="utf-8")
            if f.suffix == ".csv":
                text = "\n".join(("S9" + line[2:]) if line.startswith("S8,") else line for line in text.split("\n"))
            (d / f.name).write_text(text, encoding="utf-8")
        st = RegistryStore(path)
        I.import_registry(st, release=REL, matrices=["m1", "m2"], spec_key="spec", sources=[
            I.fixture_source("m1", d / "synthetic_matrix_v1.csv", "historical matrix", 3, "matrix", "provenance_only"),
            I.fixture_source("m2", d / "synthetic_matrix_final.csv", "latest matrix", 2, "matrix", "candidate_knowledge_after_review"),
            I.fixture_source("report", d / "synthetic_report.md", "narrative", 3, "report", "provenance_only",
                     (d / "synthetic_report_copy.md",)),
            I.fixture_source("spec", d / "synthetic_spec.md", "specification", 1, "spec", "product_constraints")])
        return st
    finally:
        shutil.rmtree(d, ignore_errors=True)


ADOPTER = M.grant("sci-1", ("adopt_science_release",), role="clinician", key="grant-sci-1")


def adoption(h, *, by="sci-1", at="19:00", state="active", version=None):
    rec = M.r("request", "sci-adopt", subject_scope={"kind": "household", "key": "home-a"},
              request_kind="science_adoption", state=state, rule_version="science-adoption/0.1-synthetic",
              registry_release=REL, registry_hash=h, adopted_by=by, available_at=M.ts(17, at),
              availability_basis="fixture")
    return {**rec, "supersedes_version": version} if version else rec


def ok(test, w, *records):
    out = w.offer(*records)
    test.assertEqual([o.outcome for o in out], ["corrected" if "supersedes_version" in r else "accepted"
                                                for r in records], [(o.outcome, o.reason) for o in out])
    w.run()
    test.assertEqual([l for l in w.reviser.log if "failed" in l], [])


def latest_hyps(w) -> dict[str, dict]:
    out = {}
    for n in w.nodes("Hypothesis"):
        if n["scope_id"] == H.A and (n["family"] not in out or n["version"] > out[n["family"]]["version"]):
            out[n["family"]] = n
    return out


class Adoption(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.addCleanup(self.reg.close)
        self.h = self.reg.content_hash()
        self.w = H.world((ADOPTER,))
        self.addCleanup(self.w.close)
        self.w.hyp.science = {self.h: self.reg}

    def view(self):
        return {h["family"]: h for h in H.view(self.w)["hypotheses"]}

    def rc(self, vid):
        w = self.w
        return receipt(w.env.store, w.read, vid, H.A, obs=w.obs, mem=w.memory, journal=w.env.journal)

    def test_science_adds_a_rationale_and_moves_no_personal_state(self):
        before = self.view()
        h5_before = latest_hyps(self.w)["H5"]
        rc_before = self.rc(h5_before["id"])
        ok(self, self.w, adoption(self.h))
        after = self.view()
        for fam in before:
            self.assertEqual(SR.personal_states_unchanged(before[fam], after[fam]), [], fam)
        h5 = after["H5"]
        # The adoption itself must have revised the household's hypotheses (new versions with context).
        self.assertGreater(latest_hyps(self.w)["H5"]["version"], h5_before["version"])
        self.assertIsNotNone(h5.get("science_context"), "adoption did not reach the hypotheses")
        # Direct semantic check before the schema check (which would also reject it, as an error).
        self.assertIs(h5["science_context"]["contributes"], False, "scientific context is never evidence")
        import json
        import jsonschema
        doc = json.loads((S.ROOT / "schemas/read-0.3-provisional.schema.json").read_text())
        jsonschema.validate(h5, {"$schema": doc["$schema"], "$defs": doc["$defs"], "$ref": "#/$defs/hypothesis"})
        sci = h5["science_context"]
        self.assertEqual((sci["status"], sci["contributes"], sci["registry_hash"]), ("applied", False, self.h))
        self.assertTrue(sci["boundaries"])
        for i in sci["cited"]:
            self.assertIsNotNone(self.reg.get([i]).get(i), i)            # exact ids that exist in the release
        rat = h5["requirements"]["scientific_rationale"]
        self.assertTrue(rat)
        self.assertTrue(all(r["ref"] in sci["cited"] for r in rat))
        # What is required is unchanged; only a rationale was added.
        self.assertEqual({k: v for k, v in h5["requirements"].items() if k != "scientific_rationale"},
                         before["H5"]["requirements"])
        # TRACE: the scientific context is a role that does not contribute.
        rc = self.rc(latest_hyps(self.w)["H5"]["id"])
        self.assertIn("scientific_context", rc, "the receipt must show the scientific context")
        self.assertEqual(rc["scientific_context"]["contributes"], False)
        self.assertEqual(rc["scientific_context"]["cited_ids"], sci["cited"])
        cited_evidence = {c["id"] for v in rc["evidence"]["contributions"].values() for c in v}
        self.assertFalse(cited_evidence & set(sci["cited"]))
        # The historical receipt is pinned: same id, still without science.
        again = self.rc(h5_before["id"])
        self.assertEqual(again["receipt_id"], rc_before["receipt_id"])
        self.assertNotIn("scientific_context", again)

    def test_reviewed_templates_expand_candidates_and_inform_nbe_without_changing_selection(self):
        """Science informs the questions (candidate propositions) and the NBE rationale; the
        selection, eligibility and every personal state are the household evidence's own."""
        reg = self.reg
        G.grant_authority(reg, release=REL, actor_id="reviewer-1", operations=["review_scientific_claim"],
                          effective_from="2026-01-01")
        env = next(e for e in reg.nodes("CandidateExplanation", {"scenario_key": "S9"})
                   if e["category"] == "ENVIRONMENTAL")
        evc = sorted(reg.nodes("EvidenceCandidate", {"scenario_key": "S9"}), key=lambda n: n["id"])[0]
        # SE-R11 (human verification is scoped and fallible) must be resolved by a reviewer first.
        item = next(i for i in reg.nodes("ReconciliationItem") if i["item_key"] == "SE-R11")
        G.review(reg, subject_id=item["id"], reviewer_id="reviewer-1", conclusion="resolved", eligible_uses=[],
                 sections=["synthetic §3"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-01",
                 release=REL)
        for subject in (env["id"], evc["id"]):
            G.review(reg, subject_id=subject, reviewer_id="reviewer-1", conclusion="approved_for_scope",
                     eligible_uses=["candidate_reasoning"], sections=["synthetic §1"], review_depth="SYNTHETIC_FIXTURE",
                     limitations="synthetic", at="2026-06-01", release=REL)
        h = reg.content_hash()
        self.w.hyp.science = {h: reg}
        before, rec_before = self.view(), H.view(self.w)["recommendation"]
        ok(self, self.w, adoption(h))
        after, rec = self.view(), H.view(self.w)["recommendation"]
        for fam in before:
            self.assertEqual(SR.personal_states_unchanged(before[fam], after[fam]), [], fam)
        props = after["H4"]["science_context"]["candidate_propositions"]
        self.assertEqual(len(props), 1)
        p = props[0]
        self.assertEqual((p["status"], p["template_rule"], p["family"]), ("unresolved", SR.TEMPLATE_RULE, "H4"))
        self.assertTrue(p["template_ref"].startswith(f"science:{REL}:"))
        self.assertIn(SR.ASSOCIATION_LIMIT, p["limitations"])
        self.assertEqual(p["personal_evidence_requirements"], before["H4"]["requirements"])
        self.assertEqual(after["H6"]["science_context"]["candidate_propositions"], [])   # unknown stays open
        # NBE: same selection, science-informed rationale, unobservable questions, unmapped registry candidates.
        for k in ("status", "recommended", "candidates", "selection"):
            self.assertEqual(rec[k], rec_before[k], k)
        sc = rec["science_context"]
        self.assertEqual((sc["contributes"], sc["selection_changed_by_science"]), (False, False))
        self.assertIn("verify_device_coverage", sc["candidate_rationale"])
        self.assertEqual({q["promotion"] for q in sc["unobservable_questions"]}, {"diagnosis", "baseline_replacement"})
        self.assertEqual([(e["ref"], e["eligibility"]) for e in sc["registry_evidence_candidates"]],
                         [(reg.latest(evc["logical_id"])["id"], "not_mapped_to_an_executable_kind")])  # the reviewed version
        import json
        import jsonschema
        doc = json.loads((S.ROOT / "schemas/read-0.3-provisional.schema.json").read_text())
        jsonschema.validate(rec, {"$schema": doc["$schema"], "$defs": doc["$defs"],
                                  "$ref": "#/$defs/evidenceRecommendation"})

    def test_unauthorised_adoption_cites_nothing(self):
        ok(self, self.w, adoption(self.h, by="nobody"))
        sci = self.view()["H5"]["science_context"]
        self.assertTrue(sci["status"].startswith("adoption_not_authorised"))
        self.assertNotIn("cited", sci)
        self.assertNotIn("scientific_rationale", self.view()["H5"]["requirements"])

    def test_a_release_with_another_hash_is_not_used(self):
        # A registry is loaded under the adopted key, but its content hash is not the adopted one.
        self.w.hyp.science = {self.h: self.reg, "0" * 64: self.reg}
        ok(self, self.w, adoption("0" * 64))
        sci = self.view()["H5"]["science_context"]
        self.assertEqual(sci["status"], "registry_unavailable")
        self.assertNotIn("scientific_rationale", self.view()["H5"]["requirements"])

    def test_retiring_the_adoption_removes_the_context_and_nothing_else(self):
        before = self.view()
        ok(self, self.w, adoption(self.h))
        ok(self, self.w, adoption(self.h, at="20:00", state="retired", version=1))
        after = self.view()
        for fam in before:
            self.assertIsNone(after[fam].get("science_context"), fam)
            self.assertEqual(SR.personal_states_unchanged(before[fam], after[fam]), [], fam)
            self.assertEqual(after[fam]["requirements"], before[fam]["requirements"])

    def test_without_an_adoption_nothing_changes(self):
        before = {f: h["version"] for f, h in latest_hyps(self.w).items()}
        self.w.run()
        self.assertEqual({f: h["version"] for f, h in latest_hyps(self.w).items()}, before)
        self.assertTrue(all(h.get("science_context") is None for h in self.view().values()))


    def test_an_unrelated_scientific_update_changes_no_reasoning(self):
        """Two releases that differ only in an S1 review (another scenario): adopting either gives
        the kitchen change (S9) the same citations, rationale, candidates and personal states."""
        def reviewed(extra_s1):
            reg = registry()
            self.addCleanup(reg.close)
            G.grant_authority(reg, release=REL, actor_id="reviewer-1", operations=["review_scientific_claim"],
                              effective_from="2026-01-01")
            item = next(i for i in reg.nodes("ReconciliationItem") if i["item_key"] == "SE-R11")
            G.review(reg, subject_id=item["id"], reviewer_id="reviewer-1", conclusion="resolved", eligible_uses=[],
                     sections=["synthetic §3"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic",
                     at="2026-06-01", release=REL)
            if extra_s1:
                s1 = sorted(reg.nodes("ScientificClaim", {"scenario_key": "S1"}), key=lambda n: n["id"])[0]
                # S1's own reconciliation items are resolved first: also part of the unrelated update
                for key in ("SE-R05",):
                    it = next(i for i in reg.nodes("ReconciliationItem") if i["item_key"] == key)
                    G.review(reg, subject_id=it["id"], reviewer_id="reviewer-1", conclusion="resolved",
                             eligible_uses=[], sections=["synthetic §3"], review_depth="SYNTHETIC_FIXTURE",
                             limitations="synthetic", at="2026-06-02", release=REL)
                G.review(reg, subject_id=s1["id"], reviewer_id="reviewer-1", conclusion="approved_for_scope",
                         eligible_uses=["candidate_reasoning"], sections=["synthetic §2"],
                         review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-02", release=REL)
            return reg
        a, b = reviewed(False), reviewed(True)
        self.assertNotEqual(a.content_hash(), b.content_hash())
        self.w.hyp.science = {a.content_hash(): a, b.content_hash(): b}
        ok(self, self.w, adoption(a.content_hash()))
        first, rec1 = self.view(), H.view(self.w)["recommendation"]
        # A release switch is a new adoption (a request may only be retired, never changed);
        # the latest active adoption known by the cut-off applies.
        ok(self, self.w, {**adoption(b.content_hash(), at="20:00"), "source_key": "sci-adopt-2"})
        second = self.view()
        strip = lambda s: {k: v for k, v in s.items() if k not in ("registry_hash", "adoption_id")}
        for fam in first:
            self.assertEqual(SR.personal_states_unchanged(first[fam], second[fam]), [], fam)
            self.assertEqual(second[fam]["science_context"]["registry_hash"], b.content_hash())
            self.assertEqual(strip(second[fam]["science_context"]), strip(first[fam]["science_context"]), fam)
            self.assertEqual(second[fam]["requirements"], first[fam]["requirements"], fam)
        for k in ("status", "recommended", "candidates", "selection"):
            self.assertEqual(rec1[k], H.view(self.w)["recommendation"][k])

    def test_a_relevant_scientific_correction_revises_the_measurement_requirement_it_informed(self):
        """R28 / 7C: release A has the kitchen scenario's measurement claim reviewed for
        measurement-boundary use; release B is A plus a retraction of that claim. Switching from A
        to B revises H5's requirement rationale (the claim leaves it), keeps the boundary that still
        applies, moves no personal state and no NBE selection, and leaves H5's earlier receipt pinned
        to the claim it cited."""
        def release(retract):
            reg = registry()
            self.addCleanup(reg.close)
            G.grant_authority(reg, release=REL, actor_id="reviewer-1", operations=["review_scientific_claim"],
                              effective_from="2026-01-01")
            G.grant_authority(reg, release=REL, actor_id="editor-1", operations=["record_correction"],
                              effective_from="2026-01-01")
            for key in ("SE-R05", "SE-R11", "SE-R12"):           # the claim's open items, resolved first
                item = next(i for i in reg.nodes("ReconciliationItem") if i["item_key"] == key)
                G.review(reg, subject_id=item["id"], reviewer_id="reviewer-1", conclusion="resolved", eligible_uses=[],
                         sections=["synthetic §3"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic",
                         at="2026-06-01", release=REL)
            claim = sorted(reg.nodes("ScientificClaim", {"scenario_key": "S9", "layer": "MEASUREMENT"}),
                           key=lambda n: n["id"])[0]
            out = G.review(reg, subject_id=claim["id"], reviewer_id="reviewer-1", conclusion="approved_for_scope",
                           eligible_uses=["measurement_boundary"], sections=["synthetic §2"],
                           review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-02", release=REL)
            if retract:
                G.record_correction(reg, subject_id=out["subject_id"], actor_id="editor-1", reason="synthetic retraction",
                                    at="2026-06-03", release=REL, retract=True)
            return reg, out["subject_id"]
        (a, claim_a), (b, _) = release(False), release(True)
        self.w.hyp.science = {a.content_hash(): a, b.content_hash(): b}
        ok(self, self.w, adoption(a.content_hash()))
        first, rec1 = self.view(), H.view(self.w)["recommendation"]
        h5_a = latest_hyps(self.w)["H5"]
        rc_a = self.rc(h5_a["id"])
        refs = lambda h: [r["ref"] for r in h["requirements"].get("scientific_rationale", [])]
        self.assertIn(claim_a, refs(first["H5"]), "the reviewed measurement claim informs H5's requirement")
        # R29: a fixture review is never worded as a reading of a source.
        entry = next(r for r in first["H5"]["requirements"]["scientific_rationale"] if r["ref"] == claim_a)
        self.assertEqual(entry["review_basis"], "synthetic fixture review, not a reading of any source")
        self.assertIn("synthetic fixture review", entry["text"])
        basis = first["H5"]["science_context"]["review_basis"]
        self.assertEqual((basis["synthetic_fixture_reviews"], basis["depths"]), (True, ["SYNTHETIC_FIXTURE"]))
        ok(self, self.w, {**adoption(b.content_hash(), at="20:00"), "source_key": "sci-adopt-2"})
        second = self.view()
        self.assertGreater(latest_hyps(self.w)["H5"]["version"], h5_a["version"])
        self.assertNotIn(claim_a, refs(second["H5"]), "a retracted claim no longer informs the requirement")
        self.assertTrue(second["H5"]["science_context"]["boundaries"], "the boundary that still applies remains")
        self.assertEqual(set(refs(first["H5"])) - set(refs(second["H5"])), {claim_a})
        for fam in first:
            self.assertEqual(SR.personal_states_unchanged(first[fam], second[fam]), [], fam)
            strip = {k: v for k, v in second[fam]["requirements"].items() if k != "scientific_rationale"}
            self.assertEqual(strip, {k: v for k, v in first[fam]["requirements"].items()
                                     if k != "scientific_rationale"}, fam)
        for k in ("status", "recommended", "candidates", "selection"):
            self.assertEqual(rec1[k], H.view(self.w)["recommendation"][k])
        again = self.rc(h5_a["id"])
        self.assertEqual(again["receipt_id"], rc_a["receipt_id"])
        self.assertIn(claim_a, again["scientific_context"]["cited_ids"])


if __name__ == "__main__":
    unittest.main()
