"""Pure observability logic: no store, no clock, no I/O.

Inputs are rows as the View returns them (dicts with `*_utc` datetimes); outputs are plain
dicts. The same function on the same rows gives the same answer, which is what makes the
Relate and SQLite runs comparable.

Three questions are kept apart (Intelligence Specification v0.2 §7):
- what was recorded            -> observation result  (detected / not_detected / no_record / invalid)
- what could have been observed -> capability         (verified_available / partial / unavailable / unknown / not_applicable)
- what that supports            -> proposition status (supported / contradicted / unresolved / independently_verified)

Coverage is resolved per channel and per segment. Segment boundaries are every start or end
of a placement, coverage window or device status that falls inside the requested window,
so a summary never hides a change of state. Heartbeats and link status are reported as
`communication`; they never raise capability. Missing data is never counted as zero activity.
"""
from __future__ import annotations

import datetime as dt
from typing import Iterable

RULE_VERSION = "obs/0.1"
U = "_utc"

# --------------------------------------------------------------------------- predicates
# A predicate names the proposition and the evidence it needs. Only `detected_in_scope` is an
# observation-level claim this engine can support; every resident-level predicate needs evidence
# this phase cannot have (identity, validated measurement, independent verification), so it
# always stays unresolved here. That is a rule, not a default: see `evaluate`.
OBSERVATION_PREDICATES = ("detected_in_scope",)
RESIDENT_PREDICATES = {
    # predicate: (missing requirements, reasons beyond attribution)
    "resident_inactive": (("actor_identity", "verified_detection_coverage"), ()),
    "resident_location_now": (("actor_identity", "continuous_presence_measurement"), ()),
    "resident_safe": (("actor_identity", "independent_verification"), ("property_not_measurable",)),
    "fall_occurred": (("actor_identity", "validated_fall_measurement"), ("property_not_measurable",)),
    "health_concern": (("actor_identity", "clinical_assessment"), ("property_not_measurable",)),
}
PREDICATES = OBSERVATION_PREDICATES + tuple(RESIDENT_PREDICATES)


def _t(row: dict, base: str) -> dt.datetime | None:
    return row.get(base + U)


def _overlap(a0, a1, b0, b1) -> bool:
    """Half-open overlap of [a0, a1) with [b0, b1); `a1=None` is open-ended. An instant
    (a0 == a1) overlaps when it lies in [b0, b1)."""
    if a1 is not None and a0 == a1:
        return b0 <= a0 < b1
    return a0 < b1 and (a1 is None or a1 > b0)


def _meet(a0, a1, b0, b1) -> bool:
    """Do two closed-or-instant event intervals share a moment? Used only to find a detection
    and an explicit negative about the same time."""
    if a0 == a1 and b0 == b1:
        return a0 == b0
    if a0 == a1:
        return b0 <= a0 < b1
    if b0 == b1:
        return a0 <= b0 < a1
    return a0 < b1 and b0 < a1


def _covers(r0, r1, s0, s1) -> bool:
    """Does [r0, r1) cover all of [s0, s1)?"""
    return r0 <= s0 and (r1 is None or r1 >= s1)


# --------------------------------------------------------------------------- segments
def boundaries(start: dt.datetime, end: dt.datetime, rows: Iterable[tuple[dt.datetime | None, dt.datetime | None]]):
    cuts = {start, end}
    for a, b in rows:
        for x in (a, b):
            if x is not None and start < x < end:
                cuts.add(x)
    cuts = sorted(cuts)
    return list(zip(cuts, cuts[1:]))


def _placement_in(placements: list[dict], s0, s1, scope: str) -> tuple[str, list[str], list[str]]:
    """-> (state, basis ids, missing). state: ok | partial | unknown | elsewhere | conflict."""
    hits = [p for p in placements if _covers(_t(p, "valid_from"), _t(p, "valid_to"), s0, s1)]
    if not hits:
        return "unknown", [], ["verified_placement"]
    where = {p["spatial_scope"] for p in hits}
    ids = [p["id"] for p in hits]
    if len(where) > 1:
        return "conflict", ids, ["verified_placement"]
    if scope not in where:
        return "elsewhere", ids, []
    p = hits[0] if len(hits) == 1 else None
    extents = {h["extent"] for h in hits}
    # Owner ruling (gate 1): a reported location (`source_reported`) is context, not placement
    # evidence. Only an independently verified placement establishes coverage of a space, or
    # places a channel there for its detections.
    verified = all(h["verification_state"] == "independently_verified" for h in hits)
    if p is None and len(extents) > 1:
        return "conflict", ids, ["verified_placement"]
    extent = extents.pop()
    if extent == "unknown" or not verified:
        return "unknown", ids, ["verified_placement"]
    return ("ok" if extent == "full" else "partial"), ids, []


