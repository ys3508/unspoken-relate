"""TRACE evidence receipts (Phase 4, provisional until Gate 1 passes).

A receipt is computed on request from one stored derived version and its graph lineage. It is
not stored: the stored versions and edges are the record, and a receipt is a deterministic
reading of them. Its `receipt_id` is a content hash of what it explains (the subject version
and every lineage node version, with roles). A new version of anything in the lineage gives a
new receipt id. This module revises nothing. It reports today's standing (`fitness`) through
the engines' own stale and pending rules, so there is no second revision mechanism.

Times are kept apart:
- `computed_at`: when the version was actually computed (runtime clock).
- `knowledge_horizon`: what it had read (`knowledge_seq`, `known_by`) and the release cut-off.
- Evidence `recorded_at`: journal ordering time, strictly increasing (G1-R05). It is not the
  physical receipt time, which is not recorded (`physical_receipt_time: not_recorded`).
- `generated_at`: when this receipt was produced. It is not part of `receipt_id`.
"""
from __future__ import annotations

import datetime as dt
import json
from typing import Any

from .. import SCHEMA_VERSION
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import Grant
from ..store import schema as S
from .lineage import CONTRIBUTING, U, lineage

RECEIPT_CONTRACT = "unspoken.trace.receipt/0.1-provisional"

# What a version concluded, by label. Memory values are JSON strings in the store.
CONCLUSION = {
    "ObservationAssessment": ("predicate", "spatial_scope", "status", "result", "capability",
                              "uncertainty_reasons", "missing_requirements"),
    "Feature": ("construct", "spatial_scope", "completeness", "eligible", "values", "reasons"),
    "RoutineVersion": ("stage", "status", "attribution", "method", "intervals", "support_days", "activation",
                       "inactive_reason"),
    "ChangeRecord": ("comparison", "status", "reasons", "sustained", "alternative_explanations", "cause"),
    "DecisionVersion": ("action_classes", "actions", "abstain_reasons", "limitations", "placement_basis",
                        "policy_id", "policy_version", "policy_status", "policy_hash"),
    "CareCase": ("case_key", "action_class", "state", "from_state", "event", "applied", "refusal", "actor_id",
                 "actor_role", "case_scope", "obligations", "policy_id", "policy_version"),
    "Notification": ("notification_key", "case_key", "channel", "recipient_role", "state"),
    "Hypothesis": ("family", "family_key", "applicability", "applicability_reason", "factor", "presence_status",
                   "presence_reason", "relationship_status", "relationship_reason", "conflict", "gaps",
                   "independence", "rule_version"),
    "EvidenceRecommendation": ("status", "recommended", "selection", "abstain_reason", "rule_version"),
    "EvidenceRequest": ("request_key", "state", "from_state", "event", "applied", "refusal", "actor_id",
                        "candidate_kind", "family", "fulfilled_by", "rule_version"),
    "InvestigationFinding": ("investigation_kind", "outcome", "answer", "reason", "measures", "evidence_class", "new_source",
                             "independent_corroboration", "source_overlap", "limitations", "config", "config_status",
                             "executed_by", "rule_version"),
}
NOT_FITNESS_ROLES = {"acted_on", "fulfilment"}
JSON_FIELDS = ("actions", "values", "intervals", "sustained", "missing", "unusable", "counts", "excluded", "days", "params",
               "gaps", "contributions", "independence", "recommended", "candidates", "selection", "requirements",
               "science_context", "measures")


def _val(n: dict, k: str):
    v = n.get(k)
    return json.loads(v) if k in JSON_FIELDS and isinstance(v, str) else v


