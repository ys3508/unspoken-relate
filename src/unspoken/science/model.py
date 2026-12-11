"""Scientific knowledge registry: logical model (Phase 7A, scientific-evidence-integration-spec §4–§6).

A separate Relate store, never merged with a household store. No resident identifiers, no
participant data. Every object is versioned (`logical_id`, `version`); a correction is a new
version linked by SUPERSEDES, and earlier versions stay readable so historical receipts resolve.

Enumerations are the specification's proposed integration enums (§4). They are not GRADE
ratings and never numerical weights. `source_grade` is kept verbatim as the source reported it.
"""
from __future__ import annotations

LAYERS = ("ASSOCIATION", "MEASUREMENT", "DECISION")
DIRECTIONS = ("SUPPORTING", "AGAINST", "MIXED", "UNKNOWN")
SEARCH_STATUS = ("FOUND", "NOT_FOUND", "NOT_REVIEWED")
MEASUREMENT_BOUNDARY = ("MEASURABLE_UNDER_CONDITIONS", "PROXY_ONLY", "STRUCTURALLY_UNOBSERVABLE", "UNKNOWN",
                        "NOT_APPLICABLE")
REVIEW_DEPTH = ("METADATA", "ABSTRACT", "FULL_TEXT_EXTRACT_VIA_AUDIT", "FULL_TEXT_DIRECT", "DATA_FILE_INSPECTED",
                "UNKNOWN", "SYNTHETIC_FIXTURE")
# SYNTHETIC_FIXTURE: a review recorded by a test or the judge generator on synthetic fixture rows.
# It is not a reading of any source and must never be shown as a scientific review. Governance
# enforces it (governance.source_origin): fixture content takes only this depth, this depth is
# refused on content from a real source, and it never supports policy-scope approval.
REVIEW_STATUS = ("IMPORTED_UNREVIEWED", "NEEDS_RECONCILIATION", "IN_REVIEW", "REVIEWED_LIMITED",
                 "REVIEWED_APPROVED_FOR_SCOPE", "RETRACTED_OR_SUPERSEDED")
# Separate eligibilities a review can grant (Phase 7 preflight §5). None of them activates policy.
ELIGIBLE_USES = ("candidate_reasoning", "measurement_boundary", "policy_consideration")
EXPLANATION_CATEGORIES = ("CLINICAL", "BEHAVIORAL", "ENVIRONMENTAL", "SOCIAL", "SENSOR_SYSTEM", "OTHER_OR_UNKNOWN")
BOUNDARY_KINDS = ("source_prohibition", "open_question", "product_constraint")
RECONCILIATION_STATUS = ("UNRESOLVED", "RESOLVED_BY_REVIEW")
AUTHORITY_OPERATIONS = ("review_scientific_claim", "approve_policy_scope", "record_correction")

_S, _I, _B, _L = "str", "int", "bool", "strlist"
# Every registry object: these, plus `SciObject` and its own label.
COMMON = {"id": (_S, True), "logical_id": (_S, True), "version": (_I, True), "kind": (_S, True),
          "review_status": (_S, True), "release_seq": (_I, True)}
