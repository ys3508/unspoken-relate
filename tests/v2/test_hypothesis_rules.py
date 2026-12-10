"""Phase 6 pure rules: hypotheses, independence, knowledge gaps, next best evidence.

No store, no graph: plain dicts shaped like the rows the engine reads. Runs in well under a second.
Scenario ids (HYP-, NBE-) follow the Phase 6 authorization; they are public engineering scenarios,
not hidden evaluation cases.
"""
from __future__ import annotations

import datetime as dt
import unittest

from unspoken.hypothesis import independence as I
from unspoken.hypothesis import nbe as N
from unspoken.hypothesis import rules as R

H = "household:synthetic:home-a"
D0 = dt.datetime(2026, 3, 1, tzinfo=dt.timezone.utc)


def day(n: float) -> dt.datetime:
    return D0 + dt.timedelta(days=n)


START, END, NOW = day(10), day(16), day(17)


def fact(key, predicate, value="present", *, by="cg-1", role="caregiver", state="source_reported", frm=10,
         to=None, at=16.5, scope=H):
    return {"id": f"ctx:{key}@1", "logical_id": f"ctx:{key}", "version": 1, "scope_id": scope,
            "predicate": predicate, "value_text": value, "valid_from_utc": day(frm),
            "valid_to_utc": day(to) if to is not None else None, "available_at_utc": day(at),
            "verification_state": state, "source_role": role, "reported_by": by}


def grant(actor, ops, *, scope=H, frm=0, at=0, state="active"):
    return {"id": f"grant:{actor}@1", "logical_id": f"grant:{actor}", "version": 1, "actor_id": actor,
            "scope_id": scope, "operations": list(ops), "state": state, "effective_from_utc": day(frm),
            "effective_to_utc": None, "available_at_utc": day(at)}


GRANTS = [grant("cg-1", ["report_context"]), grant("cg-2", ["report_context"]),
          grant("clin-1", ["record_functional_observation", "verify"]), grant("tech-1", ["verify_placement",
                                                                                          "verify_coverage"])]
CHANGE = {"id": "mem_change:x@3", "status": "observed_pattern_change", "construct": "detection_count",
          "spaces": ["kitchen"], "interval": (START, END), "sensing_days": {}, "source_id": "mem_change:x@3",
          "scope_id": H}


def assess(facts=(), *, change=None, grants=GRANTS, composition="single_occupant", placements=None, pv=None,
           coverage=None):
    return R.assess(change or CHANGE, list(facts), grants, composition=composition, placements=placements or {},
                    placement_verifications=pv or {}, coverage=coverage)


def fam(a, f):
    return next(x for x in a["families"] if x["family"] == f)


def state(a, f, part):
    return fam(a, f)["proposition"][part]["status"]


