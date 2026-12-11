"""Typed graph queries (Phase 8, R40 / ADR-06). No raw Cypher is offered.

Each operation runs under the caller's grant and one household scope, over exact version ids, and
returns the same graph shape:

    {"operation", "subject", "nodes": [{id, label, kind, version, logical_id, state, ...}],
     "edges": [{from, to, rel}], "complete": bool, "truncated": [reasons],
     "limits": {depth, fanout, max_nodes}}

- `state` is `present`, `stale`, `erased` (a tombstone: no content) or `unavailable` (an edge names a
  version that no longer exists). Erased and unavailable versions are nodes with a state, never
  omitted.
- Another household's versions are never read, named or counted. They are dropped before any
  limit is applied, so a result (nodes, edges, `complete`, `truncated`) is identical to the one the
  same household would give if those cross-household edges did not exist. Nothing reveals that they
  exist or how many there are (Phase 8 graph privacy review). A requested id of another household
  and a nonexistent id give the same refusal (the service maps both to `not_found_in_scope`).
- `complete` is true only when no limit cut the traversal. A client must not treat a partial
  graph as complete (Devin's graph.js rule) and must not infer anything from a missing edge.
- Edges come only from the store. Nothing here writes, revises or infers.
"""
from __future__ import annotations

from typing import Any

from ..contracts.jsonio import canon_value
from ..governance.gateway import AccessDenied
from ..store import schema as S
from ..trace import lineage as L

DEFAULT_DEPTH, MAX_DEPTH = 4, 12
DEFAULT_FANOUT, MAX_FANOUT = 200, 1000
MAX_NODES = 5000
EDGE_TYPES = L.EDGE_TYPES + ("SUPERSEDES",)
OBSERVABILITY_LABELS = ("Observation", "Channel", "Placement", "CoverageWindow", "CoverageVerification",
                        "PlacementVerification", "DeviceStatus", "ObservationAssessment", "Feature", "Platform")
OPERATIONS = ("lineage", "expand", "shared_ancestry", "dependants", "version_history", "scientific_context",
              "observability_path", "revision_compare", "historical_compare", "hypothetical_diff")


class GraphQueryError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def limits(depth: int | None, fanout: int | None) -> dict:
    d = DEFAULT_DEPTH if depth is None else int(depth)
    f = DEFAULT_FANOUT if fanout is None else int(fanout)
    if not 1 <= d <= MAX_DEPTH:
        raise GraphQueryError(f"depth_out_of_range:1..{MAX_DEPTH}")
    if not 1 <= f <= MAX_FANOUT:
        raise GraphQueryError(f"fanout_out_of_range:1..{MAX_FANOUT}")
    return {"depth": d, "fanout": f, "max_nodes": MAX_NODES}


def _kind(label: str) -> str:
    if label == "Tombstone":
        return "erased"
    if label in L.DERIVED:
        return "derived"
    return S.record_kind(label) if label in S.LABELS else "other"


def _node(i: str, n: dict | None, state: str | None = None) -> dict:
    if n is None:
        return {"id": i, "label": None, "kind": None, "version": None, "state": state or "unavailable"}
    if n["label"] == "Tombstone":
        return {"id": i, "label": "Tombstone", "kind": "erased", "version": None, "state": "erased"}
    out = {"id": i, "label": n["label"], "kind": _kind(n["label"]), "version": n.get("version"),
           "logical_id": n.get("logical_id"), "state": "stale" if n.get("stale") else "present"}
    for k in ("status", "family", "stage", "predicate", "channel_id", "result", "quality"):
        if n.get(k) is not None:
            out[k] = n[k]
    for k in ("cutoff", "known_by", "recorded_at", "available_at"):
        if n.get(k + "_utc") is not None:
            out[k] = canon_value(n[k + "_utc"])
    if n.get("stale"):
        out["stale_reason"] = n.get("stale_reason")
    return out


def _read(store, grant, ids: list[str], scope_id: str) -> tuple[dict[str, dict], set[str]]:
    return L._read(store, grant, ids, scope_id)


def _result(op: str, subject, nodes: dict[str, dict], edges: set[tuple[str, str, str]],
            lim: dict, truncated: list[str], not_available: int = 0, **extra) -> dict:
    # `inputs_not_available_to_caller` is the engine's one category (Gate 3, G3-08, fae6a2b): ends
    # the caller cannot read here, whether they no longer exist or are not this household's. A
    # result with any is not complete, and says nothing about why.
    return {"operation": op, "subject": subject, "nodes": [nodes[k] for k in sorted(nodes)],
            "edges": [{"from": a, "to": b, "rel": t} for a, b, t in sorted(edges) if a in nodes and b in nodes],
            "complete": not truncated and not not_available, "truncated": sorted(set(truncated)),
            "inputs_not_available_to_caller": not_available, "limits": lim, **extra}


