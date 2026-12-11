"""Ingest record -> write batch. A pure function of the journal entry, so replay is exact."""
from __future__ import annotations

import datetime as dt
from typing import Any, Callable

from ..contracts import ids, timebase
from ..contracts.records import IngestRecord, scope_id
from . import schema as S
from .ops import Batch, ChangeSpec, EdgeOp, NodeOp

LABEL_OF = {"release": "DatasetRelease", "platform": "Platform", "household": "Household",
            "participant": "StudyParticipant", "channel": "Channel", "observation": "Observation",
            "coverage": "CoverageWindow", "context_fact": "ContextFact", "label": "LabelRecord",
            "placement": "Placement", "device_status": "DeviceStatus", "request": "MonitorRequest",
            "authority_grant": "ConsentGrant", "placement_verification": "PlacementVerification",
            "care_event": "CareAction", "coverage_verification": "CoverageVerification",
            "independence_verification": "IndependenceVerification", "evidence_request": "EvidenceRequestEvent"}
CHANGE_OF = {"observation": "observation", "coverage": "coverage", "context_fact": "context",
             "placement": "coverage", "device_status": "coverage", "request": "request",
             "channel": "registry",
             # Phase 5 inputs are handled like requests: the worker applies them to what rests on them.
             "authority_grant": "request", "placement_verification": "request", "care_event": "request",
             "coverage_verification": "request", "independence_verification": "request", "evidence_request": "request"}       # OBS-R09: a new channel can change what a window could observe
_COPY = {"release": ("time_basis", "licence_status", "access_class", "study_setting", "source_uri", "manifest_sha256"),
         "platform": ("description",), "household": ("composition_status",), "participant": ("linkage_basis",),
         "channel": ("modality", "detectable_property", "unit", "value_min", "value_max", "availability_basis"),
         "observation": ("precision", "result", "quality", "value_num", "value_text", "unit", "availability_basis"),
         "coverage": ("status", "basis", "reason", "availability_basis"),
         "context_fact": ("predicate", "value_text", "verification_state", "source_role", "availability_basis",
                          "reported_by"),
         "label": ("original_type", "time_semantic", "selection_mechanism", "independence", "outcome_eligible"),
         "placement": ("spatial_scope", "extent", "verification_state", "source_role", "reason", "availability_basis"),
         "device_status": ("dimension", "state", "basis", "reason", "availability_basis"),
         "request": ("request_kind", "state", "rule_version", "property", "spatial_scope", "predicate",
                     "combine", "reason", "availability_basis", "spaces", "construct", "attribution", "target_key",
                     "target_version", "approver_role", "approver_id", "policy_id", "policy_version", "sources",
                     "episode_key", "registry_release", "registry_hash", "adopted_by"),
         "authority_grant": ("actor_id", "actor_role", "operations", "authentication", "state", "reason",
                             "availability_basis"),
         "placement_verification": ("spatial_scope", "method", "verifier_id", "source_evidence", "state", "reason",
                                    "availability_basis"),
         "coverage_verification": ("spatial_scope", "finding", "method", "verifier_id", "source_evidence", "state",
                                   "reason", "availability_basis"),
         "independence_verification": ("source_kind", "source_a", "source_b", "method", "verifier_id",
                                       "source_evidence", "state", "reason", "availability_basis"),
         "evidence_request": ("request_key", "event", "actor_id", "recommendation_id", "candidate_kind", "family",
                              "change_key", "evidence_ids", "reason", "candidate_actor", "availability_basis"),
         "care_event": ("case_key", "event", "actor_id", "verification_scope", "source_kind", "outcome",
                        "notification_key", "reason", "evidence_ids", "availability_basis")}