class Hypotheses(unittest.TestCase):
    def test_hyp01_ambiguous_change_keeps_every_applicable_family_unresolved(self):
        a = assess()
        applicable = [f["family"] for f in a["families"] if f["applicability"] == "applicable"]
        self.assertEqual(applicable, ["H1", "H2", "H5", "H6"])
        for f in applicable:
            self.assertEqual(state(a, f, "presence"), "unresolved", f)
            self.assertEqual(state(a, f, "relationship"), "unresolved", f)
        self.assertEqual(fam(a, "H3")["applicability"], "undetermined")
        self.assertNotIn("probability", str(a))
        self.assertNotIn("score", str(a))

    def test_no_change_means_nothing_to_explain(self):
        a = assess(change={**CHANGE, "status": "no_sustained_change"})
        self.assertEqual((a["status"], a["families"]), ("no_change_to_explain", []))

    def test_hyp02_routine_report_supports_presence_not_the_whole_change(self):
        a = assess([fact("r", "routine_change")])
        self.assertEqual(state(a, "H2", "presence"), "supported")
        self.assertEqual(state(a, "H2", "relationship"), "unresolved")
        self.assertEqual(fam(a, "H2")["proposition"]["relationship"]["reason"], "no_evidence_links_factor_to_change")
        self.assertEqual(state(a, "H6", "presence"), "unresolved")        # the unknown stays open
        self.assertIn("H2:relationship", [g["gap_id"] for g in a["gaps"]])

    def test_relationship_needs_verified_link_and_an_established_factor(self):
        link = fact("l", "explains_observed_change", "H2", state="independently_verified")
        a = assess([link])
        self.assertEqual(fam(a, "H2")["proposition"]["relationship"]["reason"],
                         "relationship_claimed_but_factor_not_established")
        a = assess([link, fact("r", "routine_change")])
        self.assertEqual(state(a, "H2", "relationship"), "supported")
        a = assess([fact("l2", "explains_observed_change", "H2"), fact("r", "routine_change")])
        self.assertEqual(state(a, "H2", "relationship"), "unresolved")   # unverified link does not count
        self.assertIn("unverified", [c["role"] for c in a["contributions"] if c["evidence_id"] == "ctx:l2@1"])

    def test_hyp03_visitors_support_scoped_context_without_attribution(self):
        a = assess([fact("v", "visitor_present")])
        self.assertEqual(fam(a, "H3")["applicability"], "applicable")
        self.assertEqual(state(a, "H3", "presence"), "supported")
        self.assertEqual(state(a, "H3", "relationship"), "unresolved")
        self.assertEqual(fam(a, "H3")["proposition"]["subject"]["scope"], "household")
        self.assertNotIn("resident_id", str(fam(a, "H3")))

    def test_multi_occupant_household_leaves_health_undetermined_and_not_establishable(self):
        a = assess(composition="multi_occupant")
        self.assertEqual(fam(a, "H1")["applicability"], "undetermined")
        g = next(g for g in a["gaps"] if g["gap_id"] == "H1:presence")
        self.assertEqual((g["kind"], g["addressable"]), ("not_establishable_by_modality", False))

    def test_hyp04_sensing_limitation_is_coverage_basis_not_behaviour(self):
        a = assess(change={**CHANGE, "sensing_days": {"d12": "device_failure"}})
        self.assertEqual(state(a, "H5", "presence"), "supported")
        c = [c for c in a["contributions"] if c["family"] == "H5"]
        self.assertEqual([(x["role"], x["part"]) for x in c], [("coverage_basis", "presence")])
        self.assertEqual(state(a, "H2", "presence"), "unresolved")
        self.assertEqual(state(a, "H5", "relationship"), "unresolved")

    def test_verified_placement_alone_does_not_contradict_a_sensing_limitation(self):
        a = assess(placements={"p1": "independently_verified"}, pv={"p1": "pver:1@1"})
        self.assertEqual(state(a, "H5", "presence"), "unresolved")
        self.assertEqual(fam(a, "H5")["proposition"]["presence"]["reason"], "placement_verified_coverage_unverified")
        g = next(g for g in a["gaps"] if g["gap_id"] == "H5:presence")
        self.assertEqual((g["kind"], g["addressable"]), ("missing_sensing_verification", True))

    def test_verified_placement_and_confirmed_coverage_contradict_sensing_presence(self):
        cov = {"ch1|kitchen": {"status": "confirmed", "ids": ["cver:1@1"]}}
        a = assess(placements={"p1": "independently_verified"}, pv={"p1": "pver:1@1"}, coverage=cov)
        self.assertEqual(state(a, "H5", "presence"), "contradicted")
        self.assertEqual(fam(a, "H5")["proposition"]["presence"]["contradicting"], ["cver:1@1", "pver:1@1"])
        # One fixture placement, or one channel whose coverage is only a fixture assumption: not contradicted.
        a = assess(placements={"p1": "independently_verified", "p2": "fixture_assumption"}, pv={"p1": "pver:1@1"},
                   coverage=cov)
        self.assertEqual(state(a, "H5", "presence"), "unresolved")
        cov2 = {**cov, "ch2|kitchen": {"status": "fixture_assumption", "ids": ["cver:2@1"]}}
        a = assess(placements={"p1": "independently_verified"}, pv={"p1": "pver:1@1"}, coverage=cov2)
        self.assertEqual(state(a, "H5", "presence"), "unresolved")

    def test_authorised_impairment_finding_verifies_a_sensing_limitation(self):
        cov = {"ch1|kitchen": {"status": "impaired", "ids": ["cver:3@1"]}}
        a = assess(coverage=cov)
        self.assertEqual(state(a, "H5", "presence"), "independently_verified")
        self.assertEqual([c["role"] for c in a["contributions"] if c["evidence_id"] == "cver:3@1"], ["supports"])
        # The limitation does not explain departures observed on other days.
        self.assertEqual(state(a, "H5", "relationship"), "unresolved")
        self.assertEqual(fam(a, "H5")["proposition"]["relationship"]["reason"],
                         "sensing_limited_days_are_not_the_departure_days")
        # Sensing-limited days plus an impairment: supported (the day evidence is not a verification).
        a = assess(change={**CHANGE, "sensing_days": {"d12": "device_failure"}}, coverage=cov)
        self.assertEqual(state(a, "H5", "presence"), "supported")

    def test_confirmed_coverage_against_sensing_limited_days_is_kept_as_conflict(self):
        cov = {"ch1|kitchen": {"status": "confirmed", "ids": ["cver:1@1"]}}
        a = assess(change={**CHANGE, "sensing_days": {"d12": "device_failure"}, "departure_days": ["d13"]},
                   placements={"p1": "independently_verified"}, pv={"p1": "pver:1@1"}, coverage=cov)
        p = fam(a, "H5")["proposition"]["presence"]
        self.assertEqual((p["status"], p["reason"], p["conflict"]), ("unresolved", "conflicting_evidence", True))
        g = next(g for g in a["gaps"] if g["gap_id"] == "H5:relationship")
        self.assertEqual(g["departure_days"], ["d13"])

    def test_hyp05_health_needs_authorised_verified_functional_observation(self):
        a = assess()
        self.assertEqual(state(a, "H1", "presence"), "unresolved")
        caregiver = fact("f1", "functional_observation", by="cg-1")          # no grant for the operation
        a = assess([caregiver])
        self.assertEqual(state(a, "H1", "presence"), "unresolved")
        self.assertIn("reporter_not_authorised", str(a["contributions"]))
        # A role title is not authority: a "clinician" without the grant operation does not count.
        titled = fact("f0", "functional_observation", by="cg-2", role="clinician", state="independently_verified")
        self.assertEqual(state(assess([titled]), "H1", "presence"), "unresolved")
        # Authorised but not independently verified: an unverified contribution with an addressable gap.
        unverified = fact("f2", "functional_observation", by="clin-1", role="clinician")
        a = assess([unverified])
        self.assertEqual(state(a, "H1", "presence"), "unresolved")
        c = [c for c in a["contributions"] if c["evidence_id"] == "ctx:f2@1"]
        self.assertEqual([(x["role"], x["reason"]) for x in c],
                         [("unverified", "functional_observation_not_independently_verified")])
        g = next(g for g in a["gaps"] if g["gap_id"] == "H1:presence")
        self.assertEqual((g["kind"], g["addressable"], g["unverified"]), ("unverified_context", True, ["ctx:f2@1"]))
        ok = fact("f3", "functional_observation", by="clin-1", role="clinician", state="independently_verified")
        a = assess([ok])
        self.assertEqual(state(a, "H1", "presence"), "independently_verified")
        self.assertEqual(state(a, "H1", "relationship"), "unresolved")     # not an explanation of the change
        # The grant operation, not the role, is what counts.
        cg = fact("f4", "functional_observation", by="clin-1", role="caregiver", state="independently_verified")
        self.assertEqual(state(assess([cg]), "H1", "presence"), "independently_verified")
        # A verified finding of no functional change contradicts the factor, within its scope.
        no = fact("f5", "functional_observation", "absent", by="clin-1", state="independently_verified")
        self.assertEqual(state(assess([no]), "H1", "presence"), "contradicted")

    def test_hyp06_conflict_is_kept_not_averaged(self):
        a = assess([fact("r1", "routine_change", by="cg-1"), fact("r2", "routine_change", "absent", by="cg-2")])
        p = fam(a, "H2")["proposition"]["presence"]
        self.assertEqual((p["status"], p["reason"], p["conflict"]), ("unresolved", "conflicting_evidence", True))
        self.assertEqual((p["supporting"], p["contradicting"]), (["ctx:r1@1"], ["ctx:r2@1"]))
        g = next(g for g in a["gaps"] if g["gap_id"] == "H2:presence")
        self.assertEqual(g["kind"], "conflicting_evidence")

    def test_absent_factor_contradicts_both_parts(self):
        a = assess([fact("r", "routine_change", "absent")])
        self.assertEqual(state(a, "H2", "presence"), "contradicted")
        self.assertEqual(state(a, "H2", "relationship"), "contradicted")

    def test_verified_unoccupied_makes_health_and_routine_not_applicable(self):
        a = assess([fact("u", "household_unoccupied", "true", state="independently_verified", frm=9, to=17)])
        self.assertEqual([f["applicability"] for f in a["families"][:2]], ["not_applicable"] * 2)
        self.assertNotIn("proposition", fam(a, "H1"))
        self.assertEqual(state(a, "H6", "presence"), "unresolved")

    def test_out_of_interval_and_unauthorised_context_is_excluded_or_unverified(self):
        a = assess([fact("old", "routine_change", frm=1, to=3), fact("x", "routine_change", by="nobody")])
        self.assertEqual(state(a, "H2", "presence"), "unresolved")
        roles = {c["evidence_id"]: c["role"] for c in a["contributions"]}
        self.assertEqual(roles, {"ctx:old@1": "excluded", "ctx:x@1": "unverified"})
        g = next(g for g in a["gaps"] if g["gap_id"] == "H2:presence")
        self.assertEqual(g["kind"], "unverified_context")

    def test_reports_with_no_recorded_reporter_never_count(self):
        a = assess([fact("r", "routine_change", by=None)])
        self.assertEqual(state(a, "H2", "presence"), "unresolved")

    def test_input_order_does_not_change_the_result(self):
        fs = [fact("r1", "routine_change"), fact("v", "visitor_present", by="cg-2"), fact("e", "environment_change")]
        self.assertEqual(assess(fs), assess(list(reversed(fs))))

    def test_other_household_context_does_not_change_the_result(self):
        other = fact("o", "routine_change", scope="household:synthetic:home-b")
        self.assertEqual(state(assess([other]), "H2", "presence"), "unresolved")


