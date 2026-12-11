"""Sensor capability planning (Phase 7F). A Pareto comparison: no weighted score.

Intelligence spec v0.2 §13: "Rank prospective hardware by expected unresolved-question coverage,
feasibility, privacy, cost and evidence quality; no invented coverage percentages."

- Unresolved-question coverage is a SET of the self-audit's addressable gaps that a candidate
  could address (its property and space match the gap's need). It is never a percentage, and
  only sets are compared (subset), never sizes from different gaps.
- Feasibility, privacy intrusion, cost and evidence quality are ordinal bands. `unknown` stays
  unknown: a comparison on that dimension is not made, so dominance cannot be concluded and the
  two candidates are incomparable. Unknown is never treated as best or worst.
- Evidence quality comes from the scientific registry's review state for the modality when one
  is given (`reviewed_for_scope` > `candidate_unreviewed`); never from a grade turned into a weight.
- What-if: `capability_records` turns a candidate into hypothetical channel, placement and
  coverage records for a `capability` What-if operation, so the same engines show which gaps
  would actually change. That simulation is labelled hypothetical, like every What-if result.
"""
from __future__ import annotations

RULE = "capability-planning/0.1-synthetic"
ORDER = {
    "feasibility": ("low", "medium", "high"),                  # higher is better
    "privacy_intrusion": ("high", "medium", "low"),           # less intrusive is better
    "cost_band": ("high", "medium", "low"),                   # cheaper is better
    "evidence_quality": ("candidate_unreviewed", "limited", "reviewed_for_scope"),
}
DIMENSIONS = ("unresolved_coverage",) + tuple(ORDER)


def gaps_addressed(candidate: dict, gaps: list[dict]) -> frozenset[str] | None:
    """Ids of the addressable gaps whose needed property and space the candidate senses.
    None (unknown) when a gap's need is not stated: no guessing."""
    out = set()
    for g in gaps:
        if g.get("addressable") is False:
            continue
        need_p, need_s = g.get("needs_property"), g.get("needs_space")
        if need_p is None:
            return None
        if need_p == candidate["property"] and (need_s is None or need_s in candidate.get("spaces", ())):
            out.add(g["id"])
    return frozenset(out)


def _cmp(dim: str, a, b) -> int | None:
    """+1 if a is better, -1 if worse, 0 if equal, None if not comparable (unknown)."""
    if a is None or b is None or a == "unknown" or b == "unknown":
        return None
    if dim == "unresolved_coverage":
        if a == b:
            return 0
        return 1 if a > b else -1 if a < b else None        # proper superset / subset / incomparable sets
    o = ORDER[dim]
    if a not in o or b not in o:
        return None
    return (o.index(a) > o.index(b)) - (o.index(a) < o.index(b))


def dominates(a: dict, b: dict) -> tuple[bool, list[str]]:
    """a dominates b: comparable and at least as good on every dimension, better on one."""
    better = []
    for d in DIMENSIONS:
        c = _cmp(d, a[d], b[d])
        if c is None or c < 0:
            return False, []
        if c > 0:
            better.append(d)
    return bool(better), better


def plan(candidates: list[dict], gaps: list[dict], *, evidence_quality: dict[str, str] | None = None) -> dict:
    """Profile each candidate and return the Pareto frontier. Pure and deterministic."""
    prof = []
    for c in sorted(candidates, key=lambda c: c["id"]):
        cov = gaps_addressed(c, gaps)
        eq = (evidence_quality or {}).get(c["modality"], c.get("evidence_quality", "unknown"))
        prof.append({"id": c["id"], "modality": c["modality"], "property": c["property"],
                     "spaces": sorted(c.get("spaces", ())),
                     "unresolved_coverage": cov, "feasibility": c.get("feasibility", "unknown"),
                     "privacy_intrusion": c.get("privacy_intrusion", "unknown"),
                     "cost_band": c.get("cost_band", "unknown"), "evidence_quality": eq})
    dominated = {}
    for a in prof:
        for b in prof:
            if a is not b:
                ok, dims = dominates(a, b)
                if ok:
                    dominated.setdefault(b["id"], []).append({"by": a["id"], "better_on": dims})
    unknown = {p["id"]: sorted(d for d in DIMENSIONS if p[d] is None or p[d] == "unknown") for p in prof}
    out = []
    for p in prof:
        out.append({**p, "unresolved_coverage": None if p["unresolved_coverage"] is None
                    else sorted(p["unresolved_coverage"]),
                    "unknown_dimensions": unknown[p["id"]], "dominated_by": dominated.get(p["id"], [])})
    return {"rule": RULE, "method": "pareto_no_weighted_score", "dimensions": list(DIMENSIONS),
            "candidates": out, "frontier": [p["id"] for p in out if not p["dominated_by"]],
            "statement": "a frontier is a set of trade-offs, not a ranking; unknown dimensions are not compared"}


def capability_records(candidate: dict, *, release: str, home: str, valid_from: str, cover_from: str,
                       cover_to: str, dataset_id: str = "synthetic") -> list[dict]:
    """Hypothetical channel, placement and coverage records for a `capability` What-if."""
    base = {"contract": "unspoken.ingest/1", "origin": "SYNTHETIC_LAB", "dataset_id": dataset_id, "release": release}
    ch = f"whatif-{candidate['id']}"
    out = [{**base, "entity_type": "channel", "source_key": ch, "modality": candidate["modality"],
            "detectable_property": candidate["property"], "subject_scope": {"kind": "household", "key": home},
            "available_at": valid_from, "availability_basis": "fixture"}]
    for i, space in enumerate(sorted(candidate.get("spaces", ()))):
        out.append({**base, "entity_type": "placement", "source_key": f"{ch}-p{i}", "channel_key": ch,
                    "spatial_scope": space, "extent": "full", "valid_from": valid_from, "available_at": valid_from,
                    "availability_basis": "fixture", "verification_state": "unverified", "source_role": "operator"})
    out.append({**base, "entity_type": "coverage", "source_key": f"{ch}-cov", "channel_key": ch,
                "status": "verified_available", "basis": "fixture_declared", "event_start": cover_from,
                "event_end": cover_to, "available_at": cover_to, "availability_basis": "fixture"})
    return out