def _walk(store, grant, start: str, scope_id: str, types: tuple[str, ...], lim: dict, *, reverse: bool,
          op: str) -> dict:
    """Breadth-first traversal over typed edges, forward (inputs) or reverse (dependants)."""
    top = store.get_in_scope(grant, [start], scope_id)          # engine boundary: foreign == missing
    if start not in top:
        raise LookupError(f"no version {start} in this household")
    nodes = {start: _node(start, top[start])}
    edges: set[tuple[str, str, str]] = set()
    truncated: list[str] = []
    frontier, seen = [start], {start}
    outside: set[str] = set()           # not available to the caller: never traversed or limited

    def own_pairs(ids: list[str]) -> list[tuple[str, str, str]]:
        """Typed edges of these nodes whose far end is not another household's version."""
        pairs: list[tuple[str, str, str]] = []
        for t in types:
            found = (store.edges_to if reverse else store.edges_from)(grant, ids, (t,), scope_ids=[scope_id]) \
                if ids else []
            pairs += [(s_, d_, t) for s_, d_ in found]
        far = sorted({(s_ if reverse else d_) for s_, d_, _ in pairs} - seen - outside)
        got, out = _read(store, grant, far, scope_id)
        outside.update(out)
        fetched.update(got)
        return [p for p in pairs if (p[0] if reverse else p[1]) not in outside]

    fetched: dict[str, dict] = {}
    for _ in range(lim["depth"]):
        if not frontier:
            break
        live = [i for i in frontier if nodes[i]["state"] in ("present", "stale")]
        nxt: list[str] = []
        per_node: dict[str, int] = {}
        for s_, d_, t in sorted(own_pairs(live)):
            near, far = (d_, s_) if reverse else (s_, d_)
            per_node[near] = per_node.get(near, 0) + 1
            if per_node[near] > lim["fanout"]:
                truncated.append("fanout")
                continue
            edges.add((s_, d_, t))
            if far not in seen:
                seen.add(far)
                nxt.append(far)
        for i in nxt:
            nodes[i] = _node(i, fetched.get(i))
        if len(nodes) > lim["max_nodes"]:
            truncated.append("max_nodes")
            break
        frontier = nxt
    else:
        within = len(outside)           # the depth probe below looks past the limit: not counted
        more = [i for i in frontier if nodes[i]["state"] in ("present", "stale")]
        if more and own_pairs(more):
            truncated.append("depth")
        return _result(op, start, nodes, edges, lim, truncated, within)
    return _result(op, start, nodes, edges, lim, truncated, len(outside))


# --------------------------------------------------------------------------- operations
def lineage(store, grant, version_id: str, scope_id: str) -> dict:
    """The exact lineage (TRACE) of one derived version, in graph form. Uses `trace.lineage`, so
    the followed-role rules, horizon breaches and withholding are the engine's own."""
    lin = L.lineage(store, grant, version_id, scope_id)
    nodes = {}
    got, _ = _read(store, grant, sorted(lin["nodes"]), scope_id)
    for i, e in lin["nodes"].items():
        nodes[i] = {**_node(i, got.get(i)), "depth": e["depth"], "roles": e["roles"]}
    edges = {(s, d, t) for s, d, ts in lin["edges"] for t in ts}
    return _result("lineage", version_id, nodes, edges,
                   {"depth": None, "fanout": None, "max_nodes": 20_000}, [],
                   lin["inputs_not_available_to_caller"], horizon_breaches=lin["horizon_breaches"])


def expand(store, grant, version_id: str, scope_id: str, rel: str, *, depth=None, fanout=None) -> dict:
    if rel not in EDGE_TYPES:
        raise GraphQueryError(f"unknown_relationship:{rel}")
    return _walk(store, grant, version_id, scope_id, (rel,), limits(depth, fanout), reverse=False, op="expand") \
        | {"relationship": rel}


def dependants(store, grant, version_id: str, scope_id: str, *, depth=None, fanout=None) -> dict:
    """Reverse impact: every version that rests on this one over the revision backbone
    (`DEPENDS_ON`), as revision would reach it. Versions of other households are counted only."""
    return _walk(store, grant, version_id, scope_id, ("DEPENDS_ON",), limits(depth, fanout), reverse=True,
                 op="dependants")


def shared_ancestry(store, grant, version_ids: list[str], scope_id: str) -> dict:
    if not 2 <= len(version_ids) <= 8:
        raise GraphQueryError("shared_ancestry_needs_2_to_8_versions")
    out = L.shared_ancestry(store, grant, version_ids, scope_id)
    return {"operation": "shared_ancestry", "subject": list(version_ids), **out}


def version_history(store, grant, version_id: str, scope_id: str) -> dict:
    """Every stored version of the logical object behind `version_id`, oldest first, with the
    SUPERSEDES chain. Freshness of each version is its stored state."""
    top = store.get_in_scope(grant, [version_id], scope_id)     # engine boundary: foreign == missing
    if version_id not in top:
        raise LookupError(f"no version {version_id} in this household")
    n = top[version_id]
    if n["label"] == "Tombstone" or not n.get("logical_id"):
        raise GraphQueryError("no_version_history_for_this_object")
    rows = store.select(grant, n["label"], [("logical_id", "=", n["logical_id"])], scope_ids=[scope_id])
    nodes = {r["id"]: _node(r["id"], r) for r in rows}
    edges = {(s, d, "SUPERSEDES") for s, d in store.edges_from(grant, sorted(nodes), ("SUPERSEDES",),
                                                                scope_ids=[scope_id])}
    out = _result("version_history", version_id, nodes, edges,
                  {"depth": None, "fanout": None, "max_nodes": MAX_NODES}, [])
    out["versions"] = sorted((x for x in out["nodes"]), key=lambda x: (x.get("version") or 0))
    out["logical_id"] = n["logical_id"]
    return out