class Independence(unittest.TestCase):
    def test_hyp07_metrics_from_the_same_raw_records_are_shared_evidence(self):
        pair = {"a": "f1", "b": "f2", "lineage_complete": True, "shared_evidence": ["obs:1@1"]}
        self.assertEqual(I.interpret(pair), "known_shared_evidence")
        g = I.groups(["f1", "f2", "f3"], [{**pair, "category": I.interpret(pair)},
                                         {"a": "f1", "b": "f3", "category": "known_shared_evidence"},
                                         {"a": "f2", "b": "f3", "category": "known_shared_evidence"}])
        self.assertEqual((g["known_distinct_groups"], g["independence_claimed"]), (1, False))

    def test_hyp08_shared_channel_or_reporter_is_a_shared_source(self):
        self.assertEqual(I.interpret({"a": "x", "b": "y", "lineage_complete": True,
                                      "shared_direct_channels": ["ch:1"]}), "known_shared_source")
        pairs = I.reporter_pairs([fact("r1", "routine_change"), fact("v", "visitor_present")])
        self.assertEqual(pairs[0]["category"], "known_shared_source")

    def test_hyp09_incomplete_lineage_or_missing_reporter_is_unknown(self):
        self.assertEqual(I.interpret({"a": "x", "b": "y", "lineage_complete": False}), "independence_unknown")
        pairs = I.reporter_pairs([fact("r1", "routine_change", by=None), fact("v", "visitor_present", by="cg-2")])
        self.assertEqual(pairs[0]["category"], "independence_unknown")
        g = I.groups(["a", "b"], [{"a": "a", "b": "b", "category": "independence_unknown"}])
        self.assertEqual(g["known_distinct_groups"], 1)

    def test_no_known_overlap_is_not_independence(self):
        pair = {"a": "x", "b": "y", "lineage_complete": True, "independent_direct_sources": True}
        self.assertEqual(I.interpret(pair), "no_known_overlap")
        g = I.groups(["x", "y"], [{**pair, "category": "no_known_overlap"}])
        self.assertEqual((g["known_distinct_groups"], g["independence_claimed"]), (2, False))

    def test_scoped_independence_verification_only_upgrades_no_known_overlap(self):
        fs = [fact("r1", "routine_change", by="cg-1"), fact("v", "visitor_present", by="cg-2"),
              fact("r2", "routine_change", by="cg-1"), fact("x", "visitor_present", by=None)]
        calls = []

        def verify(a, b, at):
            calls.append((a, b))
            return "iver:1@1"
        pairs = {(p["a"], p["b"]): p for p in I.reporter_pairs(fs, verify)}
        self.assertEqual(pairs[("ctx:r1@1", "ctx:v@1")]["category"], "verified_independent")
        self.assertEqual(pairs[("ctx:r1@1", "ctx:v@1")]["verification_id"], "iver:1@1")
        self.assertEqual(pairs[("ctx:r1@1", "ctx:r2@1")]["category"], "known_shared_source")   # never overridden
        self.assertEqual(pairs[("ctx:r1@1", "ctx:x@1")]["category"], "independence_unknown")   # never overridden
        self.assertTrue(all(set(c) == {"cg-1", "cg-2"} for c in calls))
        two = [fs[0], fs[1]]
        g = I.groups([f["id"] for f in two], I.reporter_pairs(two, verify))
        self.assertEqual((g["known_distinct_groups"], g["independence_claimed"]), (2, True))
        g = I.groups([f["id"] for f in two], I.reporter_pairs(two))
        self.assertEqual((g["known_distinct_groups"], g["independence_claimed"]), (2, False))

    def test_unexamined_pairs_are_not_separate(self):
        g = I.groups(["x", "y", "z"], [{"a": "x", "b": "y", "category": "no_known_overlap"}])
        self.assertEqual(g["known_distinct_groups"], 1)

    def test_duplicating_a_source_adds_no_distinct_group(self):
        base = [fact("r1", "routine_change", by="cg-1"), fact("v", "visitor_present", by="cg-2")]
        dup = base + [fact("r2", "routine_change", by="cg-1")]
        n = [I.groups([f["id"] for f in fs], I.reporter_pairs(fs))["known_distinct_groups"] for fs in (base, dup)]
        self.assertEqual(n, [2, 2])

    def test_hyp10_anything_downstream_of_a_hypothesis_is_circular(self):
        out = I.circular({"ctx:r@1": ["ContextFact"], "dv:1@2": ["DecisionVersion", "ChangeRecord"],
                          "hyp:1@1": ["HypothesisAssessment"], "rec:1@1": ["EvidenceRecommendation"]})
        self.assertEqual([o["id"] for o in out], ["dv:1@2", "hyp:1@1", "rec:1@1"])


