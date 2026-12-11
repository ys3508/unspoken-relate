"""The ingest record contract, `unspoken.ingest/1`.

A source adapter emits one JSON object per fact. This module checks the object against a
closed field list, parses its times in the time basis of its dataset release, and returns a
normalised record with a payload hash. Unknown keys are refused; nothing is defaulted.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable

from . import enums as E
from . import ids, timebase
from .errors import ContractError
from .jsonio import canon_value, content_hash

CONTRACT = "unspoken.ingest/1"

_NAMESPACE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_VERSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*@[1-9][0-9]*$")   # an exact stored version
_TEXT_MAX = 200
INT64 = (-2**63, 2**63 - 1)         # what both stores can hold; a larger value would pass here and fail at write


def _clean_text(v: str) -> bool:
    """No control characters, line or paragraph separators, or lone surrogates (which cannot be
    encoded, and would fail the journal write after validation)."""
    return not any(ord(c) < 32 or 0x7F <= ord(c) < 0xA0 or 0xD800 <= ord(c) <= 0xDFFF or c in "\u2028\u2029"
                   for c in v)

ID_TYPE = {"release": "release", "platform": "platform", "household": "household",
           "participant": "participant", "channel": "channel", "observation": "observation",
           "coverage": "coverage", "context_fact": "context", "label": "label",
           "placement": "placement", "device_status": "device_status", "request": "request",
           "authority_grant": "authority", "placement_verification": "placement_verification",
           "care_event": "care_event", "coverage_verification": "coverage_verification",
           "independence_verification": "independence_verification", "evidence_request": "evidence_request"}
VERSIONED = ("observation", "coverage", "context_fact", "label", "placement", "device_status", "request",
             "authority_grant", "placement_verification", "care_event", "coverage_verification",
             "independence_verification", "evidence_request")

COMMON_REQUIRED = ("contract", "origin", "dataset_id", "release", "entity_type", "source_key")
COMMON_OPTIONAL = ("supersedes_version",)

# field -> kind. Kinds: text, part, num, int, bool, scope, pointer, time, or a tuple of allowed values.
REQUIRED: dict[str, dict[str, Any]] = {
    "release": {"time_basis": E.TIME_BASES, "licence_status": "text", "access_class": E.ACCESS_CLASSES,
                "study_setting": "text"},
    "platform": {},
    "household": {},
    "participant": {},
    "channel": {"modality": "part", "subject_scope": "scope", "detectable_property": "part"},
    "observation": {"channel_key": "part", "subject_scope": "scope", "event_start": "time", "event_end": "time",
                    "precision": E.PRECISIONS, "available_at": "time", "availability_basis": E.AVAILABILITY_BASES,
                    "result": E.OBSERVATION_RESULTS, "quality": E.QUALITIES, "source_pointer": "pointer"},
    "coverage": {"channel_key": "part", "event_start": "time", "event_end": "time", "available_at": "time",
                 "availability_basis": E.AVAILABILITY_BASES, "status": E.COVERAGE_STATUSES,
                 "basis": E.COVERAGE_BASES},
    "context_fact": {"subject_scope": "scope", "predicate": "part", "valid_from": "time", "available_at": "time",
                     "availability_basis": E.AVAILABILITY_BASES, "verification_state": E.VERIFICATION_STATES,
                     "source_role": E.SOURCE_ROLES},
    "label": {"subject_scope": "scope", "original_type": "text", "time_semantic": E.LABEL_TIME_SEMANTICS,
              "selection_mechanism": "text", "independence": E.LABEL_INDEPENDENCE, "outcome_eligible": "bool"},
    # Where a channel was, and how much of that space it covers. `spatial_scope` names a room
    # of the channel's household; `extent` says whether the channel covers all of it.
    "placement": {"channel_key": "part", "spatial_scope": "part", "extent": E.PLACEMENT_EXTENTS,
                  "valid_from": "time", "available_at": "time", "availability_basis": E.AVAILABILITY_BASES,
                  "verification_state": E.VERIFICATION_STATES, "source_role": E.SOURCE_ROLES},
    # One technical dimension of one channel over an interval: communication (heartbeat, link)
    # or completeness (were the records of this interval received). Neither says the sensor
    # measured correctly; measurement validity is a coverage record.
    "device_status": {"channel_key": "part", "dimension": E.STATUS_DIMENSIONS, "state": E.STATUS_STATES,
                      "basis": E.COVERAGE_BASES, "event_start": "time", "event_end": "time",
                      "available_at": "time", "availability_basis": E.AVAILABILITY_BASES},
    # A durable request: what the system is obliged to compute and keep current for a subject.
    # `available_at` is when it was registered (activation); retirement is a correction with
    # `state=retired`. Kind-specific fields: REQUEST_FIELDS below.
    "request": {"subject_scope": "scope", "request_kind": E.REQUEST_KINDS, "state": E.REQUEST_STATES,
                "available_at": "time", "availability_basis": E.AVAILABILITY_BASES, "rule_version": "text"},
    # Phase 5. Synthetic authority: an actor may perform `operations` for the household from
    # `effective_from` (and until `effective_to`, if given). Revocation is a correction with
    # state=revoked; it takes effect at its own available_at. Never an authenticated identity.
    "authority_grant": {"subject_scope": "scope", "actor_id": "part", "actor_role": E.ACTOR_ROLES,
                        "operations": "partlist", "effective_from": "time", "available_at": "time",
                        "availability_basis": E.AVAILABILITY_BASES, "authentication": E.AUTHENTICATION,
                        "state": E.GRANT_STATES},
    # Who verified that a channel is where a placement says, how, on what evidence, for when.
    "placement_verification": {"subject_scope": "scope", "placement_key": "part", "channel_key": "part",
                               "spatial_scope": "part", "method": E.PLACEMENT_VERIFICATION_METHODS,
                               "verifier_id": "part", "valid_from": "time", "available_at": "time",
                               "availability_basis": E.AVAILABILITY_BASES, "state": E.GRANT_STATES},
    # Who verified that a channel's sensing worked (or did not) in a space over an interval, how.
    "coverage_verification": {"subject_scope": "scope", "channel_key": "part", "spatial_scope": "part",
                              "finding": E.COVERAGE_FINDINGS, "method": E.COVERAGE_VERIFICATION_METHODS,
                              "verifier_id": "part", "valid_from": "time", "valid_to": "time", "available_at": "time",
                              "availability_basis": E.AVAILABILITY_BASES, "state": E.GRANT_STATES},
    # Who verified that two named sources are independent for this household, how, for when.
    "independence_verification": {"subject_scope": "scope", "source_kind": E.INDEPENDENCE_SOURCE_KINDS,
                                  "source_a": "part", "source_b": "part",
                                  "method": E.INDEPENDENCE_VERIFICATION_METHODS, "verifier_id": "part",
                                  "valid_from": "time", "available_at": "time",
                                  "availability_basis": E.AVAILABILITY_BASES, "state": E.GRANT_STATES},
    # One event of an evidence request (open, accept, decline, fulfil, cancel).
    "evidence_request": {"subject_scope": "scope", "request_key": "text", "event": E.EVIDENCE_REQUEST_EVENTS,
                         "actor_id": "part", "occurred_at": "time", "available_at": "time",
                         "availability_basis": E.AVAILABILITY_BASES},
    # A care event: an authorised human (or the notification sandbox) acting on one care case.
    "care_event": {"subject_scope": "scope", "case_key": "text", "event": E.CARE_EVENTS, "actor_id": "part",
                   "occurred_at": "time", "available_at": "time", "availability_basis": E.AVAILABILITY_BASES},
}
REQUEST_FIELDS = {
    "observation_assessment": ("property", "spatial_scope", "predicate", "combine", "window_start", "window_end",
                               "first_cutoff"),
    # window_* is the reference period, monitor_* the monitoring period; whole UTC days.
    "memory": ("property", "spaces", "construct", "attribution", "window_start", "window_end", "monitor_start",
               "monitor_end", "first_cutoff"),
    "baseline_approval": ("target_key", "target_version", "approver_role", "approver_id"),
    # A durable care-decision request: which monitoring requests it reads, under which policy.
    "care_decision": ("policy_id", "policy_version", "sources", "episode_key", "first_cutoff"),
    # Phase 7B: which pinned registry release (by content hash) the household uses as scientific
    # context, and who adopted it (an `adopt_science_release` grant is checked when it is read).
    "science_adoption": ("registry_release", "registry_hash", "adopted_by"),
}
# Care-event fields that depend on the event (one table for the Python check and the JSON Schema).
CARE_EVENT_FIELDS = ("verification_scope", "source_kind", "outcome", "notification_key", "evidence_ids")
CARE_EVENT_NEEDS = {"verified_outcome": ("verification_scope", "source_kind", "outcome"),
                    # reviewed administrative cancellation: an explicit reason and supporting evidence
                    "administrative_cancel": ("reason", "evidence_ids")}
CARE_EVENT_MAY = {"start_verification": ("verification_scope",), "follow_up_verification": ("verification_scope",)}


# Evidence request events: what each must carry (one table for the Python check and the JSON Schema).
EVIDENCE_REQUEST_FIELDS = ("recommendation_id", "candidate_kind", "family", "change_key", "evidence_ids", "reason",
                           "candidate_actor")
EVIDENCE_REQUEST_NEEDS = {"request": ("recommendation_id", "candidate_kind", "change_key"),
                          "decline": ("reason",), "cancel": ("reason",), "fulfil": ("evidence_ids",),
                          "unable_to_obtain": ("reason",)}
EVIDENCE_REQUEST_MAY = {"request": ("family", "reason", "candidate_actor"), "accept": ("reason",), "fulfil": ("reason",),
                        "execute": ("reason",)}


def care_event_needs(event: str) -> tuple:
    return ("notification_key",) if event.startswith("notification_") else CARE_EVENT_NEEDS.get(event, ())


OPTIONAL: dict[str, dict[str, Any]] = {
    "release": {"source_uri": "text", "manifest_sha256": "sha256"},
    "platform": {"description": "text"},
    "household": {"composition_status": E.COMPOSITION_STATUSES},
    "participant": {"linkage_basis": "text"},
    # OBS-R09: when the channel became known, in the release's basis. Absent: it belongs to the
    # release's initial registry (known at every cut-off), an owner-review rule.
    "channel": {"platform_key": "part", "unit": "part", "value_min": "num", "value_max": "num",
                "available_at": "time", "availability_basis": E.AVAILABILITY_BASES},
    "observation": {"value_num": "num", "value_text": "text", "unit": "part"},
    "coverage": {"reason": "text"},
    "context_fact": {"value_text": "text", "valid_to": "time", "reported_by": "part"},
    "label": {"event_start": "time", "process_key": "part"},
    "placement": {"valid_to": "time", "reason": "text"},
    "device_status": {"reason": "text"},
    "request": {"property": "part", "spatial_scope": "part", "predicate": E.OBS_PREDICATES,
                "combine": E.COMBINE_MODES, "window_start": "time", "window_end": "time", "first_cutoff": "time",
                "spaces": "partlist", "construct": E.MEMORY_CONSTRUCTS, "attribution": E.ATTRIBUTIONS,
                "monitor_start": "time", "monitor_end": "time", "target_key": "text", "target_version": "int",
                "approver_role": E.SOURCE_ROLES, "approver_id": "part", "reason": "text", "policy_id": "part",
                "policy_version": "part", "sources": "partlist", "episode_key": "part",
                "registry_release": "part", "registry_hash": "part", "adopted_by": "part"},
    "authority_grant": {"effective_to": "time", "reason": "text"},
    "placement_verification": {"valid_to": "time", "source_evidence": "partlist", "reason": "text"},
    "coverage_verification": {"source_evidence": "partlist", "reason": "text"},
    "independence_verification": {"valid_to": "time", "source_evidence": "partlist", "reason": "text"},
    "evidence_request": {"recommendation_id": "idlist", "candidate_kind": "part", "family": E.HYPOTHESIS_FAMILIES,
                         "change_key": "text", "evidence_ids": "idlist", "reason": "text", "candidate_actor": "part"},
    "care_event": {"verification_scope": "partlist", "source_kind": E.OUTCOME_SOURCES, "outcome": E.OUTCOMES,
                   "notification_key": "text", "reason": "text", "evidence_ids": "idlist"},
}


@dataclass(frozen=True)
class IngestRecord:
    entity_type: str
    origin: str
    dataset_id: str
    release: str
    source_key: str
    logical_id: str
    basis: str
    supersedes_version: int | None
    payload: dict[str, Any]            # canonical, JSON-able; times normalised
    payload_hash: str
    times: dict[str, Any] = field(compare=False)      # field -> stored Python value
    notes: dict[str, Any] = field(compare=False)      # not hashed: original offsets

    @property
    def versioned(self) -> bool:
        return self.entity_type in VERSIONED


def scope_id(dataset_id: str, release: str, scope: dict[str, str]) -> str:
    return ids.make(dataset_id, release, scope["kind"], scope["key"])


def _check(kind: Any, name: str, v: Any) -> Any:
    if isinstance(kind, tuple):
        if v not in kind:
            raise ContractError(f"bad_enum:{name}", repr(v))
        return v
    if kind == "text":
        if not isinstance(v, str) or not v or len(v) > _TEXT_MAX or not _clean_text(v):
            raise ContractError(f"bad_type:{name}", "expected a short single-line string")
        return v
    if kind == "part":
        if not isinstance(v, str) or not _PART.fullmatch(v) or len(v) > 96:
            raise ContractError(f"bad_type:{name}", "expected an identifier part")
        return v
    if kind == "partlist":
        if not isinstance(v, list) or not 1 <= len(v) <= 32 or len(set(map(str, v))) != len(v):
            raise ContractError(f"bad_type:{name}", "expected 1 to 32 distinct identifier parts")
        return sorted(_check("part", name, x) for x in v)
    if kind == "idlist":
        if not isinstance(v, list) or not 1 <= len(v) <= 32 or len(set(map(str, v))) != len(v) or not all(
                isinstance(x, str) and len(x) <= 200 and _VERSION_ID.fullmatch(x) for x in v):
            raise ContractError(f"bad_type:{name}", "expected 1 to 32 distinct exact version ids")
        return sorted(v)
    if kind == "sha256":
        if not isinstance(v, str) or not _SHA256.fullmatch(v):
            raise ContractError(f"bad_type:{name}", "expected a lower-case SHA-256")
        return v
    if kind == "num":
        try:
            ok = not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(float(v))
        except OverflowError:
            ok = False
        if not ok:
            raise ContractError(f"bad_type:{name}", "expected a finite number")
        return float(v)
    if kind == "int":
        if isinstance(v, bool) or not isinstance(v, int) or not INT64[0] <= v <= INT64[1]:
            raise ContractError(f"bad_type:{name}", "expected a 64-bit integer")
        return v
    if kind == "bool":
        if not isinstance(v, bool):
            raise ContractError(f"bad_type:{name}", "expected true or false")
        return v
    if kind == "scope":
        if not isinstance(v, dict) or set(v) != {"kind", "key"}:
            raise ContractError(f"bad_type:{name}", "expected {kind, key}")
        _check(E.SCOPE_KINDS, f"{name}.kind", v["kind"])
        _check("part", f"{name}.key", v["key"])
        return {"kind": v["kind"], "key": v["key"]}
    if kind == "pointer":
        if not isinstance(v, dict) or v.get("kind") not in ("fixture", "file"):
            raise ContractError(f"bad_type:{name}", "expected a fixture or file pointer")
        if v["kind"] == "fixture":
            if set(v) != {"kind"}:
                raise ContractError(f"unknown_key:{name}", str(sorted(set(v) - {"kind"})))
            return {"kind": "fixture"}
        allowed = {"kind", "file_sha256", "row_start", "row_end", "session_key"}
        if set(v) - allowed:
            raise ContractError(f"unknown_key:{name}", str(sorted(set(v) - allowed)))
        for req in ("file_sha256", "row_start", "row_end"):
            if req not in v:
                raise ContractError(f"missing_key:{name}.{req}")
        out = {"kind": "file", "file_sha256": _check("sha256", f"{name}.file_sha256", v["file_sha256"]),
               "row_start": _check("int", f"{name}.row_start", v["row_start"]),
               "row_end": _check("int", f"{name}.row_end", v["row_end"])}
        if out["row_start"] < 1 or out["row_end"] < out["row_start"]:
            raise ContractError(f"bad_type:{name}", "row range must be 1-based and ordered")
        if "session_key" in v:
            out["session_key"] = _check("part", f"{name}.session_key", v["session_key"])
        return out
    raise AssertionError(kind)


def validate(obj: Any, basis_lookup: Callable[[str, str], str | None]) -> IngestRecord:
    """Check one ingest object. `basis_lookup(dataset_id, release)` gives the time basis of a
    registered release, or None. Raises ContractError with a reason code."""
    if not isinstance(obj, dict):
        raise ContractError("bad_type:record", "expected an object")
    for k in COMMON_REQUIRED:
        if k not in obj:
            raise ContractError(f"missing_key:{k}")
    if obj["contract"] != CONTRACT:
        raise ContractError("bad_contract", repr(obj["contract"]))
    et = _check(E.ENTITY_TYPES, "entity_type", obj["entity_type"])
    origin = _check(E.MODES, "origin", obj["origin"])
    dataset_id = obj["dataset_id"]
    if not isinstance(dataset_id, str) or not _NAMESPACE.fullmatch(dataset_id):
        raise ContractError("bad_type:dataset_id", "expected a lower-case namespace")
    release = _check("part", "release", obj["release"])
    source_key = _check("part", "source_key", obj["source_key"])

    required, optional = REQUIRED[et], OPTIONAL[et]
    allowed = set(COMMON_REQUIRED) | set(required) | set(optional)
    if et in VERSIONED:
        allowed |= set(COMMON_OPTIONAL)
    extra = set(obj) - allowed
    if extra:
        raise ContractError("unknown_key", str(sorted(extra)))
    for k in required:
        if k not in obj:
            raise ContractError(f"missing_key:{k}")

    supersedes = obj.get("supersedes_version")
    if supersedes is not None and (isinstance(supersedes, bool) or not isinstance(supersedes, int)
                                   or not 1 <= supersedes <= INT64[1]):
        raise ContractError("bad_type:supersedes_version", "expected an integer >= 1")

    basis = obj["time_basis"] if et == "release" else basis_lookup(dataset_id, release)
    if et == "release":
        _check(E.TIME_BASES, "time_basis", basis)
    elif basis is None:
        raise ContractError("unregistered_release", f"{dataset_id}:{release}")

    payload: dict[str, Any] = {"contract": CONTRACT, "origin": origin, "dataset_id": dataset_id,
                               "release": release, "entity_type": et, "source_key": source_key}
    if supersedes is not None:
        payload["supersedes_version"] = supersedes
    times: dict[str, Any] = {}
    notes: dict[str, Any] = {}
    for name, kind in {**required, **optional}.items():
        if name not in obj:
            continue
        if kind == "time":
            times[name] = timebase.parse(basis, obj[name], name)
            payload[name] = canon_value(times[name])
            if basis == "utc" and (off := timebase.original_offset(obj[name])) not in (None, "Z", "+00:00"):
                notes.setdefault("tz_original", {})[name] = off
        else:
            payload[name] = _check(kind, name, obj[name])

    if "value_num" in payload and "value_text" in payload:
        raise ContractError("value_conflict", "give value_num or value_text, not both")
    if "value_min" in payload and "value_max" in payload and payload["value_min"] > payload["value_max"]:
        raise ContractError("bad_type:value_min", "value_min exceeds value_max")
    if et == "request":
        want = set(REQUEST_FIELDS[payload["request_kind"]])
        have = set(payload) & set(OPTIONAL["request"])
        if want - have:
            raise ContractError("missing_key:" + sorted(want - have)[0])
        if have - want - {"reason"}:
            raise ContractError("unknown_key", str(sorted(have - want - {"reason"})))
    if et == "care_event":
        need = care_event_needs(payload["event"])
        for k in need:
            if k not in payload:
                raise ContractError("missing_key:" + k)
        extra = set(CARE_EVENT_FIELDS) & set(payload) - set(need) - set(CARE_EVENT_MAY.get(payload["event"], ()))
        if payload["event"] == "administrative_cancel" and not payload["evidence_ids"]:
            raise ContractError("missing_key:evidence_ids", "administrative cancellation needs supporting evidence")
        if extra:
            raise ContractError("unknown_key", str(sorted(extra)))
    if et == "evidence_request":
        need = EVIDENCE_REQUEST_NEEDS.get(payload["event"], ())
        for k in need:
            if k not in payload:
                raise ContractError("missing_key:" + k)
        extra = set(EVIDENCE_REQUEST_FIELDS) & set(payload) - set(need) - set(EVIDENCE_REQUEST_MAY.get(payload["event"], ()))
        if extra:
            raise ContractError("unknown_key", str(sorted(extra)))
        for k in ("recommendation_id", "evidence_ids"):
            if k in payload and not payload[k]:
                raise ContractError("missing_key:" + k)
    if et == "independence_verification" and payload["source_a"] == payload["source_b"]:
        raise ContractError("bad_type:source_b", "a source cannot be verified independent of itself")
    if et == "authority_grant" and not set(payload["operations"]) <= set(E.OPERATIONS):
        raise ContractError("bad_type:operations", str(sorted(set(payload["operations"]) - set(E.OPERATIONS))))
    if et == "coverage" and payload["status"] == "verified_available":
        ok = ("device_report", "operator_record") + (("fixture_declared",) if origin in E.SYNTHETIC_MODES else ())
        if payload["basis"] not in ok:
            raise ContractError("coverage_basis_too_weak",
                                f"verified_available cannot rest on basis {payload['basis']!r}")

    return IngestRecord(entity_type=et, origin=origin, dataset_id=dataset_id, release=release,
                        source_key=source_key,
                        logical_id=ids.make(dataset_id, release, ID_TYPE[et], source_key), basis=basis,
                        supersedes_version=supersedes, payload=payload, payload_hash=content_hash(payload),
                        times=times, notes=notes)
