"""Next best evidence. Pure, deterministic, no probabilities.

Candidates come from the current hypothesis assessment (its unresolved, addressable gaps), the open
care obligations and the household's grants. Each candidate is one evidence kind, asked of one
actor who could provide it (or of nobody yet, when no actor holds the operation).

1. Hard constraints, before any ranking:
     modality    the kind can establish at least one unresolved part   else `unsupported_by_modality`
     useful      that part is not already independently verified       else `already_verified`
     authorised  an actor holds the operation, effective now           else `requires_authorization`
     available   the kind is not declared unavailable                  else `requires_external_availability`
   Eligibility is one of: executable_now, requires_authorization, requires_external_availability,
   not_currently_executable, unsupported_or_prohibited.
2. Discrimination contract (rule table DISCRIMINATION): which (family, part) the kind can test,
   which families it distinguishes, what counts as support, contradiction or no answer, whether it
   establishes context only or tests the explanatory relationship, and whether the actor is a new
   source for that family (an actor who already reported on it is a known shared source).
3. Priority classes, in order:
     0 urgent_care_obligation   an open URGENT_VERIFY case: authorised verification, always first
     1 executable_discriminating
     2 informational            discriminating but needs authorisation or availability
     3 excluded
   Routine candidates never displace class 0; while one is open they are listed as deferred.
4. Proportionality: while a low/medium-burden, low/medium-privacy executable candidate exists, the
   high-burden or high-privacy ones are deferred (listed, with the reason), never dropped.
   Within class 1, Pareto dominance: A dominates B when A tests a superset of B's parts and is no
   worse on reliability, source novelty, burden, privacy and cost, and strictly better on one.
   The non-dominated candidates are all recommended: ties are kept. `operational_order` lists them
   by kind and actor id and says so: it is not a claim that one is better.
5. Nothing in class 0 or 1: abstain with `no_useful_authorized_evidence_available` and the reasons.
6. Scientific suitability (Phase 7, applied by the hypothesis engine only when the household has an
   authorised, hash-pinned science adoption; `science.reasoning.nbe_suitability`). A kind whose
   answer relies on the household's own sensing declares `relies_on: "household_sensing"` and, per
   tested part, the construct an answer must establish (`answers_construct`). If an admitted
   product-constraint boundary for the household's modality prohibits concluding that construct,
   the part is removed from what the candidate tests; a candidate left testing nothing is excluded
   (`scientifically_unsuitable_measurement`). Suitability only narrows. It never adds a test,
   never changes an actor, an authorisation, an availability, an urgent obligation, burden,
   privacy or cost, and never makes an excluded candidate eligible. Kinds that do not rely on
   household sensing (technical checks, human reports, clinical observation) are not affected by
   modality boundaries.
   Deployments may add kinds (`contracts`); an added kind must declare a complete contract and
   cannot replace a built-in one (`validate_contracts`).
7. Research-derived household kinds (owner matrix markers in `research_basis`; the text stays local):
   historical comparison, multi-week trend, sensor-health review and cross-sensor consistency.
   They are generated like every other kind, so modality, usefulness, suitability, availability,
   authorisation, urgency and proportionality all apply. Each also declares `prerequisites`, which
   the hypothesis engine evaluates from the household's own records known at the cut-off
   (`HypothesisEngine._prerequisites`, thresholds in `investigation.CONFIG`):
     comparable_history      enough eligible baseline days and change days (multi-week)
     same_season_history     enough eligible days in the same calendar window one year earlier
     device_status_records   communication-status records for the channels behind the change
                             (an analysis of records already held, never new evidence)
     second_channel          at least two channels cover the change's spaces
   Unmet data prerequisites give `requires_external_availability` (a request for records the
   household does not hold), with the first unmet one as the reason and all of them in
   `unmet_prerequisites`. With every prerequisite met, the kind is an analysis of records already
   held (`evidence_class: analysis_of_authorised_records`). It then goes through authorisation like
   any kind (operation `run_investigation`) and is fulfilled by execution through the evidence
   request lifecycle (request, accept, execute; investigation.py), which records a derived
   finding with its full lineage. A kind already investigated for this version of the change is
   not offered again (`already_investigated`, with the finding); after the change is revised it is
   offered again, naming the earlier finding (`previous_finding`).
   An investigation is never a new source (`new_source: false`): its result re-reads evidence
   already assessed and does not corroborate it, and agreement between sensors does not
   establish their independence. Telemetry establishes communication availability only, never
   verified sensing coverage.

Ordinal levels (burden, privacy, cost, reliability) are declared, unvalidated development values.
"""
from __future__ import annotations

