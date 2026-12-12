"""Capability manifest and route table (Phase 8, R34 discovery; `unspoken.api/1`).

The eighteen capabilities use the frontend's ids and kind names (`frontend/assets/platform/
capabilities.js` on `v2/frontend-integration`), so discovery is one shared vocabulary. A kind is
listed as implemented only if this build serves it end to end (engine method, service dispatch
and route); otherwise it is listed under `not_implemented` with a reason. Nothing is reported
as implemented because it is planned.
"""
from __future__ import annotations

from ..whatif.branch import KINDS as WHATIF_KINDS
from . import graph as GQ
from . import versions as V

BASE = "/api/1"

# route name -> (HTTP method, path). The client binds this table and calls nothing else.
ROUTES: dict[str, tuple[str, str]] = {
    "version": ("GET", f"{BASE}/version"), "capabilities": ("GET", f"{BASE}/capabilities"),
    "capability_availability": ("GET", f"{BASE}/capabilities/availability"),
    "health": ("GET", "/health"), "ready": ("GET", "/ready"), "metrics": ("GET", f"{BASE}/metrics"),
    "session": ("POST", f"{BASE}/session"), "session_actor": ("POST", f"{BASE}/session/actor"),
    "session_reset": ("POST", f"{BASE}/session/reset"), "session_end": ("DELETE", f"{BASE}/session"),
    "session_release": ("POST", f"{BASE}/session/release"),
    "session_view": ("GET", f"{BASE}/session"),
    "command": ("POST", f"{BASE}/command"), "command_status": ("GET", f"{BASE}/command_status"),
    "what_if": ("POST", f"{BASE}/what_if"), "whatif_schemas": ("GET", f"{BASE}/what_if/schemas"),
    "capability_plan": ("POST", f"{BASE}/capability_plan"),
    **{f"graph_{op}": ("POST", f"{BASE}/graph/{op}") for op in GQ.OPERATIONS},
}
READS = ("observation_assessment", "assessment_history", "explain", "coverage", "monitoring_summary", "memory_objects",
         "lineage", "receipt", "shared_ancestry", "care", "care_case_history", "care_policy", "hypotheses",
         "hypothesis_history", "evidence_requests", "investigation_findings", "science_registry",
         "science_applicability", "inference_check", "self_audit", "comparable_episodes", "label_audit")
ROUTES.update({k: ("GET", f"{BASE}/read/{k}") for k in READS})

REGISTRY_KINDS = ("science_registry", "science_applicability", "inference_check")
# kind -> how it is served
KINDS: dict[str, str] = {**{k: k for k in READS}, "what_if": "what_if", "whatif_schemas": "whatif_schemas",
                         "capability_plan": "capability_plan", "graph_query": "graph_*",
                         "version_history": "graph_version_history", "revision_compare": "graph_revision_compare",
                         "as_of": "as_of parameter on observation_assessment, memory_objects, care, hypotheses, "
                                  "investigation_findings; graph_historical_compare",
                         "baseline_approval": "command:baseline_approval",
                         "evidence_request_command": "command:evidence_request_command",
                         "investigation_execute": "command:evidence_request_command (event execute)",
                         "care_event_command": "command:care_event_command",
                         "science_adoption": "command:science_adoption", "context_report": "command:context_report",
                         "verification_command": "command:verification_command",
                         "withdraw_consent": "command:withdraw_consent", "erasure": "command:erasure",
                         "requeue_change": "command:requeue_change"}

CAPABILITIES = [
    ("observability", "Household observability", ["observation_assessment", "coverage", "monitoring_summary"]),
    ("memory", "Living memory and baselines", ["memory_objects", "baseline_approval"]),
    ("hypotheses", "Competing hypotheses", ["hypotheses", "hypothesis_history"]),
    ("nbe", "Next Best Evidence", ["hypotheses"]),
    ("acquisition", "Evidence acquisition and qualification",
     ["evidence_requests", "evidence_request_command", "investigation_findings", "investigation_execute"]),
    ("trace", "TRACE and provenance", ["lineage", "receipt", "shared_ancestry"]),
    ("care", "Care decisions and lifecycle", ["care", "care_case_history", "care_policy", "care_event_command"]),
    ("revision", "Selective belief revision", ["version_history", "revision_compare"]),
    ("science_graph", "Scientific knowledge graph", ["science_registry"]),
    ("science_reasoning", "Scientific reasoning and scientific TRACE",
     ["science_applicability", "inference_check", "receipt", "science_adoption"]),
    ("whatif", "What-if (eleven operations)", ["what_if", "whatif_schemas"]),
    ("self_audit", "Observability self-audit", ["self_audit"]),
    ("capability_planning", "Sensor capability planning", ["capability_plan"]),
    ("episodes", "Historical and comparable episodes", ["comparable_episodes", "as_of"]),
    ("label_audit", "Label provenance audit", ["label_audit"]),
    ("research", "Researcher workflows", ["science_registry", "what_if", "label_audit"]),
    ("replay", "V2 Home Replay", ["what_if"]),
    ("graph", "Interactive graph queries and revision compare", ["graph_query", "revision_compare"]),
]


def manifest(*, has_registry: bool, commands: list[str], mode: str) -> dict:
    missing = {}
    if not has_registry:
        missing.update({k: "no_science_release_in_bundle" for k in REGISTRY_KINDS})
    implemented = sorted(k for k in KINDS if k not in missing and (not KINDS[k].startswith("command:")
                                                                    or KINDS[k].split(":")[1].split(" ")[0] in commands))
    not_impl = [{"kind": k, "reason": r} for k, r in sorted(missing.items())]
    caps = [{"id": cid, "title": title, "needs": needs,
             "available": all(n in implemented for n in needs)} for cid, title, needs in CAPABILITIES]
    return {"implemented": implemented, "not_implemented": not_impl, "capabilities": caps,
            "kinds": {k: v for k, v in KINDS.items()},
            "routes": {k: {"method": m, "path": p} for k, (m, p) in sorted(ROUTES.items())},
            "commands": commands, "whatif_kinds": list(WHATIF_KINDS), "graph_operations": list(GQ.OPERATIONS),
            "graph_limits": {"default_depth": GQ.DEFAULT_DEPTH, "max_depth": GQ.MAX_DEPTH,
                             "default_fanout": GQ.DEFAULT_FANOUT, "max_fanout": GQ.MAX_FANOUT,
                             "max_nodes": GQ.MAX_NODES},
            "freshness_states": ["current", "pending_revision", "stale", "superseded", "not_fit_for_current_use"],
            "revision_states": ["accepted", "pending", "completed", "failed", "retryable", "superseded"],
            "revision_states_note": "this engine reports pending, completed, failed and retryable; accepted and "
                                    "superseded are in the contract but no current path produces them",
            "command_outcomes": ["accepted", "corrected", "duplicate", "rejected", "quarantined", "applied",
                                 "requeued", "refused"],
            "accept_contract": sorted(V.SERVED.values()), "mode": mode,
            "identity": "synthetic_unauthenticated"}