def nbe(a, *, grants=GRANTS, facts=(), urgent=(), unavailable=frozenset()):
    fmap = {f["id"]: f for f in facts}
    c = N.candidates(a, grants=grants, scope_id=H, now=NOW, facts=fmap, urgent_cases=list(urgent),
                     unavailable=unavailable)
    return N.select(c)


def kinds(rows):
    return sorted({(r["kind"], r.get("actor")) for r in rows})


class NextBestEvidence(unittest.TestCase):
    def test_nbe01_discriminating_candidates_with_exposed_rationale(self):
        out = nbe(assess())
        self.assertEqual(out["status"], "recommend")
        rec = kinds(out["recommended"])
        self.assertIn(("verify_device_coverage", "tech-1"), rec)
        self.assertIn(("clarify_routine_change", "cg-1"), rec)
        c = next(c for c in out["candidates"] if c["kind"] == "clarify_routine_change" and c["actor"] == "cg-1")
        self.assertEqual(c["tests"], [["H2", "presence"], ["H2", "relationship"]])
        self.assertEqual(c["establishes"], "tests_relationship")
        self.assertTrue(c["outcomes"]["contradict"])
        self.assertTrue(c["cannot_establish"])
        self.assertTrue(out["tied"])
        self.assertEqual(out["operational_order"]["basis"], "operational_tiebreak_not_scientific")

    def test_high_burden_observation_waits_behind_lower_burden_candidates(self):
        out = nbe(assess())
        d = [d["reason"] for d in out["deferred"] if d["kind"] == "authorised_functional_observation"]
        self.assertEqual(d, ["proportionality_lower_burden_candidates_first"])
        only = [g for g in GRANTS if g["actor_id"] == "clin-1"]
        out = nbe(assess(), grants=only)
        self.assertEqual(kinds(out["recommended"]), [("authorised_functional_observation", "clin-1")])

    def test_coverage_dominates_placement_check_on_discrimination(self):
        out = nbe(assess())
        d = next(d for d in out["deferred"] if d["kind"] == "verify_device_placement")
        self.assertEqual((d["by"]["kind"], d["on"][0]), ("verify_device_coverage", "discrimination"))

    def test_nbe02_unauthorised_candidate_is_informational_only(self):
        grants = [g for g in GRANTS if g["actor_id"] != "clin-1"]
        out = nbe(assess(), grants=grants)
        self.assertNotIn("authorised_functional_observation", [r["kind"] for r in out["recommended"]])
        elig = [x["eligibility"] for x in out["excluded"] if x["kind"] == "authorised_functional_observation"]
        self.assertEqual(elig, ["requires_authorization"])

    def test_revoked_or_future_grant_gives_no_executable_actor(self):
        grants = [grant("tech-1", ["verify_coverage"], state="revoked"), grant("cg-1", ["report_context"], frm=20)]
        out = nbe(assess(), grants=grants)
        self.assertEqual(out["recommended"], [])
        self.assertEqual(out["status"], "abstain")

    def test_nbe03_more_ambient_data_is_never_recommended(self):
        out = nbe(assess())
        x = [(x["eligibility"], x["reason"]) for x in out["excluded"] if x["kind"] == "additional_ambient_observation"]
        self.assertEqual(x, [("unsupported_or_prohibited", "unsupported_by_modality")])
        self.assertNotIn("additional_ambient_observation", [r["kind"] for r in out["recommended"]])

    def test_nbe04_asking_the_same_reporter_again_is_not_a_new_source(self):
        f = fact("r", "routine_change", by="cg-1")
        out = nbe(assess([f]), facts=[f])
        c = {(c["kind"], c["actor"]): c for c in out["candidates"] if c["kind"] == "clarify_routine_change"}
        self.assertEqual((c[("clarify_routine_change", "cg-1")]["new_source"],
                          c[("clarify_routine_change", "cg-2")]["new_source"]), (False, True))
        self.assertIn(("clarify_routine_change", "cg-2"), kinds(out["recommended"]))
        d = next(d for d in out["deferred"] if (d["kind"], d["actor"]) == ("clarify_routine_change", "cg-1"))
        self.assertIn("source_novelty", d["on"])

    def test_nbe05_higher_privacy_burden_never_wins_alone(self):
        a = assess()
        cands = N.candidates(a, grants=GRANTS, scope_id=H, now=NOW, facts={}, urgent_cases=[])
        rt = next(c for c in cands if c["kind"] == "clarify_routine_change" and c["actor"] == "cg-1")
        lighter = {**rt, "actor": "cg-8", "privacy": "low"}
        heavier = {**rt, "actor": "cg-9", "privacy": "medium"}   # same information, more intrusion
        out = N.select(cands + [lighter, heavier])
        self.assertNotIn(("clarify_routine_change", "cg-9"), kinds(out["recommended"]))
        d = next(d for d in out["deferred"] if d["actor"] == "cg-9")
        self.assertEqual((d["reason"], d["by"]["actor"], d["on"]), ("dominated", "cg-8", ["privacy"]))

    def test_nbe06_urgent_obligation_comes_first_and_routine_is_deferred(self):
        out = nbe(assess(), urgent=[{"case_key": "ep:URGENT_VERIFY#1", "case_scope": ["bathroom"]}])
        self.assertEqual(out["status"], "urgent_obligation_first")
        self.assertEqual(kinds(out["recommended"]), [("urgent_verification", "clin-1")])
        self.assertTrue(all(d["reason"] in ("deferred_behind_urgent_obligation", "dominated",
                                            "proportionality_lower_burden_candidates_first")
                            for d in out["deferred"]))
        self.assertIn("deferred_behind_urgent_obligation", [d["reason"] for d in out["deferred"]])

    def test_urgent_obligation_stays_first_without_an_authorised_verifier(self):
        grants = [g for g in GRANTS if g["actor_id"] != "clin-1"]
        out = nbe(assess(), grants=grants, urgent=[{"case_key": "k"}])
        self.assertEqual(out["status"], "urgent_obligation_first")
        c = next(c for c in out["candidates"] if c["kind"] == "urgent_verification")
        self.assertEqual(c["eligibility"], "requires_authorization")

    def test_nbe07_abstain_when_nothing_useful_is_authorised(self):
        out = nbe(assess(), grants=[])
        self.assertEqual((out["status"], out["abstain_reason"]), ("abstain", "no_useful_authorized_evidence_available"))
        self.assertIn("no_actor_holds:report_context", out["abstain_detail"])
        out = nbe(assess(change={**CHANGE, "status": "no_sustained_change"}))
        self.assertEqual(out["status"], "abstain")

    def test_already_verified_part_is_not_asked_again(self):
        ok = fact("f3", "functional_observation", by="clin-1", role="clinician", state="independently_verified")
        out = nbe(assess([ok]))
        x = next(x for x in out["excluded"] if x["kind"] == "authorised_functional_observation")
        self.assertEqual(x["reason"], "already_verified")

    def test_unavailable_kind_is_not_executable(self):
        out = nbe(assess(), unavailable=frozenset({"verify_device_coverage"}))
        x = next(x for x in out["excluded"] if x["kind"] == "verify_device_coverage")
        self.assertEqual(x["eligibility"], "requires_external_availability")
        self.assertIn(("verify_device_placement", "tech-1"), kinds(out["recommended"]))

    def test_unverified_report_creates_a_provenance_candidate(self):
        f = fact("x", "routine_change", by="nobody")
        out = nbe(assess([f]), facts=[f])
        c = next(c for c in out["candidates"] if c["kind"] == "clarify_report_provenance" and c["actor"] == "cg-1")
        self.assertEqual(c["tests"], [["H2", "presence"]])

    def test_selection_is_deterministic_under_reordering(self):
        a = assess()
        cands = N.candidates(a, grants=GRANTS, scope_id=H, now=NOW, facts={}, urgent_cases=[])
        self.assertEqual(N.select(cands)["recommended"], N.select(list(reversed(cands)))["recommended"])

    def test_a_recommendation_is_not_evidence(self):
        a = assess()
        out = nbe(a)
        self.assertEqual(assess(), a)
        self.assertNotIn("evidence_id", str(out["recommended"]))