def fitness(store, grant: Grant, node: dict, scope_id: str, *, obs=None, mem=None, care=None) -> dict[str, Any]:
    """Today's standing of one stored version: current, superseded, stale or pending_revision.
    The stale and pending rules are the engines' own; nothing is recomputed."""
    versions = store.select(grant, node["label"], [("logical_id", "=", node["logical_id"])], scope_ids=[scope_id])
    newer = sorted((v for v in versions if v["version"] > node["version"]), key=lambda v: v["version"])
    if newer:
        return {"fitness": "superseded", "superseded_by": newer[-1]["id"]}
    if node.get("stale"):
        return {"fitness": "stale", "stale_reason": node.get("stale_reason")}
    if node["label"] == "ObservationAssessment":
        if obs is None:
            return {"fitness": "unknown", "reason": "no_engine_to_check_pending_changes"}
        pending = obs._pending([node]).get(node["logical_id"])
    elif node["label"] in ("DecisionVersion", "CareCase", "Notification"):
        # The care engine is passed explicitly (ReadAPI); `mem.care` is kept only as a fallback
        # (G2-T09: the public ReadAPI never set it, so every care receipt read "unknown").
        care = care if care is not None else (getattr(mem, "care", None) if mem is not None else None)
        if care is None:
            return {"fitness": "unknown", "reason": "no_engine_to_check_pending_changes"}
        view = care.read(grant, node["request_key"], scope_id)
        part = (view["decision"] if node["label"] == "DecisionVersion" else
                view["cases"].get(node.get("case_key")) if node["label"] == "CareCase" else
                view["notifications"].get(node.get("notification_key")))
        pending = "care" if part and part.get("freshness") == "pending_revision" else None
    elif node["label"] in ("Hypothesis", "EvidenceRecommendation"):
        hyp = getattr(mem, "hypothesis", None) if mem is not None else None
        if hyp is None:
            return {"fitness": "unknown", "reason": "no_engine_to_check_pending_changes"}
        pending = hyp.pending(scope_id).get(node["logical_id"])
    elif node["label"] == "EvidenceRequest":
        hyp = getattr(mem, "hypothesis", None) if mem is not None else None
        if hyp is None:
            return {"fitness": "unknown", "reason": "no_engine_to_check_pending_changes"}
        rows = [r for r in hyp.evidence_requests(grant, node["change_key"], scope_id) if r["id"].split("@")[0]
                == node["logical_id"]]
        pending = "evidence_request_event" if rows and rows[0]["freshness"] == "pending_revision" else None
    else:
        if mem is None:
            return {"fitness": "unknown", "reason": "no_engine_to_check_pending_changes"}
        pending = node["logical_id"] if node["logical_id"] in mem._pending(scope_id) else None
    if pending:
        return {"fitness": "pending_revision"} | ({"pending_change": pending} if pending.startswith("chg:") else {})
    return {"fitness": "current"}


def _superseded_inputs(store, grant: Grant, lin: dict, version_id: str, scope_id: str) -> dict[str, str]:
    """Inputs that a later version of the same record has replaced (a correction), as
    {input id: newest version id}. The subject's own earlier versions, erased inputs and records
    cited only as acted on or as fulfilment are left out. A version resting on a replaced input
    keeps its identity and its history; it is not presented as fit for current use (R30)."""
    subject_lid = lin["nodes"][version_id].get("logical_id")
    out = {}
    for i, n in sorted(lin["nodes"].items()):
        if i == version_id or n["state"] == "erased" or n.get("logical_id") in (None, subject_lid) \
                or (n["roles"] and set(n["roles"]) <= NOT_FITNESS_ROLES):
            continue
        rows = store.select(grant, n["label"], [("logical_id", "=", n["logical_id"])], scope_ids=[scope_id])
        newest = max(rows, key=lambda r: r["version"], default=None)
        if newest is not None and newest["version"] > n["version"]:
            out[i] = newest["id"]
    return out