import datetime as dt

from ..care import authority as A
from . import investigation as INV
from . import rules as R

RULE_VERSION = "nbe/0.1-unvalidated"
LEVEL = {"low": 0, "medium": 1, "high": 2}

# kind -> contract. `tests`: (family, part) it can establish. `operation`: what the actor must hold.
DISCRIMINATION = {
    "verify_device_placement": {
        "tests": [("H5", "presence")], "operation": "verify_placement", "establishes": "context_only",
        "source": "technical_check", "burden": "low", "privacy": "low", "cost": "medium", "reliability": "high",
        "support": "a channel behind the change was not where it was recorded",
        "contradict": "every channel behind the change was verified in place for the interval",
        "unresolved": "verification not possible for one or more channels",
        "cannot_establish": "what happened in the household; any resident's activity"},
    "verify_device_coverage": {
        "tests": [("H5", "presence"), ("H5", "relationship")], "operation": "verify_coverage",
        "establishes": "tests_relationship", "source": "technical_check", "burden": "low", "privacy": "low",
        "cost": "medium", "reliability": "high",
        "support": "coverage was degraded on the compared days",
        "contradict": "coverage was verified complete on the compared days",
        "unresolved": "coverage records for the days cannot be checked",
        "cannot_establish": "whether the household's routine changed"},
    "clarify_routine_change": {
        "tests": [("H2", "presence"), ("H2", "relationship")], "operation": "report_context",
        "establishes": "tests_relationship", "source": "human_report", "burden": "low", "privacy": "medium",
        "cost": "low", "reliability": "medium",
        "support": "an authorised report of a routine change in the interval, and of its timing and spaces",
        "contradict": "an authorised report that the routine did not change",
        "unresolved": "no answer, or an answer without timing",
        "cannot_establish": "a health or functional change; who produced the sensor activity"},
    "clarify_household_composition": {
        "tests": [("H3", "presence"), ("H3", "relationship")], "operation": "report_context",
        "establishes": "tests_relationship", "source": "human_report", "burden": "low", "privacy": "medium",
        "cost": "low", "reliability": "medium",
        "support": "an authorised report of visitors or new occupants during the interval",
        "contradict": "an authorised report of no visitors and no composition change",
        "unresolved": "no answer, or visitors at other times only",
        "cannot_establish": "which person produced any given sensor event"},
    "clarify_environment": {
        "tests": [("H4", "presence"), ("H4", "relationship")], "operation": "report_context",
        "establishes": "tests_relationship", "source": "human_report", "burden": "low", "privacy": "low",
        "cost": "low", "reliability": "medium",
        "support": "an authorised report of an environmental change in the interval",
        "contradict": "an authorised report of no environmental change",
        "unresolved": "no answer",
        "cannot_establish": "a resident's health; a routine change"},
    "authorised_functional_observation": {
        "tests": [("H1", "presence")], "operation": "record_functional_observation",
        "establishes": "context_only", "source": "clinical_observation", "burden": "high", "privacy": "high",
        "cost": "high", "reliability": "high",
        "support": "an independently verified functional change within the observation's own scope",
        "contradict": "an independently verified observation finding no functional change",
        "unresolved": "observation not possible, or outside the interval",
        "cannot_establish": "that a functional change explains the household sensor change; a diagnosis"},
    "clarify_report_provenance": {
        "tests": [], "operation": "report_context", "establishes": "context_only", "source": "human_report",
        "burden": "low", "privacy": "low", "cost": "low", "reliability": "medium", "for_gap": "unverified_context",
        "support": "an authorised reporter confirms the unverified report",
        "contradict": "an authorised reporter disputes the unverified report",
        "unresolved": "no authorised reporter can confirm it",
        "cannot_establish": "more than the confirmed report says"},
    "additional_ambient_observation": {
        "tests": [], "operation": None, "establishes": "context_only", "source": "same_sensors",
        "burden": "low", "privacy": "medium", "cost": "low", "reliability": "medium",
        "support": "-", "contradict": "-", "unresolved": "-", "relies_on": "household_sensing",
        "cannot_establish": "any explanation: more data from the same sensors repeats the same source and "
                            "cannot observe routine, visitors, environment, health or device placement"},
}
OPTIONAL_KEYS = ("relies_on", "answers_construct", "prerequisites", "fulfilment", "reanalysis", "research_basis",
                 "source_overlap")
