"""Evidence independence and circular corroboration. Pure.

Reads the Phase 4 `shared_ancestry` result (graph traversal over exact versions) and the context
facts' reporters. It never claims more than the graph shows:

    known_shared_evidence   the two share raw or derived evidence
    known_shared_source     they share a channel (physical device) or a human reporter
    shared_coverage_basis   they rest on the same coverage records
    no_known_overlap        lineage is complete and nothing is shared: NOT independence
    independence_unknown    lineage incomplete or provenance missing
    verified_independent    only with an explicit independence verification for that pair
                            and scope (none exists in this rule version)

Phase 4's `independent_direct_sources` field is read as `no_known_overlap` only.

Corroboration groups merge every pair that is not `no_known_overlap` (unknown counts as shared:
conservative). The number of groups is reported as `known_distinct_groups`, never as a number of
independent sources, and `independence_claimed` stays false.
"""
from __future__ import annotations

CATEGORIES = ("known_shared_evidence", "known_shared_source", "shared_coverage_basis", "no_known_overlap",
              "independence_unknown", "verified_independent")
# Derived from a hypothesis or downstream of it: never support for a hypothesis (no circularity).
DOWNSTREAM_LABELS = ("HypothesisAssessment", "EvidenceRecommendation", "DecisionVersion", "CareCase",
                     "Notification")


def interpret(pair: dict, verified_pairs: frozenset = frozenset()) -> str:
    """Category of one `shared_ancestry` pair."""
    if not pair.get("lineage_complete"):
        return "independence_unknown"
    if pair.get("shared_evidence") or pair.get("shared_derived"):
        return "known_shared_evidence"
    if pair.get("shared_direct_channels") or pair.get("shared_channels"):
        return "known_shared_source"
    if pair.get("shares_coverage_basis"):
        return "shared_coverage_basis"
    if (pair["a"], pair["b"]) in verified_pairs or (pair["b"], pair["a"]) in verified_pairs:
        return "verified_independent"
    return "no_known_overlap"


def reporter_pairs(facts: list[dict]) -> list[dict]:
    """Pairs of context facts from the same human reporter (a shared source), and pairs where
    either has no recorded reporter (unknown)."""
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
            out.append({"a": a["id"], "b": b["id"], "category": cat, "basis": "reporter"})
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
    return {"groups": out, "known_distinct_groups": len(out), "independence_claimed": False}


def circular(inputs: dict[str, list[str]]) -> list[dict]:
    """Inputs whose lineage passes through a hypothesis or anything downstream of one.
    `inputs`: evidence id -> labels found in its lineage (itself included)."""
    return [{"id": i, "reason": "circular_corroboration"} for i, labels in sorted(inputs.items())
            if set(labels) & set(DOWNSTREAM_LABELS)]