def _measurement(coverages: list[dict], s0, s1) -> tuple[str, list[str]]:
    """-> (verified | partial | unavailable | not_applicable | unknown | conflict, ids).
    An explicit failure and a usable declaration for the same segment are a conflict, kept as
    such; neither wins by order of arrival."""
    hits = [c for c in coverages if _overlap(_t(c, "event_start"), _t(c, "event_end"), s0, s1)]
    states = {c["status"] for c in hits}
    ids = [c["id"] for c in hits]
    if "unavailable" in states and states & {"verified_available", "partial"}:
        return "conflict", ids
    for state, name in (("unavailable", "unavailable"), ("not_applicable", "not_applicable"),
                        ("partial", "partial"), ("verified_available", "verified")):
        if state in states:
            return name, ids
    return "unknown", ids


def _status(statuses: list[dict], dimension: str, s0, s1) -> tuple[str, list[str]]:
    """-> (ok | failed | unknown | conflict, ids) for one dimension."""
    hits = [x for x in statuses if x["dimension"] == dimension
            and _overlap(_t(x, "event_start"), _t(x, "event_end"), s0, s1)]
    states = {x["state"] for x in hits} - {"unknown"}
    ids = [x["id"] for x in hits]
    if {"ok", "failed"} <= states:
        return "conflict", ids
    return (states.pop() if states else "unknown"), ids


def channel_segment(channel: dict, prop: str, scope: str, placements, coverages, statuses, s0, s1) -> dict:
    """Capability of one channel for one property, space and segment."""
    out = {"channel_id": channel["id"], "basis_ids": [], "reasons": [], "missing": []}
    comm, comm_ids = _status(statuses, "communication", s0, s1)
    out["communication"] = {"ok": "connected", "failed": "disconnected"}.get(comm, "unknown")
    out["basis_ids"] += comm_ids
    if channel["detectable_property"] != prop:
        return {**out, "capability": "not_applicable", "reasons": ["property_not_measurable"], "completeness": "unknown"}
    place, place_ids, place_missing = _placement_in(placements, s0, s1, scope)
    out["basis_ids"] += place_ids
    # Only a placement that names this space lets the channel's records speak for it. With no
    # placement, or a conflicting one, the channel may limit capability (unknown) but its
    # detections are not evidence about this space. Gate 1 (owner boundary, I-17): a placement
    # of unknown extent or marked `unverified` does not place the channel either; it cannot
    # establish a definite spatial fact. (`source_reported` still counts: owner decision I-17.)
    out["placed"] = place in ("ok", "partial")
    if place == "elsewhere":
        return {**out, "capability": "not_applicable", "reasons": ["outside_spatial_scope"], "completeness": "unknown"}
    meas, meas_ids = _measurement(coverages, s0, s1)
    comp, comp_ids = _status(statuses, "completeness", s0, s1)
    out["basis_ids"] += meas_ids + comp_ids
    out["completeness"] = {"ok": "complete", "failed": "incomplete"}.get(comp, "unknown")
    if meas == "not_applicable":
        return {**out, "capability": "not_applicable", "reasons": ["property_not_measurable"]}
    if "conflict" in (place, meas, comp):
        return {**out, "capability": "unknown", "reasons": ["conflicting_evidence"],
                "missing": ["conflict_resolution"]}
    if meas == "unavailable":
        return {**out, "capability": "unavailable", "reasons": ["coverage_gap"]}
    if comp == "failed":
        return {**out, "capability": "unavailable", "reasons": ["source_not_collected"]}
    missing = list(place_missing)
    if meas == "unknown":
        missing.append("verified_measurement_coverage")
    if comp == "unknown":
        missing.append("complete_receipt")
    if missing:
        return {**out, "capability": "unknown", "reasons": ["coverage_gap"], "missing": missing}
    if meas == "verified" and place == "ok":
        return {**out, "capability": "verified_available"}
    return {**out, "capability": "partial", "reasons": ["coverage_gap"]}


