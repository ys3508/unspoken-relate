"""Read-only query contracts over the scientific registry (spec §9; Phase 7A/7B).

The household engines never get raw query access to the registry. They call these functions,
and anything they keep is an application-level reference that pins the exact release and
version (`ref`). No function here reads or returns personal data.

A scientific object is never evidence about a household. The household engines use it as
context: a requirement, a rationale or a boundary. They cite it with a non-contributing role
(TRACE `scientific_context`). It never counts as an independent root for a resident proposition.
"""
from __future__ import annotations

from .store import RegistryStore

REASONING, BOUNDARY = "candidate_reasoning", "measurement_boundary"


def ref(store: RegistryStore, node: dict, role: str) -> dict:
    """Application-level reference to one exact registry version (no native cross-store edge)."""
    man = getattr(store, "manifest", None) or {}
    revs = [store.get([s])[s] for _, s, _ in store.edges([node["id"]], ["REVIEWS"], forward=False)]
    depth = max(revs, key=lambda r: r["reviewed_at"])["review_depth"] if revs else None
    return {"registry_release": man.get("registry_release"), "registry_hash": man.get("registry_hash"),
            "object_id": node["id"], "logical_id": node["logical_id"], "version": node["version"],
            "label": node["label"], "review_status": node["review_status"], "role": role,
            "review_depth": depth, "synthetic_fixture_review": depth == "SYNTHETIC_FIXTURE"}


def _latest_all(store: RegistryStore, label: str, where: dict | None = None) -> list[dict]:
    best: dict[str, dict] = {}
    for n in store.nodes(label, where):
        if n["logical_id"] not in best or n["version"] > best[n["logical_id"]]["version"]:
            best[n["logical_id"]] = n
    return sorted(best.values(), key=lambda n: n["id"])


RETRACTED = "RETRACTED_OR_SUPERSEDED"


def get_boundaries(store: RegistryStore, *, modality: str | None = None, prop: str | None = None,
                   scenario: str | None = None) -> list[dict]:
    """Product constraints for a modality/property, and the scenario's source prohibitions and
    open questions. Applicability:
      applicable              the constraint's modality and property both match
      partially_applicable    the modality matches but the property differs or was not given
      not_applicable          another modality
      undetermined            no modality was given
    Product constraints restrict, so they are enforced whatever their review status (unreviewed or
    awaiting reconciliation included: a protective constraint stays on until governance removes it),
    with one exception: a constraint whose current version was retracted by a governed correction
    (`RETRACTED_OR_SUPERSEDED`) is `retracted` and not enforced. Its history is kept (earlier versions,
    the correction, every pinned receipt); it is no longer a current scientific basis. Only the latest
    version of each boundary is considered, so superseded versions never act. Source prohibitions
    and open questions are context: they are cited, not enforced. (Gate 3 retraction semantics.)"""
    out = []
    for b in _latest_all(store, "InferenceBoundary"):
        if scenario and b["scenario_key"] != scenario:
            continue
        if b["boundary_kind"] == "product_constraint":
            if modality is None:
                appl = "undetermined"
            elif b.get("modality") != modality:
                appl = "not_applicable"
            elif prop is not None and b.get("property") == prop:
                appl = "applicable"
            else:
                appl = "partially_applicable"
            if appl == "not_applicable" and scenario is None:
                continue
            retracted = b.get("review_status") == RETRACTED
            out.append({**_view(b), "applicability": appl, "retracted": retracted,
                        "enforced": appl in ("applicable", "partially_applicable") and not retracted})
        elif scenario is not None or modality is None:
            out.append({**_view(b), "applicability": "undetermined", "enforced": False})
    return out


