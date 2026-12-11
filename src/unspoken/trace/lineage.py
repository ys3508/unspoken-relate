"""Exact evidence lineage (Phase 4 TRACE, provisional until Gate 1 passes).

A derived version (ObservationAssessment, Feature, RoutineVersion, ChangeRecord) is traced
over the stored graph:

- `DEPENDS_ON` is the backbone, as for revision. Typed role edges, which parallel it, say what
  each input did. No traversal here writes anything, and nothing here revises anything.
- Every node is an exact version id. Nothing is resolved by logical id, so a newer version of
  an input never appears in an older version's lineage.
- Reads use the caller's grant, limited to the subject's household. An input the caller cannot
  read there (it no longer exists, or it is not this household's) is never read, named or
  traversed, and the two reasons are one category: `inputs_not_available_to_caller`, a single
  count (Gate 3, G3-08). A tombstone (the trace of an erasure) is `erased`, and its content is not shown.
- The knowledge horizon is checked. Each evidence node's journal ordering time must lie
  within the subject's `known_by`, which G1-R05 makes equivalent to the journal position
  `knowledge_seq`. Evidence that contributed must also be available by the subject's cut-off.
  Any breach is reported, never hidden.
"""
from __future__ import annotations

from typing import Any

from ..contracts.jsonio import canon_value
from ..governance.gateway import Grant

U = "_utc"
DERIVED = ("ObservationAssessment", "Feature", "RoutineVersion", "ChangeRecord", "DecisionVersion", "CareCase",
           "Notification", "Hypothesis", "EvidenceRecommendation", "EvidenceRequest",
           # Phase 7 R28: an executed investigation's recorded result; it depends on every input
           # version it read (DEPENDS_ON) and on the journalled execute event.
           "InvestigationFinding")

# role edge -> how the input contributed (the receipt groups by this)
ROLE = {
    "SUPPORTED_BY": "direct_support", "CONTRADICTED_BY": "direct_contradiction",
    "COVERAGE_BASIS": "coverage", "CONTEXT_FOR": "context", "READ_REGISTRY": "registry",
    "SUMMARISES": "derived_input", "BASELINE_FROM": "derived_input", "APPROVED_FROM": "derived_input",
    "COMPARED_AGAINST": "derived_input", "MONITORED": "derived_input", "EXCLUDED": "excluded",
    # Phase 5: a decision rests on the input versions behind each action class; a case version
    # records the decision version it follows, the care event it applied (reported, not
    # observed) and the grant that authorised the act (cited, never followed).
    "ACTION_BASIS": "derived_input", "DECIDED_BY": "derived_input", "FOR_DECISION": "derived_input",
    "APPLIED_EVENT": "reported_event", "AUTHORISED_BY": "authority",
    # Phase 6: a hypothesis rests on the change it explains and on the evidence for each part of
    # its proposition; a recommendation tests hypotheses and is constrained (never supported) by
    # open care obligations, which are cited and not followed.
    "ABOUT_CHANGE": "derived_input", "FACTOR_SUPPORTED_BY": "direct_support",
    "FACTOR_CONTRADICTED_BY": "direct_contradiction", "LINK_SUPPORTED_BY": "direct_support",
    "LINK_CONTRADICTED_BY": "direct_contradiction", "SENSING_BASIS": "coverage", "EXCLUDED_CONTEXT": "excluded",
    "TESTS": "derived_input", "CONSTRAINED_BY": "constraint",
    # Phase 6 completion: the coverage verifications an H5 hypothesis read (coverage evidence);
    # the independence verification behind a verified_independent pair (cited, never followed);
    # an evidence request acts on one exact recommendation version (cited, never followed: a later
    # revision of that recommendation is history, not a defect of the request), applies a journalled event,
    # and names the exact evidence versions supplied (cited as fulfilment, never as support).
    "COVERAGE_VERIFIED_BY": "coverage", "INDEPENDENCE_VERIFIED_BY": "independence_basis",
    "FOR_RECOMMENDATION": "acted_on", "APPLIED_REQUEST_EVENT": "reported_event", "FULFILLED_BY": "fulfilment",
}
# Inputs that did not contribute to the conclusion: cited, never followed further.
# Context, registry and excluded inputs are cited but never traced into: only CONTRIBUTING
# roles (or a plain dependency) are followed, see _followed().
CONTRIBUTING = {"direct_support", "direct_contradiction", "coverage", "derived_input", "reported_event"}
EDGE_TYPES = ("DEPENDS_ON",) + tuple(ROLE)