def cver(key, finding="coverage_confirmed", *, frm=10, to=16, at=16.5, by="tech-1", method="on_site_walk_test",
         ch="ch1", space="kitchen", state="active", version=1):
    return {"id": f"cver:{key}@{version}", "logical_id": f"cver:{key}", "version": version, "scope_id": H,
            "channel_id": ch, "spatial_scope": space, "finding": finding, "method": method, "verifier_id": by,
            "valid_from_utc": day(frm), "valid_to_utc": day(to), "available_at_utc": day(at), "state": state}


class CoverageAndIndependenceAuthority(unittest.TestCase):
    def status(self, vers, *, known=NOW, grants=GRANTS):
        from unspoken.care import authority as A
        return A.coverage_status("ch1", "kitchen", START, END, vers, grants, known_at=known)

    def test_confirmed_only_when_authorised_and_covering_the_whole_interval(self):
        self.assertEqual(self.status([cver("a")])[:2], ("confirmed", ["cver:a@1"]))
        self.assertEqual(self.status([cver("a", to=14)])[2], "confirmation_does_not_cover_interval")
        self.assertEqual(self.status([cver("a", to=13), cver("b", frm=13)])[0], "confirmed")     # contiguous pieces
        self.assertEqual(self.status([cver("a", to=12), cver("b", frm=13)])[0], "unverified")    # a gap
        self.assertEqual(self.status([cver("a", by="cg-1")])[2], "verifier_not_authorised:operation_not_granted")
        self.assertEqual(self.status([cver("a", method="synthetic_fixture_assumption")])[0], "fixture_assumption")
        self.assertEqual(self.status([cver("a", ch="ch2")])[0], "unverified")                   # another channel
        self.assertEqual(self.status([cver("a", space="hall")])[0], "unverified")               # another space

    def test_impairment_outranks_confirmation_and_later_knowledge_does_not_leak(self):
        self.assertEqual(self.status([cver("a"), cver("b", "coverage_impaired", frm=12, to=13)])[:2],
                         ("impaired", ["cver:b@1"]))
        self.assertEqual(self.status([cver("a", at=18)])[0], "unverified")                      # known later
        revoked = cver("a", state="revoked", at=16.8, version=2)
        self.assertEqual(self.status([cver("a"), revoked])[0], "unverified")
        self.assertEqual(self.status([cver("a"), revoked], known=day(16.6))[0], "confirmed")   # as known then

    def test_independence_verification_is_scoped_authorised_and_not_a_fixture(self):
        from unspoken.care import authority as A
        g = GRANTS + [grant("aud-1", ["verify_independence"])]
        v = {"id": "iver:1@1", "logical_id": "iver:1", "version": 1, "scope_id": H, "source_kind": "reporter",
             "source_a": "cg-1", "source_b": "cg-2", "method": "documented_separate_provenance",
             "verifier_id": "aud-1", "valid_from_utc": day(0), "valid_to_utc": None,
             "available_at_utc": day(5), "state": "active"}
        ok = dict(scope_id=H, known_at=NOW)
        self.assertEqual(A.independence_verification("reporter", "cg-2", "cg-1", day(16), [v], g, **ok), "iver:1@1")
        self.assertIsNone(A.independence_verification("channel", "cg-1", "cg-2", day(16), [v], g, **ok))
        self.assertIsNone(A.independence_verification("reporter", "cg-1", "cg-3", day(16), [v], g, **ok))
        self.assertIsNone(A.independence_verification("reporter", "cg-1", "cg-2", day(16), [v], GRANTS, **ok))
        self.assertIsNone(A.independence_verification("reporter", "cg-1", "cg-2", day(16), [v], g,
                                                      scope_id="household:synthetic:home-b", known_at=NOW))
        self.assertIsNone(A.independence_verification("reporter", "cg-1", "cg-2", day(16), [v], g,
                                                      scope_id=H, known_at=day(4)))
        fx = {**v, "method": "synthetic_fixture_assumption"}
        self.assertIsNone(A.independence_verification("reporter", "cg-1", "cg-2", day(16), [fx], g, **ok))