def get_candidate_explanations(store: RegistryStore, scenario: str, *, include_unreviewed: bool = False) -> list[dict]:
    """Candidate explanation templates for a scenario; never diagnoses. Reviewed templates
    (eligible for candidate reasoning) are `usable`. The other_or_unknown option is always present."""
    out = []
    for e in _latest_all(store, "CandidateExplanation", {"scenario_key": scenario}):
        usable = REASONING in (e.get("eligible_uses") or []) and e["review_status"] == "REVIEWED_APPROVED_FOR_SCOPE"
        if usable or include_unreviewed or e["category"] == "OTHER_OR_UNKNOWN":
            out.append({**_view(e), "usable": usable or e["category"] == "OTHER_OR_UNKNOWN"})
    return out


def get_evidence_candidates(store: RegistryStore, scenario: str, *, include_unreviewed: bool = False) -> list[dict]:
    """Scenario-specific evidence candidates, no ranking. Availability and authorisation are
    gated by the caller (the household's grants and channels), never here."""
    out = []
    for c in _latest_all(store, "EvidenceCandidate", {"scenario_key": scenario}):
        usable = REASONING in (c.get("eligible_uses") or []) and c["review_status"] == "REVIEWED_APPROVED_FOR_SCOPE"
        if usable or include_unreviewed:
            out.append({**_view(c), "usable": usable})
    return out


def claims(store: RegistryStore, scenario: str, layer: str | None = None) -> list[dict]:
    rows = _latest_all(store, "ScientificClaim", {"scenario_key": scenario})
    return [_view(c) for c in rows if layer is None or c["layer"] == layer]


def explain_scientific_context(store: RegistryStore, object_id: str) -> dict:
    """Exact provenance of one version: source cells, reviews, candidate references,
    unresolved reconciliation items and the supersession chain."""
    from .governance import unresolved_items
    got = store.get([object_id])
    if object_id not in got:
        raise LookupError("no such scientific object version")
    n = got[object_id]
    latest = store.latest(n["logical_id"])
    cells = []
    for _, _, c in store.edges([object_id], ["EXTRACTED_FROM"]):
        cell = store.get([c])[c]
        art = store.get([cell["artifact_id"]])[cell["artifact_id"]]
        cells.append({"cell_id": c, "artifact": art["filename"], "artifact_sha256": art["sha256"],
                      "row": cell["row_key"], "column": cell["column"], "cell_sha256": cell["sha256"],
                      "synthetic_fixture": bool(art.get("synthetic_fixture"))})
    reviews = []
    for _, r, _ in store.edges([object_id], ["REVIEWS"], forward=False):
        rv = store.get([r])[r]
        reviews.append({k: rv.get(k) for k in ("id", "reviewer_id", "conclusion", "eligible_uses", "sections",
                                               "review_depth", "limitations", "reviewed_at", "source_origin")})
    refs = [store.get([d])[d] for _, _, d in store.edges([object_id], ["CANDIDATE_REFERENCE"])]
    history = sorted(store.nodes(where={"logical_id": n["logical_id"]}), key=lambda x: x["version"])
    return {"object": _view(n), "is_current": latest["id"] == object_id, "current_id": latest["id"],
            "source_cells": sorted(cells, key=lambda c: (c["column"], c["cell_id"])), "reviews": reviews,
            "candidate_references": sorted({r["identifier"] for r in refs}),
            "candidate_references_are_support": False,
            "unresolved_reconciliation": unresolved_items(store, n),
            "versions": [{"id": h["id"], "version": h["version"], "review_status": h["review_status"]}
                         for h in history]}


def affected_by_science_revision(store: RegistryStore, refs: list[dict]) -> list[dict]:
    """For pinned references (from household rules or receipts): those whose object has a newer
    version. The answer is a review requirement, never a medical conclusion and never a change
    to a historical receipt."""
    out = []
    for r in refs:
        latest = store.latest(r["logical_id"])
        if latest is not None and latest["id"] != r["object_id"]:
            out.append({"ref": r, "current_id": latest["id"], "current_review_status": latest["review_status"],
                        "action": "stale_review_required"})
    return out


def _view(n: dict) -> dict:
    return {k: v for k, v in n.items() if k != "release_seq"}
