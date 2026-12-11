"""Evidence request lifecycle (Phase 6 completion). Journalled events, derived request versions.

A recommendation names evidence worth obtaining; a request is a human (synthetic) decision to ask
for it; fulfilment names the exact evidence versions that were supplied. None of these is evidence
for a hypothesis: the supplied evidence is ingested on its own (a context fact, a coverage
verification, ...) and revises the hypotheses through its own change, exactly as if it had
arrived unrequested. The request only records who asked, for what, on which recommendation
version, and what was supplied.

States:   REQUESTED -> ACCEPTED -> FULFILLED | UNOBTAINABLE
          REQUESTED | ACCEPTED -> DECLINED | CANCELLED
Events:   request (needs request_evidence), cancel (request_evidence),
          accept / decline / fulfil / unable_to_obtain (respond_evidence_request),
          execute (run_investigation; research-derived investigations only, Phase 7 R28).

Investigations (investigation.py) are fulfilled by `execute`, never by `fulfil`: the engine
re-reads the records at the event's horizon, re-checks the prerequisites and either records a
derived finding (FULFILLED by it) or makes the request UNOBTAINABLE with the unmet prerequisite.
Only the candidate's actor may execute. Supplied evidence never fulfils an investigation.

Fulfilment (Phase 7G) is candidate-specific: `FULFILMENT` names, per candidate kind, the evidence
label, predicate, authority and channel/space/interval the evidence must match (`match`). Each
named id gets an assessment (received, relevant, qualified, outcome, reason); only qualified
evidence fulfils, and the outcome (support / contradict / inconclusive) is recorded, never a
verdict about the household. Evidence known before the request, revoked, superseded, from the
wrong actor or without authority does not qualify. Ids outside the household are reported only
as not found.

Each event writes one EvidenceRequest version, applied or refused (refusal code kept), so the
history is auditable after restart. A refused first `request` writes nothing: there is no request
to version, and the journalled event itself stays as the record of the refused attempt.
Authorisation uses the synthetic grant contract (never an authenticated person). Pure apart from
the reads the engine passes in.
"""
from __future__ import annotations

from ..care import authority as A
from . import investigation as INV

RULE_VERSION = "evreq/0.2-synthetic"
OPEN = ("REQUESTED", "ACCEPTED")
OPERATION = {"request": "request_evidence", "cancel": "request_evidence", "accept": "respond_evidence_request",
             "decline": "respond_evidence_request", "fulfil": "respond_evidence_request",
             "unable_to_obtain": "respond_evidence_request", "execute": "run_investigation"}
NEXT = {("request", None): "REQUESTED", ("accept", "REQUESTED"): "ACCEPTED",
        ("decline", "REQUESTED"): "DECLINED", ("decline", "ACCEPTED"): "DECLINED",
        ("cancel", "REQUESTED"): "CANCELLED", ("cancel", "ACCEPTED"): "CANCELLED",
        ("fulfil", "ACCEPTED"): "FULFILLED", ("unable_to_obtain", "ACCEPTED"): "UNOBTAINABLE",
        ("execute", "ACCEPTED"): "FULFILLED"}     # the engine makes it UNOBTAINABLE if prerequisites fail
# Labels that can never fulfil a request: derived reasoning, or the request machinery itself.
NOT_EVIDENCE = ("Hypothesis", "EvidenceRecommendation", "EvidenceRequest", "EvidenceRequestEvent", "DecisionVersion",
                "InvestigationFinding",
                "CareCase", "Notification", "ConsentGrant", "MonitorRequest")
U = "_utc"
# One refusal for "does not exist" and "exists in another household": a caller must not learn
# that a foreign object exists (Phase 7G privacy rule). Reads are scoped, so a foreign object is
# simply absent.
NOT_FOUND = "not_found_in_scope"