class EvidenceRequestLifecycle(unittest.TestCase):
    G = GRANTS + [grant("cg-1b", ["request_evidence"]), grant("tech-1b", ["respond_evidence_request"])]
    REC = {"id": "rec:1@2", "scope_id": H, "change_key": "chg", "cutoff_utc": day(16),
           "candidates": [{"kind": "verify_device_coverage", "eligibility": "executable_now"},
                          {"kind": "additional_ambient_observation", "eligibility": "unsupported_or_prohibited"}]}

    def ev(self, event, actor="cg-1b", **kw):
        return {"id": f"ev:{event}@1", "scope_id": H, "event": event, "actor_id": actor, "occurred_at_utc": day(17),
                "available_at_utc": day(17), "change_key": "chg", "candidate_kind": "verify_device_coverage",
                "evidence_ids": [], **kw}

    def judge(self, ev, prev=None, rec=REC, evidence=None):
        from unspoken.hypothesis import requests as Q
        return Q.judge(ev, prev, self.G, recommendation=rec, evidence=evidence or {})

    def test_request_needs_authority_and_an_executable_candidate_of_that_recommendation(self):
        self.assertEqual(self.judge(self.ev("request")), ("REQUESTED", None))
        self.assertEqual(self.judge(self.ev("request", actor="tech-1b"))[1],
                         "actor_not_authorised:operation_not_granted")
        self.assertEqual(self.judge(self.ev("request", actor="system"))[1],
                         "actor_not_authorised:system_cannot_authorise_itself")
        self.assertEqual(self.judge(self.ev("request", candidate_kind="additional_ambient_observation"))[1],
                         "candidate_not_executable_in_recommendation")
        self.assertEqual(self.judge(self.ev("request"), rec={**self.REC, "scope_id": "household:x:y"})[1],
                         "recommendation_other_household")
        self.assertEqual(self.judge(self.ev("request"), rec={**self.REC, "cutoff_utc": day(18)})[1],
                         "recommendation_not_known_when_requested")
        self.assertEqual(self.judge(self.ev("request"), rec=None)[1], "recommendation_not_found")

    def test_transitions_and_fulfilment_with_exact_acquired_evidence(self):
        req = {"state": "REQUESTED"}
        self.assertEqual(self.judge(self.ev("request"), prev=req)[1], "request_already_exists")
        self.assertEqual(self.judge(self.ev("fulfil", actor="tech-1b", evidence_ids=["cver:a@1"]), prev=req)[1],
                         "transition_not_allowed:REQUESTED->fulfil")
        self.assertEqual(self.judge(self.ev("accept", actor="tech-1b"), prev=req), ("ACCEPTED", None))
        acc = {"state": "ACCEPTED"}
        good = {"cver:a@1": {"label": "CoverageVerification", "scope_id": H, "available_at_utc": day(16.9)}}
        f = self.ev("fulfil", actor="tech-1b", evidence_ids=["cver:a@1"])
        self.assertEqual(self.judge(f, prev=acc, evidence=good), ("FULFILLED", None))
        self.assertEqual(self.judge(f, prev=acc, evidence={})[1], "evidence_not_found")
        late = {"cver:a@1": {**good["cver:a@1"], "available_at_utc": day(18)}}
        self.assertEqual(self.judge(f, prev=acc, evidence=late)[1], "evidence_not_available_when_fulfilled")
        other = {"cver:a@1": {**good["cver:a@1"], "scope_id": "household:x:y"}}
        self.assertEqual(self.judge(f, prev=acc, evidence=other)[1], "evidence_other_household")
        for lbl in ("Hypothesis", "EvidenceRecommendation", "EvidenceRequest", "DecisionVersion"):
            bad = {"cver:a@1": {**good["cver:a@1"], "label": lbl}}
            self.assertEqual(self.judge(f, prev=acc, evidence=bad)[1], "not_acquired_evidence", lbl)
        for st in ("FULFILLED", "DECLINED", "CANCELLED"):
            self.assertIsNotNone(self.judge(self.ev("cancel", reason="x"), prev={"state": st})[1], st)
        self.assertEqual(self.judge(self.ev("cancel", reason="x"), prev=acc), ("CANCELLED", None))
        self.assertEqual(self.judge(self.ev("decline", actor="tech-1b", reason="x"), prev=acc), ("DECLINED", None))
        self.assertEqual(self.judge(self.ev("accept", actor="tech-1b"), prev=None)[1], "no_request")


if __name__ == "__main__":
    unittest.main()
