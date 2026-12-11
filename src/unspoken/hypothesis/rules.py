"""Competing hypotheses for one observed change, and the knowledge gaps they leave. Pure.

Six families (H1-H6). Each applicable family is one concrete, scoped proposition in two parts:

- presence:      the explanatory factor was present during the change interval;
- relationship:  that factor explains the observed change.

Evidence that a factor existed is not evidence that it explains the change (a confirmed visitor
does not explain every activity change). The two parts carry separate epistemic states from the
established proposition vocabulary: supported, contradicted, unresolved, independently_verified.
Conflict is kept, never averaged: both sides are listed and the part stays unresolved with reason
`conflicting_evidence`. Lack of support is not contradiction. Not applicable is not contradicted.
Families are not exclusive and are never normalised against each other.

Context facts (ContextFact rows) carry the household-specific evidence. A fact counts as support
or contradiction only if its reporter held `report_context` (or, for functional observations,
`record_functional_observation`) for the household when it was reported; otherwise it is
recorded as an unverified contribution and leaves a gap. Ambient sensing never supports H1.
Scientific context (Phase 7) may inform applicability and requirements, never a personal fact.

H1 (owner direction, 2026-12-10): authority comes from the grant operation
`record_functional_observation`, not from a role title. An authorised observation that is
independently verified may support or contradict the functional-change factor within its own
scope; an authorised but unverified one is an unverified contribution with an addressable gap (it
is neither support nor an exclusion). A functional change never establishes the relationship to
the household change by itself.

H5: placement verification says where a device is, not that its sensing worked. The sensing-
limitation factor is contradicted only by verified placement of every channel AND an authorised
coverage verification (`coverage_confirmed`) of every channel over the whole interval; an
authorised `coverage_impaired` finding supports it (verified), as do the change record's own
sensing-limited days (supported, not verified). The relationship stays unresolved: memory never
classes a sensing-limited day as a departure, so the departures were observed on other days, and
only a coverage verification of those days could link or unlink them.

Rule version `hyp/0.2-unvalidated`: every rule below is a synthetic development rule.
"""
from __future__ import annotations

from ..care import authority as A

RULE_VERSION = "hyp/0.2-unvalidated"
U = "_utc"

# family -> (key, factor)
FAMILIES = {
    "H1": ("health_functional", "functional_change"),
    "H2": ("routine", "routine_change"),
    "H3": ("household_composition", "household_composition_or_visitors"),
    "H4": ("environmental", "environmental_change"),
    "H5": ("sensing_technical", "sensing_limitation"),
    "H6": ("other_unknown", "factor_outside_the_model"),
}
# ContextFact predicate -> the family whose factor it reports (value_text: present | absent)
FACTOR_PREDICATES = {"functional_observation": "H1", "routine_change": "H2", "visitor_present": "H3",
                     "household_composition_change": "H3", "environment_change": "H4", "device_issue": "H5"}
# ContextFact predicate stating a relationship; value_text names the family (H1..H5)
RELATION_PREDICATES = {"explains_observed_change": "supports", "does_not_explain_observed_change": "contradicts"}
GATE_PREDICATES = ("household_unoccupied",)
CONTEXT_PREDICATES = tuple(FACTOR_PREDICATES) + tuple(RELATION_PREDICATES) + GATE_PREDICATES
SENSING_DAY_CLASSES = ("device_failure", "device_relocation", "incomplete_sensing")
# Who may report what (by grant operation, never by role title).
OPERATION_FOR = {"functional_observation": "record_functional_observation"}
DEFAULT_OPERATION = "report_context"
PARTS = ("presence", "relationship")

# What would count, per family (the proposition's declared evidence requirements).
REQUIREMENTS = {
    "H1": {"presence": "functional observation recorded under record_functional_observation and independently verified",
           "presence_against": "authorised functional observation finding no change",
           "relationship": "authorised assessment linking the functional change to the observed change"},
    "H2": {"presence": "authorised report of a routine change in the interval",
           "presence_against": "authorised report that the routine did not change",
           "relationship": "authorised report that the routine change accounts for the observed change "
                           "(timing and spaces)"},
    "H3": {"presence": "authorised report of visitors or a household composition change",
           "presence_against": "authorised report of no visitors and no composition change",
           "relationship": "authorised report that the visitors or new occupants account for the observed "
                           "activity"},
    "H4": {"presence": "authorised report of an environmental change (season, heating, works)",
           "presence_against": "authorised report of no environmental change",
           "relationship": "authorised report linking the environmental change to the observed change"},
    "H5": {"presence": "coverage or device records showing a sensing limitation in the interval",
           "presence_against": "independently verified placement of every channel and an authorised coverage "
                               "verification (coverage_confirmed) of every channel over the whole interval",
           "relationship": "coverage verification of the days on which the change was observed"},
    "H6": {"presence": "none: an explanation outside the model cannot be observed directly",
           "presence_against": "none: an explanation outside the model cannot be excluded",
           "relationship": "none"},
}


