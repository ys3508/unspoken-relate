"""Capability availability for one actor in one household (Phase 8, R34 discovery, approved item 4).

Four separate answers per kind, never merged into one "enabled" flag:

- `implemented`: this build serves the kind end to end (the manifest's own answer).
- `authorized`: the actor may use it here. Reads: the gateway issues the read grant this actor
  would get (`StoreHost.read_grant`). Commands: the engine's own journalled authority
  (`care.authority.authorise` over the household's ConsentGrant records, at `at`: the caller's
  time if given, else the household's latest available record time), for any operation the command can carry; privacy commands: the household's own resident
  (the service rule). The service never grants anything here.
- `prerequisites`: what the household must already contain (for example a detected change with
  hypotheses, a care case, an adopted science release in the bundle). Evaluated only when the actor
  is authorized: otherwise `not_evaluated`, so an unauthorized actor learns nothing about records it
  could not read.
- `eligible`: implemented, authorized and every prerequisite met. Only that means "can do it now".

Nothing here changes state. The household itself is checked first (`scope_not_granted`), exactly as
for every read.
"""
from __future__ import annotations

import datetime as dt

from ..care import authority as A
from ..care import lifecycle as LC
from ..governance.gateway import AccessDenied
from ..hypothesis import requests as Q
from ..hypothesis import rules as R
from ..product.manifest import CAPABILITIES, KINDS, REGISTRY_KINDS, manifest

# command kind -> operations the engine checks for it (any one suffices to be authorized for some use)
COMMAND_OPERATIONS: dict[str, frozenset[str]] = {
    "baseline_approval": frozenset({"approve_baseline"}),
    "evidence_request_command": frozenset(op for op in Q.OPERATION.values() if op != "run_investigation"),
    "investigation_execute": frozenset({"run_investigation"}),
    "care_event_command": frozenset(LC.OPERATION.values()),
    "science_adoption": frozenset({"adopt_science_release"}),
    "context_report": frozenset(R.OPERATION_FOR.values()) | {R.DEFAULT_OPERATION},
    "verification_command": frozenset({"verify_placement", "verify_coverage", "verify_independence"}),
    "requeue_change": frozenset({"requeue_change"}),
}
PRIVACY_COMMANDS = ("withdraw_consent", "erasure")

# kind -> (store label that must exist in the household, what it means). Registry kinds need the
# bundle's science release instead.
_CHANGE = ("Hypothesis", "a_detected_change_with_hypotheses")
PREREQUISITES: dict[str, tuple[str, str]] = {
    **{k: ("MonitorRequest", "a_monitoring_request") for k in
       ("observation_assessment", "assessment_history", "explain", "coverage", "monitoring_summary", "memory_objects")},
    "baseline_approval": ("RoutineVersion", "a_routine_baseline_candidate"),
    **{k: _CHANGE for k in ("hypotheses", "hypothesis_history", "evidence_requests", "evidence_request_command",
                            "investigation_findings", "version_history", "revision_compare", "comparable_episodes")},
    **{k: ("Feature", "a_derived_version") for k in ("lineage", "receipt", "shared_ancestry", "graph_query")},
    "investigation_execute": ("EvidenceRequest", "an_evidence_request"),
    **{k: ("CareCase", "a_care_case") for k in ("care", "care_case_history", "care_event_command")},
}
NEEDS_REGISTRY = frozenset(REGISTRY_KINDS) | {"science_adoption"}


PRESENT_LABELS = ("ConsentGrant", "ChangeRecord", "ContextFact", "EvidenceRequestEvent", "CareCase")


def _present(host, eng, scope_id: str) -> dt.datetime | None:
    """The household's present as the engine knows it: the latest `available_at` among its
    authority, change, context, request and care records. The engine judges authority at an event's
    own time, so this is the time a command describing "now" would carry."""
    ts = [r["available_at_utc"] for lb in PRESENT_LABELS
          for r in host.store.select(eng, lb, [], scope_ids=[scope_id]) if r.get("available_at_utc")]
    return max(ts) if ts else None