def receipt(store, grant: Grant, version_id: str, scope_id: str, *, obs=None, mem=None, journal=None,
            clock=None, care=None) -> dict[str, Any]:
    """The receipt of one stored derived version, read with the caller's grant."""
    lin = lineage(store, grant, version_id, scope_id)
    node = store.get(grant, [version_id], scope_ids=[scope_id])[version_id]
    fit = fitness(store, grant, node, scope_id, obs=obs, mem=mem, care=care)
    # A record cited only as what a request acted on, or as what fulfilled it, does not decide the
    # request's fitness (its own lifecycle does); every other stale input does.
    stale_inputs = sorted(i for i, n in lin["nodes"].items() if i != version_id and n["state"] == "stale"
                          and not (n["roles"] and set(n["roles"]) <= NOT_FITNESS_ROLES))
    erased = sorted(i for i, n in lin["nodes"].items() if n["state"] == "erased")
    superseded = _superseded_inputs(store, grant, lin, version_id, scope_id)

    conclusion = {k: _val(node, k) for k in CONCLUSION[node["label"]] if k in node}
    # A version that is not current today is explained as history: its conclusion is shown
    # under `historical_conclusion`, never as the current answer.
    current = (fit["fitness"] == "current" and not stale_inputs and not erased and not superseded
               and not lin["horizon_breaches"])

    contributions: dict[str, list] = {}
    for i, n in sorted(lin["nodes"].items()):
        if i == version_id:
            continue
        for r in n["roles"]:
            contributions.setdefault(r, []).append(_cite(i, n))
    ex_ids = sorted(i for i, n in lin["nodes"].items() if "excluded" in n["roles"])
    ex_nodes = store.get(grant, ex_ids, scope_ids=[scope_id]) if ex_ids else {}
    # An excluded day says why it was left out (not eligible, and its own reasons).
    excluded = [dict(_cite(i, lin["nodes"][i]), reasons=ex_nodes.get(i, {}).get("reasons") or [],
                     completeness=ex_nodes.get(i, {}).get("completeness")) for i in ex_ids]

    gaps = _gaps(node)
    redacted = _redacted_through(journal, node.get("knowledge_seq")) if journal is not None else None
    body = {
        "contract": RECEIPT_CONTRACT,
        "kind": "historical_assessment",
        "subject": {"id": version_id, "label": node["label"], "logical_id": node["logical_id"],
                    "version": node["version"], "scope_id": scope_id},
        "conclusion" if current else "historical_conclusion": conclusion,
        "evidence": {"lineage_nodes": len(lin["nodes"]) - 1, "contributions": contributions,
                     "excluded": excluded},
        # one category for inputs the caller cannot read, whatever the reason (Gate 3, G3-08)
        "missing_disputed_unavailable": gaps | {"inputs_not_available_to_caller": lin["inputs_not_available_to_caller"],
                                                 "erased_inputs": len(erased)},
        "knowledge_horizon": {"knowledge_seq": node.get("knowledge_seq"),
                              "known_by": canon_value(node.get("known_by" + U)),
                              "cutoff": canon_value(node.get("cutoff" + U)),
                              "journal": {"store_id": store.store_id, "dataset": node.get("dataset_id"),
                                          "release": node.get("release")},
                              "breaches": lin["horizon_breaches"]},
        "configuration": {"rule_version": node.get("rule_version"), "params": _val(node, "params"),
                          "schema": S.SCHEMA_ID, "schema_version": SCHEMA_VERSION},
        "times": {"computed_at": canon_value(node.get("computed_at" + U)),
                  "trigger": node.get("trigger"),
                  "evidence_time_axis": "recorded_at = journal ordering time (strictly increasing)",
                  "physical_receipt_time": "not_recorded"},
    }
    # Phase 7B: scientific context is cited with exact registry ids and the pinned release hash,
    # and never contributes: it is not evidence and it moved no epistemic state.
    sci = _val(node, "science_context")
    if sci:
        body["scientific_context"] = {
            "contributes": False, "role": sci.get("role", "scientific_context"), "status": sci.get("status"),
            "adoption_id": sci.get("adoption_id"), "registry_release": sci.get("registry_release"),
            "registry_hash": sci.get("registry_hash"), "cited_ids": sci.get("cited") or [],
            "boundaries": sci.get("boundaries") or [], "blocked_promotions": sci.get("blocked_promotions") or [],
            # R29: the basis of every review behind the cited objects travels with the receipt, so a
            # synthetic fixture review is never read as a reading of a source.
            "review_basis": sci.get("review_basis")}
    # What is explained: exact versions and their roles. Today's standing (stale, superseded,
    # pending) is reported in `current_standing` and does not change the receipt's identity.
    ident = {"subject": version_id, "nodes": {i: [n.get("version"), n["roles"]] for i, n in lin["nodes"].items()}}
    if sci:
        ident["science"] = [sci.get("registry_hash"), sorted(sci.get("cited") or [])]
    rid = content_hash(json.dumps(ident, sort_keys=True))[:32]
    standing = fit | ({"inputs_stale": stale_inputs} if stale_inputs else {}) \
        | ({"inputs_superseded": superseded} if superseded else {})
    if not current and fit["fitness"] == "current":
        # The version itself stands, but something it rests on does not.
        standing = {**standing, "fitness": "not_fit_for_current_use",
                    "reasons": sorted(({"stale_inputs"} if stale_inputs else set())
                                      | ({"superseded_inputs"} if superseded else set())
                                      | ({"erased_inputs"} if erased else set())
                                      | ({"horizon_breach"} if lin["horizon_breaches"] else set()))}
    reproducible = ("not_reproducible:evidence_erased" if erased
                    else "not_reproducible:inputs_not_available" if lin["inputs_not_available_to_caller"]
                    else "not_verified:journal_entries_redacted" if redacted
                    else "unchecked:no_journal" if journal is None
                    else "reproducible_from_journal_prefix")
    clock = clock or (lambda: dt.datetime.now(dt.timezone.utc))
    return {"receipt_id": rid, **body, "current_standing": standing, "reproducibility": reproducible,
            "lineage_access": "complete" if not (lin["inputs_not_available_to_caller"] or erased)
            else "incomplete", "generated_at": canon_value(clock())}