def _overlaps(a0, a1, b0, b1) -> bool:
    return (b1 is None or a0 < b1) and (a1 is None or b0 < a1)


def _covers(f: dict, start, end) -> bool:
    return f["valid_from" + U] <= start and (f.get("valid_to" + U) is None or f["valid_to" + U] >= end)


def families_of(f: dict) -> tuple[str, ...]:
    """The families a context fact can bear on (the only hypotheses that read it)."""
    if f["predicate"] in FACTOR_PREDICATES:
        return (FACTOR_PREDICATES[f["predicate"]],)
    if f["predicate"] in RELATION_PREDICATES:
        return (f["value_text"],) if f["value_text"] in FAMILIES else ()
    if f["predicate"] in GATE_PREDICATES:
        return ("H1", "H2")
    return ()


def _authorised(f: dict, grants: list[dict]) -> tuple[bool, str | None]:
    actor = f.get("reported_by")
    if not actor:
        return False, "no_reporter_recorded"
    op = OPERATION_FOR.get(f["predicate"], DEFAULT_OPERATION)
    g, why = A.authorise(grants, actor_id=actor, operation=op, scope_id=f["scope_id"],
                         at=f["available_at" + U], known_at=f["available_at" + U])
    return g is not None, why


def classify_context(facts: list[dict], grants: list[dict], start, end) -> dict:
    """Sort context facts into what may count, and why the rest may not."""
    out = {"usable": [], "unverified": [], "excluded": []}
    for f in sorted(facts, key=lambda f: f["id"]):
        if f["predicate"] not in CONTEXT_PREDICATES:
            continue
        if not _overlaps(start, end, f["valid_from" + U], f.get("valid_to" + U)):
            out["excluded"].append({"id": f["id"], "reason": "outside_change_interval", "families": families_of(f)})
            continue
        ok, why = _authorised(f, grants)
        if not ok:
            out["unverified"].append({"id": f["id"], "reason": f"reporter_not_authorised:{why}",
                                      "predicate": f["predicate"], "families": families_of(f)})
            continue
        if f["predicate"] == "functional_observation" and f["verification_state"] != "independently_verified":
            out["unverified"].append({"id": f["id"], "reason": "functional_observation_not_independently_verified",
                                      "predicate": f["predicate"], "families": families_of(f)})
            continue
        out["usable"].append(f)
    return out


def _state(support: list[str], against: list[str], verified: bool, none_reason: str) -> dict:
    if support and against:
        return {"status": "unresolved", "reason": "conflicting_evidence", "conflict": True,
                "supporting": support, "contradicting": against}
    if support:
        return {"status": "independently_verified" if verified else "supported", "reason": None, "conflict": False,
                "supporting": support, "contradicting": []}
    if against:
        return {"status": "contradicted", "reason": None, "conflict": False, "supporting": [],
                "contradicting": against}
    return {"status": "unresolved", "reason": none_reason, "conflict": False, "supporting": [], "contradicting": []}


def applicability(fam: str, change: dict, usable: list[dict], composition: str) -> tuple[str, str]:
    start, end = change["interval"]
    if fam in ("H1", "H2") and any(f["predicate"] == "household_unoccupied" and f["value_text"] == "true"
                                   and f["verification_state"] == "independently_verified"
                                   and _covers(f, start, end) for f in usable):
        return "not_applicable", "household_verified_unoccupied_for_the_whole_interval"
    has_fact = any(FACTOR_PREDICATES.get(f["predicate"]) == fam for f in usable)
    if fam == "H1":
        if composition != "single_occupant":
            return "undetermined", "household_activity_not_attributable_to_a_resident"
        return "applicable", "activity_change_of_a_single_occupant_household"
    if fam == "H2":
        return "applicable", "activity_constructs_reflect_daily_routine"
    if fam == "H3":
        if composition != "single_occupant" or has_fact:
            return "applicable", "multiple_or_unknown_occupants_or_reported_visitors"
        return "undetermined", "visitors_cannot_be_observed_by_ambient_sensing"
    if fam == "H4":
        if has_fact or change.get("construct") == "time_of_day":
            return "applicable", "environment_reported_or_construct_sensitive_to_daylight"
        return "undetermined", "no_environmental_information"
    if fam == "H5":
        return "applicable", "change_is_derived_from_sensors"
    return "applicable", "explanations_outside_the_model_cannot_be_excluded"


