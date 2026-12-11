"""Closed vocabularies. The store does not enforce enumerations, so these are the authority."""
from __future__ import annotations

MODES = ("SYNTHETIC_LAB", "RESEARCH_REPLAY", "PROSPECTIVE_PILOT", "LIVE_CARE", "WHAT_IF")
ENABLED_MODES = ("SYNTHETIC_LAB", "RESEARCH_REPLAY", "WHAT_IF")
# WHAT_IF (Phase 7D): an in-memory branch of a synthetic store, rebuilt by the same engines.
# It is synthetic: in Phase 7 only synthetic stores are branched.
SYNTHETIC_MODES = ("SYNTHETIC_LAB", "WHAT_IF")
SYNTHETIC_NAMESPACE = "synthetic"

STORE_ROLES = ("authoritative", "engineering_control")

TIME_BASES = ("utc", "local_wall_clock", "relative_seconds", "day")
PRECISIONS = ("instant", "second", "minute", "hour_window", "day", "period")
AVAILABILITY_BASES = ("measured", "replay_assumption", "fixture")

ENTITY_TYPES = ("release", "platform", "household", "participant", "channel",
                "observation", "coverage", "context_fact", "label", "placement", "device_status", "request",
                "authority_grant", "placement_verification", "care_event",
                # Phase 6 completion: scoped coverage verification, scoped source-independence
                # verification, and the evidence request lifecycle (a request is never evidence).
                "coverage_verification", "independence_verification", "evidence_request")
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
REQUEST_KINDS = ("observation_assessment", "memory", "baseline_approval", "care_decision",
                 # Phase 7B: a household adopts one pinned scientific registry release as context.
                 "science_adoption")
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

# --------------------------------------------------------------------------- Phase 5 (care)
# Synthetic authority (owner ruling, gate 1 -> Phase 5): who may do what, for which household,
# from when, until revoked. Nothing here is an authenticated real-world identity.
ACTOR_ROLES = ("caregiver", "clinician", "operator", "resident", "installer")
OPERATIONS = ("adopt_science_release", "approve_baseline", "acknowledge", "verify", "record_outcome", "cancel_by_policy",
              "verify_placement", "record_notification",
              # Phase 6: who may report household context, record a functional observation, or
              # verify sensing coverage (distinct from verifying physical placement).
              "report_context", "record_functional_observation", "verify_coverage",
              # Gate 2 owner directions (2026-12-10): synthetic escalation after an unresolved urgent
              # verification, reviewed administrative cancellation, operator requeue of parked work.
              "escalate", "cancel_administratively", "requeue_change",
              # Phase 6 completion: verify that two sources are independent (scoped), and open,
              # answer or fulfil an evidence request.
              "verify_independence", "request_evidence", "respond_evidence_request",
              # Phase 7 R28: run a research-derived investigation over records already held.
              "run_investigation")
AUTHENTICATION = ("synthetic_unauthenticated",)
# Phase 6: competing hypotheses and next best evidence (synthetic development rules).
HYPOTHESIS_FAMILIES = ("H1", "H2", "H3", "H4", "H5", "H6")
HYPOTHESIS_APPLICABILITY = ("applicable", "not_applicable", "undetermined")
HYPOTHESIS_STATES = ("supported", "contradicted", "unresolved", "independently_verified")
NBE_STATUSES = ("recommend", "urgent_obligation_first", "abstain")
GRANT_STATES = ("active", "revoked")
# Placement verification provenance. A fixture assumption is labelled as such and never counts
# as an independently verified fact.
PLACEMENT_VERIFICATION_METHODS = ("on_site_inspection", "installer_commissioning_record", "photo_review",
                                  "synthetic_fixture_assumption")
# Coverage verification (Phase 6): whether a channel's sensing worked in a space over an interval.
# Distinct from placement (where the device is). A fixture assumption never counts as verified.
COVERAGE_VERIFICATION_METHODS = ("on_site_walk_test", "remote_functional_test", "installer_commissioning_record",
                                 "synthetic_fixture_assumption")
COVERAGE_FINDINGS = ("coverage_confirmed", "coverage_impaired", "coverage_inconclusive")
# Source independence verification (Phase 6): two named sources (human reporters or channels) are
# independent for a household over an interval. Graph separation alone never establishes this.
INDEPENDENCE_SOURCE_KINDS = ("reporter", "channel")
INDEPENDENCE_VERIFICATION_METHODS = ("documented_separate_provenance", "synthetic_fixture_assumption")
# Evidence request lifecycle (Phase 6). Journalled events; the derived EvidenceRequest node moves
# REQUESTED -> ACCEPTED -> FULFILLED, or DECLINED / CANCELLED. A request is never evidence.
EVIDENCE_REQUEST_EVENTS = ("request", "accept", "decline", "fulfil", "cancel", "unable_to_obtain", "execute")
INVESTIGATION_OUTCOMES = ("support", "contradict", "inconclusive")
EVIDENCE_REQUEST_STATES = ("REQUESTED", "ACCEPTED", "FULFILLED", "DECLINED", "CANCELLED", "UNOBTAINABLE")
# Care decision engine (Spec v0.2 §10; lifecycle review L1-L11). Four separate state spaces.
ACTION_CLASSES = ("RECORD", "REVIEW", "URGENT_VERIFY", "COVERAGE_LOST", "ABSTAIN")
CARE_STATES = ("OPEN", "ACKNOWLEDGED", "VERIFYING", "RESOLVED", "REOPENED", "SUPERSEDED", "UNRESOLVED",
               "CANCELLED_BY_POLICY", "CANCELLED_ADMINISTRATIVELY")
NOTIFICATION_STATES = ("QUEUED", "SENT", "DELIVERED", "FAILED", "ACKNOWLEDGED")
# Human (or sandbox) care events, journalled. `sensor_activity` and coverage are not care events.
CARE_EVENTS = ("acknowledge", "start_verification", "verified_outcome", "verification_lapsed", "policy_cancel",
               "follow_up_verification", "escalate", "administrative_cancel",
               "notification_sent", "notification_delivered", "notification_failed", "notification_acknowledged")
OUTCOME_SOURCES = ("direct_observation", "resident_report", "clinical_confirmation")
OUTCOMES = ("safe_verified", "concern_confirmed", "no_finding", "inconclusive")
POLICY_STATUSES = ("synthetic_development", "reviewed")
