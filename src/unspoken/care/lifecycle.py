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
"""
from __future__ import annotations

OPEN_STATES = ("OPEN", "ACKNOWLEDGED", "VERIFYING", "REOPENED")
CLOSED_STATES = ("RESOLVED", "UNRESOLVED", "SUPERSEDED", "CANCELLED_BY_POLICY")
OPERATION = {"acknowledge": "acknowledge", "start_verification": "verify", "verified_outcome": "record_outcome",
             "verification_lapsed": "cancel_by_policy", "policy_cancel": "cancel_by_policy"}


def apply_care_event(state: str, action_class: str, event: dict, policy, *, opened_scope: list[str]) -> tuple[str, str | None]:
    """(new state, refusal). On refusal the state is unchanged. `event` is the stored CareAction
    or Outcome with `event`, and for outcomes `verification_scope` and `source_kind`."""
    kind = event["event"]
    if state in ("SUPERSEDED", "CANCELLED_BY_POLICY"):
        return state, "case_closed_permanently"                     # L11: a successor case carries on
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
        return ("RESOLVED" if covered else "UNRESOLVED"), None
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
