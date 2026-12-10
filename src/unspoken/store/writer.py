"""The write layer: application-level schema validation.

Nothing reaches a store without passing `validate_batch`. It checks what Relate 1.6.0 does not:
closed vocabularies, enumerated values, relationship direction, identity scope, time types,
version chains, evidence dependencies and illegal cycles. A violation raises SchemaViolation
with a reason code and nothing is written.
"""
from __future__ import annotations

import datetime as dt
import math
from typing import Any, Callable, Iterable

from ..contracts import enums as E
from ..contracts import ids, timebase
from ..contracts.errors import ContractError
from ..governance.modes import check_namespace
from . import schema as S
from .ops import Batch

MAX_REACH = 20_000        # nodes visited by one cycle check before it gives up and refuses


class SchemaViolation(ValueError):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        super().__init__(f"{code}: {detail}" if detail else code)


INT64 = (-2**63, 2**63 - 1)


def check_value(kind: str, name: str, v: Any) -> None:
    """Raise SchemaViolation unless `v` is a valid stored value of this property kind."""
    ok = {"str": isinstance(v, str),
          "int": isinstance(v, int) and not isinstance(v, bool) and INT64[0] <= v <= INT64[1],
          "float": isinstance(v, float) and math.isfinite(v),
          "bool": isinstance(v, bool),
          "strlist": isinstance(v, list) and all(isinstance(x, str) for x in v)}.get(kind)
    if kind == "utc":
        ok = isinstance(v, dt.datetime) and v.tzinfo is not None and v.utcoffset() == dt.timedelta(0)
    if kind.startswith("time_"):
        try:
            timebase.check_stored(kind[4:], v, name)
        except ContractError as e:
            raise SchemaViolation(e.code, e.detail) from None
        return
    if not ok:
        raise SchemaViolation("property_type", f"{name}: {type(v).__name__} is not {kind}")


def validate_batch(batch: Batch, *, mode: str,
                   node_info: Callable[[Iterable[str]], dict[str, dict[str, Any]]],
                   out_edges: Callable[[list[str], tuple[str, ...]], list[tuple[str, str]]]) -> None:
    """`node_info(ids)` returns {id: {"label": ..., props...}} for nodes already stored.
    `out_edges(ids, types)` returns stored (src, dst) pairs of those relationship types."""
    new: dict[str, dict[str, Any]] = {}
    for op in batch.nodes:
        spec = S.LABELS.get(op.label)
        if spec is None:
            raise SchemaViolation("unknown_label", op.label)
        if op.id in new:
            raise SchemaViolation("duplicate_node", op.id)
        allowed = spec.properties()
        extra = set(op.props) - set(allowed)
        if extra:
            raise SchemaViolation("unknown_property", f"{op.label}: {sorted(extra)}")
        if op.props.get("id") != op.id:
            raise SchemaViolation("id_mismatch", op.id)
        for name, (kind, required, enum) in allowed.items():
            if name not in op.props or op.props[name] is None:
                if required:
                    raise SchemaViolation("missing_property", f"{op.label}.{name}")
                continue
            check_value(kind, f"{op.label}.{name}", op.props[name])
            if enum is not None and op.props[name] not in enum:
                raise SchemaViolation("enum_value", f"{op.label}.{name}={op.props[name]!r}")
        # identity: the id, its namespace and release must agree with the node's own fields
        try:
            logical, version = ids.split_node_id(op.id)
            parsed = ids.parse(logical)
            check_namespace(mode, parsed.namespace)
        except ContractError as e:
            raise SchemaViolation(e.code, e.detail) from None
        if op.props["origin"] != mode:
            raise SchemaViolation("mode_mismatch", f"{op.id} has origin {op.props['origin']} in a {mode} store")
        if (parsed.namespace, parsed.release) != (op.props["dataset_id"], op.props["release"]):
            raise SchemaViolation("identity_scope", f"{op.id} does not belong to its declared release")
        if spec.versioned:
            if version is None or op.props["logical_id"] != logical or op.props["version"] != version:
                raise SchemaViolation("version_identity", op.id)
        elif version is not None:
            raise SchemaViolation("version_identity", f"{op.label} is not versioned: {op.id}")
        for ref in ("scope_id", "channel_id", "platform_id", "source_id", "process_id"):
            if ref in op.props and op.props[ref] is not None and ids.namespace_of(op.props[ref]) != parsed.namespace:
                raise SchemaViolation("identity_scope", f"{op.id}.{ref} points into another namespace")
        new[op.id] = {"label": op.label, **op.props}

    if any(op.id in node_info([op.id]) for op in batch.nodes):
        raise SchemaViolation("node_exists", "facts are immutable; a change is a new version")

    # time family: every time value must be in the family of the node's release
    _check_time_family(batch, new, node_info)

    wanted = {i for e in batch.edges for i in (e.src, e.dst)} - set(new)
    known = {**node_info(wanted), **new}
    seen: set[tuple[str, str, str]] = set()
    for e in batch.edges:
        rel = S.RELS.get(e.type)
        if rel is None:
            raise SchemaViolation("unknown_relationship", e.type)
        if (e.type, e.src, e.dst) in seen:
            raise SchemaViolation("duplicate_edge", f"{e.src}-[{e.type}]->{e.dst}")
        seen.add((e.type, e.src, e.dst))
        for end, want, side in ((e.src, rel.source, "source"), (e.dst, rel.target, "target")):
            if end not in known:
                raise SchemaViolation("dangling_edge", f"{e.type}: {end} does not exist")
            if not S.has_label(known[end]["label"], want):
                raise SchemaViolation("relationship_direction",
                                      f"{e.type} {side} must be {want}, got {known[end]['label']}")
        if ids.namespace_of(e.src) != ids.namespace_of(e.dst):
            raise SchemaViolation("identity_scope", f"{e.type} would join two namespaces")
        if e.src == e.dst:
            raise SchemaViolation("illegal_cycle", f"{e.type} self-loop on {e.src}")
        if e.type == "SUPERSEDES":
            a, b = known[e.src], known[e.dst]
            if a["label"] != b["label"] or a["logical_id"] != b["logical_id"] or a["version"] != b["version"] + 1:
                raise SchemaViolation("version_chain", "SUPERSEDES links version n+1 to version n of one logical object")
        if e.type in ("DEPENDS_ON", "DERIVED_FROM"):
            _check_dependency_time(known[e.src], known[e.dst])

    for family, types in S.FAMILIES.items():
        fresh = [(e.src, e.dst) for e in batch.edges if e.type in types]
        for src, dst in fresh:
            if _reaches(dst, src, types, fresh, out_edges):
                raise SchemaViolation("illegal_cycle", f"{family} edge {src} -> {dst} would close a cycle")