# Phase 7G: candidate-specific fulfilment contract. Which acquired evidence can fulfil a request
# for each candidate kind, which operation its source must hold, how it must be scoped to the
# change, and how its content maps to the candidate's outcomes. Received evidence that fails any
# condition does not fulfil the request (refusal names the failed condition, never foreign data).
#   where: "channel_space_interval" (one of the change's channels, in one of its spaces, valid over
#          part of its interval) or "interval" (valid over part of the change interval).
FULFILMENT = {
    "verify_device_placement": {"label": "PlacementVerification", "operation": "verify_placement",
                                "source_field": "verifier_id", "where": "channel_space_interval"},
    "verify_device_coverage": {"label": "CoverageVerification", "operation": "verify_coverage",
                               "source_field": "verifier_id", "where": "channel_space_interval"},
    "clarify_routine_change": {"label": "ContextFact", "operation": "report_context", "source_field": "reported_by",
                               "where": "interval", "predicates": ("routine_change",), "family": "H2"},
    "clarify_household_composition": {"label": "ContextFact", "operation": "report_context",
                                      "source_field": "reported_by", "where": "interval", "family": "H3",
                                      "predicates": ("visitor_present", "household_composition_change")},
    "clarify_environment": {"label": "ContextFact", "operation": "report_context", "source_field": "reported_by",
                            "where": "interval", "predicates": ("environment_change",), "family": "H4"},
    "authorised_functional_observation": {"label": "ContextFact", "operation": "record_functional_observation",
                                          "source_field": "reported_by", "where": "interval",
                                          "predicates": ("functional_observation",), "family": "H1"},
    "clarify_report_provenance": {"label": "ContextFact", "operation": "report_context",
                                  "source_field": "reported_by", "where": "interval", "predicates": None},
}
# Candidate kinds that are never fulfilled through an evidence request.
NOT_REQUESTABLE = {"urgent_verification": "urgent_verification_uses_care_lifecycle",
                   "additional_ambient_observation": "candidate_cannot_be_acquired"}


def outcome_of(kind: str, n: dict) -> str:
    """The candidate outcome the evidence reports: support | contradict | inconclusive.
    What it reports about the candidate's own question, not whether any proposition is resolved."""
    if n["label"] == "CoverageVerification":
        return {"coverage_impaired": "support", "coverage_confirmed": "contradict"}.get(n["finding"], "inconclusive")
    if n["label"] == "PlacementVerification":
        return "contradict"                       # placement verified as recorded (support needs a correction)
    if n["label"] == "ContextFact":
        return {"present": "support", "absent": "contradict"}.get(n.get("value_text"), "inconclusive")
    return "inconclusive"


def match(kind: str, n: dict, *, change: dict, grants: list[dict], requested_at, fulfilled_at, latest_version: int,
          candidate_actor: str | None) -> dict:
    """Assess one received evidence version against the requested candidate. Pure.
    Returns {"id", "received": True, "relevant", "qualified", "outcome", "reason"}; reason is None
    only when the evidence both is relevant and qualifies."""
    c = FULFILMENT[kind]
    out = {"id": n["id"], "received": True, "relevant": False, "qualified": False, "outcome": None, "reason": None}

    def no(reason, **kw):
        return {**out, **kw, "reason": reason}
    if n["label"] in NOT_EVIDENCE:
        return no("not_acquired_evidence")
    if n["label"] != c["label"]:
        return no(f"wrong_evidence_type:{c['label']}")
    if c.get("predicates") and n.get("predicate") not in c["predicates"]:
        return no("wrong_predicate")
    known = n.get("available_at" + U)
    if known is None:
        return no("insufficient_provenance")
    if known > fulfilled_at:
        return no("evidence_not_available_when_fulfilled")
    if known <= requested_at:
        return no("evidence_known_before_request")
    if n.get("state", "active") != "active":
        return no("evidence_revoked")
    if n.get("version", 1) < latest_version:
        return no("evidence_superseded")
    start, end = change["interval"]
    vf, vt = n.get("valid_from" + U), n.get("valid_to" + U)
    if vf is None:
        return no("insufficient_provenance")
    if not (vf < end and (vt is None or start < vt)):
        return no("wrong_interval")
    if c["where"] == "channel_space_interval":
        if n.get("channel_id") not in change["channels"]:
            return no("wrong_channel")
        if n.get("spatial_scope") not in change["spaces"]:
            return no("wrong_space")
    out = {**out, "relevant": True, "outcome": outcome_of(kind, n)}
    source = n.get(c["source_field"])
    if not source:
        return no("insufficient_provenance", relevant=True, outcome=out["outcome"])
    if candidate_actor is not None and source != candidate_actor:
        return no("wrong_actor", relevant=True, outcome=out["outcome"])
    g, why = A.authorise(grants, actor_id=source, operation=c["operation"], scope_id=n["scope_id"], at=vf,
                         known_at=known)
    if g is None:
        return no(f"source_not_authorised:{why}", relevant=True, outcome=out["outcome"])
    if n["label"] == "ContextFact" and kind == "authorised_functional_observation" \
            and n.get("verification_state") != "independently_verified":
        # Received and relevant, but not qualified: an unverified functional observation fulfils
        # nothing (it stays an addressable unverified_context gap).
        return no("not_independently_verified", relevant=True, outcome=out["outcome"])
    return {**out, "qualified": True}