def combine(parts: list[dict], mode: str) -> str:
    """Capability of a space from its channels in one segment. Channels that do not apply are
    left out; whether one channel suffices (union) or all are needed (all) is the caller's
    declaration, never assumed."""
    caps = [p["capability"] for p in parts if p["capability"] != "not_applicable"]
    if not caps:
        return "not_applicable"
    if mode == "union":
        for c in ("verified_available", "partial"):
            if c in caps:
                return c
        return "unavailable" if set(caps) == {"unavailable"} else "unknown"
    if set(caps) == {"verified_available"}:
        return "verified_available"
    if set(caps) == {"unavailable"}:
        return "unavailable"
    if "unknown" in caps and not set(caps) & {"verified_available", "partial"}:
        return "unknown"
    return "partial"


def summarise(states: list[str]) -> str:
    """Window capability from its segments (Observability spec §7.2; proposed rule, owner review)."""
    applicable = [s for s in states if s != "not_applicable"]
    if not applicable:
        return "not_applicable"
    kinds = set(applicable)
    if kinds == {"verified_available"}:
        return "verified_available"
    if kinds == {"unavailable"}:
        return "unavailable"
    if "verified_available" in kinds or "partial" in kinds:
        return "partial"
    return "unknown"


def _fold(values: list[str], all_same: dict[str, str], default: str, mixed: str) -> str:
    kinds = set(values)
    if len(kinds) == 1:
        return all_same.get(kinds.pop(), default)
    return mixed


def resolve_coverage(*, channels: list[dict], prop: str, scope: str, start, end, placements: dict,
                     coverages: dict, statuses: dict, mode: str) -> dict:
    """Ordered, non-overlapping segments with their capability, and a window summary.
    `placements`, `coverages`, `statuses`: channel id -> rows."""
    with_prop = [c for c in channels if c["detectable_property"] == prop]
    rows = []
    for c in with_prop:
        rows += [(_t(p, "valid_from"), _t(p, "valid_to")) for p in placements.get(c["id"], [])]
        rows += [(_t(x, "event_start"), _t(x, "event_end")) for x in coverages.get(c["id"], []) + statuses.get(c["id"], [])]
    segments, basis = [], []
    for s0, s1 in boundaries(start, end, rows):
        parts = [channel_segment(c, prop, scope, placements.get(c["id"], []), coverages.get(c["id"], []),
                                 statuses.get(c["id"], []), s0, s1) for c in with_prop]
        applicable = [p for p in parts if p["capability"] != "not_applicable"]
        if not channels:
            cap, reasons, missing = "unknown", ["coverage_gap"], ["channel_registry"]
        elif not with_prop:
            cap, reasons, missing = "not_applicable", ["property_not_measurable"], []
        elif not applicable:
            # Channels exist for the property but none is known to be in this space: unknown,
            # never "nothing happened here".
            cap, reasons, missing = "unknown", ["coverage_gap"], ["channel_in_scope"]
        else:
            cap = combine(parts, mode)
            reasons = sorted({r for p in applicable for r in p["reasons"]}) if cap != "verified_available" else []
            missing = sorted({m for p in applicable for m in p["missing"]}) if cap != "verified_available" else []
        seg = {"start": s0, "end": s1, "capability": cap, "reasons": reasons, "missing": missing,
               "communication": _fold([p["communication"] for p in applicable] or ["unknown"],
                                      {"connected": "connected", "disconnected": "disconnected"}, "unknown", "mixed"),
               "completeness": _fold([p["completeness"] for p in applicable] or ["unknown"],
                                     {"complete": "complete"}, "unknown",
                                     "incomplete" if any(p["completeness"] == "incomplete" for p in applicable) else "unknown"),
               "channels": [{"channel_id": p["channel_id"], "capability": p["capability"], "reasons": p["reasons"]}
                            for p in parts],
               "applicable_channels": sorted(p["channel_id"] for p in applicable),
               "placed_channels": sorted(p["channel_id"] for p in applicable if p.get("placed"))}
        if any(p["completeness"] == "incomplete" for p in applicable):
            seg["completeness"] = "incomplete"
        segments.append(seg)
        basis += [i for p in parts for i in p["basis_ids"]]
    states = [s["capability"] for s in segments]
    durations: dict[str, float] = {}
    for s in segments:
        durations[s["capability"]] = durations.get(s["capability"], 0.0) + (s["end"] - s["start"]).total_seconds()
    comms = [s["communication"] for s in segments]
    comps = [s["completeness"] for s in segments if s["capability"] != "not_applicable"] or ["unknown"]
    return {
        "segments": segments,
        "capability": summarise(states),
        "communication_status": _fold(comms, {"connected": "connected", "disconnected": "disconnected",
                                              "unknown": "unknown"}, "unknown", "mixed"),
        "aggregate_completeness": "complete" if set(comps) == {"complete"} else
                                  ("incomplete" if "incomplete" in comps else "unknown"),
        "durations_s": {k: durations[k] for k in sorted(durations)},
        "basis_ids": sorted(set(basis)),
        "reasons": sorted({r for s in segments for r in s["reasons"]}),
        "missing": sorted({m for s in segments for m in s["missing"]}),
    }