CONTRACT_KEYS = ("tests", "operation", "establishes", "source", "burden", "privacy", "cost", "reliability",
                 "support", "contradict", "unresolved", "cannot_establish")
RELIES_ON = (None, "household_sensing")


def validate_contracts(extra: dict | None) -> dict:
    """The built-in table plus deployment-added kinds, each checked; a built-in kind cannot be
    replaced. A kind relying on household sensing names the construct each tested part needs."""
    extra = extra or {}
    for kind, c in extra.items():
        if kind in DISCRIMINATION or kind == URGENT_KIND:
            raise ValueError(f"contract_replaces_builtin:{kind}")
        missing = [k for k in CONTRACT_KEYS if k not in c]
        if missing:
            raise ValueError(f"contract_incomplete:{kind}:{','.join(missing)}")
        if c.get("relies_on") not in RELIES_ON:
            raise ValueError(f"contract_relies_on_unknown:{kind}")
        for k in ("burden", "privacy", "cost", "reliability"):
            if c[k] not in LEVEL:
                raise ValueError(f"contract_level_unknown:{kind}:{k}")
        if c.get("relies_on") == "household_sensing":
            need = {f"{f}:{p}" for f, p in c["tests"]}
            if need - set(c.get("answers_construct") or {}):
                raise ValueError(f"contract_construct_missing:{kind}")
    return {**DISCRIMINATION, **extra}
