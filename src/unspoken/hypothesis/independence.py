"""Evidence independence and circular corroboration. Pure.

Reads the Phase 4 `shared_ancestry` result (graph traversal over exact versions) and the context
facts' reporters. It never claims more than the graph shows:

    known_shared_evidence   the two share raw or derived evidence
    known_shared_source     they share a channel (physical device) or a human reporter
    shared_coverage_basis   they rest on the same coverage records
    no_known_overlap        lineage is complete and nothing is shared: NOT independence
    independence_unknown    lineage incomplete or provenance missing
    verified_independent    only with an authorised IndependenceVerification naming the two
                            sources, valid for the household at the time, and only over a pair
                            that is otherwise no_known_overlap (verification never overrides a
                            known overlap or an unknown)

The graph categories come from Phase 4's `trace.lineage.overlap_status` (one rule, not two copies);
this module adds the reporter basis and the scoped verification. Phase 4's deprecated
`independent_direct_sources` field is never read.

Corroboration groups merge every pair that is not `no_known_overlap` (unknown counts as shared:
conservative). The number of groups is reported as `known_distinct_groups`, never as a number of
independent sources. `independence_claimed` is true only when every pair across groups carries a
scoped independence verification.
"""
from __future__ import annotations

from ..trace.lineage import overlap_status

CATEGORIES = ("known_shared_evidence", "known_shared_source", "shared_coverage_basis", "no_known_overlap",
              "independence_unknown", "verified_independent")
# Derived from a hypothesis or downstream of it: never support for a hypothesis (no circularity).
DOWNSTREAM_LABELS = ("HypothesisAssessment", "Hypothesis", "EvidenceRecommendation", "EvidenceRequest",
                     "DecisionVersion", "CareCase", "Notification")


def interpret(pair: dict, verified_pairs: frozenset = frozenset()) -> str:
    """Category of one `shared_ancestry` pair."""
    cat = overlap_status(pair)
    if cat != "no_known_overlap":
        return cat
    if (pair["a"], pair["b"]) in verified_pairs or (pair["b"], pair["a"]) in verified_pairs:
        return "verified_independent"
    return "no_known_overlap"


def reporter_pairs(facts: list[dict], verify=None) -> list[dict]:
    """Pairs of context facts from the same human reporter (a shared source), and pairs where
    either has no recorded reporter (unknown). `verify(reporter_a, reporter_b, at)` returns the id
    of a qualifying independence verification or None; it is consulted only for no_known_overlap."""
    out = []
    fs = sorted(facts, key=lambda f: f["id"])
    for i, a in enumerate(fs):
        for b in fs[i + 1:]:
            ra, rb = a.get("reported_by"), b.get("reported_by")
            if not ra or not rb:
                cat = "independence_unknown"
            elif ra == rb:
                cat = "known_shared_source"
            else:
                cat = "no_known_overlap"
            row = {"a": a["id"], "b": b["id"], "category": cat, "basis": "reporter"}
            if cat == "no_known_overlap" and verify is not None:
                at = max(a["available_at_utc"], b["available_at_utc"])
                vid = verify(ra, rb, at)
                if vid:
                    row.update(category="verified_independent", verification_id=vid)
            out.append(row)
    return out


def groups(ids: list[str], categorised: list[dict]) -> dict:
    """Union every pair that is not known to be separate. Returns the groups and the pairs."""
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    seen = set()
    for p in categorised:
        if p["a"] in parent and p["b"] in parent:
            seen.add(frozenset((p["a"], p["b"])))
            if p["category"] not in ("no_known_overlap", "verified_independent"):
                parent[find(p["a"])] = find(p["b"])
    # A pair the analysis never looked at is unknown, not separate.
    for i, a in enumerate(sorted(ids)):
        for b in sorted(ids)[i + 1:]:
            if frozenset((a, b)) not in seen:
                parent[find(a)] = find(b)
    g: dict[str, list[str]] = {}
    for i in ids:
        g.setdefault(find(i), []).append(i)
    out = sorted(sorted(v) for v in g.values())
    # Independence is claimed only when every pair across groups carries a scoped verification.
    cat = {frozenset((p["a"], p["b"])): p["category"] for p in categorised}
    gid = {i: k for k, grp in enumerate(out) for i in grp}
    across = [cat.get(frozenset((a, b))) for i, a in enumerate(sorted(ids)) for b in sorted(ids)[i + 1:]
              if gid[a] != gid[b]]
    claimed = bool(across) and all(c == "verified_independent" for c in across)
    return {"groups": out, "known_distinct_groups": len(out), "independence_claimed": claimed,
            "verified_pairs": sorted([p["a"], p["b"]] for p in categorised if p["category"] == "verified_independent")}


def circular(inputs: dict[str, list[str]]) -> list[dict]:
    """Inputs whose lineage passes through a hypothesis or anything downstream of one.
    `inputs`: evidence id -> labels found in its lineage (itself included)."""
    return [{"id": i, "reason": "circular_corroboration"} for i, labels in sorted(inputs.items())
            if set(labels) & set(DOWNSTREAM_LABELS)]