def assess(change: dict, facts: list[dict], grants: list[dict], *, composition: str,
           placements: dict[str, str], placement_verifications: dict[str, str],
           coverage: dict[str, dict] | None = None, day_coverage: dict | None = None) -> dict:
    """Hypotheses for one ChangeRecord version.

    `change`: id, status, construct, spaces, interval (start, end of the monitored period),
    sensing_days (day -> sensing class), source_id (the ChangeRecord version, the coverage basis
    for H5). `placements`: placement id -> independently_verified | fixture_assumption |
    unverified for the channels behind the change; `placement_verifications`: placement id ->
    verification id when verified. `coverage`: "channel|space" -> {"status": confirmed | impaired |
    fixture_assumption | unverified, "ids": [...]} from `authority.coverage_status`.
    `day_coverage` (Phase 7G): departure day id -> {"status": impaired | confirmed | unverified,
    "ids": [...]}, the coverage verification status of the channels behind the change on that day."""
    coverage = coverage or {}
    day_coverage = day_coverage or {}
    if change["status"] != "observed_pattern_change":
        return {"rule_version": RULE_VERSION, "change_id": change["id"], "status": "no_change_to_explain",
                "families": [], "contributions": [], "gaps": [], "excluded": []}
    start, end = change["interval"]
    ctx = classify_context(facts, grants, start, end)
    usable = ctx["usable"]
    families, contributions, gaps = [], [], []
    for fam in FAMILIES:
        key, factor = FAMILIES[fam]
        appl, why = applicability(fam, change, usable, composition)
        entry = {"family": fam, "key": key, "applicability": appl, "applicability_reason": why}
        if appl == "not_applicable":
            families.append(entry)
            continue
        pres_for, pres_against, rel_for, rel_against, verified = [], [], [], [], True
        for f in usable:
            fam_of = FACTOR_PREDICATES.get(f["predicate"])
            if fam_of == fam:
                (pres_for if f["value_text"] == "present" else pres_against).append(f["id"])
                if f["value_text"] == "present":
                    verified &= f["verification_state"] == "independently_verified"
            elif f["predicate"] in RELATION_PREDICATES and f["value_text"] == fam:
                if f["verification_state"] != "independently_verified":
                    contributions.append({"evidence_id": f["id"], "family": fam, "part": "relationship",
                                          "role": "unverified"})
                    continue
                (rel_for if RELATION_PREDICATES[f["predicate"]] == "supports" else rel_against).append(f["id"])
        none_reason = "no_evidence"
        if fam == "H5":
            days = sorted(d for d, c in change.get("sensing_days", {}).items() if c in SENSING_DAY_CLASSES)
            impaired = sorted({i for c in coverage.values() if c["status"] == "impaired" for i in c["ids"]})
            if days:
                pres_for.append(change["source_id"])
                verified = False
            pres_for += impaired
            placed = bool(placements) and all(s == "independently_verified" for s in placements.values())
            confirmed = bool(coverage) and all(c["status"] == "confirmed" for c in coverage.values())
            if placed and confirmed:
                pres_against += sorted(placement_verifications.values())
                pres_against += sorted({i for c in coverage.values() for i in c["ids"]})
            elif placed:
                none_reason = "placement_verified_coverage_unverified"
        if fam == "H6":
            presence = _state([], [], False, "outside_model_cannot_be_observed")
            relationship = _state([], [], False, "outside_model_cannot_be_excluded")
        else:
            presence = _state(sorted(pres_for), sorted(pres_against), verified and bool(pres_for), none_reason)
            if presence["status"] == "contradicted":
                relationship = _state([], sorted(set(pres_against) | set(rel_against)), False, "")
                relationship["reason"] = "factor_absent"
            elif rel_for and presence["status"] in ("supported", "independently_verified"):
                # No stronger than the factor it links: verified only if the factor is verified too.
                relationship = _state(sorted(rel_for), sorted(rel_against),
                                      presence["status"] == "independently_verified", "")
            else:
                relationship = _state([], sorted(rel_against), False, "no_evidence_links_factor_to_change")
                if rel_for:          # a relation claim without an established factor does not count
                    relationship["reason"] = "relationship_claimed_but_factor_not_established"
                elif fam == "H5" and presence["status"] in ("supported", "independently_verified"):
                    relationship["reason"] = "sensing_limited_days_are_not_the_departure_days"
            if fam == "H5":
                relationship = _h5_impact(change, presence, relationship, day_coverage)
        entry["proposition"] = {
            "subject": {"scope": "household", "scope_id": change.get("scope_id")},
            "spaces": list(change.get("spaces") or []), "interval": [start, end],
            "observed_change": change["id"], "factor": factor,
            "presence": presence, "relationship": relationship,
            "requirements": REQUIREMENTS[fam]}
        for part, st in (("presence", presence), ("relationship", relationship)):
            for e in st["supporting"]:
                contributions.append({"evidence_id": e, "family": fam, "part": part,
                                      "role": "coverage_basis" if e == change["source_id"] else "supports"})
            for e in st["contradicting"]:
                contributions.append({"evidence_id": e, "family": fam, "part": part, "role": "contradicts"})
            if st["status"] == "unresolved":
                gaps.append(_gap(fam, part, st, entry, ctx, change))
        families.append(entry)
    for u in ctx["unverified"]:
        part = "relationship" if u["predicate"] in RELATION_PREDICATES else "presence"
        for fam in u["families"]:
            contributions.append({"evidence_id": u["id"], "family": fam, "part": part, "role": "unverified",
                                  "reason": u["reason"]})
    for x in ctx["excluded"]:
        for fam in x["families"]:
            contributions.append({"evidence_id": x["id"], "family": fam, "part": None, "role": "excluded",
                                  "reason": x["reason"]})
    return {"rule_version": RULE_VERSION, "change_id": change["id"], "status": "assessed", "families": families,
            "contributions": _dedupe(contributions), "gaps": gaps, "excluded": ctx["excluded"]}


