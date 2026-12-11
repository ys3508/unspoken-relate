"""Build the Phase 7 synthetic judge artifact and the frontend contract examples by running the
real engines. Not a test module. Every value comes from the implementation; nothing is hand-written.

    python tests/v2/make_phase7_judge.py <out-dir>

<out-dir> must not exist. It receives:
  stores/household.rl, stores/household.journal   persistent native Relate store (synthetic only)
  stores/registry.rl, stores/registry.manifest.json  the synthetic scientific registry release
  scenarios/A..F.json                              demonstration scenarios (engine output)
  contracts/*.json                                 frontend contract examples (engine output)
  queries.json                                     executable Relate queries and their actual rows
  manifest.json                                    inputs, versions, content hashes, checksums
Deterministic: fixed clocks, synthetic fixtures. Store files are never committed (V2-04); the
manifest's content hashes let anyone check a regenerated store.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "src")]
import _care as C  # noqa: E402
import _hyp as H  # noqa: E402
import _mem as M  # noqa: E402
import _support as S  # noqa: E402
from test_science_engine import (ADOPTER, AMBIENT, DECLINE, REL, adoption,  # noqa: E402
                                 differences_apart_from_scientific_narrowing, registry)
from unspoken.audit import labels as LA  # noqa: E402
from unspoken.memory import episodes as EP  # noqa: E402
from unspoken.audit import selfaudit as SA  # noqa: E402
from unspoken.capability import planning as P  # noqa: E402
from unspoken.care import policy as CP  # noqa: E402
from unspoken.science import governance as G  # noqa: E402
from unspoken.science import reasoning as SR  # noqa: E402
from unspoken.science import registry as RG  # noqa: E402
from unspoken.science.store import RegistryStore  # noqa: E402
from unspoken.store import schema as SCH  # noqa: E402
from unspoken.trace.api import ReadAPI  # noqa: E402
from unspoken.whatif import branch as WB  # noqa: E402
from unspoken.whatif import engine as W  # noqa: E402

CONTRACT = "unspoken.phase7/0.1-provisional"
CLOCK = lambda: dt.datetime(2026, 3, 18, 12, 0, tzinfo=dt.timezone.utc)
CUT = dt.datetime(2026, 3, 17, tzinfo=dt.timezone.utc)
FIXTURES = ["fixtures/science/" + f for f in ("synthetic_matrix_v1.csv", "synthetic_matrix_final.csv",
                                             "synthetic_report.md", "synthetic_report_copy.md", "synthetic_spec.md")]


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Out:
    def __init__(self, root: pathlib.Path):
        self.root = root
        self.files = []

    def dump(self, rel: str, obj) -> None:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
        self.files.append(rel)


def envelope(kind: str, data, *, status="example_snapshot", note=""):
    """Every contract example says what it is: an example snapshot of a Python API result, a
    hypothetical result, or a refusal. No network service is implied."""
    return {"contract": CONTRACT, "kind": kind, "interface": "python_api", "status": status, "synthetic": True,
            **({"note": note} if note else {}), "data": data}


def reviewed_registry(path: pathlib.Path, *, amend=None, release_id: str | None = None) -> dict:
    """The synthetic registry (S8 rows re-keyed to S9) in a file store, with one reviewed S9
    template and one reviewed evidence candidate after SE-R11 is resolved; then released.
    `amend(store)` (Phase 8 scenarios) runs governed operations before the release; it and
    `release_id` default to nothing, so the judge registry is unchanged."""
    st = registry(path)
    G.grant_authority(st, release=REL, actor_id="reviewer-1", operations=["review_scientific_claim"],
                      effective_from="2026-01-01")
    item = next(i for i in st.nodes("ReconciliationItem") if i["item_key"] == "SE-R11")
    G.review(st, subject_id=item["id"], reviewer_id="reviewer-1", conclusion="resolved", eligible_uses=[],
             sections=["synthetic §3"], review_depth="SYNTHETIC_FIXTURE", limitations="synthetic", at="2026-06-01",
             release=REL)
    env = next(e for e in st.nodes("CandidateExplanation", {"scenario_key": "S9"}) if e["category"] == "ENVIRONMENTAL")
    evc = sorted(st.nodes("EvidenceCandidate", {"scenario_key": "S9"}), key=lambda n: n["id"])[0]
    for subject in (env["id"], evc["id"]):
        G.review(st, subject_id=subject, reviewer_id="reviewer-1", conclusion="approved_for_scope",
                 eligible_uses=["candidate_reasoning"], sections=["synthetic §1"], review_depth="SYNTHETIC_FIXTURE",
                 limitations="synthetic", at="2026-06-01", release=REL)
    if amend is not None:
        amend(st)
    man = st.release(release_id or REL, path.with_name("registry.manifest.json"))
    st.close()
    return man


def relevant_correction() -> dict:
    """R28: release A has the S9 measurement claim reviewed (fixture) for measurement-boundary use;
    release B is A plus a retraction of that claim. A separate in-memory household adopts A, then B.
    The engine output shows which requirement rationale the retraction revises, and what stays."""
    def release(retract):
        reg = registry()
        for actor, ops in (("reviewer-1", ["review_scientific_claim"]), ("editor-1", ["record_correction"])):
            G.grant_authority(reg, release=REL, actor_id=actor, operations=ops, effective_from="2026-01-01")
        for key in ("SE-R05", "SE-R11", "SE-R12"):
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
    (a, claim), (b, _) = release(False), release(True)
    w = H.world([ADOPTER])
    try:
        w.hyp.science = {a.content_hash(): a, b.content_hash(): b}
        ok(w, adoption(a.content_hash(), at="19:00"))
        first, rec1 = by_family(w), H.view(w)["recommendation"]
        ok(w, {**adoption(b.content_hash(), at="20:00"), "source_key": "sci-adopt-2"})
        second, rec2 = by_family(w), H.view(w)["recommendation"]
        refs = lambda h: [r["ref"] for r in h["requirements"].get("scientific_rationale", [])]
        return {"retracted_claim": claim, "release_A_hash": a.content_hash(), "release_B_hash": b.content_hash(),
                "H5_requirement_rationale_A": first["H5"]["requirements"]["scientific_rationale"],
                "H5_requirement_rationale_B": second["H5"]["requirements"]["scientific_rationale"],
                "removed_from_requirement": sorted(set(refs(first["H5"])) - set(refs(second["H5"]))),
                "boundaries_still_applied": second["H5"]["science_context"]["boundaries"],
                "review_basis_A": first["H5"]["science_context"]["review_basis"],
                "H5_versions": [first["H5"]["version"], second["H5"]["version"]],
                "personal_fields_changed": {f: SR.personal_states_unchanged(first[f], second[f]) for f in second},
                "requirements_other_than_rationale_unchanged": all(
                    {k: v for k, v in first[f]["requirements"].items() if k != "scientific_rationale"} ==
                    {k: v for k, v in second[f]["requirements"].items() if k != "scientific_rationale"} for f in second),
                "recommendation_selection_unchanged": all(rec1[k] == rec2[k] for k in
                                                          ("status", "recommended", "candidates", "selection"))}
    finally:
        w.close()
        a.close()
        b.close()


def suitability_example() -> dict:
    """R28: a deployment that adds two kinds relying on household sensing (synthetic validation).
    Before adoption both test their parts; after adoption the motion boundary narrows one and
    excludes the other. Built-in kinds are unchanged."""
    reg = registry()
    w = H.world([ADOPTER])
    try:
        h = reg.content_hash()
        w.hyp.science = {h: reg}
        w.hyp.nbe_contracts = {"synthetic_ambient_trend_review": AMBIENT, "synthetic_ambient_decline_screen": DECLINE}
        ok(w, adoption(h, state="retired"))
        before = H.view(w)["recommendation"]
        ok(w, {**adoption(h, at="20:00"), "source_key": "sci-adopt-2"})
        after = H.view(w)["recommendation"]
        pick = lambda r: [{k: c.get(k) for k in ("kind", "actor", "tests", "eligibility", "reason", "priority_class",
                                                 "scientific_narrowing", "eligibility_before_science")}
                          for c in r["candidates"] if c["kind"].startswith("synthetic_ambient")]
        return {"validation": "synthetic deployment kinds; no built-in kind relies on household sensing",
                "added_kinds_before_adoption": pick(before), "added_kinds_after_adoption": pick(after),
                "recommended_before": before["recommended"], "recommended_after": after["recommended"],
                "suitability": after["science_context"]["suitability"],
                "selection_changed_by_science": after["science_context"]["selection_changed_by_science"],
                "builtin_candidate_differences_apart_from_scientific_narrowing":
                    differences_apart_from_scientific_narrowing(
                        [c for c in before["candidates"] if not c["kind"].startswith("synthetic_ambient")],
                        [c for c in after["candidates"] if not c["kind"].startswith("synthetic_ambient")])}
    finally:
        w.close()
        reg.close()


def ok(w, *records):
    out = w.offer(*records)
    bad = [(o.outcome, o.reason) for o in out if o.outcome not in ("accepted", "corrected")]
    assert not bad, bad
    w.run()
    assert not [l for l in w.reviser.log if "failed" in l]


def by_family(w):
    return {h["family"]: h for h in H.view(w)["hypotheses"]}


def personal(view):
    return {f: {k: h.get(k) for k in ("presence_status", "presence_reason", "relationship_status",
                                      "relationship_reason", "conflict")} for f, h in view.items()}


def whatif(w, g, kind, **params):
    e = w.env
    return W.what_if(e.store, e.journal, e.gw, g, H.A, WB.Operation(kind, params), science=w.hyp.science)


def main() -> int:
    out_dir = pathlib.Path(sys.argv[1]).resolve()
    if out_dir.exists():
        print(f"refusing to write into an existing path: {out_dir}", file=sys.stderr)
        return 2
    (out_dir / "stores").mkdir(parents=True)
    o = Out(out_dir)

    # -- the scientific registry release (file Relate), reopened read-only by its manifest
    reg_path = out_dir / "stores" / "registry.rl"
    man = reviewed_registry(reg_path)
    reg = RegistryStore.open_release(reg_path, reg_path.with_name("registry.manifest.json"))
    h = man["registry_hash"]

    # -- the judge household (persistent native Relate): kitchen change, care, grants, adopter
    w = H.world(list(H.PHASE6_GRANTS) + [ADOPTER], in_memory=False, tmp=out_dir / "stores", name="household")
    w.hyp.science = {h: reg}
    g = w.read
    cg = w.caregiver(H.A)
    api = ReadAPI(w.env.store, w.obs, w.memory, w.env.journal, clock=CLOCK, care=w.care, hypothesis=w.hyp)

    # ---------------------------------------------------------------- Scenario A
    # Same visible signal (identical kitchen observations), different verified coverage.
    base_view = by_family(w)
    a_imp = whatif(w, cg, "coverage_variation", records=[H.coverage_ver("wi-imp", "coverage_impaired", frm=12, to=17)])
    a_ok = whatif(w, cg, "coverage_variation", records=[H.coverage_ver("wi-ok", "coverage_confirmed", frm=12, to=17)])
    o.dump("scenarios/A_same_signal_different_knowledge.json", {
        "scenario": "A", "question": "the same drop in kitchen detections, under three coverage conditions",
        "actual_unverified_coverage": {"H5": base_view["H5"], "personal_states": personal(base_view)},
        "hypothetical_coverage_impaired": a_imp, "hypothetical_coverage_confirmed": a_ok})

    # Request-outcome simulation, while verify_device_coverage is still executable (before C acts on it).
    rec_e = H.view(w)["recommendation"]
    e_req = whatif(w, cg, "request_outcome", records=[
        H.evreq("we1", "wrq", "request", "carer-3", recommendation_id=[rec_e["id"]],
                candidate_kind="verify_device_coverage", change_key=H.view(w)["change_key"], family="H5", at="21:00"),
        H.evreq("we2", "wrq", "accept", "inst-2", at="21:10"),
        H.coverage_ver("wcv", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="21:20"),
        H.evreq("we3", "wrq", "fulfil", "inst-2", at="21:30", evidence_ids=[H.ID + "coverage_verification:wcv@1"])])
    # ---------------------------------------------------------------- Scenario C
    rec = H.view(w)["recommendation"]
    hyp_before = {f: x["version"] for f, x in by_family(w).items()}
    ck = H.view(w)["change_key"]
    ok(w, H.evreq("e1", "rq-1", "request", "carer-3", recommendation_id=[rec["id"]],
                  candidate_kind="verify_device_coverage", change_key=ck, family="H5"))
    ok(w, H.evreq("e2", "rq-1", "accept", "inst-2", at="18:10"))
    ok(w, H.coverage_ver("cv1", "coverage_impaired", verifier="inst-2", frm=13, to=14, hhmm="18:20"))
    cv = H.ID + "coverage_verification:cv1@1"
    ok(w, H.evreq("e3", "rq-1", "fulfil", "inst-2", at="18:30", evidence_ids=[cv]))
    after = by_family(w)
    reqs = w.hyp.evidence_requests(g, ck, H.A)
    o.dump("scenarios/C_active_evidence_acquisition.json", {
        "scenario": "C", "recommendation_acted_on": rec, "evidence_request": reqs[0],
        "revised_families": sorted(f for f in after if after[f]["version"] != hyp_before[f]),
        "unchanged_families": sorted(f for f in after if after[f]["version"] == hyp_before[f]),
        "H5_after": after["H5"], "recommendation_after": H.view(w)["recommendation"]})
    o.dump("contracts/evidence_request_lifecycle.json", envelope("evidence_request", reqs[0]))

    # ---------------------------------------------------------------- Scenario D
    before_d = by_family(w)
    rec_before_d = H.view(w)["recommendation"]
    h5_old = before_d["H5"]["id"]
    rc_old = api.receipt(g, h5_old, H.A)
    ok(w, adoption(h, at="19:00"))
    after_d = by_family(w)
    rec_d = H.view(w)["recommendation"]
    rc_new = api.receipt(g, after_d["H5"]["id"], H.A)
    o.dump("scenarios/D_scientific_inference_boundary.json", {
        "scenario": "D", "registry_release": man,
        "personal_states_before": personal(before_d), "personal_states_after": personal(after_d),
        "personal_fields_changed": {f: SR.personal_states_unchanged(before_d[f], after_d[f]) for f in after_d},
        "H5_requirements_before": before_d["H5"]["requirements"], "H5_requirements_after": after_d["H5"]["requirements"],
        "H4_candidate_propositions": after_d["H4"]["science_context"]["candidate_propositions"],
        "recommendation_selection_unchanged": all(rec_d[k] == rec_before_d[k] for k in
                                                  ("status", "recommended", "selection")),
        "candidate_differences_apart_from_scientific_narrowing": differences_apart_from_scientific_narrowing(
            rec_before_d["candidates"], rec_d["candidates"]),
        "candidates_narrowed_by_science": [{"kind": c["kind"], "tests": c["tests"],
                                            "scientific_narrowing": c["scientific_narrowing"]}
                                           for c in rec_d["candidates"] if "scientific_narrowing" in c],
        "recommendation_science": rec_d["science_context"],
        "receipt_before_adoption_pinned": {"receipt_id": rc_old["data"]["receipt_id"],
                                           "receipt_id_after_adoption": api.receipt(g, h5_old, H.A)["data"]["receipt_id"],
                                           "has_scientific_context": "scientific_context" in rc_old["data"]},
        "receipt_after": rc_new, "relevant_correction": relevant_correction(),
        "scientific_suitability": suitability_example()})
    o.dump("contracts/science_hypothesis.json", envelope("hypothesis", after_d["H5"]))
    o.dump("contracts/science_candidate_propositions.json", envelope("hypothesis", after_d["H4"]))
    o.dump("contracts/science_nbe_recommendation.json", envelope("evidence_recommendation", rec_d))
    o.dump("contracts/science_trace_receipt.json", envelope("receipt", rc_new))
    o.dump("contracts/trace_receipt_historical_pinned.json", envelope("receipt", api.receipt(g, h5_old, H.A)))
    # registry browsing, provenance, applicability, boundaries, revision impact
    claim = sorted(reg.nodes("ScientificClaim", {"scenario_key": "S9"}), key=lambda n: n["id"])[0]
    o.dump("contracts/registry_claims_S9.json", envelope("registry_claims", RG.claims(reg, "S9")))
    o.dump("contracts/registry_boundaries_motion.json", envelope("registry_boundaries",
                                                                 RG.get_boundaries(reg, modality="motion_pir")))
    o.dump("contracts/registry_candidate_explanations_S9.json",
           envelope("registry_candidate_explanations", RG.get_candidate_explanations(reg, "S9", include_unreviewed=True)))
    o.dump("contracts/registry_evidence_candidates_S9.json",
           envelope("registry_evidence_candidates", RG.get_evidence_candidates(reg, "S9", include_unreviewed=True)))
    o.dump("contracts/registry_explain_claim.json", envelope("registry_provenance",
                                                             RG.explain_scientific_context(reg, claim["id"])))
    o.dump("contracts/registry_applicability.json", envelope("applicability", [
        {"scenario": s_, "modalities": ["motion_pir"], "property": "presence",
         "result": SR.scenario_applicability(reg, s_, modalities={"motion_pir"}, prop="presence")}
        for s_ in ("S1", "S2", "S4", "S9")]))
    o.dump("contracts/inference_check.json", envelope("inference_check", [
        SR.inference_check(reg, modalities={"motion_pir"}, prop="activity", promotion=p_)
        for p_ in ("diagnosis", "baseline_replacement", "routine_change")]))

    # ---------------------------------------------------------------- Scenario E
    n = sum(1 for _ in w.env.journal.entries())
    e_rm = whatif(w, cg, "source_ablation", channel_key=C.help_channel()[0]["source_key"])
    e_add = whatif(w, cg, "additive", records=[M.det("kitchen-pir", "home-a", 16, 50, "21:30")])
    e_sub = whatif(w, cg, "substitution", key=["coverage_verification", "cv1"], fields={"finding": "coverage_confirmed"})
    e_hist = whatif(w, cg, "horizon_replay", seq=n // 2)
    e_ref = whatif(w, w.caregiver(M.B, actor="carer-b"), "baseline")
    e_scoped = whatif(w, cg, "scoped_removal", keys=[["observation", f"kitchen-pir-14-{i:02d}"] for i in range(2)])
    e_mod = whatif(w, cg, "modality_ablation", modality="synthetic_help_signal")
    e_ctx = whatif(w, cg, "context_variation", records=[H.fact("wi-r1", "routine_change", by="carer-1")])
    o.dump("scenarios/E_general_whatif.json", {"scenario": "E", "removal": e_rm, "addition": e_add,
                                               "substitution": e_sub, "historical_replay": e_hist,
                                               "refused_out_of_scope": e_ref, "scoped_removal": e_scoped,
                                               "modality_ablation": e_mod, "context_variation": e_ctx,
                                               "request_outcome": e_req})
    for fam, rep in (("additive", e_add), ("scoped_removal", e_scoped), ("source_ablation", e_rm),
                     ("modality_ablation", e_mod), ("context_variation", e_ctx), ("request_outcome", e_req)):
        o.dump(f"contracts/whatif_{fam}.json", envelope("whatif_report", rep, status="hypothetical_result"))
    o.dump("contracts/whatif_coverage_variation.json",
           envelope("whatif_report", a_imp, status="hypothetical_result"))
    o.dump("contracts/whatif_substitution.json", envelope("whatif_report", e_sub, status="hypothetical_result"))
    o.dump("contracts/whatif_historical_replay.json", envelope("whatif_report", e_hist, status="hypothetical_result"))
    o.dump("contracts/whatif_refused.json", envelope("whatif_report", e_ref, status="refusal"))
    o.dump("contracts/whatif_invalid_operation.json", envelope("whatif_report", whatif(
        w, cg, "context_variation", records=[M.det("kitchen-pir", "home-a", 16, 51, "21:31")]), status="refusal"))

    # ---------------------------------------------------------------- Scenario F
    audit = SA.self_audit(w.env.store, g, H.A, cutoff=dt.datetime(2026, 3, 18, tzinfo=dt.timezone.utc), registry=reg)
    q = audit["sensing_questions"] + [{"id": "bedroom:presence", "needs_property": "presence",
                                       "needs_space": "bedroom", "addressable": True, "from_gap": "no_channel"}]
    cands = [{"id": "bedroom-pir", "modality": "motion", "property": "presence", "spaces": ["bedroom"],
              "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "low"},
             {"id": "bedroom-radar", "modality": "radar", "property": "presence", "spaces": ["bedroom"],
              "feasibility": "medium", "privacy_intrusion": "medium", "cost_band": "high"},
             {"id": "kitchen-pir-2", "modality": "motion", "property": "presence", "spaces": ["kitchen"],
              "feasibility": "high", "privacy_intrusion": "medium", "cost_band": "unknown"}]
    plan = P.plan(cands, q, evidence_quality={"motion": "limited", "radar": "candidate_unreviewed"})
    cap = whatif(w, cg, "capability", records=P.capability_records(cands[0], release=M.REL, home="home-a",
                                                                    valid_from=M.ts(17, "20:00"),
                                                                    cover_from=M.ts(17, "20:00"), cover_to=M.ts(18)))
    o.dump("scenarios/F_sensor_capability_planning.json", {"scenario": "F", "self_audit": audit,
                                                           "questions": q, "plan": plan, "capability_whatif": cap})
    o.dump("contracts/self_audit.json", envelope("self_audit", audit))
    chg = max((n for n in w.nodes("ChangeRecord") if n["scope_id"] == H.A), key=lambda n: n["knowledge_seq"])
    o.dump("contracts/comparable_episodes.json",
           envelope("comparable_episodes", EP.comparable_episodes(w.env.store, cg, H.A, chg["id"])))
    scorer = w.env.grant("offline_scorer", kinds={"label", "registry"}, purpose="offline_scoring", scopes=[H.A])
    o.dump("contracts/label_audit.json", envelope("label_audit", LA.label_audit(w.env.store, scorer, H.A)))
    o.dump("contracts/capability_plan.json", envelope("capability_plan", plan))
    o.dump("contracts/whatif_capability.json", envelope("whatif_report", cap, status="hypothetical_result"))

    # ---------------------------------------------------------------- Scenario B (its own world)
    wb = H.world([H.fact("r1", "routine_change", by="carer-1"), H.fact("r2", "routine_change", by="carer-1",
                                                                       hhmm="13:00")])
    try:
        vb = by_family(wb)
        apib = ReadAPI(wb.env.store, wb.obs, wb.memory, wb.env.journal, clock=CLOCK, care=wb.care, hypothesis=wb.hyp)
        last = lambda label: max((n for n in wb.nodes(label) if n["scope_id"] == H.A),
                                 key=lambda n: (n["recorded_at_utc"], n["version"]))["id"]
        # Two derived conclusions that look like separate signals: the memory change record and
        # the care decision. Their lineage shows the same kitchen observations underneath.
        derived = [last("ChangeRecord"), last("DecisionVersion")]
        o.dump("scenarios/B_shared_source_corroboration.json", {
            "scenario": "B", "H2": vb["H2"], "independence_of_two_reports_by_one_carer": vb["H2"]["independence"],
            "derived_compared": derived,
            "shared_ancestry_of_derived": apib.shared_ancestry(wb.read, derived, H.A),
            "receipt_H2": apib.receipt(wb.read, vb["H2"]["id"], H.A)})
    finally:
        wb.close()

    # ---------------------------------------------------------------- Relate-native queries
    raw = w.env.grant("researcher", "raw_query")
    h5 = after_d["H5"]["id"]
    queries = [
        ("exact_version_lineage", "Exact-version evidence lineage of the current H5 hypothesis",
         "MATCH (h {id: $id})-[r]->(x) RETURN type(r) AS rel, x.id AS id ORDER BY rel, id", {"id": h5}),
        ("reverse_impact", "Derived versions that depend (directly or transitively) on one coverage verification",
         "MATCH (d)-[:DEPENDS_ON*1..4]->(x {id: $id}) RETURN DISTINCT d.id AS id ORDER BY id", {"id": cv}),
        ("recommendation_dependencies", "What the current recommendation tests and depends on",
         "MATCH (r {id: $id})-[e:TESTS|DEPENDS_ON|CONSTRAINED_BY]->(x) RETURN type(e) AS rel, x.id AS id "
         "ORDER BY rel, id", {"id": rec_d["id"]}),
        ("selective_revision", "Every version of each hypothesis of the household, and what superseded what",
         "MATCH (n:Hypothesis)-[:SUPERSEDES]->(p) WHERE n.scope_id = $s RETURN n.family AS family, n.id AS id, "
         "p.id AS supersedes ORDER BY family, id", {"s": H.A}),
        ("coverage_to_observation", "Observations each channel produced, and its coverage windows",
         "MATCH (c:Channel)-[:PRODUCED]->(o:Observation) RETURN c.id AS channel, count(o) AS observations "
         "ORDER BY channel", {}),
        ("coverage_windows", "Coverage windows per channel, with their status and basis",
         "MATCH (c:Channel)-[:HAS_COVERAGE]->(w:CoverageWindow) RETURN c.id AS channel, w.id AS window, "
         "w.status AS status, w.basis AS basis ORDER BY channel, window", {}),
        ("request_fulfilment", "The evidence request and the exact evidence that fulfilled it",
         "MATCH (q)-[e:FULFILLED_BY|FOR_RECOMMENDATION]->(x) RETURN q.id AS request, type(e) AS rel, x.id AS id "
         "ORDER BY request, rel", {}),
    ]
    rows = []
    for key, what, text, params in queries:
        try:
            got = w.env.store.raw_query(raw, text, params)
            rows.append({"key": key, "what": what, "store": "household", "query": text, "params": params,
                         "rows": got, "ok": True})
        except Exception as ex:                                     # reported, never hidden
            rows.append({"key": key, "what": what, "store": "household", "query": text, "params": params,
                         "ok": False, "error": f"{type(ex).__name__}: {ex}"})
    reg_q = [("typed_scientific_relationships", "Typed relationships out of one S9 claim in the registry",
              "MATCH (c {id: $id})-[r]->(x) RETURN type(r) AS rel, x.id AS id ORDER BY rel, id", {"id": claim["id"]}),
             ("applicability_path", "Product constraints of the motion modality and the scenarios they bound",
              "MATCH (b:InferenceBoundary)-[r]->(x) WHERE b.modality = $m RETURN b.id AS boundary, type(r) AS rel, "
              "x.id AS id ORDER BY boundary, rel, id", {"m": "motion_pir"})]
    for key, what, text, params in reg_q:
        try:
            got = reg.query(text, params)
            rows.append({"key": key, "what": what, "store": "registry", "query": text, "params": params,
                         "rows": got, "ok": True})
        except Exception as ex:
            rows.append({"key": key, "what": what, "store": "registry", "query": text, "params": params,
                         "ok": False, "error": f"{type(ex).__name__}: {ex}"})
    o.dump("queries.json", {"contract": CONTRACT, "note": "executed against the generated stores; rows are actual "
                                                          "results", "queries": rows})

    # ---------------------------------------------------------------- manifest
    content = {"household": w.env.hash(), "registry": reg.content_hash()}
    w.close()
    reg.close()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--", "src", "tests", "fixtures"], cwd=ROOT,
                                capture_output=True, text=True).stdout.strip())
    files = {}
    for p in sorted(out_dir.rglob("*")):
        if p.is_file() and not p.name.endswith(".lock"):
            files[str(p.relative_to(out_dir))] = sha(p)
    o.dump("manifest.json", {
        "contract": CONTRACT, "generator": "tests/v2/make_phase7_judge.py",
        "command": "python tests/v2/make_phase7_judge.py <out-dir>",
        "code": {"commit": head, "uncommitted_changes": dirty},
        "inputs": {"fixtures": {f: sha(ROOT / f) for f in FIXTURES},
                   "household": "tests/v2/_mem.py, _hyp.py, _care.py synthetic builders (sha256 below)",
                   "builders": {f: sha(HERE / f) for f in ("_mem.py", "_hyp.py", "_care.py", "test_science_engine.py")}},
        "schema": SCH.SCHEMA_ID, "care_policy": "synthetic-care@0.1", "registry": man,
        "content_hashes": content, "files_sha256": files,
        "data": "synthetic only: no participant, resident, holdout or hidden-benchmark data",
        "entry_points": {"household_store": "stores/household.rl (mode SYNTHETIC_LAB, store_id household)",
                         "registry": "stores/registry.rl, opened with RegistryStore.open_release(path, manifest)",
                         "scenarios": sorted(f for f in o.files if f.startswith("scenarios/")),
                         "contracts": sorted(f for f in o.files if f.startswith("contracts/"))}})
    print(json.dumps({"out": str(out_dir), "content_hashes": content,
                      "queries_ok": sum(r["ok"] for r in rows), "queries": len(rows)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
