"""Care-case and notification lifecycles. Pure: no store, no clock.

Implements the transition table of `docs/v2/review/care-lifecycle-transition-review.md` (L1-L11,
invariants I1-I5). A care case is (episode, action class); every event applied to it, or refused,
becomes one immutable case version. Notifications have their own lifecycle and never move a case.

Open states: OPEN, ACKNOWLEDGED, VERIFYING, REOPENED. Closed: RESOLVED, UNRESOLVED, SUPERSEDED,
CANCELLED_BY_POLICY.

Decisions recorded here (synthetic development; owner and care review pending, Q1-Q9):
- No time limit is invented: a lapse (L6) is an explicit, authorised event, admitted only for the
  classes a policy lists in `verification_deadline`.
- A notification acknowledgement is never recorded as a care acknowledgement (Q7 undecided).
- No reviewed rule may cancel URGENT_VERIFY yet (L9, Q8): such a cancellation is always refused.

Owner directions (Gate 2, 2026-12-10):
- An unsuccessful verification does not remove an urgent obligation. A verification that covers
  less than the case, an `inconclusive` outcome or a lapse makes the case UNRESOLVED with its
  reason, and an UNRESOLVED URGENT_VERIFY still carries `urgent_verification_outstanding`. An
  authorised `follow_up_verification` moves it back to VERIFYING; an authorised `escalate` (only
  where the policy names an escalation route) records a sandbox escalation and leaves it UNRESOLVED.
- `administrative_cancel` is a separate, reviewed act (CANCELLED_ADMINISTRATIVELY): only for a
  reason the policy lists (confirmed duplicate, test case, incorrectly attributed), with supporting
  evidence. It is never a resolution or a safety verification. `policy_cancel` of URGENT_VERIFY
  stays refused.
- Reopening (L7) uses exact evidence versions and the journal position known at closure, not
  recorded or event time (`reopen_evidence`).
"""
from __future__ import annotations

OPEN_STATES = ("OPEN", "ACKNOWLEDGED", "VERIFYING", "REOPENED")
CLOSED_STATES = ("RESOLVED", "UNRESOLVED", "SUPERSEDED", "CANCELLED_BY_POLICY", "CANCELLED_ADMINISTRATIVELY")
PERMANENT = ("SUPERSEDED", "CANCELLED_BY_POLICY", "CANCELLED_ADMINISTRATIVELY")
OPERATION = {"acknowledge": "acknowledge", "start_verification": "verify", "verified_outcome": "record_outcome",
             "verification_lapsed": "cancel_by_policy", "policy_cancel": "cancel_by_policy",
             "follow_up_verification": "verify", "escalate": "escalate",
             "administrative_cancel": "cancel_administratively"}
REOPEN_RULE = "reopen/0.1-synthetic:new_evidence_version_after_closure_horizon"