def judge(ev: dict, prev: dict | None, grants: list[dict], *, recommendation: dict | None,
          evidence: dict[str, dict], change: dict | None = None, latest: dict[str, int] | None = None
          ) -> tuple[str | None, str | None, list[dict]]:
    """(next state, None, assessments) or (None, refusal code, assessments) for one event against the
    request's latest version. `recommendation`: the named recommendation version (for `request`),
    read within the household; `evidence`: the named evidence versions read within the household
    (for `fulfil`; others absent); `change`: {"interval", "spaces", "channels"} of the request's
    change; `latest`: logical id -> latest version number known at the event."""
    state = prev["state"] if prev else None
    if ev["event"] == "request" and prev is not None:
        return None, "request_already_exists", []
    nxt = NEXT.get((ev["event"], state))
    if nxt is None:
        return None, ("no_request" if prev is None else f"transition_not_allowed:{state}->{ev['event']}"), []
    g, why = A.authorise(grants, actor_id=ev["actor_id"], operation=OPERATION[ev["event"]], scope_id=ev["scope_id"],
                         at=ev["occurred_at" + U], known_at=ev["available_at" + U])
    if g is None:
        return None, f"actor_not_authorised:{why}", []
    if ev["event"] == "request":
        if ev["candidate_kind"] in NOT_REQUESTABLE:
            return None, NOT_REQUESTABLE[ev["candidate_kind"]], []
        if recommendation is None or recommendation.get("scope_id") != ev["scope_id"]:
            return None, f"recommendation_{NOT_FOUND}", []
        if recommendation["change_key"] != ev["change_key"]:
            return None, "recommendation_not_for_change", []
        if recommendation["cutoff" + U] > ev["available_at" + U]:
            return None, "recommendation_not_known_when_requested", []
        cands = [c for c in recommendation.get("candidates") or []
                 if c["kind"] == ev["candidate_kind"] and c.get("eligibility") == "executable_now"]
        if not cands:
            return None, "candidate_not_executable_in_recommendation", []
        if ev.get("candidate_actor") and not any(c.get("actor") == ev["candidate_actor"] for c in cands):
            return None, "candidate_actor_not_in_recommendation", []
    if ev["event"] == "execute":
        if prev["candidate_kind"] not in INV.KINDS:
            return None, "candidate_not_an_investigation", []
        if prev.get("candidate_actor") and ev["actor_id"] != prev["candidate_actor"]:
            return None, "executor_is_not_the_candidate_actor", []
        if change is None:
            return None, f"change_{NOT_FOUND}", []
        return nxt, None, []
    if ev["event"] == "fulfil" and prev["candidate_kind"] in INV.KINDS:
        return None, "investigation_is_fulfilled_by_execution", []
    if ev["event"] == "fulfil":
        if change is None:
            return None, f"change_{NOT_FOUND}", []
        kind = prev["candidate_kind"]
        assessed = []
        for i in ev["evidence_ids"]:
            n = evidence.get(i)
            if n is None or n.get("scope_id") != ev["scope_id"]:
                return None, f"evidence_{NOT_FOUND}", []
            assessed.append(match(kind, n, change=change, grants=grants, requested_at=prev["requested_at" + U],
                                  fulfilled_at=ev["available_at" + U],
                                  latest_version=(latest or {}).get(n["logical_id"], n.get("version", 1)),
                                  candidate_actor=prev.get("candidate_actor")))
        bad = [a for a in assessed if a["reason"]]
        if bad:
            return None, f"evidence_does_not_fulfil:{bad[0]['reason']}", assessed
        return nxt, None, assessed
    return nxt, None, []
