# Synthetic care command interface (`unspoken.ingest/1`, Phase 5, provisional)

The UI never writes to the graph. Every interactive care or evidence step is an **ingest record**
offered to the journal (`Ingestor.offer`). The revision worker then derives the new decision,
case or notification version in one transaction. Reads go through `unspoken.read/0.3-provisional`.

Everything here is synthetic development: actors are `synthetic_unauthenticated`, policies are
`synthetic_development`, notifications stay in a sandbox, and nothing is sent.

## Commands

| UI action | `entity_type` | Required fields (besides the common `contract`, `origin`, `dataset_id`, `release`, `source_key`, `subject_scope`, `available_at`, `availability_basis`) | Effect |
|---|---|---|---|
| Register a synthetic actor | `authority_grant` | `actor_id`, `actor_role`, `operations`, `effective_from`, `authentication: "synthetic_unauthenticated"`, `state: "active"` | Read when an act is judged; moves nothing by itself |
| Revoke an actor | `authority_grant` (same `source_key`) | `state: "revoked"`, `supersedes_version` | Acts reported after `available_at` are refused |
| Start care monitoring | `request` | `request_kind: "care_decision"`, `policy_id`, `policy_version`, `sources` (request keys), `episode_key`, `first_cutoff`, `rule_version` | First decision version, its cases and sandbox notifications |
| Acknowledge | `care_event` | `case_key`, `event: "acknowledge"`, `actor_id`, `occurred_at` | `ACKNOWLEDGED`. Never resolves |
| Start verification | `care_event` | `event: "start_verification"` (optional `verification_scope`) | `VERIFYING` |
| Record a verified outcome | `care_event` | `event: "verified_outcome"`, `verification_scope`, `source_kind`, `outcome` | `RESOLVED` only if the source may resolve the class and the scope covers the case scope; otherwise `UNRESOLVED` or refused |
| Policy cancellation | `care_event` | `event: "policy_cancel"`, `reason` (cancel rule id) | Allowed only by a listed rule; never for `URGENT_VERIFY` |
| Lapse | `care_event` | `event: "verification_lapsed"` | Only for classes the policy gives a deadline |
| Follow-up verification (Gate 2) | `care_event` | `event: "follow_up_verification"` (optional `verification_scope`) | Only from an `UNRESOLVED` `URGENT_VERIFY`; back to `VERIFYING`. Operation `verify` |
| Synthetic escalation (Gate 2) | `care_event` | `event: "escalate"` (optional `reason`) | Only from an `UNRESOLVED` `URGENT_VERIFY`, only where the policy names an escalation route (synthetic-care 0.2: sandbox `operator`). The case stays `UNRESOLVED`; a sandbox notification is queued; nothing is sent. Operation `escalate` |
| Administrative cancellation (Gate 2) | `care_event` | `event: "administrative_cancel"`, `reason` (a reason the policy lists: `confirmed_duplicate`, `test_case`, `incorrectly_attributed`), `evidence_ids` (exact version ids in the same household) | `CANCELLED_ADMINISTRATIVELY`; never a resolution or a safety verification. Operation `cancel_administratively`. Not from `RESOLVED` |
| Sandbox delivery state | `care_event` | `event: "notification_sent" / "_delivered" / "_failed" / "_acknowledged"`, `notification_key` | Moves the notification only, never the case |
| Verify a placement | `placement_verification` | `placement_key`, `channel_key`, `spatial_scope`, `method`, `verifier_id`, `valid_from`, `state` | Recomputes only the decisions citing that placement |
| Approve a candidate baseline | `request` | `request_kind: "baseline_approval"`, `target_key`, `target_version`, `approver_id`, `approver_role` | Activates exactly that candidate version if the approver holds `approve_baseline` |

## Ingest outcomes the UI must show

- `accepted`, or `corrected` for a revocation.
- `rejected` with a reason, for example `available_before_event`, `care_event_not_correctable`, `revocation_without_grant`, `change_not_revocation`, or a schema error.

An accepted act can still be refused when it is judged. The refusal is a stored case version with `applied: false` and a `refusal` code, so it stays visible in `care_case_history`:
- `not_authorised:<code>`, where `<code>` is `system_cannot_authorise_itself`, `no_grant_for_actor`, `grant_revoked`, `operation_not_granted`, or `grant_not_effective`;
- `outcome_source_cannot_resolve_class`, `outcome_requires_verifying`, `outcome_before_case_opened`;
- `urgent_verify_cannot_be_cancelled_by_policy`, `no_cancel_rule_for_class`, `case_closed`, `case_closed_permanently`.

Between an accepted command and the worker's pass, affected reads return `freshness: pending_revision` and withhold their values.

## Not offered

- Clinical thresholds.
- Real notification delivery.
- Authentication of real people.
- Escalation of an `UNRESOLVED` urgent case: the obligation `urgent_verification_unresolved_escalation_rule_pending` is shown instead.