def _read(store, grant: Grant, ids: list[str], scope_id: str) -> tuple[dict[str, dict], set[str]]:
    """(readable nodes of the caller's household, ids not available to the caller). An id of another
    household and an id that does not exist are the same thing here: not available, never
    distinguished, never named to the caller. (Gate 3, G3-08.)"""
    if not ids:
        return {}, set()
    found = store.get_in_scope(grant, ids, scope_id)
    return found, {i for i in ids if i not in found}


def lineage(store, grant: Grant, subject_id: str, scope_id: str, *, max_nodes: int = 20_000) -> dict[str, Any]:
    """The exact lineage of one derived version.

    Returns `subject`, `nodes` (id -> {label, version, roles, depth, state, ...}), `edges`
    ([parent, child, [edge types]], between returned nodes only), `inputs_not_available_to_caller`
    and `horizon_breaches`.

    `inputs_not_available_to_caller` counts the inputs that edges of returned nodes name but the
    caller cannot read in this household: an input that no longer exists and an input of another
    household are one category, with no ids and no split (Gate 3, G3-08). Neither is traversed, so
    neither changes depth, node limits or anything else returned. Any such input makes the lineage
    incomplete for this caller: receipts and shared ancestry say so, without saying why."""
    # The subject is read in the caller's household: a caller without access to that household gets
    # the refusal (AccessDenied); a version of another household is answered exactly like one that
    # does not exist (Gate 3, G3-08). The store also admits no edge between two households
    # (`Store._check_subjects`), so engine-written lineage never reaches another household at all.
    top = store.get_in_scope(grant, [subject_id], scope_id)
    if subject_id not in top or top[subject_id]["label"] not in DERIVED:
        raise LookupError(f"no derived version {subject_id} in this household")
    subject = top[subject_id]
    raw: dict[str, dict] = {subject_id: subject}
    depth_of: dict[str, int] = {subject_id: 0}
    edges: dict[tuple[str, str], set[str]] = {}
    not_available: set[str] = set()
    expanded: set[str] = set()
    frontier = [subject_id]
    depth = 0

    def roles_of(c: str) -> list[str]:
        ts = {t for (s, d), tt in edges.items() if d == c and s in raw for t in tt if t != "DEPENDS_ON"}
        return sorted({ROLE[t] for t in ts}) or ["dependency"]

    while frontier:
        depth += 1
        expanded |= set(frontier)
        for t in EDGE_TYPES:
            for src, dst in store.edges_from(grant, frontier, (t,), scope_ids=[scope_id]):
                edges.setdefault((src, dst), set()).add(t)
        named = sorted({d for (s, d) in edges if s in frontier})
        new = [c for c in named if c not in raw and c not in not_available]
        got, missing = _read(store, grant, new, scope_id)
        not_available |= missing
        for c, n in got.items():
            raw[c] = n
            depth_of[c] = depth
        if len(raw) > max_nodes:
            raise RuntimeError(f"lineage of {subject_id} exceeds {max_nodes} nodes")
        # Follow a derived input once, and only if some parent used it as a contributing input
        # (an excluded day or a cited context fact did not shape the conclusion).
        frontier = [c for c in named if c in raw and c not in expanded and raw[c]["label"] in DERIVED
                    and _followed(roles_of(c))]
    nodes = {i: _entry(n, depth=depth_of[i], roles=[] if i == subject_id else roles_of(i)) for i, n in raw.items()}
    return {"subject": subject_id, "label": subject["label"], "nodes": nodes,
            "edges": sorted([s, d, sorted(ts)] for (s, d), ts in edges.items()
                            if s in raw and d in raw),
            "inputs_not_available_to_caller": len(not_available),
            "horizon_breaches": _breaches(subject, raw, nodes)}


def _followed(roles: list[str]) -> bool:
    """A derived input is traced further if it contributed, or if it is a plain dependency
    with no role edge (it is then on the revision backbone and cannot be assumed inert)."""
    return bool(set(roles) & CONTRIBUTING) or roles == ["dependency"]


def _entry(n: dict, *, depth: int, roles: list[str]) -> dict:
    state = "erased" if n["label"] == "Tombstone" else "stale" if n.get("stale") else "present"
    e = {"label": n["label"], "version": n.get("version"), "logical_id": n.get("logical_id"), "depth": depth,
         "roles": roles, "state": state}
    if state == "erased":
        return {"label": "Tombstone", "depth": depth, "roles": roles, "state": "erased"}   # no content
    for k in ("channel_id", "result", "quality", "status", "stage", "predicate"):
        if n.get(k) is not None:
            e[k] = n[k]
    # `recorded_at` is the journal ordering time only for evidence. A derived node's is the time
    # it was written (runtime), so it is reported as `computed_at` and never as recorded time.
    times = ("cutoff", "known_by", "computed_at") if n["label"] in DERIVED else ("recorded_at", "available_at",
                                                                                 "event_start", "event_end")
    for k in times:
        if n.get(k + U) is not None:
            e[k] = canon_value(n[k + U])
    if n.get("knowledge_seq") is not None:
        e["knowledge_seq"] = n["knowledge_seq"]
    if n.get("stale"):
        e["stale_reason"] = n.get("stale_reason")
    return e


