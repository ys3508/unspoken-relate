"""Synthetic label-provenance audit (Phase 7E).

Reference labels sit in their own partition. Only an offline scorer's grant (purpose
`offline_scoring`) reads them, and no engine does. This audit reads that partition and reports,
per label:
- how the label came to be: its generating process, selection mechanism and time semantic;
- whether it can serve as an independent outcome, given its declared independence.

The audit also checks the structural guarantee that no derived engine version depends on a label.

The audit is defined over the synthetic store. Applying it to real labels (for example the
TIHM or MAISON annotations named in the research record) is a governed real-data activity.
That activity is blocked by governance and data availability; it is not a missing feature.
"""
from __future__ import annotations

from ..governance.gateway import Grant

RULE = "label-audit/0.1-synthetic"
FINDINGS = {
    "circular_with_sensing": "the label was produced from the sensing it would be used to evaluate",
    "model_selected": "the labelled cases were selected by a model; prevalence and timing are biased",
    "independence_unknown": "the independence of the label is not declared",
    "outcome_eligible_but_not_independent": "declared outcome-eligible although not independent",
    "onset_not_established": "the label time is a review or assessment time, not the event onset",
    "time_semantic_unknown": "what the label time means is unknown",
    "process_unknown": "no generating process is recorded",
}


def label_findings(label: dict, has_process: bool) -> list[str]:
    out = []
    ind = label["independence"]
    if ind == "same_channel_threshold":
        out.append("circular_with_sensing")
    elif ind == "model_selected":
        out.append("model_selected")
    elif ind == "unknown":
        out.append("independence_unknown")
    if label["outcome_eligible"] and ind != "independent":
        out.append("outcome_eligible_but_not_independent")
    ts = label["time_semantic"]
    if ts in ("review_time", "assessment_date"):
        out.append("onset_not_established")
    elif ts == "unknown":
        out.append("time_semantic_unknown")
    if not has_process:
        out.append("process_unknown")
    return out


def label_audit(store, grant: Grant, scope_id: str) -> dict:
    """`grant` must be an offline scorer's grant with the label kind. The store refuses any other."""
    labels = store.select(grant, "LabelRecord", [("scope_id", "=", scope_id)], scope_ids=[scope_id])
    latest: dict[str, dict] = {}
    for x in labels:
        if x["logical_id"] not in latest or x["version"] > latest[x["logical_id"]]["version"]:
            latest[x["logical_id"]] = x
    ids = sorted(x["id"] for x in latest.values())
    procs = {s: d for s, d in store.edges_from(grant, ids, ("GENERATED_BY",), scope_ids=[scope_id])} if ids else {}
    rows = []
    for lid in ids:
        x = next(v for v in latest.values() if v["id"] == lid)
        f = label_findings(x, lid in procs)
        rows.append({"id": lid, "original_type": x["original_type"], "time_semantic": x["time_semantic"],
                     "selection_mechanism": x["selection_mechanism"], "independence": x["independence"],
                     "outcome_eligible": x["outcome_eligible"], "process": procs.get(lid),
                     "findings": f, "usable_as_independent_outcome": not f})
    engine_dependents = sorted(store.dependents(ids)) if ids else []
    return {"rule": RULE, "scope": scope_id, "labels": rows, "finding_meanings": FINDINGS,
            "usable_as_independent_outcome": [r["id"] for r in rows if r["usable_as_independent_outcome"]],
            "engine_versions_depending_on_labels": engine_dependents,
            "label_partition_respected": not engine_dependents,
            "real_data": "governance_blocked: applying this audit to real labels is a governed research activity"}
