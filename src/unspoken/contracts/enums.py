"""Closed vocabularies. The store does not enforce enumerations, so these are the authority."""
from __future__ import annotations

MODES = ("SYNTHETIC_LAB", "RESEARCH_REPLAY", "PROSPECTIVE_PILOT", "LIVE_CARE")
ENABLED_MODES = ("SYNTHETIC_LAB", "RESEARCH_REPLAY")
SYNTHETIC_NAMESPACE = "synthetic"

STORE_ROLES = ("authoritative", "engineering_control")

TIME_BASES = ("utc", "local_wall_clock", "relative_seconds", "day")
PRECISIONS = ("instant", "second", "minute", "hour_window", "day", "period")
AVAILABILITY_BASES = ("measured", "replay_assumption", "fixture")

ENTITY_TYPES = ("release", "platform", "household", "participant", "channel",
                "observation", "coverage", "context_fact", "label", "placement", "device_status", "request")
SCOPE_KINDS = ("household", "participant", "platform")

OBSERVATION_RESULTS = ("detected", "not_detected", "no_record", "invalid")
QUALITIES = ("ok", "suspect", "imputed", "imputation_unknown")
COVERAGE_STATUSES = ("verified_available", "partial", "unavailable", "unknown", "not_applicable")
COVERAGE_BASES = ("device_report", "operator_record", "inferred_from_gap", "fixture_declared", "none")
PROPOSITION_STATUSES = ("supported", "contradicted", "unresolved", "independently_verified", "superseded")

VERIFICATION_STATES = ("unverified", "source_reported", "independently_verified")
SOURCE_ROLES = ("resident", "caregiver", "clinician", "operator", "system", "fixture")
ACCESS_CLASSES = ("synthetic", "open", "restricted", "request_only")
COMPOSITION_STATUSES = ("single_occupant", "multi_occupant", "unknown")

LABEL_TIME_SEMANTICS = ("event_onset", "review_time", "assessment_date", "unknown")
LABEL_INDEPENDENCE = ("independent", "same_channel_threshold", "model_selected", "unknown")

INGEST_OUTCOMES = ("accepted", "duplicate", "corrected", "quarantined", "rejected")
CHANGE_KINDS = ("observation", "correction", "coverage", "context", "outcome", "consent", "policy", "request",
                "registry")
QUEUE_STATUSES = ("pending", "in_flight", "done", "failed")

# Privacy operations are distinct and must not be conflated (owner decision 2, 2026-12-09).
PRIVACY_ACTIONS = ("revoke_access", "withdraw_consent", "erasure", "correct_record")

# Observability (Phase 2). A placement says where a channel was and what part of that space it
# covers; a device status reports one technical dimension and nothing else.
PLACEMENT_EXTENTS = ("full", "partial", "unknown")
STATUS_DIMENSIONS = ("communication", "completeness")
STATUS_STATES = ("ok", "failed", "unknown")
COMMUNICATION_STATUSES = ("connected", "disconnected", "mixed", "unknown")
COMPLETENESS_STATUSES = ("complete", "incomplete", "unknown")
COMBINE_MODES = ("union", "all")
UNCERTAINTY_REASONS = ("coverage_gap", "insufficient_evidence", "conflicting_evidence", "timing_uncertain",
                       "attribution_unknown", "indistinguishable", "property_not_measurable", "stale",
                       "source_not_collected")

# Durable requests (Phase 2 closure A1). A monitoring request is journalled, so a rebuild can
# reconstruct what it obliged the system to compute; a one-off historical query is not.
OBS_PREDICATES = ("detected_in_scope", "resident_inactive", "resident_location_now", "resident_safe",
                  "fall_occurred", "health_concern")
REQUEST_KINDS = ("observation_assessment", "memory", "baseline_approval")
# Temporal memory (Phase 3). Household sensors give household-level memory only.
ATTRIBUTIONS = ("household", "resident")
MEMORY_CONSTRUCTS = ("detection_count", "room_transitions", "time_of_day", "room_share")
BASELINE_STAGES = ("reference", "candidate", "approved")
BASELINE_STATUSES = ("established", "insufficient_history", "attribution_unavailable")
# Activation of an approved baseline as the comparison baseline (owner baseline policy, gate 1).
BASELINE_ACTIVATION = ("active", "inactive")
CHANGE_COMPARISONS = ("reference", "approved")
CHANGE_STATUSES = ("observed_pattern_change", "no_sustained_change", "not_assessable")
REQUEST_STATES = ("active", "retired")
FRESHNESS = ("current", "stale", "pending_revision")