# Thresholds are investigation.CONFIG (declared, versioned, unvalidated development values).
REANALYSIS = "reanalysis_of_existing_observations"
INVESTIGATION = {"event": "execute", "executor": "engine_analysis", "rule": INV.RULE_VERSION}
DISCRIMINATION.update({
    "multi_week_trend_review": {
        "tests": [("H1", "presence"), ("H2", "presence")], "operation": "run_investigation",
        "establishes": "context_only", "source": "same_sensors", "burden": "low", "privacy": "medium",
        "cost": "low", "reliability": "medium", "relies_on": "household_sensing",
        "answers_construct": {"H1:presence": "diagnosis", "H2:presence": "sustained_activity_change"},
        "prerequisites": ["comparable_history"], "fulfilment": INVESTIGATION, "reanalysis": True,
        "research_basis": ["S2:a", "S3:c", "S5:a", "S6:a", "S9:b"],
        "support": "the change persists across weeks against an adequate, comparable personal baseline",
        "contradict": "over weeks the change returns within the personal baseline",
        "unresolved": "too few comparable days, or coverage gaps in the compared periods",
        "cannot_establish": "a diagnosis or a functional cause; as a reanalysis of the same sensors it is not "
                            "independent of the evidence behind the change"},
    "seasonal_baseline_comparison": {
        "tests": [("H1", "presence"), ("H2", "presence"), ("H4", "presence")], "operation": "run_investigation",
        "establishes": "context_only", "source": "same_sensors", "burden": "low", "privacy": "medium",
        "cost": "low", "reliability": "medium", "relies_on": "household_sensing",
        "answers_construct": {"H1:presence": "diagnosis", "H2:presence": "sustained_activity_change",
                              "H4:presence": "seasonal_pattern"},
        "prerequisites": ["same_season_history"], "fulfilment": INVESTIGATION, "reanalysis": True,
        "research_basis": ["S9:b"],
        "support": "the change departs from the same season one year earlier",
        "contradict": "the same season one year earlier shows the same pattern (a seasonal effect)",
        "unresolved": "no comparable same-season period, or coverage gaps in it",
        "cannot_establish": "a diagnosis; it is a reanalysis of the same household's sensors, not an "
                            "independent source"},
    "sensor_health_log_review": {
        "tests": [("H5", "presence")], "operation": "run_investigation", "establishes": "context_only",
        "source": "technical_check", "burden": "low", "privacy": "low", "cost": "low", "reliability": "medium",
        "prerequisites": ["device_status_records"], "fulfilment": INVESTIGATION, "reanalysis": True,
        "research_basis": ["S9:c", "S10:b"],
        "source_overlap": INV.SOURCE_OVERLAP["sensor_health_log_review"],
        "support": "device-status records show a communication interruption on a channel behind the change",
        "contradict": "device-status records show uninterrupted communication for every channel behind it",
        "unresolved": "no device-status records retained for the interval",
        "cannot_establish": "verified sensing coverage: telemetry establishes communication availability "
                            "only; a powered, connected sensor can still be displaced or occluded"},
    "cross_sensor_consistency_check": {
        "tests": [("H5", "presence")], "operation": "run_investigation", "establishes": "context_only",
        "source": "same_sensors", "burden": "low", "privacy": "low", "cost": "low", "reliability": "medium",
        "relies_on": "household_sensing", "answers_construct": {"H5:presence": "coverage_certification"},
        "prerequisites": ["second_channel"], "fulfilment": INVESTIGATION, "reanalysis": True,
        "research_basis": ["S1:a", "S10:a", "S10:c"],
        "support": "never produced: a change confined to some channels does not distinguish a sensing fault "
                   "from a localised change in activity",
        "contradict": "every channel in the spaces changed together, and an authorised verification covers "
                      "their independence",
        "unresolved": "channels changed differently, rates are not computable, or channel independence is not "
                      "verified",
        "cannot_establish": "certified coverage, or source independence: agreement between sensors of one "
                            "household system establishes neither"},
})
URGENT_KIND = "urgent_verification"


def _actors(grants: list[dict], op: str, scope_id: str, now: dt.datetime) -> list[str]:
    known = A._known(grants, now).values()
    out = []
    for g in known:
        if g["scope_id"] == scope_id and op in g["operations"]:
            got, _ = A.authorise(grants, actor_id=g["actor_id"], operation=op, scope_id=scope_id, at=now,
                                 known_at=now)
            if got is not None:
                out.append(g["actor_id"])
    return sorted(set(out))


def _reporters(contributions: list[dict], facts: dict[str, dict]) -> dict[str, set[str]]:
    """family -> actors who already reported evidence on it."""
    out: dict[str, set[str]] = {}
    for c in contributions:
        f = facts.get(c["evidence_id"])
        if f and f.get("reported_by") and c["family"]:
            out.setdefault(c["family"], set()).add(f["reported_by"])
    return out


def _parts(assessment: dict) -> dict[tuple[str, str], dict]:
    out = {}
    for fam in assessment["families"]:
        p = fam.get("proposition")
        if p:
            for part in R.PARTS:
                out[(fam["family"], part)] = p[part]
    return out