# --------------------------------------------------------------------------- reducer
def _segment_of(segments: list[dict], t: dt.datetime) -> dict | None:
    for s in segments:
        if s["start"] <= t < s["end"]:
            return s
    return None


def reduce_observations(observations: list[dict], coverage: dict, start, end) -> dict:
    """Classify eligible observation rows and decide the window's observation result.

    An observation counts only if its channel applies to the requested space at its time.
    `not_detected` needs every applicable segment of the window verified, which includes a
    complete receipt; a zero count of *received* events is reported as such, never as zero
    activity."""
    segs = coverage["segments"]
    classes = {"detected": [], "negative": [], "declared_missing": [], "invalid": [], "unusable": [], "unplaced": []}
    for o in observations:
        t0 = max(_t(o, "event_start"), start)
        seg = _segment_of(segs, t0)
        if seg is None or o["channel_id"] not in seg["placed_channels"]:
            classes["unplaced"].append(o)
            continue
        if o["result"] == "invalid":
            classes["invalid"].append(o)
        elif o["result"] == "no_record":
            classes["declared_missing"].append(o)      # a source saying "no data here": missingness, not a negative
        elif o["quality"] != "ok":
            classes["unusable"].append(o)              # imputed or suspect values support nothing
        elif o["result"] == "detected":
            classes["detected"].append(o)
        else:
            classes["negative"].append(o)
    conflicts = sorted({(d["id"], n["id"]) for d in classes["detected"] for n in classes["negative"]
                        if _meet(_t(d, "event_start"), _t(d, "event_end"), _t(n, "event_start"), _t(n, "event_end"))})
    # Verified coverage says the channel could have recorded; an invalid record, a source saying it
    # did not collect, or an imputed/suspect value inside the window says it may not have. Then no
    # negative is asserted (Intelligence Spec §7: missing or invalid data is not absence).
    clean = not (classes["invalid"] or classes["declared_missing"] or classes["unusable"])
    if classes["detected"]:
        result = "detected"
    elif coverage["capability"] == "verified_available" and clean:
        result = "not_detected"
    elif classes["invalid"]:
        result = "invalid"
    else:
        result = "no_record"
    verified_sub: list[tuple] = []
    for s in segs:
        if s["capability"] != "verified_available":
            continue
        if verified_sub and verified_sub[-1][1] == s["start"]:
            verified_sub[-1] = (verified_sub[-1][0], s["end"])      # adjacent verified segments are one stretch
        else:
            verified_sub.append((s["start"], s["end"]))
    ids = {k: sorted(o["id"] for o in v) for k, v in classes.items()}
    counts = {"received_detections": len(classes["detected"]), "explicit_negatives": len(classes["negative"]),
              "declared_missing": len(classes["declared_missing"]), "invalid": len(classes["invalid"]),
              "unusable": len(classes["unusable"]), "outside_scope_or_unplaced": len(classes["unplaced"])}
    return {"result": result, "ids": ids, "counts": counts, "conflicts": [list(c) for c in conflicts],
            "verified_subwindows": verified_sub}


