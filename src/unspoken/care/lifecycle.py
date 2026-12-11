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
  reason the policy lists (confirmed duplicate, test case, incorrectly attributed), with evidence
  that establishes that reason (`cancellation_evidence`, Phase 7G). It is never a resolution or a safety verification. `policy_cancel` of URGENT_VERIFY
  stays refused.
- Reopening (L7) uses the exact acquired evidence under the new basis and the closure horizon
  (`reopen_assessment`, Phase 7G): a recomputed derived version is not new evidence.
"""
from __future__ import annotations

OPEN_STATES = ("OPEN", "ACKNOWLEDGED", "VERIFYING", "REOPENED")
CLOSED_STATES = ("RESOLVED", "UNRESOLVED", "SUPERSEDED", "CANCELLED_BY_POLICY", "CANCELLED_ADMINISTRATIVELY")
PERMANENT = ("SUPERSEDED", "CANCELLED_BY_POLICY", "CANCELLED_ADMINISTRATIVELY")
OPERATION = {"acknowledge": "acknowledge", "start_verification": "verify", "verified_outcome": "record_outcome",
             "verification_lapsed": "cancel_by_policy", "policy_cancel": "cancel_by_policy",
             "follow_up_verification": "verify", "escalate": "escalate",
             "administrative_cancel": "cancel_administratively"}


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


# Phase 7G: reason-specific evidence for administrative cancellation. Existence of some
# same-household evidence is not enough; each reason names what would make it true.
CANCEL_RULE = "admin-cancel/0.2-synthetic:reason_specific_evidence"
TEST_CASE_PREDICATE = "case_is_synthetic_test"          # ContextFact value_text = the case key
ATTRIBUTION_LABELS = ("Placement", "PlacementVerification", "CoverageVerification")


def cancellation_evidence(reason: str, case: dict, evidence: list[dict], *, case_channels: set[str],
                          other_cases: list[dict], grants: list[dict], at, known_at) -> str | None:
    """None if the named evidence establishes the reason for this case; else a refusal code. Pure.
    `evidence`: the named versions, read within the household (a foreign or erased id is absent:
    the caller refuses it as not found before this). `case_channels`: channels behind the case's
    basis. `other_cases`: the latest versions of the household's other care cases, known at the
    event. Evidence must be active and known when the cancellation is reported."""
    from . import authority as A
    for n in evidence:
        if (n.get("available_at_utc") or n.get("known_by_utc") or n["recorded_at_utc"]) > known_at:
            return "cancel_evidence_not_known_when_reported"
        if n.get("state", "active") not in ("active",) and n.get("label") != "CareCase":
            return "cancel_evidence_revoked"
    if reason == "confirmed_duplicate":
        # Link to a canonical case: same household and class, another case, opened no later, not
        # itself cancelled, resting on at least one of the same exact evidence versions.
        for n in evidence:
            if n.get("label") != "CareCase" or n["logical_id"] == case["logical_id"]:
                continue
            canon = next((c for c in other_cases if c["logical_id"] == n["logical_id"]), None)
            if canon is None or canon["action_class"] != case["action_class"]:
                continue
            if canon["state"] == "CANCELLED_ADMINISTRATIVELY":
                continue
            if canon.get("opened_at_utc") and case.get("opened_at_utc") and canon["opened_at_utc"] > case["opened_at_utc"]:
                continue
            if set(canon.get("basis_ids") or []) & set(case.get("basis_ids") or []):
                return None
        return "duplicate_requires_canonical_case_sharing_basis"
    if reason == "test_case":
        for n in evidence:
            if n.get("label") == "ContextFact" and n.get("predicate") == TEST_CASE_PREDICATE \
                    and n.get("value_text") == case["case_key"] and n.get("reported_by"):
                g, _ = A.authorise(grants, actor_id=n["reported_by"], operation="cancel_administratively",
                                   scope_id=case["scope_id"], at=n["valid_from_utc"], known_at=n["available_at_utc"])
                if g is not None:
                    return None
        return "test_case_requires_authorised_test_provenance"
    if reason == "incorrectly_attributed":
        # Evidence about the devices behind the case: a placement correction (a later version), or an
        # authorised placement or coverage verification of one of those channels.
        for n in evidence:
            if n.get("label") not in ATTRIBUTION_LABELS or n.get("channel_id") not in case_channels:
                continue
            if n["label"] == "Placement" and n.get("version", 1) > 1:
                return None
            if n["label"] == "CoverageVerification" and n.get("finding") != "coverage_impaired":
                continue
            if n["label"] in ("PlacementVerification", "CoverageVerification"):
                op = "verify_placement" if n["label"] == "PlacementVerification" else "verify_coverage"
                ok, _ = A._verifier_ok(n, grants, op)
                if ok:
                    return None
        return "attribution_error_requires_device_evidence_for_case_channels"
    return "no_admin_cancel_reason_in_policy"


REOPEN_RULE_UNDERLYING = "reopen/0.2-synthetic:new_underlying_evidence_after_closure_horizon"
REOPEN_RULE_UNKNOWN = "reopen/0.2-synthetic:provenance_unknown_requires_verification"


def reopen_assessment(case: dict, basis: list[dict], *, underlying: dict[str, set[str] | None],
                      prior_underlying: set[str], entered: dict[str, object]) -> tuple[list[str], list[str], str | None]:
    """Phase 7G reopening (L7) by underlying lineage. Pure.

    A new derived version is not new evidence: each basis version the case had not relied on is
    traced (`underlying`) to the acquired evidence versions it rests on. Evidence is new only if
    the case's basis did not already rest on it and it entered the journal after the case's
    closure horizon (`entered`: id -> journal recording time, monotonic; `case["known_by_utc"]`).
    Recording time stands in for journal position because `Journal.append` keeps recording times
    strictly increasing with sequence (G1-R05), whatever the clock does (stepped back, frozen),
    and every evidence version carries its own entry's time. So "entered after the horizon" is
    "has a later journal position". Checked in `tests/v2/test_reopen_time.py`.
    A recomputation from unchanged evidence, a replay and a duplicate reopen nothing. A basis
    version whose lineage cannot be traced (None) is not called new evidence: it reopens under a
    separate rule that says renewed verification is needed because provenance is unknown.
    Returns (new basis ids, new underlying ids, rule) with rule None when nothing reopens."""
    seen, horizon = set(case["basis_ids"]), case.get("known_by_utc")
    new_basis, new_under, unknown = set(), set(), set()
    for n in basis:
        if n["id"] in seen:
            continue
        und = underlying.get(n["id"])
        if und is None:
            unknown.add(n["id"])
            continue
        for u in und - prior_underlying:
            t = entered.get(u)
            if t is None:
                unknown.add(n["id"])
            elif horizon is None or t > horizon:
                new_basis.add(n["id"])
                new_under.add(u)
    if new_under:
        return sorted(new_basis), sorted(new_under), REOPEN_RULE_UNDERLYING
    if unknown:
        return sorted(unknown), [], REOPEN_RULE_UNKNOWN
    return [], [], None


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