def apply_care_event(state: str, action_class: str, event: dict, policy, *, opened_scope: list[str]) -> tuple[str, str | None]:
    """(new state, refusal). On refusal the state is unchanged. `event` is the stored CareAction
    or Outcome with `event`, and for outcomes `verification_scope` and `source_kind`."""
    kind = event["event"]
    if state in PERMANENT:
        return state, "case_closed_permanently"                     # L11: a successor case carries on
    if kind == "administrative_cancel":                              # owner direction, reviewed; never L4
        if state == "RESOLVED":
            return state, "case_closed"                              # nothing outstanding to cancel
        if event.get("reason") not in policy.admin_cancel.get(action_class, []):
            return state, "no_admin_cancel_reason_in_policy"
        if not event.get("evidence_ids"):
            return state, "cancel_requires_evidence"
        return "CANCELLED_ADMINISTRATIVELY", None
    if state == "UNRESOLVED" and action_class == "URGENT_VERIFY":   # the obligation is still outstanding
        if kind == "follow_up_verification":
            return "VERIFYING", None
        if kind == "escalate":
            if not policy.escalation.get(action_class):
                return state, "no_escalation_rule_in_policy"
            return state, None                                       # recorded; stays UNRESOLVED
    if kind in ("follow_up_verification", "escalate"):
        return state, "only_for_unresolved_urgent_verify"
    if state in ("RESOLVED", "UNRESOLVED"):
        return state, "case_closed"                                  # L11: only material evidence reopens (L7)
    if kind == "acknowledge":                                        # L2
        if state not in ("OPEN", "REOPENED"):
            return state, "acknowledge_not_allowed_from_" + state.lower()
        return "ACKNOWLEDGED", None
    if kind == "start_verification":                                 # L3
        if state not in ("OPEN", "ACKNOWLEDGED", "REOPENED"):
            return state, "verification_not_allowed_from_" + state.lower()
        return "VERIFYING", None
    if kind == "verified_outcome":                                   # L4 / L5
        if state != "VERIFYING":
            return state, "outcome_requires_verifying"
        if event["source_kind"] not in policy.resolvable_by.get(action_class, []):
            return state, "outcome_source_cannot_resolve_class"
        covered = set(event["verification_scope"]) >= set(opened_scope)
        if not covered or event.get("outcome") == "inconclusive":
            return "UNRESOLVED", None                                # L5; or a full-scope attempt that settled nothing
        return "RESOLVED", None
    if kind == "verification_lapsed":                                # L6
        if action_class not in policy.verification_deadline:
            return state, "no_verification_deadline_in_policy"
        return "UNRESOLVED", None
    if kind == "policy_cancel":                                      # L9
        if action_class == "URGENT_VERIFY":
            return state, "urgent_verify_cannot_be_cancelled_by_policy"
        rule = event.get("reason")
        if action_class not in policy.cancel_rules.get(rule, []):
            return state, "no_cancel_rule_for_class"
        return "CANCELLED_BY_POLICY", None
    return state, "not_a_care_event"                                 # notification_* and anything else


def unresolved_reason(event: dict, opened_scope: list[str]) -> str | None:
    """Why an event left a case UNRESOLVED (recorded on the case version)."""
    if event["event"] == "verification_lapsed":
        return "verification_lapsed"
    if event["event"] == "verified_outcome":
        if not set(event["verification_scope"]) >= set(opened_scope):
            return "verification_scope_narrower_than_case"
        if event.get("outcome") == "inconclusive":
            return "verification_inconclusive"
    return None


def reopen_evidence(case: dict, basis: list[dict]) -> list[str]:
    """The exact evidence versions that justify reopening a closed case (L7): versions in the new
    decision's basis that the case had not relied on and that entered the journal after the case's
    closure horizon (`knowledge_seq`). A replay or recomputation of evidence already known at
    closure has no later journal position and reopens nothing; late-arriving evidence and a
    correction (a new version) do. A basis version without a journal position counts as new
    (conservative: a safety case is not kept closed on missing provenance)."""
    seen, horizon = set(case["basis_ids"]), case.get("knowledge_seq")
    out = []
    for n in basis:
        if n["id"] in seen:
            continue
        seq = n.get("knowledge_seq")
        if horizon is None or seq is None or seq > horizon:
            out.append(n["id"])
    return sorted(out)


NOTIFY = {"notification_sent": ("QUEUED", "SENT"), "notification_failed": ("QUEUED", "FAILED"),
          "notification_delivered": ("SENT", "DELIVERED"), "notification_acknowledged": ("DELIVERED", "ACKNOWLEDGED")}


def apply_notification_event(state: str, event: dict) -> tuple[str, str | None]:
    """QUEUED -> SENT -> DELIVERED -> ACKNOWLEDGED, or QUEUED -> FAILED. Never touches a case."""
    frm, to = NOTIFY.get(event["event"], (None, None))
    if frm is None:
        return state, "not_a_notification_event"
    if state != frm:
        return state, f"{event['event']}_not_allowed_from_{state.lower()}"
    return to, None