def observability_path(store, grant, version_id: str, scope_id: str) -> dict:
    """The part of a version's exact lineage that is observation and coverage: which channels,
    placements, coverage windows and verifications the conclusion rests on."""
    lin = lineage(store, grant, version_id, scope_id)
    keep = {n["id"] for n in lin["nodes"] if n["label"] in OBSERVABILITY_LABELS or n["id"] == version_id
            or n["state"] in ("erased", "unavailable")}
    lin["nodes"] = [n for n in lin["nodes"] if n["id"] in keep]
    lin["edges"] = [e for e in lin["edges"] if e["from"] in keep and e["to"] in keep]
    lin["operation"] = "observability_path"
    lin["note"] = "a filtered view of the exact lineage; edges between kept versions only"
    return lin


def _conclusion(n: dict) -> dict:
    keys = ("status", "presence_status", "relationship_status", "stage", "result", "quality", "applicability",
            "direction", "decision", "state", "selection", "recommended")
    return {k: n[k] for k in keys if n.get(k) is not None}


def revision_compare(store, grant, version_a: str, version_b: str, scope_id: str) -> dict:
    """Two versions of one logical object: their conclusions, the lineage difference, and the
    change that revised the later one (its SUPERSEDES edge and its triggering inputs). Computed
    server-side from stored versions only (R40)."""
    got = store.get_in_scope(grant, [version_a, version_b], scope_id)   # engine boundary: foreign == missing
    for v in (version_a, version_b):
        if v not in got:
            raise LookupError(f"no version {v} in this household")
    a, b = got[version_a], got[version_b]
    if a.get("logical_id") != b.get("logical_id") or not a.get("logical_id"):
        raise GraphQueryError("versions_of_different_objects")
    la, lb = L.lineage(store, grant, version_a, scope_id), L.lineage(store, grant, version_b, scope_id)
    na, nb = set(la["nodes"]), set(lb["nodes"])
    older, newer = (a, b) if (a.get("version") or 0) <= (b.get("version") or 0) else (b, a)
    sup = store.edges_from(grant, [newer["id"]], ("SUPERSEDES",), scope_ids=[scope_id])
    return {"operation": "revision_compare", "logical_id": a["logical_id"],
            "versions": [{"id": x["id"], "version": x.get("version"), "conclusion": _conclusion(x),
                          "state": "stale" if x.get("stale") else "present"} for x in (older, newer)],
            "supersedes": [d for _, d in sup],
            "trigger": newer.get("trigger"),
            "lineage_only_in_older": sorted((na if older is a else nb) - (nb if older is a else na)),
            "lineage_only_in_newer": sorted((nb if older is a else na) - (na if older is a else nb)),
            "authority": "engine"}


def historical_compare(store, grant, version_id: str, scope_id: str, as_of_a, as_of_b) -> dict:
    """The versions of one logical object that were the latest known at two points in time
    (`known_by`, the journal knowledge horizon), compared with `revision_compare`."""
    hist = version_history(store, grant, version_id, scope_id)
    rows = store.get(grant, [n["id"] for n in hist["versions"]], scope_ids=[scope_id])

    def at(t):
        cand = [r for r in rows.values() if r.get("known_by_utc") is not None and r["known_by_utc"] <= t]
        return max(cand, key=lambda r: r.get("version") or 0)["id"] if cand else None
    va, vb = at(as_of_a), at(as_of_b)
    base = {"operation": "historical_compare", "logical_id": hist["logical_id"],
            "as_of": [canon_value(as_of_a), canon_value(as_of_b)], "version_at": [va, vb]}
    if va is None or vb is None:
        return {**base, "status": "not_known_at_one_of_the_points"}
    if va == vb:
        return {**base, "status": "same_version"}
    return {**base, "status": "compared", "comparison": revision_compare(store, grant, va, vb, scope_id)}


def scientific_context(store, grant, version_id: str, scope_id: str) -> dict:
    """The scientific context recorded on one version (hypothesis or recommendation): registry
    references, boundaries and review basis. Context only (`contributes: false`); never support."""
    got = store.get_in_scope(grant, [version_id], scope_id)       # engine boundary: foreign == missing
    if version_id not in got:
        raise LookupError(f"no version {version_id} in this household")
    n = got[version_id]
    raw = n.get("science_context")
    import json
    ctx = json.loads(raw) if isinstance(raw, str) else raw
    return {"operation": "scientific_context", "subject": version_id, "label": n["label"],
            "science_context": ctx, "status": "recorded" if ctx else "none_recorded", "contributes": False}


def refusal(exc: Exception) -> dict:
    return {"type": "access_denied" if isinstance(exc, AccessDenied) else "invalid_query",
            "code": getattr(exc, "code", None)}