def build(rec: IngestRecord, *, seq: int, version: int, recorded_at: dt.datetime, notes: dict[str, Any],
          lookup: Callable[[str], dict | None]) -> Batch:
    """`lookup(node_id)` returns a stored node or None.

    A SourceRecord or LabelProcess node is created the first time a record refers to it. It
    takes its `recorded_at` from its release, not from the record that happened to come first,
    so that removing that record (an erasure) does not change what a rebuild produces.
    """
    ns, rel, p = rec.dataset_id, rec.release, rec.payload
    nid = ids.node_id(rec.logical_id, version if rec.versioned else None)
    core = {"origin": rec.origin, "dataset_id": ns, "release": rel, "recorded_at_utc": recorded_at}
    props: dict[str, Any] = {"id": nid, **core, **{k: p[k] for k in _COPY[rec.entity_type] if k in p}}
    if rec.versioned:
        props.update(logical_id=rec.logical_id, version=version)
    sfx = timebase.suffix(rec.basis)
    for name, value in rec.times.items():
        props[name + sfx] = value
    nodes: list[NodeOp] = []
    edges: list[EdgeOp] = []

    if "subject_scope" in p:
        sid = scope_id(ns, rel, p["subject_scope"])
        props.update(scope_id=sid, scope_kind=p["subject_scope"]["kind"])
    if "channel_key" in p:
        props["channel_id"] = ids.make(ns, rel, "channel", p["channel_key"])

    et = rec.entity_type
    if et == "channel":
        edges.append(EdgeOp("SERVES", nid, props["scope_id"]))
        if "platform_key" in p:
            props["platform_id"] = ids.make(ns, rel, "platform", p["platform_key"])
            edges.append(EdgeOp("USES_PLATFORM", nid, props["platform_id"]))
    elif et == "observation":
        ptr = p["source_pointer"]
        src = ids.make(ns, rel, "source", "fixture" if ptr["kind"] == "fixture" else "file-" + ptr["file_sha256"][:16])
        if lookup(src) is None:
            nodes.append(NodeOp("SourceRecord", src, {"id": src, **_aux_core(core, lookup), "pointer_kind": ptr["kind"],
                                                      "file_sha256": ptr.get("file_sha256")}))
            edges.append(EdgeOp("IN_RELEASE", src, ids.make(ns, rel, "release", rel)))
        props.update(source_id=src, source_row_start=ptr.get("row_start"), source_row_end=ptr.get("row_end"))
        if "tz_original" in notes and "event_start" in notes["tz_original"]:
            props["tz_original"] = notes["tz_original"]["event_start"]
        edges += [EdgeOp("FROM_SOURCE", nid, src), EdgeOp("PRODUCED", props["channel_id"], nid),
                  EdgeOp(S.SCOPE_EDGE[props["scope_kind"]], nid, props["scope_id"])]
    elif et == "coverage":
        edges.append(EdgeOp("HAS_COVERAGE", props["channel_id"], nid))
    elif et == "context_fact":
        edges.append(EdgeOp("APPLIES_TO", nid, props["scope_id"]))
    elif et == "placement":
        # The room is a node of the channel's household, created the first time it is named.
        channel = lookup(props["channel_id"])
        home = channel["scope_id"]
        room = ids.make(ns, rel, "room", ids.parse(home).key + "." + p["spatial_scope"])
        if lookup(room) is None:
            nodes.append(NodeOp("Room", room, {"id": room, **_aux_core(core, lookup), "scope_id": home,
                                               "name": p["spatial_scope"]}))
            edges.append(EdgeOp("CONTAINS", home, room))
        props["room_id"] = room
        edges += [EdgeOp("PLACED", props["channel_id"], nid), EdgeOp("IN_ROOM", nid, room)]
    elif et == "request":
        edges.append(EdgeOp("REQUESTED_FOR", nid, props["scope_id"]))
    elif et == "authority_grant":
        edges.append(EdgeOp("GRANTED_FOR", nid, props["scope_id"]))
    elif et == "placement_verification":
        # The verified placement is named by its source key; the edge goes to its latest
        # version known when the verification arrived (the verification names a placement, not a version).
        plid = ids.make(ns, rel, "placement", p["placement_key"])
        props["placement_id"] = plid
        props.pop("channel_id", None)
        props["channel_id"] = ids.make(ns, rel, "channel", p["channel_key"])
        target = None
        v = 1
        while lookup(ids.node_id(plid, v)) is not None:
            target, v = ids.node_id(plid, v), v + 1
        if target is not None:
            edges.append(EdgeOp("VERIFIES", nid, target))
    elif et == "coverage_verification":
        edges.append(EdgeOp("VERIFIES_COVERAGE", nid, props["channel_id"]))
    elif et == "independence_verification":
        edges.append(EdgeOp("INDEPENDENCE_FOR", nid, props["scope_id"]))
    elif et == "device_status":
        edges.append(EdgeOp("HAS_STATUS", props["channel_id"], nid))
    elif et == "label":
        edges.append(EdgeOp("LABEL_FOR", nid, props["scope_id"]))
        if "process_key" in p:
            proc = ids.make(ns, rel, "label_process", p["process_key"])
            props["process_id"] = proc
            if lookup(proc) is None:
                nodes.append(NodeOp("LabelProcess", proc, {"id": proc, **_aux_core(core, lookup)}))
            edges.append(EdgeOp("GENERATED_BY", nid, proc))

    props = {k: v for k, v in props.items() if v is not None}
    label = LABEL_OF[et]
    if et == "care_event" and p["event"] == "verified_outcome":
        label = "Outcome"                       # the ontology keeps verified outcomes apart from actions
    nodes.append(NodeOp(label, nid, props))
    if rec.versioned and version > 1:
        edges.append(EdgeOp("SUPERSEDES", nid, ids.node_id(rec.logical_id, version - 1)))
    # A label never raises a change event: reference labels must not drive revision.
    changes = ()
    if et in CHANGE_OF:
        # A request keeps its own kind when corrected (retired): the worker must know it is a request.
        kind = CHANGE_OF[et] if et == "request" or version == 1 else "correction"
        changes = (ChangeSpec(kind, nid),)
    return Batch(seq=seq, nodes=tuple(nodes), edges=tuple(edges), changes=changes)


def _aux_core(core: dict[str, Any], lookup) -> dict[str, Any]:
    release = lookup(ids.make(core["dataset_id"], core["release"], "release", core["release"]))
    return {**core, "recorded_at_utc": release["recorded_at_utc"]} if release else core


def tombstone(*, seq: int, notes: dict[str, Any], origin: str, recorded_at: dt.datetime) -> Batch:
    """The node an erasure leaves behind, rebuilt from the journal's erasure marker."""
    nid = notes["tombstone_id"]
    ns, rel = ids.release_of(nid)
    return Batch(seq=seq, nodes=(NodeOp("Tombstone", nid, {
        "id": nid, "origin": origin, "dataset_id": ns, "release": rel, "recorded_at_utc": recorded_at,
        "n_nodes": notes["n_nodes"], "n_edges": notes["n_edges"], "reason": "erasure"}),))