def _breaches(subject: dict, raw: dict[str, dict], nodes: dict[str, dict]) -> list[dict]:
    """Evidence the subject could not have known. Only evidence nodes are checked: derived
    inputs are checked at their own level, and their own horizon is no later than this one."""
    kb, cut = subject.get("known_by" + U), subject.get("cutoff" + U)
    out = []
    for i, n in raw.items():
        if i == subject["id"] or n["label"] in DERIVED or n["label"] == "Tombstone":
            continue
        rec = n.get("recorded_at" + U)
        if kb is not None and rec is not None and rec > kb:
            out.append({"id": i, "reason": "recorded_after_known_by"})
        avail = n.get("available_at" + U)
        if cut is not None and avail is not None and avail > cut and set(nodes[i]["roles"]) & CONTRIBUTING:
            out.append({"id": i, "reason": "available_after_cutoff"})
    return out


# --------------------------------------------------------------------------- shared ancestry
def sources(lin: dict) -> dict[str, Any]:
    """The contributing evidence leaves of a lineage, by role, and the channels behind them."""
    by_role: dict[str, list[str]] = {}
    for i, n in sorted(lin["nodes"].items()):
        if n["label"] in DERIVED or n["state"] == "erased":
            continue
        for r in set(n["roles"]) & CONTRIBUTING:
            by_role.setdefault(r, []).append(i)
    leaves = sorted({i for v in by_role.values() for i in v})
    chan = lambda ids_: sorted({lin["nodes"][i]["channel_id"] for i in ids_ if lin["nodes"][i].get("channel_id")})
    channels = chan(leaves)
    direct = chan(by_role.get("direct_support", []) + by_role.get("direct_contradiction", []))
    # Evidence-bearing leaves: every contributing role except coverage (a contextual dependency).
    bearing = chan([i for r, v in by_role.items() if r != "coverage" for i in v])
    derived = sorted(i for i, n in lin["nodes"].items() if n["label"] in DERIVED and i != lin["subject"])
    return {"evidence": leaves, "by_role": by_role, "channels": channels, "direct_channels": direct,
            "evidence_channels": bearing, "derived": derived}


OVERLAP_STATUSES = ("independence_unknown", "known_shared_evidence", "known_shared_source", "shared_coverage_basis",
                    "no_known_overlap")


def overlap_status(pair: dict) -> str:
    """What the graph shows about one pair, in order of precedence. Never independence: graph
    separation is not source independence, and an incomplete lineage proves nothing.

        independence_unknown    a lineage is incomplete (an input not available to the caller, or erased)
        known_shared_evidence   shared raw evidence (any role) or a shared derived object
        known_shared_source     a shared channel or a shared device (platform) behind two
                                channels: one physical source, however many records
        shared_coverage_basis   only the coverage records deciding what could be observed
        no_known_overlap        nothing shared in complete lineages: NOT verified independence

    EF-001: a source is shared only through evidence-bearing roles (every contributing role except
    `coverage`; `shared_evidence_channels` / `shared_evidence_devices`). A channel or device that
    the two share only through coverage records is a contextual dependency: a shared coverage
    basis, not one physical evidence source. Both categories are overlap (never independence).
    Pairs built without the evidence-bearing fields keep the earlier rule (any shared channel)."""
    if not pair.get("lineage_complete"):
        return "independence_unknown"
    roles = pair.get("shared_by_role")
    # Coverage records shared alone are a shared coverage basis, not shared evidence.
    shared_ev = (any(v for r, v in roles.items() if r != "coverage") if roles is not None
                 else bool(pair.get("shared_evidence")))
    if shared_ev or pair.get("shared_derived"):
        return "known_shared_evidence"
    if "shared_evidence_channels" in pair:
        shared_src = bool(pair.get("shared_direct_channels") or pair.get("shared_direct_devices")
                          or pair.get("shared_evidence_channels") or pair.get("shared_evidence_devices"))
        context_only = bool(pair.get("shared_channels") or pair.get("shared_devices")) and not shared_src
    else:                                     # a pair dict without the role split: the earlier rule
        shared_src = bool(pair.get("shared_direct_channels") or pair.get("shared_channels") or pair.get("shared_devices"))
        context_only = False
    if shared_src:
        return "known_shared_source"          # one channel, or two channels of one device
    if context_only:
        return "shared_coverage_basis"        # the shared channel/device enters only through coverage
    if pair.get("shares_coverage_basis"):
        return "shared_coverage_basis"
    return "no_known_overlap"