def candidates(assessment: dict, *, grants: list[dict], scope_id: str, now: dt.datetime, facts: dict[str, dict],
               urgent_cases: list[dict], unavailable: frozenset = frozenset(),
               contracts: dict | None = None, prerequisites: dict | None = None) -> list[dict]:
    parts = _parts(assessment)
    open_gaps = {(g["family"], g["part"]): g for g in assessment["gaps"] if g["addressable"]}
    gap_kinds = {g["kind"] for g in assessment["gaps"]}
    reporters = _reporters(assessment["contributions"], facts)
    out = []
    for case in urgent_cases:
        actors = _actors(grants, "verify", scope_id, now)
        out.append({"kind": URGENT_KIND, "actor": actors[0] if actors else None, "case_key": case["case_key"],
                    "case_scope": case.get("case_scope"),
                    "eligibility": "executable_now" if actors else "requires_authorization",
                    "operation": "verify", "tests": [], "distinguishes": [], "new_source": None,
                    "reason": "open URGENT_VERIFY case: authorised verification under the care policy",
                    "priority_class": 0})
    if assessment["status"] != "assessed":
        return out
    for kind, c in (contracts or DISCRIMINATION).items():
        if kind == "clarify_report_provenance" and "unverified_context" not in gap_kinds:
            continue
        if kind == "additional_ambient_observation" and not open_gaps:
            continue
        tests = sorted(t for t in c["tests"] if t in open_gaps)
        if kind == "clarify_report_provenance":
            tests = sorted(k for k, g in open_gaps.items() if g["kind"] == "unverified_context")
        base = {"kind": kind, "operation": c["operation"], "establishes": c["establishes"],
                "tests": [list(t) for t in tests],
                "distinguishes": sorted({t[0] for t in tests}), "outcomes": {
                    "support": c["support"], "contradict": c["contradict"], "unresolved": c["unresolved"]},
                "cannot_establish": c["cannot_establish"],
                **{k: c[k] for k in ("burden", "privacy", "cost", "reliability", "source")}}
        if not tests:
            verified = [t for t in c["tests"] if parts.get(t, {}).get("status") == "independently_verified"]
            why = "already_verified" if verified else "unsupported_by_modality" if not c["tests"] \
                else "no_open_question_it_can_test"
            out.append({**base, "actor": None, "eligibility": "unsupported_or_prohibited", "new_source": None,
                        "reason": why, "priority_class": 3})
            continue
        if c.get("reanalysis"):
            base = {**base, "source_overlap": c.get("source_overlap") or REANALYSIS}
        if "prerequisites" in c:
            pre = (prerequisites or {}).get(kind) or {"unmet": ["prerequisites_not_evaluated"]}
            base = {**base, "research_basis": list(c.get("research_basis") or []),
                    **({"config": pre["config"]} if pre.get("config") else {}),
                    **({"previous_finding": pre["previous_finding"]} if pre.get("previous_finding") else {})}
            if pre.get("investigated"):
                out.append({**base, "actor": None, "eligibility": "not_currently_executable", "new_source": False,
                            "evidence_class": "analysis_of_authorised_records", "reason": "already_investigated",
                            "finding_id": pre["investigated"], "priority_class": 3})
                continue
            unmet = list(pre.get("unmet") or []) + ([] if c.get("fulfilment") else ["no_fulfilment_contract"])
            if unmet:
                out.append({**base, "actor": None, "new_source": False if c.get("reanalysis") else None,
                            "eligibility": "requires_external_availability" if pre.get("unmet")
                            else "not_currently_executable",
                            "evidence_class": "request_for_unavailable_records" if pre.get("unmet")
                            else "analysis_of_authorised_records",
                            "reason": f"prerequisite:{unmet[0]}", "unmet_prerequisites": unmet, "priority_class": 2})
                continue
            base = {**base, "evidence_class": "analysis_of_authorised_records"}
        known = False if c.get("reanalysis") else None     # a reanalysis is never a new source, whoever runs it
        if kind in unavailable:
            out.append({**base, "actor": None, "eligibility": "requires_external_availability", "new_source": known,
                        "reason": "declared_unavailable", "priority_class": 2})
            continue
        actors = _actors(grants, c["operation"], scope_id, now)
        if not actors:
            out.append({**base, "actor": None, "eligibility": "requires_authorization", "new_source": known,
                        "reason": f"no_actor_holds:{c['operation']}", "priority_class": 2})
            continue
        for a in actors:
            fams = {t[0] for t in tests}
            new = not c.get("reanalysis") and not any(a in reporters.get(f, set()) for f in fams)
            out.append({**base, "actor": a, "eligibility": "executable_now", "new_source": new,
                        "source_overlap": None if new else base.get("source_overlap") or "known_shared_source",
                        "reason": "tests_open_parts", "priority_class": 1})
    return out