def _h5_impact(change: dict, presence: dict, relationship: dict, day_coverage: dict) -> dict:
    """Phase 7G: the H5 relationship as a scoped measurement-impact proposition: "a sensing
    limitation affected the measurement on the departure days". It never says what the household
    did: `resident_behaviour` stays unknown whatever the outcome.
    - an authorised impairment finding covering a departure day supports impact on those days;
    - authorised confirmations covering every departure day contradict it (the departure was
      measured with working sensing);
    - otherwise it stays unresolved, listing the days still unverified."""
    days = list(change.get("departure_days") or [])
    impaired = sorted(d for d in days if day_coverage.get(d, {}).get("status") == "impaired")
    confirmed = sorted(d for d in days if day_coverage.get(d, {}).get("status") == "confirmed")
    unverified = sorted(set(days) - set(impaired) - set(confirmed))
    scope = {"kind": "measurement_impact", "departure_days": days, "impaired_days": impaired,
             "confirmed_days": confirmed, "unverified_days": unverified, "resident_behaviour": "unknown"}
    if presence["status"] == "contradicted":
        return {**relationship, "scope": scope}
    if impaired:
        # Verified only when every departure day was found impaired; a partial finding supports
        # impact on the named days without explaining the change as a whole.
        whole = not unverified and not confirmed
        ids = sorted({i for d in impaired for i in day_coverage[d]["ids"]})
        st = _state(ids, sorted(relationship["contradicting"]), whole and presence["status"] == "independently_verified", "")
        why = "verified_impairment_on_all_departure_days" if whole else "verified_impairment_on_some_departure_days"
        return {**st, "reason": st["reason"] or why, "scope": scope}
    if days and not unverified:
        ids = sorted({i for d in confirmed for i in day_coverage[d]["ids"]})
        st = _state([], ids, False, "")
        return {**st, "reason": st["reason"] or "coverage_confirmed_on_departure_days", "scope": scope}
    return {**relationship, "scope": scope}


def _gap(fam: str, part: str, st: dict, entry: dict, ctx: dict, change: dict) -> dict:
    unverified = [u["id"] for u in ctx["unverified"] if fam in u["families"]
                  and u["predicate"] in FACTOR_PREDICATES]
    if fam == "H6":
        kind, addressable = "outside_model", False
    elif st["reason"] == "conflicting_evidence":
        kind, addressable = "conflicting_evidence", True
    elif unverified and part == "presence":
        kind, addressable = "unverified_context", True
    elif fam == "H5":
        kind, addressable = "missing_sensing_verification", True
    elif fam == "H1" and entry["applicability"] == "undetermined":
        kind, addressable = "not_establishable_by_modality", False   # ambient sensing cannot attribute
    else:
        kind, addressable = "missing_information", True
    return {"gap_id": f"{fam}:{part}", "family": fam, "part": part, "kind": kind, "addressable": addressable,
            "reason": st["reason"], "supporting": st["supporting"], "contradicting": st["contradicting"],
            "unverified": unverified if part == "presence" else [],
            **({"departure_days": list(change.get("departure_days") or [])} if fam == "H5" and part == "relationship"
               else {}),
            "requirement": REQUIREMENTS[fam]["presence" if part == "presence" else "relationship"],
            "spaces": list(change.get("spaces") or []), "interval": list(change["interval"]),
            "applicability": entry["applicability"]}


def _dedupe(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in rows:
        k = (r["evidence_id"], r["family"], r["part"], r["role"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return sorted(out, key=lambda r: (r["family"] or "", r["part"] or "", r["role"], r["evidence_id"]))