def _read_authorized(host, actor, scope_id: str, kind: str) -> tuple[bool, str | None]:
    try:
        host.read_grant(actor, scope_id, labels=kind == "label_audit")
    except AccessDenied as e:
        return False, e.code
    return True, None


def _command_authorized(host, actor, scope_id: str, kind: str, grants: list[dict],
                        now: dt.datetime) -> tuple[bool, str | None, list[str]]:
    if kind in PRIVACY_COMMANDS:
        ok = actor.role == "resident"
        return ok, None if ok else "privacy_command_needs_the_households_resident", []
    held = []
    why = "no_operation_held"
    for op in sorted(COMMAND_OPERATIONS.get(kind, ())):
        g, w = A.authorise(grants, actor_id=actor.actor_id, operation=op, scope_id=scope_id, at=now, known_at=now)
        if g is not None:
            held.append(op)
        elif w:
            why = w
    return bool(held), None if held else why, held


def availability(host, actor, scope_id: str, *, has_registry: bool, commands: list[str], mode: str,
                 at: dt.datetime | None = None) -> dict:
    """Runs on the store's owner thread. `scope_id` has already been checked against the actor."""
    man = manifest(has_registry=has_registry, commands=commands, mode=mode)
    implemented = set(man["implemented"])
    eng = host.engine_grant()
    now, basis = (at, "caller") if at is not None else (_present(host, eng, scope_id), "household_latest_record")
    if now is None:
        now, basis = host.bundle.gateway_time, "bundle_clock"
    grants = [g for g in host.store.select(eng, "ConsentGrant", [], scope_ids=[scope_id])]
    present: dict[str, bool] = {}

    def exists(label: str) -> bool:
        if label not in present:
            present[label] = bool(host.store.select(eng, label, [], scope_ids=[scope_id]))
        return present[label]

    kinds = {}
    for k in sorted(KINDS):
        impl = k in implemented
        if KINDS[k].startswith("command:"):
            ok, why, held = _command_authorized(host, actor, scope_id, k, grants, now)
            auth = {"authorized": ok, "basis": "engine_authority" if k not in PRIVACY_COMMANDS else "household_resident",
                    **({"operations_held": held} if held else {}), **({"reason": why} if why else {})}
        else:
            ok, why = _read_authorized(host, actor, scope_id, k)
            auth = {"authorized": ok, "basis": "gateway_read_grant", **({"reason": why} if why else {})}
        if not ok:
            pre = {"status": "not_evaluated"}
        elif k in NEEDS_REGISTRY:
            pre = {"status": "met" if has_registry else "unmet", "requires": "an_adopted_science_release_in_the_bundle"}
        elif k in PREREQUISITES:
            label, what = PREREQUISITES[k]
            pre = {"status": "met" if exists(label) else "unmet", "requires": what}
        else:
            pre = {"status": "none_required"}
        kinds[k] = {"implemented": impl, **auth, "prerequisites": pre,
                    "eligible": impl and ok and pre["status"] in ("met", "none_required")}
    caps = []
    for cid, title, needs in CAPABILITIES:
        ks = [kinds[n] for n in needs if n in kinds]
        caps.append({"id": cid, "title": title, "needs": needs,
                     "implemented": all(x["implemented"] for x in ks),
                     "authorized": all(x["authorized"] for x in ks),
                     "eligible": all(x["eligible"] for x in ks),
                     "eligible_parts": sorted(n for n in needs if kinds.get(n, {}).get("eligible"))})
    return {"actor": actor.actor_id, "role": actor.role, "scope": scope_id,
            "evaluated_at": now.isoformat(), "evaluated_at_basis": basis, "kinds": kinds, "capabilities": caps,
            "semantics": {"implemented": "served end to end by this build",
                          "authorized": "this actor may use it in this household (gateway grant or engine authority)",
                          "prerequisites": "the household holds what it needs; not_evaluated when not authorized",
                          "eligible": "implemented and authorized and prerequisites met"}}