# --------------------------------------------------------------------------- propositions
# Who may independently verify an observation-level fact. Not the resident (self-report is a
# report, not an independent check), not the system that produced the data, not a fixture author.
INDEPENDENT_ROLES = ("caregiver", "clinician", "operator")


def verifies(c: dict, predicate: str, spatial_scope: str, prop: str | None) -> bool:
    """Does context fact `c` independently verify `predicate` for this space and property?

    A populated `verification_state` is not enough: the fact must also come from an
    independent role, name the space, and name the property. The ingest contract has no
    property field for context facts yet, so no fact can name it and this returns False until
    the contract carries one (owner decision; see docs/v2/review/observability/)."""
    return (c["predicate"] == predicate and c.get("value_text") == spatial_scope
            and c["verification_state"] == "independently_verified" and c.get("source_role") in INDEPENDENT_ROLES
            and prop is not None and c.get("property") == prop)


def evaluate(predicate: str, coverage: dict, reduced: dict, context: list[dict], spatial_scope: str,
             prop: str | None = None) -> dict:
    """One scoped proposition from the evidence. Returns status, reasons, missing requirements
    and the evidence ids in each role."""
    ids = reduced["ids"]
    considered = ids["invalid"] + ids["declared_missing"] + ids["unusable"]
    out = {"supporting_ids": [], "contradicting_ids": [], "context_ids": sorted(considered),
           "uncertainty_reasons": [], "missing_requirements": []}
    if predicate in RESIDENT_PREDICATES:
        # A household signal is not a resident's action; absence of records is not inactivity.
        need, extra = RESIDENT_PREDICATES[predicate]
        reasons = {"attribution_unknown", *extra}
        if coverage["capability"] != "verified_available":
            reasons.add("coverage_gap")
        out.update(status="unresolved", uncertainty_reasons=sorted(reasons),
                   missing_requirements=sorted(set(need) | set(coverage["missing"])),
                   context_ids=sorted(considered + ids["detected"] + ids["negative"]))
        return _cite_all(out, ids)
    if predicate != "detected_in_scope":
        raise ValueError(predicate)
    verified = [c for c in context if verifies(c, predicate, spatial_scope, prop)]
    # A report about this predicate and space that does not qualify is still cited as context.
    reported = [c["id"] for c in context if c["predicate"] == predicate and c.get("value_text") == spatial_scope]
    out["context_ids"] = sorted(set(considered + reported))
    result = reduced["result"]
    if reduced["conflicts"]:
        out.update(status="unresolved", supporting_ids=ids["detected"], contradicting_ids=ids["negative"],
                   uncertainty_reasons=["conflicting_evidence"], missing_requirements=["conflict_resolution"])
    elif result == "detected":
        out.update(status="independently_verified" if verified else "supported", supporting_ids=ids["detected"])
    elif result == "not_detected":
        if verified:
            out.update(status="unresolved", supporting_ids=[c["id"] for c in verified],
                       contradicting_ids=ids["negative"], uncertainty_reasons=["conflicting_evidence"],
                       missing_requirements=["conflict_resolution"])
        else:
            out.update(status="contradicted", contradicting_ids=ids["negative"])
    else:
        reasons = set(coverage["reasons"]) or {"insufficient_evidence"}
        if result == "invalid":
            reasons.add("insufficient_evidence")
        if ids["declared_missing"]:
            reasons.add("source_not_collected")
        out.update(status="unresolved", uncertainty_reasons=sorted(reasons & _REASONS),
                   missing_requirements=coverage["missing"] or ["valid_observation"])
        if not out["uncertainty_reasons"]:
            out["uncertainty_reasons"] = ["insufficient_evidence"]
    return _cite_all(out, ids)


def _cite_all(out: dict, ids: dict) -> dict:
    """Every observation the reducer classified and counted is in exactly one place in the
    lineage: a negative that did not contradict, or a record outside the space, is context.
    Otherwise a count could rest on evidence the dependency graph does not hold."""
    everything = {i for v in ids.values() for i in v}
    rest = everything - set(out["supporting_ids"]) - set(out["contradicting_ids"])
    return {**out, "context_ids": sorted(set(out["context_ids"]) | rest)}


_REASONS = {"coverage_gap", "insufficient_evidence", "conflicting_evidence", "timing_uncertain", "attribution_unknown",
            "indistinguishable", "property_not_measurable", "stale", "source_not_collected"}