def _cite(i: str, n: dict) -> dict:
    out = {"id": i, "label": n["label"]}
    for k in ("version", "channel_id", "result", "quality", "status", "recorded_at", "available_at", "event_start",
              "cutoff", "knowledge_seq", "state", "stale_reason"):
        if n.get(k) is not None:
            out[k] = n[k]
    return out


def _gaps(node: dict) -> dict[str, Any]:
    """What the version itself recorded as missing, unusable, disputed or unresolved."""
    out: dict[str, Any] = {}
    if node["label"] == "ObservationAssessment":
        counts = _val(node, "counts") or {}
        out["uncertainty_reasons"] = node.get("uncertainty_reasons") or []
        out["missing_requirements"] = node.get("missing_requirements") or []
        out["record_counts"] = {k: counts.get(k) for k in ("invalid", "declared_missing", "unusable",
                                                           "outside_scope_or_unplaced") if k in counts}
        out["conflicts"] = counts.get("conflicts", [])
    elif node["label"] == "Feature":
        out["missing_intervals"] = _val(node, "missing") or []
        out["unusable_intervals"] = _val(node, "unusable") or []
        out["disputed_ids"] = node.get("disputed_ids") or []
    else:
        out["reasons"] = node.get("reasons") or []
    return out


def _redacted_through(journal, seq: int | None) -> bool:
    """Has any journal entry up to this position been redacted? Then the version can no longer
    be recomputed from the journal and the receipt must not claim it can. (Conservative: the
    erased stub does not say whose entry it was.)"""
    if seq is None:
        return True
    return any(e.outcome == "erased" for e in journal.entries() if e.seq <= seq)


def replay_receipt(answer: dict) -> dict[str, Any]:
    """A receipt for an answer computed now at some cut-off (`Engine.evaluate`), never stored.
    It cites the evidence ids the computation used, by role, and says plainly that it is a
    replay, not an assessment that was made at that time."""
    roles = {"direct_support": answer.get("supporting_ids", []),
             "direct_contradiction": answer.get("contradicting_ids", []),
             "coverage": answer.get("coverage_basis_ids", []), "context": answer.get("context_ids", []),
             "registry": answer.get("registry_ids", [])}
    body = {"contract": RECEIPT_CONTRACT, "kind": "replay",
            "note": "computed now at the stated cut-off; not a record of an assessment made at that time",
            "conclusion": {k: answer.get(k) for k in CONCLUSION["ObservationAssessment"]},
            "evidence": {"contributions": {k: sorted(v) for k, v in roles.items() if v}},
            "knowledge_horizon": {"knowledge_seq": answer.get("knowledge_seq"), "cutoff": answer.get("cutoff"),
                                  "known_by": answer.get("known_by")},
            "configuration": {"rule_version": answer.get("rule_version")}}
    return {"receipt_id": content_hash(json.dumps(body, sort_keys=True, default=str))[:32], **body}