def shared_ancestry(store, grant: Grant, subject_ids: list[str], scope_id: str) -> dict[str, Any]:
    """For Phase 6 corroboration checks: which pairs of conclusions rest on the same evidence
    (by role), the same derived objects, or the same producing channel.

    `overlap_status` (see `overlap_status`) is the field to read. `verified_independence` is
    always false here: lineage can only show overlap, never establish independence; a scoped
    verification record does that (Phase 6). `independent_direct_sources` is kept for contract
    0.2/0.3 readers and is DEPRECATED: it means only "no known direct-source overlap in complete
    lineages", never independence.
    Different observation ids from one channel are one source, not two. A shared coverage basis
    (the same placement or device status deciding what could be observed) is reported
    separately (`shares_coverage_basis`): it correlates the two, and Phase 6 must weigh it."""
    lins = {s: lineage(store, grant, s, scope_id) for s in subject_ids}
    src = {s: sources(lin) for s, lin in lins.items()}
    # Phase 7G: channels are not the physical unit. Two channels of one platform (device) are one
    # source; a channel with no recorded platform leaves the device relation unknown.
    chans = sorted({c for s in src.values() for c in s["channels"]})
    got, _ = _read(store, grant, chans, scope_id) if chans else ({}, set())
    device = {c: got[c].get("platform_id") for c in chans if c in got}
    for s in src.values():
        s["devices"] = sorted({device[c] for c in s["channels"] if device.get(c)})
        s["direct_devices"] = sorted({device[c] for c in s["direct_channels"] if device.get(c)})
        s["evidence_devices"] = sorted({device[c] for c in s["evidence_channels"] if device.get(c)})
        s["channels_without_device"] = sorted(c for c in s["channels"] if not device.get(c))
    pairs = []
    for i, a in enumerate(subject_ids):
        for b in subject_ids[i + 1:]:
            ev = sorted(set(src[a]["evidence"]) & set(src[b]["evidence"]))
            roles = {r: sorted(set(src[a]["by_role"].get(r, [])) & set(src[b]["by_role"].get(r, [])))
                     for r in sorted(set(src[a]["by_role"]) | set(src[b]["by_role"]))}
            dv = sorted((set(src[a]["derived"]) | {a}) & (set(src[b]["derived"]) | {b}))
            ch = sorted(set(src[a]["channels"]) & set(src[b]["channels"]))
            dch = sorted(set(src[a]["direct_channels"]) & set(src[b]["direct_channels"]))
            dev = sorted(set(src[a]["devices"]) & set(src[b]["devices"]))
            ddev = sorted(set(src[a]["direct_devices"]) & set(src[b]["direct_devices"]))
            ech = sorted(set(src[a]["evidence_channels"]) & set(src[b]["evidence_channels"]))
            edev = sorted(set(src[a]["evidence_devices"]) & set(src[b]["evidence_devices"]))
            direct_ev = [e for r in ("direct_support", "direct_contradiction") for e in roles.get(r, [])]
            # Erased evidence makes a lineage incomplete too: what it was cannot be compared.
            complete = all(not lins[s]["inputs_not_available_to_caller"]
                           and not any(n["state"] == "erased" for n in lins[s]["nodes"].values()) for s in (a, b))
            pairs.append({"a": a, "b": b, "shared_evidence": ev,
                          "shared_by_role": {r: v for r, v in roles.items() if v},
                          "shared_derived": dv, "shared_channels": ch,
                          "shared_direct_channels": dch,
                          "shared_devices": dev, "shared_direct_devices": ddev,
                          "shared_evidence_channels": ech, "shared_evidence_devices": edev,
                          "device_relation_unknown": bool(src[a]["channels_without_device"]
                                                          or src[b]["channels_without_device"]),
                          # Never claimed from an incomplete lineage.
                          "independent_direct_sources": complete and not (direct_ev or dv or dch or ddev),
                          "shares_coverage_basis": bool(roles.get("coverage")),
                          "lineage_complete": complete})
            pairs[-1]["overlap_status"] = overlap_status(pairs[-1])
            pairs[-1]["verified_independence"] = False
    return {"sources": src, "pairs": pairs}