def _check_time_family(batch: Batch, new: dict[str, dict[str, Any]], node_info) -> None:
    basis_of: dict[tuple[str, str], str] = {}
    for op in batch.nodes:
        if op.label == "DatasetRelease":
            basis_of[(op.props["dataset_id"], op.props["release"])] = op.props["time_basis"]
    for op in batch.nodes:
        present = {p for p in S.time_props(op.label) if op.props.get(p) is not None}
        spec = S.LABELS[op.label]
        if not present and not any(spec.times.values()):
            continue
        key = (op.props["dataset_id"], op.props["release"])
        if key not in basis_of:
            rid = ids.make(key[0], key[1], "release", key[1])
            info = node_info([rid]).get(rid)
            if info is None:
                raise SchemaViolation("unregistered_release", f"{key[0]}:{key[1]}")
            basis_of[key] = info["time_basis"]
        sfx = timebase.suffix(basis_of[key])
        wrong = sorted(p for p in present if not p.endswith(sfx))
        if wrong:
            raise SchemaViolation("time_type_mismatch", f"{op.id}: {wrong} not in the release's family {sfx}")
        for base, required in spec.times.items():
            if required and op.props.get(base + sfx) is None:
                raise SchemaViolation("missing_property", f"{op.label}.{base}{sfx}")


def _check_dependency_time(src: dict[str, Any], dst: dict[str, Any]) -> None:
    """A derived node may not depend on anything that became known after its own cut-off.

    The dependency's known-at time is its `available_at` (a fact) or its `cutoff` (another
    derived node). When the dependency has one, the dependent must state a cut-off in the same
    time family: without it the rule could not be checked at all, and values of two families
    are never compared (Relate would compare them as null)."""
    def family(node, base):
        return {sfx: node[base + sfx] for sfx in timebase.SUFFIX.values() if node.get(base + sfx) is not None}
    cutoff = family(src, "cutoff")
    known = family(dst, "available_at") or family(dst, "cutoff")
    for sfx, at in known.items():
        if sfx not in cutoff:
            raise SchemaViolation("missing_cutoff", f"{src['id']} depends on {dst['id']} without a {sfx} cut-off")
        if at > cutoff[sfx]:
            raise SchemaViolation("evidence_after_cutoff", f"{src['id']} depends on {dst['id']}, known only later")


def _reaches(start: str, goal: str, types: tuple[str, ...], fresh: list[tuple[str, str]], out_edges) -> bool:
    frontier, seen = [start], {start}
    while frontier:
        if goal in seen:
            return True
        if len(seen) > MAX_REACH:
            raise SchemaViolation("cycle_check_too_large", "refusing an edge whose ancestry cannot be checked")
        nxt = {d for s, d in out_edges(frontier, types)} | {d for s, d in fresh if s in frontier}
        frontier = [n for n in nxt if n not in seen]
        seen.update(frontier)
    return goal in seen