LABELS: dict[str, dict[str, tuple[str, bool]]] = {
    "SourceArtifact": {"filename": (_S, True), "sha256": (_S, True), "size_bytes": (_I, True), "role": (_S, True),
                       "precedence": (_I, True), "artifact_kind": (_S, True), "allowed_purpose": (_S, True),
                       "review_depth": (_S, True), "aliases": (_L, False), "retrieval_date": (_S, False),
                       "synthetic_fixture": (_B, True)},
    "SourceCell": {"artifact_id": (_S, True), "row_key": (_S, True), "row_index": (_I, True), "column": (_S, True),
                   "text": (_S, True), "sha256": (_S, True), "disposition": (_S, True)},
    "ScenarioDefinition": {"scenario_key": (_S, True), "title": (_S, True), "observable_text": (_S, True)},
    "ScientificClaim": {"scenario_key": (_S, True), "layer": (_S, True), "text": (_S, True),
                        "source_grade": (_S, False), "source_grade_raw": (_S, False), "compound_grade": (_B, True),
                        "search_status": (_S, True), "evidence_direction": (_S, True),
                        "reviewed_strength": (_S, True), "measurement_boundary": (_S, True),
                        "policy_eligible": (_B, True), "flags": (_L, False), "eligible_uses": (_L, False),
                        "citation_keys": (_L, False)},
    "Study": {"identifier": (_S, True), "citation_status": (_S, True), "review_depth": (_S, True)},
    "CandidateExplanation": {"scenario_key": (_S, True), "category": (_S, True), "text": (_S, True),
                             "origin": (_S, True), "eligible_uses": (_L, False)},
    "EvidenceCandidate": {"scenario_key": (_S, True), "marker": (_S, True), "text": (_S, True),
                          "eligible_uses": (_L, False)},
    "InferenceBoundary": {"scenario_key": (_S, True), "boundary_kind": (_S, True), "text": (_S, True),
                          "modality": (_S, False), "property": (_S, False),
                          "prohibited_promotions": (_L, False), "measurement_boundary": (_S, False),
                          "spec_pointer": (_S, False)},
    "ScientificConflict": {"scenario_key": (_S, True), "text": (_S, True), "treatment": (_S, True)},
    "PolicyProposal": {"scenario_key": (_S, True), "text": (_S, True), "policy_eligible": (_B, True),
                       "status": (_S, True), "absolute_language": (_L, False)},
    "ReconciliationItem": {"item_key": (_S, True), "status": (_S, True), "summary": (_S, True),
                           "spec_pointer": (_S, True)},
    "SensingModality": {"modality_key": (_S, True), "description": (_S, True)},
    "Construct": {"construct_key": (_S, True), "construct_kind": (_S, True), "description": (_S, True)},
    "Population": {"description": (_S, True)},
    "MeasurementMethod": {"description": (_S, True)},
    "EvidenceReview": {"reviewer_id": (_S, True), "authority_id": (_S, True), "subject_id": (_S, True),
                       "conclusion": (_S, True), "eligible_uses": (_L, False), "sections": (_L, True),
                       "review_depth": (_S, True), "limitations": (_S, True), "reviewed_at": (_S, True),
                       "approval_scope": (_S, False), "source_origin": (_S, False)},
    "ReviewAuthority": {"actor_id": (_S, True), "operations": (_L, True), "state": (_S, True),
                        "effective_from": (_S, True), "effective_to": (_S, False)},
    "PolicyScopeApproval": {"approver_id": (_S, True), "authority_id": (_S, True), "subject_id": (_S, True),
                            "review_id": (_S, True), "scope": (_S, True), "approved_at": (_S, True),
                            "activates_policy": (_B, True)},
    "Correction": {"actor_id": (_S, True), "subject_logical_id": (_S, True), "from_id": (_S, True),
                   "to_id": (_S, True), "reason": (_S, True), "recorded_at": (_S, True)},
}
# (type, source label, target label). `SciObject` is the super-label every object carries.
RELS = (
    ("EXTRACTED_FROM", "SciObject", "SourceCell"),
    ("CELL_OF", "SourceCell", "SourceArtifact"),
    ("CANDIDATE_REFERENCE", "SciObject", "Study"),
    ("SUPPORTED_BY_STUDY", "ScientificClaim", "Study"),
    ("CHALLENGED_BY_STUDY", "ScientificClaim", "Study"),
    ("HAS_CLAIM", "ScenarioDefinition", "ScientificClaim"),
    ("HAS_PLAUSIBLE_EXPLANATION", "ScenarioDefinition", "CandidateExplanation"),
    ("HAS_EVIDENCE_CANDIDATE", "ScenarioDefinition", "EvidenceCandidate"),
    ("MAY_HELP_DISTINGUISH", "EvidenceCandidate", "CandidateExplanation"),
    ("HAS_INFERENCE_LIMIT", "SciObject", "InferenceBoundary"),
    ("HAS_CONFLICT", "ScenarioDefinition", "ScientificConflict"),
    ("HAS_POLICY_PROPOSAL", "ScenarioDefinition", "PolicyProposal"),
    ("ABOUT_MODALITY", "SciObject", "SensingModality"),
    ("HAS_OBSERVABLE_SIGNAL", "ScenarioDefinition", "Construct"),
    ("STUDIED_IN", "ScientificClaim", "Population"),
    ("MEASURES_CONSTRUCT", "MeasurementMethod", "Construct"),
    ("CONCERNS", "ReconciliationItem", "SciObject"),
    ("REVIEWS", "EvidenceReview", "SciObject"),
    ("UNDER_AUTHORITY", "SciObject", "ReviewAuthority"),
    ("APPROVES_SCOPE_OF", "PolicyScopeApproval", "SciObject"),
    ("CORRECTS", "Correction", "SciObject"),
    ("SUPERSEDES", "SciObject", "SciObject"),
)
REL_TYPES = {r[0] for r in RELS}


def sci_id(release: str, kind: str, key: str, version: int = 1) -> str:
    """`science:<registry-release>:<kind>:<stable-key>@<version>` (spec §5)."""
    return f"{logical_id(release, kind, key)}@{version}"


def logical_id(release: str, kind: str, key: str) -> str:
    return f"science:{release}:{kind}:{key}"


def check(label: str, props: dict) -> list[str]:
    """Application-layer semantic checks before any write. Returns problems (empty if none)."""
    spec = {**COMMON, **LABELS[label]}
    out = [f"missing:{k}" for k, (_, req) in spec.items() if req and props.get(k) is None]
    out += [f"unknown_property:{k}" for k in props if k not in spec]
    enum = {"layer": LAYERS, "evidence_direction": DIRECTIONS, "search_status": SEARCH_STATUS,
            "measurement_boundary": MEASUREMENT_BOUNDARY, "review_depth": REVIEW_DEPTH,
            "review_status": REVIEW_STATUS, "category": EXPLANATION_CATEGORIES, "boundary_kind": BOUNDARY_KINDS}
    for k, allowed in enum.items():
        if props.get(k) is not None and props[k] not in allowed:
            out.append(f"bad_enum:{k}")
    for k in ("eligible_uses",):
        if any(u not in ELIGIBLE_USES for u in props.get(k) or []):
            out.append(f"bad_enum:{k}")
    if label == "ReviewAuthority" and any(o not in AUTHORITY_OPERATIONS for o in props.get("operations") or []):
        out.append("bad_enum:operations")
    if label == "ReconciliationItem" and props.get("status") not in RECONCILIATION_STATUS:
        out.append("bad_enum:status")
    if label == "PolicyProposal" and props.get("status") != "disabled":
        out.append("policy_proposal_must_be_disabled")
    if label == "PolicyScopeApproval" and props.get("activates_policy") is not False:
        out.append("approval_never_activates_policy")
    return out