def _criteria(c: dict) -> tuple:
    return (-LEVEL[c["reliability"]], 0 if c["new_source"] else 1, LEVEL[c["burden"]], LEVEL[c["privacy"]],
            LEVEL[c["cost"]])


def _dominates(a: dict, b: dict) -> list[str] | None:
    """Criteria on which a is strictly better, if a dominates b; else None."""
    ta, tb = {tuple(t) for t in a["tests"]}, {tuple(t) for t in b["tests"]}
    if not ta >= tb:
        return None
    ca, cb = _criteria(a), _criteria(b)
    if any(x > y for x, y in zip(ca, cb)):
        return None
    names = ("reliability", "source_novelty", "burden", "privacy", "cost")
    better = [n for n, x, y in zip(names, ca, cb) if x < y]
    if ta > tb:
        better.insert(0, "discrimination")
    return better or None


def select(cands: list[dict]) -> dict:
    urgent = [c for c in cands if c["priority_class"] == 0]
    ranked = [c for c in cands if c["priority_class"] == 1]
    front, deferred = [], []
    # Proportionality (declared rule): a high-burden or high-privacy candidate waits while any
    # lower-burden executable candidate can still test something. It stays visible, with the reason.
    light = [c for c in ranked if LEVEL[c["burden"]] < 2 and LEVEL[c["privacy"]] < 2]
    if light:
        heavy = [c for c in ranked if c not in light]
        deferred += [{**_ref(c), "reason": "proportionality_lower_burden_candidates_first"} for c in heavy]
        ranked = light
    for c in ranked:
        dom = [(o, why) for o in ranked if o is not c for why in [_dominates(o, c)] if why]
        if dom:
            o, why = sorted(dom, key=lambda d: (d[0]["kind"], d[0]["actor"] or ""))[0]
            deferred.append({**_ref(c), "reason": "dominated", "by": _ref(o), "on": why})
        else:
            front.append(c)
    front.sort(key=lambda c: (c["kind"], c["actor"] or ""))
    if urgent:
        status = "urgent_obligation_first"
        recommended = [_ref(c) for c in urgent]
        deferred = [{**_ref(c), "reason": "deferred_behind_urgent_obligation"} for c in front] + deferred
    elif front:
        status = "recommend"
        recommended = [_ref(c) for c in front]
    else:
        status = "abstain"
        recommended = []
    excluded = [{**_ref(c), "reason": c["reason"], "eligibility": c["eligibility"]}
                for c in cands if c["priority_class"] in (2, 3)]
    out = {"rule_version": RULE_VERSION, "status": status, "recommended": recommended,
           "tied": len(recommended) > 1 and status == "recommend",
           "operational_order": {"order": [_ref(c) for c in front], "basis": "operational_tiebreak_not_scientific"}
           if len(front) > 1 else None,
           "deferred": deferred, "excluded": excluded, "candidates": cands}
    if status == "abstain":
        out["abstain_reason"] = "no_useful_authorized_evidence_available"
        out["abstain_detail"] = sorted({c["reason"] for c in cands}) or ["no_open_addressable_gap"]
    return out


def _ref(c: dict) -> dict:
    return {"kind": c["kind"], "actor": c.get("actor"), **({"case_key": c["case_key"]} if "case_key" in c else {})}
