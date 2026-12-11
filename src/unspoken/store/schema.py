"""The schema registry: the single definition of labels, properties and relationship types.

Both stores generate their DDL from this module and the write layer validates against it.
Relate 1.6.0 enforces part of it (keys, required properties, property types, one source and
one target label per relationship type); it does not enforce closed vocabularies,
enumerations or acyclicity (capability spike S02b, S02c, G05), so the write layer does.

Deviations from `docs/main/graph-ontology-v0.1.md`, each forced by a spike finding:
- Shared super-labels carry the edge contracts, because a relationship type can name only one
  source and one target label.
- `FROM_SOURCE` (fact -> source record) is separate from `DERIVED_FROM` (derived -> evidence),
  for the same reason.
- `SERVES` (channel -> scope) and `LABEL_FOR` (label -> scope) make scope membership explicit.
- A `Placement` node carries the validity interval that the ontology put on `LOCATED_IN`,
  because relationship-property indexes are not used by the planner (M05b).

Labels marked `declared` are registered so the vocabulary is complete; their property
contracts are added with the module that owns them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..contracts import enums as E
from ..contracts.timebase import SUFFIX

SCHEMA_ID = "unspoken-graph/7"   # /7: Phase 7 (request fields, care reopening lineage, hypothesis relationship and science context, science adoption); /3: Phase 5 care labels; /4: Gate 2 case fields and states; /5: Phase 6 hypothesis labels; /6: coverage and independence verification, evidence requests (synthetic stores rebuild from the journal)

# Property kinds: str, int, float, bool, strlist, utc (always-UTC datetime), time (basis-dependent).
CORE = {"id": ("str", True, None), "origin": ("str", True, E.MODES), "dataset_id": ("str", True, None),
        "release": ("str", True, None), "recorded_at_utc": ("utc", True, None)}
VERSIONED = {"logical_id": ("str", True, None), "version": ("int", True, None)}
OPERATIONAL_PROPS = ("stale", "stale_reason")       # processing state, excluded from the content hash
# When a derived node was actually computed and written. Kept on the node, but not part of what
# it says: two runs, or a rebuild, give the same answer at different times (closure A4).
RUNTIME_PROPS = ("recorded_at_utc", "computed_at_utc")
OPERATIONAL_LABELS = ("StoreMeta", "ChangeEvent", "PrivacyMark")   # not facts; never exported or hashed

SUPER_LABELS = ("Node", "Evidence", "Derived", "Versioned", "Scope", "Label", "CareRecord")


@dataclass(frozen=True)
class LabelSpec:
    name: str
    supers: tuple[str, ...] = ()
    props: dict = field(default_factory=dict)         # name -> (kind, required, enum or None)
    times: dict = field(default_factory=dict)         # base name -> required
    indexed: tuple[str, ...] = ()                     # property or time base names
    status: str = "active"                            # active | declared

    @property
    def versioned(self) -> bool:
        return "Versioned" in self.supers

    def all_labels(self) -> tuple[str, ...]:
        return ("Node", self.name) + self.supers

    def properties(self) -> dict:
        """Physical properties: name -> (kind, required, enum)."""
        out = dict(CORE)
        if self.versioned:
            out.update(VERSIONED)
        out.update(self.props)
        for base in self.times:
            for sfx in SUFFIX.values():
                out[base + sfx] = ("time" + sfx, False, None)
        return out


@dataclass(frozen=True)
class RelSpec:
    name: str
    source: str            # a label or super-label
    target: str
    family: str | None = None      # "dependency" or "version": must stay acyclic within the family


def _L(name, supers=(), props=None, times=None, indexed=(), status="active"):
    return LabelSpec(name, tuple(supers), props or {}, times or {}, tuple(indexed), status)


_S, _I, _F, _B = "str", "int", "float", "bool"
_AVAIL = {"availability_basis": (_S, True, E.AVAILABILITY_BASES)}
# Common to the memory objects: scope, the request they answer, the construct, runtime metadata.
_MEM = {"scope_id": (_S, True, None), "scope_kind": (_S, True, None), "request_id": (_S, True, None),
        "request_key": (_S, True, None), "construct": (_S, True, None), "property": (_S, True, None),
        "spaces": ("strlist", True, None), "spatial_scope": (_S, True, None), "rule_version": (_S, True, None),
        "trigger": (_S, True, None), "computed_at_utc": ("utc", True, None), "known_by_utc": ("utc", True, None),
        "knowledge_seq": (_I, True, None)}       # journal position read up to (OBS-R14, I-03)
_MEM_T = {"event_start": True, "event_end": True, "cutoff": True}
# Common to the Phase 6 objects: scope, rule version, runtime metadata, knowledge horizon.
_HYP = {"scope_id": (_S, True, None), "scope_kind": (_S, True, None), "rule_version": (_S, True, None),
        "trigger": (_S, True, None), "computed_at_utc": ("utc", True, None), "known_by_utc": ("utc", True, None),
        "knowledge_seq": (_I, True, None)}
# Common to the care objects (Phase 5): scope, the care request, the policy, runtime metadata.
_CARE = {"scope_id": (_S, True, None), "scope_kind": (_S, True, None), "request_id": (_S, True, None),
         "request_key": (_S, True, None), "episode_key": (_S, True, None), "policy_id": (_S, True, None),
         "policy_version": (_S, True, None), "policy_status": (_S, True, E.POLICY_STATUSES),
         "policy_hash": (_S, True, None), "rule_version": (_S, True, None), "trigger": (_S, True, None),
         "computed_at_utc": ("utc", True, None), "known_by_utc": ("utc", True, None),
         "knowledge_seq": (_I, True, None)}
_INPUT = {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "state": (_S, True, E.GRANT_STATES),
          "reason": (_S, False, None), **_AVAIL}

LABELS: dict[str, LabelSpec] = {s.name: s for s in [
    _L("DatasetRelease", (), {"time_basis": (_S, True, E.TIME_BASES), "licence_status": (_S, True, None),
                              "access_class": (_S, True, E.ACCESS_CLASSES), "study_setting": (_S, True, None),
                              "source_uri": (_S, False, None), "manifest_sha256": (_S, False, None)}),
    _L("SourceRecord", (), {"pointer_kind": (_S, True, ("fixture", "file")), "file_sha256": (_S, False, None)}),
    _L("Platform", ("Scope",), {"description": (_S, False, None)}),
    _L("Household", ("Scope",), {"composition_status": (_S, False, E.COMPOSITION_STATUSES)}),
    _L("StudyParticipant", ("Scope",), {"linkage_basis": (_S, False, None)}),
    _L("Channel", (), {"modality": (_S, True, None), "detectable_property": (_S, True, None),
                       "scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS),
                       "platform_id": (_S, False, None), "unit": (_S, False, None),
                       "value_min": (_F, False, None), "value_max": (_F, False, None),
                       "availability_basis": (_S, False, E.AVAILABILITY_BASES)},
       {"available_at": False}, indexed=("scope_id",)),
    _L("Observation", ("Evidence", "Versioned"),
       {"channel_id": (_S, True, None), "scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS),
        "precision": (_S, True, E.PRECISIONS), "result": (_S, True, E.OBSERVATION_RESULTS),
        "quality": (_S, True, E.QUALITIES), "value_num": (_F, False, None), "value_text": (_S, False, None),
        "unit": (_S, False, None), "tz_original": (_S, False, None), "source_id": (_S, True, None),
        "source_row_start": (_I, False, None), "source_row_end": (_I, False, None), **_AVAIL},
       {"event_start": True, "event_end": True, "available_at": True},
       indexed=("logical_id", "scope_id", "channel_id", "event_start", "available_at")),
    _L("CoverageWindow", ("Evidence", "Versioned"),
       {"channel_id": (_S, True, None), "status": (_S, True, E.COVERAGE_STATUSES),
        "basis": (_S, True, E.COVERAGE_BASES), "reason": (_S, False, None), **_AVAIL},
       {"event_start": True, "event_end": True, "available_at": True},
       indexed=("logical_id", "channel_id", "event_start", "available_at")),
    _L("ContextFact", ("Evidence", "Versioned"),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "predicate": (_S, True, None),
        "value_text": (_S, False, None), "verification_state": (_S, True, E.VERIFICATION_STATES),
        "source_role": (_S, True, E.SOURCE_ROLES), "reported_by": (_S, False, None), **_AVAIL},
       {"valid_from": True, "valid_to": False, "available_at": True},
       indexed=("logical_id", "scope_id", "valid_from", "available_at")),
    _L("LabelRecord", ("Label", "Versioned"),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "original_type": (_S, True, None),
        "time_semantic": (_S, True, E.LABEL_TIME_SEMANTICS), "selection_mechanism": (_S, True, None),
        "independence": (_S, True, E.LABEL_INDEPENDENCE), "outcome_eligible": (_B, True, None),
        "process_id": (_S, False, None)},
       {"event_start": False}, indexed=("logical_id", "scope_id")),
    _L("LabelProcess", ("Label",)),
    _L("VerificationRecord", ("Label",), status="declared"),
    # What is left after an erasure: a count and a time. It names no subject and no erased record.
    _L("Tombstone", ("Evidence",), {"n_nodes": (_I, True, None), "n_edges": (_I, True, None),
                                    "reason": (_S, True, ("erasure",))}),
    # Declared: vocabulary complete, property contracts arrive with their modules.
    _L("Resident", ("Scope",), status="declared"),
    # Observability (Phase 2, `unspoken-graph/2`).
    _L("Room", (), {"scope_id": (_S, True, None), "name": (_S, True, None)}, indexed=("scope_id",)),
    _L("Sensor", status="declared"),
    _L("Placement", ("Evidence", "Versioned"),
       {"channel_id": (_S, True, None), "room_id": (_S, True, None), "spatial_scope": (_S, True, None),
        "extent": (_S, True, E.PLACEMENT_EXTENTS), "verification_state": (_S, True, E.VERIFICATION_STATES),
        "source_role": (_S, True, E.SOURCE_ROLES), "reason": (_S, False, None), **_AVAIL},
       {"valid_from": True, "valid_to": False, "available_at": True},
       indexed=("logical_id", "channel_id", "valid_from", "available_at")),
    _L("DeviceStatus", ("Evidence", "Versioned"),
       {"channel_id": (_S, True, None), "dimension": (_S, True, E.STATUS_DIMENSIONS),
        "state": (_S, True, E.STATUS_STATES), "basis": (_S, True, E.COVERAGE_BASES),
        "reason": (_S, False, None), **_AVAIL},
       {"event_start": True, "event_end": True, "available_at": True},
       indexed=("logical_id", "channel_id", "event_start", "available_at")),
    # One deterministic answer of the observability engine: an observation result, a capability
    # and one scoped proposition, for one subject, property, space, window and knowledge cut-off.
    # The *_ids lists keep each evidence item's role; DEPENDS_ON edges carry the same set.
    _L("ObservationAssessment", ("Evidence", "Derived", "Versioned"),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "request_key": (_S, True, None),
        "property": (_S, True, None), "spatial_scope": (_S, True, None), "combine": (_S, True, E.COMBINE_MODES),
        "predicate": (_S, True, None), "result": (_S, True, E.OBSERVATION_RESULTS),
        "capability": (_S, True, E.COVERAGE_STATUSES), "communication_status": (_S, True, E.COMMUNICATION_STATUSES),
        "aggregate_completeness": (_S, True, E.COMPLETENESS_STATUSES),
        "status": (_S, True, E.PROPOSITION_STATUSES), "uncertainty_reasons": ("strlist", True, None),
        "missing_requirements": ("strlist", True, None), "supporting_ids": ("strlist", True, None),
        "contradicting_ids": ("strlist", True, None), "coverage_basis_ids": ("strlist", True, None),
        "context_ids": ("strlist", True, None), "segments": (_S, True, None), "counts": (_S, True, None),
        "rule_version": (_S, True, None), "trigger": (_S, True, None), "request_id": (_S, False, None),
        "computed_at_utc": ("utc", True, None), "known_by_utc": ("utc", False, None),
        "knowledge_seq": (_I, True, None), "registry_ids": ("strlist", True, None)},
       {"event_start": True, "event_end": True, "cutoff": True},
       indexed=("logical_id", "scope_id", "request_key", "event_start", "cutoff")),
    # A durable request (closure A1): registered, journalled, retired by a correction.
    _L("MonitorRequest", ("Versioned",),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS),
        "request_kind": (_S, True, E.REQUEST_KINDS), "state": (_S, True, E.REQUEST_STATES),
        "rule_version": (_S, True, None), "property": (_S, False, None), "spatial_scope": (_S, False, None),
        "predicate": (_S, False, E.OBS_PREDICATES), "combine": (_S, False, E.COMBINE_MODES),
        "spaces": ("strlist", False, None), "construct": (_S, False, E.MEMORY_CONSTRUCTS),
        "attribution": (_S, False, E.ATTRIBUTIONS), "target_key": (_S, False, None),
        "target_version": (_I, False, None), "approver_role": (_S, False, E.SOURCE_ROLES),
        "approver_id": (_S, False, None), "policy_id": (_S, False, None), "policy_version": (_S, False, None),
        "sources": ("strlist", False, None), "episode_key": (_S, False, None),
        "registry_release": (_S, False, None), "registry_hash": (_S, False, None), "adopted_by": (_S, False, None),
        "reason": (_S, False, None), **_AVAIL},
       {"window_start": False, "window_end": False, "first_cutoff": False, "monitor_start": False,
        "monitor_end": False, "available_at": True},
       indexed=("logical_id", "scope_id", "available_at")),
    _L("Capability", status="declared"),
    _L("OccupancyAssertion", ("Evidence", "Versioned"), status="declared"),
    # Temporal memory (Phase 3). A period summary is the ontology's Feature; a baseline its
    # RoutineVersion (stage reference / candidate / approved); a ChangeRecord is new.
    _L("Feature", ("Evidence", "Derived", "Versioned"), {**_MEM,
       "completeness": (_S, True, ("complete", "partial", "none")), "eligible": (_B, True, None),
       "values": (_S, True, None), "verified_seconds": (_F, True, None), "period_seconds": (_F, True, None),
       "missing": (_S, True, None), "unusable": (_S, True, None), "reasons": ("strlist", True, None),
       "supporting_ids": ("strlist", True, None), "assessment_ids": ("strlist", True, None),
       "disputed_ids": ("strlist", False, None)},
       _MEM_T, indexed=("logical_id", "scope_id", "request_key", "event_start", "cutoff")),
    _L("Episode", ("Evidence", "Derived", "Versioned"), status="declared"),
    _L("RoutineVersion", ("Evidence", "Derived", "Versioned"), {**_MEM,
       "stage": (_S, True, E.BASELINE_STAGES), "status": (_S, True, E.BASELINE_STATUSES),
       "attribution": (_S, True, E.ATTRIBUTIONS), "method": (_S, True, None), "intervals": (_S, True, None),
       "support_days": (_I, True, None), "params": (_S, True, None), "source_ids": ("strlist", True, None),
       "eligible_ids": ("strlist", True, None), "excluded": (_S, True, None), "approved_from": (_S, False, None),
       "approval_id": (_S, False, None), "activation": (_S, False, E.BASELINE_ACTIVATION),
       "approval_grant_id": (_S, False, None),
       "inactive_reason": (_S, False, None)},
       _MEM_T, indexed=("logical_id", "scope_id", "request_key", "cutoff")),
    _L("ChangeRecord", ("Evidence", "Derived", "Versioned"), {**_MEM,
       "status": (_S, True, E.CHANGE_STATUSES), "reasons": ("strlist", True, None), "days": (_S, True, None),
       "sustained": (_S, True, None), "alternative_explanations": ("strlist", True, None),
       "cause": (_S, True, ("not_assessed",)), "baseline_id": (_S, True, None), "summary_ids": ("strlist", True, None),
       "candidate_id": (_S, False, None), "context_ids": ("strlist", True, None),
       "comparison": (_S, True, E.CHANGE_COMPARISONS)},
       _MEM_T, indexed=("logical_id", "scope_id", "request_key", "cutoff")),
    # Phase 6. One competing hypothesis family for one observed change (ChangeRecord), as a
    # concrete scoped proposition in two parts: the factor was present (`presence_*`), and it
    # explains the change (`relationship_*`). Applicability, epistemic state and version status
    # are separate fields. No probabilities. JSON fields: requirements, gaps, contributions,
    # independence.
    _L("Hypothesis", ("Evidence", "Derived", "Versioned"), {**_HYP,
       "change_id": (_S, True, None), "change_key": (_S, True, None), "family": (_S, True, E.HYPOTHESIS_FAMILIES),
       "family_key": (_S, True, None), "applicability": (_S, True, E.HYPOTHESIS_APPLICABILITY),
       "applicability_reason": (_S, True, None), "factor": (_S, False, None),
       "presence_status": (_S, False, E.HYPOTHESIS_STATES), "presence_reason": (_S, False, None),
       "relationship_status": (_S, False, E.HYPOTHESIS_STATES), "relationship_reason": (_S, False, None),
       "relationship_scope": (_S, False, None), "science_context": (_S, False, None),
       "analytical_findings": (_S, False, None),
       "conflict": (_B, True, None), "spaces": ("strlist", True, None), "requirements": (_S, False, None),
       "gaps": (_S, True, None), "contributions": (_S, True, None), "independence": (_S, True, None),
       "input_ids": ("strlist", True, None)},
       {"event_start": True, "event_end": True, "cutoff": True},
       indexed=("logical_id", "scope_id", "change_key", "cutoff")),
    # Phase 6. The next best evidence for one observed change: candidates, hard-constraint
    # eligibility, discrimination contract, priority class, selection or abstention. JSON fields:
    # candidates, selection. A recommendation is never evidence for a hypothesis.
    _L("EvidenceRecommendation", ("Evidence", "Derived", "Versioned"), {**_HYP,
       "change_id": (_S, True, None), "change_key": (_S, True, None), "status": (_S, True, E.NBE_STATUSES),
       "recommended": (_S, True, None), "candidates": (_S, True, None), "selection": (_S, True, None),
       "hypothesis_ids": ("strlist", True, None), "care_case_ids": ("strlist", True, None),
       "abstain_reason": (_S, False, None), "science_context": (_S, False, None)},
       {"cutoff": True}, indexed=("logical_id", "scope_id", "change_key", "cutoff")),
    _L("AssessmentVersion", ("Evidence", "Derived", "Versioned"), {"rule_version": (_S, False, None)},
       {"cutoff": False}, status="declared"),
    # Phase 5. One decision version: the action classes a policy recommends for one care
    # episode at one knowledge cut-off, with each class's basis. `actions` is canonical JSON.
    _L("DecisionVersion", ("Evidence", "Derived", "Versioned"), {**_CARE,
       "action_classes": ("strlist", True, None), "actions": (_S, True, None), "input_ids": ("strlist", True, None),
       "abstain_reasons": ("strlist", True, None), "limitations": ("strlist", True, None),
       "placement_basis": (_S, True, ("independently_verified", "fixture_assumption", "unverified", "not_used")),
       "context_ids": ("strlist", True, None)},
       {"cutoff": True}, indexed=("logical_id", "scope_id", "request_key", "cutoff")),
    # One care case (episode x action class), one version per care event applied or refused:
    # an immutable event row. The latest version is the case's current state.
    _L("CareCase", ("Evidence", "Derived", "Versioned"), {**_CARE,
       "case_key": (_S, True, None), "action_class": (_S, True, E.ACTION_CLASSES),
       "state": (_S, True, E.CARE_STATES), "from_state": (_S, False, E.CARE_STATES), "event": (_S, True, None),
       "event_id": (_S, True, None), "applied": (_B, True, None), "refusal": (_S, False, None),
       "actor_id": (_S, False, None), "actor_role": (_S, False, None), "grant_id": (_S, False, None),
       "basis_ids": ("strlist", True, None), "decision_id": (_S, True, None),
       "case_scope": ("strlist", True, None), "predecessor": (_S, False, None),
       "successor": (_S, False, None), "obligations": ("strlist", True, None),
       # Gate 2 owner directions: why a case is UNRESOLVED; the rule and exact evidence versions
       # that reopened it; an administrative cancellation's reason and supporting evidence.
       "unresolved_reason": (_S, False, None), "reopen_rule": (_S, False, None),
       "reopen_evidence_ids": ("strlist", False, None), "reopen_underlying_ids": ("strlist", False, None),
       "cancel_reason": (_S, False, None),
       "cancel_evidence_ids": ("strlist", False, None)},
       {"cutoff": True}, indexed=("logical_id", "scope_id", "request_key", "cutoff")),
    _L("PolicyVersion", ("Evidence", "Versioned"), status="declared"),
    _L("Watch", status="declared"),
    # A message about one care case. Its own lifecycle; the sender is a sandbox: nothing is sent.
    _L("Notification", ("Evidence", "Derived", "Versioned"), {**_CARE,
       "notification_key": (_S, True, None), "case_key": (_S, True, None), "channel": (_S, True, ("sandbox",)),
       "recipient_role": (_S, True, E.ACTOR_ROLES), "state": (_S, True, E.NOTIFICATION_STATES),
       "event_id": (_S, True, None), "decision_id": (_S, True, None)},
       {"cutoff": True}, indexed=("logical_id", "scope_id", "request_key", "cutoff")),
    # Care events as received (journalled): a claim that an actor did something. Whether it
    # moves a case is decided by the lifecycle (a CareCase version), never by the event itself.
    _L("CareAction", ("Evidence", "CareRecord", "Versioned"),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "case_key": (_S, True, None),
        "event": (_S, True, E.CARE_EVENTS), "actor_id": (_S, True, None),
        "verification_scope": ("strlist", False, None), "notification_key": (_S, False, None),
        "reason": (_S, False, None), "evidence_ids": ("strlist", False, None), **_AVAIL},
       {"occurred_at": True, "available_at": True}, indexed=("logical_id", "scope_id", "case_key", "available_at")),
    _L("Outcome", ("Evidence", "CareRecord", "Versioned"),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "case_key": (_S, True, None),
        "event": (_S, True, ("verified_outcome",)), "actor_id": (_S, True, None),
        "verification_scope": ("strlist", True, None), "source_kind": (_S, True, E.OUTCOME_SOURCES),
        "outcome": (_S, True, E.OUTCOMES), "reason": (_S, False, None), **_AVAIL},
       {"occurred_at": True, "available_at": True}, indexed=("logical_id", "scope_id", "case_key", "available_at")),
    # Synthetic authority (the ontology's ConsentGrant: permitted actor, purpose/operations,
    # effective time, revocation). `authentication` is always synthetic_unauthenticated.
    _L("ConsentGrant", ("Versioned",),
       {**_INPUT, "actor_id": (_S, True, None), "actor_role": (_S, True, E.ACTOR_ROLES),
        "operations": ("strlist", True, None), "authentication": (_S, True, E.AUTHENTICATION)},
       {"effective_from": True, "effective_to": False, "available_at": True},
       indexed=("logical_id", "scope_id", "available_at")),
    # Placement verification provenance (owner decision). Not the label family's
    # VerificationRecord: that belongs to the label partition, which online reads never see.
    _L("PlacementVerification", ("Evidence", "Versioned"),
       {**_INPUT, "placement_id": (_S, True, None), "channel_id": (_S, True, None),
        "spatial_scope": (_S, True, None), "method": (_S, True, E.PLACEMENT_VERIFICATION_METHODS),
        "verifier_id": (_S, True, None), "source_evidence": ("strlist", False, None)},
       {"valid_from": True, "valid_to": False, "available_at": True},
       indexed=("logical_id", "scope_id", "placement_id", "available_at")),
    # Phase 6 completion. Coverage verification provenance: an authorised actor found a channel's
    # sensing in a space working (coverage_confirmed) or not (coverage_impaired) over [valid_from,
    # valid_to). Distinct from placement verification (where the device is).
    _L("CoverageVerification", ("Evidence", "Versioned"),
       {**_INPUT, "channel_id": (_S, True, None), "spatial_scope": (_S, True, None),
        "finding": (_S, True, E.COVERAGE_FINDINGS), "method": (_S, True, E.COVERAGE_VERIFICATION_METHODS),
        "verifier_id": (_S, True, None), "source_evidence": ("strlist", False, None)},
       {"valid_from": True, "valid_to": True, "available_at": True},
       indexed=("logical_id", "scope_id", "channel_id", "available_at")),
    # Scoped verification that two named sources (reporters or channels) are independent.
    _L("IndependenceVerification", ("Evidence", "Versioned"),
       {**_INPUT, "source_kind": (_S, True, E.INDEPENDENCE_SOURCE_KINDS), "source_a": (_S, True, None),
        "source_b": (_S, True, None), "method": (_S, True, E.INDEPENDENCE_VERIFICATION_METHODS),
        "verifier_id": (_S, True, None), "source_evidence": ("strlist", False, None)},
       {"valid_from": True, "valid_to": False, "available_at": True},
       indexed=("logical_id", "scope_id", "available_at")),
    # One journalled evidence request event (open, accept, decline, fulfil, cancel).
    _L("EvidenceRequestEvent", ("Evidence", "Versioned"),
       {"scope_id": (_S, True, None), "scope_kind": (_S, True, E.SCOPE_KINDS), "request_key": (_S, True, None),
        "event": (_S, True, E.EVIDENCE_REQUEST_EVENTS), "actor_id": (_S, True, None),
        "recommendation_id": ("strlist", False, None), "candidate_kind": (_S, False, None),
        "family": (_S, False, E.HYPOTHESIS_FAMILIES), "change_key": (_S, False, None),
        "evidence_ids": ("strlist", False, None), "reason": (_S, False, None),
        "candidate_actor": (_S, False, None), **_AVAIL},
       {"occurred_at": True, "available_at": True}, indexed=("logical_id", "scope_id", "request_key", "available_at")),
    # Phase 7 R28: the recorded result of one executed research-derived investigation. A derived
    # analytical finding: it re-reads records already held (DEPENDS_ON every input version), is
    # never a new source and never independent corroboration; its outcome answers the
    # investigation's own question, never a hypothesis's state.
    _L("InvestigationFinding", ("Evidence", "Derived", "Versioned"), {**_HYP,
       "change_id": (_S, True, None), "change_key": (_S, True, None), "request_key": (_S, True, None),
       "request_id": (_S, True, None), "event_id": (_S, True, None), "investigation_kind": (_S, True, None),
       "tests": (_S, True, None), "outcome": (_S, True, E.INVESTIGATION_OUTCOMES), "reason": (_S, True, None),
       "answer": (_S, True, None),
       "measures": (_S, True, None), "input_ids": ("strlist", True, None), "input_labels": (_S, True, None),
       "evidence_class": (_S, True, None), "new_source": (_B, True, None),
       "independent_corroboration": (_B, True, None), "source_overlap": (_S, True, None),
       "limitations": (_S, True, None), "config": (_S, True, None), "config_status": (_S, True, None),
       "config_values": (_S, True, None), "executed_by": (_S, True, None), "grant_id": (_S, True, None),
       "scientific_narrowing": (_S, False, None), "science_basis": (_S, False, None)},
       {"event_start": True, "event_end": True, "cutoff": True},
       indexed=("logical_id", "scope_id", "change_key", "cutoff")),
    # The evidence request itself, one version per event applied or refused. Never evidence for a
    # hypothesis (a request is not acquired evidence); fulfilment names exact evidence versions.
    _L("EvidenceRequest", ("Evidence", "Derived", "Versioned"), {**_HYP,
       "request_key": (_S, True, None), "state": (_S, True, E.EVIDENCE_REQUEST_STATES),
       "from_state": (_S, False, E.EVIDENCE_REQUEST_STATES), "event": (_S, True, None), "event_id": (_S, True, None),
       "applied": (_B, True, None), "refusal": (_S, False, None), "actor_id": (_S, True, None),
       "grant_id": (_S, False, None), "change_key": (_S, True, None), "recommendation_id": (_S, True, None),
       "candidate_kind": (_S, True, None), "family": (_S, False, E.HYPOTHESIS_FAMILIES),
       "fulfilled_by": ("strlist", True, None), "reason": (_S, False, None),
       # Phase 7G: who may supply it, when it was asked, how each received item was judged.
       "candidate_actor": (_S, False, None),
       "evidence_assessment": (_S, False, None), "outcomes": ("strlist", False, None)},
       {"cutoff": True, "requested_at": True}, indexed=("logical_id", "scope_id", "request_key", "change_key", "cutoff")),
    _L("EvidenceReceipt", status="declared"),
    _L("Claim", status="declared"),
    _L("Study", status="declared"),
    _L("ScientificClaim", status="declared"),
    _L("EvidenceReview", status="declared"),
]}

RELS: dict[str, RelSpec] = {r.name: r for r in [
    RelSpec("IN_RELEASE", "SourceRecord", "DatasetRelease"),
    RelSpec("FROM_SOURCE", "Evidence", "SourceRecord"),
    RelSpec("USES_PLATFORM", "Channel", "Platform"),
    RelSpec("SERVES", "Channel", "Scope"),
    RelSpec("PRODUCED", "Channel", "Observation"),
    RelSpec("HAS_COVERAGE", "Channel", "CoverageWindow"),
    RelSpec("HAS_CAPABILITY", "Channel", "Capability"),
    RelSpec("OBSERVED_IN", "Observation", "Household"),
    RelSpec("RECORDED_FOR", "Observation", "StudyParticipant"),
    RelSpec("OBSERVED_ON", "Observation", "Platform"),
    RelSpec("APPLIES_TO", "ContextFact", "Scope"),
    RelSpec("LABEL_FOR", "LabelRecord", "Scope"),
    RelSpec("GENERATED_BY", "LabelRecord", "LabelProcess"),
    RelSpec("INPUT_CHANNEL", "LabelProcess", "Channel"),
    RelSpec("CONFIRMED_BY", "LabelRecord", "VerificationRecord"),
    RelSpec("CONTAINS", "Household", "Room"),
    RelSpec("HAS_PLACEMENT", "Sensor", "Placement"),
    RelSpec("PLACED", "Channel", "Placement"),
    RelSpec("HAS_STATUS", "Channel", "DeviceStatus"),
    RelSpec("ASSESSES", "ObservationAssessment", "Scope"),
    RelSpec("REQUESTED_FOR", "MonitorRequest", "Scope"),
    RelSpec("ANSWERS", "Derived", "MonitorRequest"),
    RelSpec("MEMORY_OF", "Derived", "Scope"),            # a memory object -> the household it describes
    # I-06: the role of each evidence item, queryable in the graph. They parallel DEPENDS_ON
    # (which stays the one edge that dependency traversal and revision follow).
    RelSpec("SUPPORTED_BY", "ObservationAssessment", "Evidence"),
    RelSpec("CONTRADICTED_BY", "ObservationAssessment", "Evidence"),
    RelSpec("COVERAGE_BASIS", "ObservationAssessment", "Evidence"),
    RelSpec("CONTEXT_FOR", "Derived", "Evidence"),        # cited context, any derived object (Phase 5)
    RelSpec("READ_REGISTRY", "Derived", "Channel"),      # registry inputs that decided the answer
    # Phase 4 (provisional, owner decision at gate 1): the role of each input of a memory object.
    # Like the roles above they parallel DEPENDS_ON and never drive revision.
    RelSpec("SUMMARISES", "Feature", "ObservationAssessment"),   # a day summary -> the answers it reads
    RelSpec("BASELINE_FROM", "RoutineVersion", "Feature"),       # a baseline -> its eligible days
    RelSpec("EXCLUDED", "RoutineVersion", "Feature"),            # a baseline -> the days it left out
    RelSpec("APPROVED_FROM", "RoutineVersion", "RoutineVersion"),  # an activation -> the candidate version
    RelSpec("COMPARED_AGAINST", "ChangeRecord", "RoutineVersion"),  # a change record -> its baseline
    RelSpec("MONITORED", "ChangeRecord", "Feature"),             # a change record -> the days it compares
    RelSpec("IN_ROOM", "Placement", "Room"),
    RelSpec("HAS_CHANNEL", "Sensor", "Channel"),
    RelSpec("HAS_EPISODE", "Household", "Episode"),
    RelSpec("INVOLVES", "Episode", "Resident"),
    RelSpec("COMPARED_WITH", "Episode", "RoutineVersion"),
    RelSpec("SIMILAR_TO", "Episode", "Episode"),
    RelSpec("DERIVED_FROM", "Derived", "Evidence", "dependency"),
    RelSpec("DEPENDS_ON", "Derived", "Evidence", "dependency"),
    RelSpec("SUPERSEDES", "Versioned", "Versioned", "version"),
    RelSpec("SUPPORTS", "AssessmentVersion", "Hypothesis"),
    RelSpec("CONTRADICTS", "AssessmentVersion", "Hypothesis"),
    RelSpec("WATCHES", "DecisionVersion", "Watch"),
    RelSpec("FOR_DECISION", "Notification", "DecisionVersion"),
    # Phase 5 roles (parallel DEPENDS_ON; never drive revision).
    RelSpec("ACTION_BASIS", "DecisionVersion", "Evidence"),   # an input that set an action class
    RelSpec("DECIDED_BY", "CareCase", "DecisionVersion"),     # the decision version a case answers
    RelSpec("APPLIED_EVENT", "CareCase", "CareRecord"),        # the care event a case version applied/refused
    RelSpec("AUTHORISED_BY", "Derived", "ConsentGrant"),       # the grant that authorised an act
    # Phase 6 roles (parallel DEPENDS_ON; never drive revision). The part of the proposition is
    # in the name: FACTOR_* (the factor was present), LINK_* (it explains the change).
    RelSpec("ABOUT_CHANGE", "Hypothesis", "ChangeRecord"),           # the observed change to explain
    RelSpec("FACTOR_SUPPORTED_BY", "Hypothesis", "Evidence"),
    RelSpec("FACTOR_CONTRADICTED_BY", "Hypothesis", "Evidence"),
    RelSpec("LINK_SUPPORTED_BY", "Hypothesis", "Evidence"),
    RelSpec("LINK_CONTRADICTED_BY", "Hypothesis", "Evidence"),
    RelSpec("SENSING_BASIS", "Hypothesis", "Evidence"),     # establishes a sensing limitation only
    RelSpec("EXCLUDED_CONTEXT", "Hypothesis", "Evidence"),  # consulted, not counted (see `contributions`)
    RelSpec("TESTS", "EvidenceRecommendation", "Hypothesis"),   # a candidate could test it
    RelSpec("CONSTRAINED_BY", "EvidenceRecommendation", "CareCase"),  # an open obligation it must respect
    RelSpec("GRANTED_FOR", "ConsentGrant", "Scope"),
    RelSpec("VERIFIES_COVERAGE", "CoverageVerification", "Channel"),
    RelSpec("INDEPENDENCE_FOR", "IndependenceVerification", "Scope"),
    RelSpec("COVERAGE_VERIFIED_BY", "Hypothesis", "CoverageVerification"),   # H5 coverage provenance read
    RelSpec("INDEPENDENCE_VERIFIED_BY", "Hypothesis", "IndependenceVerification"),
    RelSpec("FOR_RECOMMENDATION", "EvidenceRequest", "EvidenceRecommendation"),  # the exact version it acts on
    RelSpec("FULFILLED_BY", "EvidenceRequest", "Evidence"),        # exact evidence versions supplied
    RelSpec("APPLIED_REQUEST_EVENT", "EvidenceRequest", "EvidenceRequestEvent"),
    RelSpec("VERIFIES", "PlacementVerification", "Placement"),
    RelSpec("ADDRESSES", "CareRecord", "Evidence"),
    RelSpec("USED", "EvidenceReceipt", "Evidence"),
    RelSpec("HAS_CLAIM", "EvidenceReceipt", "Claim"),
    RelSpec("REVIEWS", "EvidenceReview", "ScientificClaim"),
    RelSpec("ABOUT_STUDY", "ScientificClaim", "Study"),
    RelSpec("INFORMED_BY", "PolicyVersion", "EvidenceReview"),
]}

FAMILIES = {fam: tuple(r.name for r in RELS.values() if r.family == fam) for fam in ("dependency", "version")}
SCOPE_LABEL = {"household": "Household", "participant": "StudyParticipant", "platform": "Platform"}
SCOPE_EDGE = {"household": "OBSERVED_IN", "participant": "RECORDED_FOR", "platform": "OBSERVED_ON"}


RECORD_KIND = {"Observation": "observation", "CoverageWindow": "coverage", "ContextFact": "context_fact",
               "Placement": "coverage", "DeviceStatus": "coverage", "PlacementVerification": "coverage",
               "CoverageVerification": "coverage", "IndependenceVerification": "context_fact"}
RELATE_TYPE = {"str": "STRING", "int": "INTEGER", "float": "FLOAT", "bool": "BOOLEAN", "utc": "ZONED DATETIME",
               "time_utc": "ZONED DATETIME", "time_local": "LOCAL DATETIME", "time_day": "DATE",
               "time_rel_s": "FLOAT"}


def record_kind(label: str) -> str:
    """The access-control partition a label belongs to."""
    if label in RECORD_KIND:
        return RECORD_KIND[label]
    supers = LABELS[label].supers
    if "Label" in supers:
        return "label"
    return "derived" if "Derived" in supers else "registry"


def primary_label(labels) -> str:
    found = [x for x in labels if x in LABELS]
    if len(found) != 1:
        raise ValueError(f"node does not have exactly one registered label: {sorted(labels)}")
    return found[0]


def labels_of(label: str) -> tuple[str, ...]:
    return LABELS[label].all_labels()


def has_label(label: str, wanted: str) -> bool:
    return wanted in labels_of(label)


def time_props(label: str) -> list[str]:
    return [base + sfx for base in LABELS[label].times for sfx in SUFFIX.values()]
