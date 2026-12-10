"""Evidence request lifecycle (Phase 6 completion). Journalled events, derived request versions.

A recommendation names evidence worth obtaining; a request is a human (synthetic) decision to ask
for it; fulfilment names the exact evidence versions that were supplied. None of these is evidence
for a hypothesis: the supplied evidence is ingested on its own (a context fact, a coverage
verification, ...) and revises the hypotheses through its own change, exactly as if it had
arrived unrequested. The request only records who asked, for what, on which recommendation
version, and what was supplied.

States:   REQUESTED -> ACCEPTED -> FULFILLED
          REQUESTED | ACCEPTED -> DECLINED | CANCELLED
Events:   request (needs request_evidence), cancel (request_evidence),
          accept / decline / fulfil (respond_evidence_request).

Each event writes one EvidenceRequest version, applied or refused (refusal code kept), so the
history is auditable after restart. A refused first `request` writes nothing: there is no request
to version, and the journalled event itself stays as the record of the refused attempt.
Authorisation uses the synthetic grant contract (never an authenticated person). Pure apart from
the reads the engine passes in.
"""
from __future__ import annotations

from ..care import authority as A

RULE_VERSION = "evreq/0.1-synthetic"
OPEN = ("REQUESTED", "ACCEPTED")
OPERATION = {"request": "request_evidence", "cancel": "request_evidence", "accept": "respond_evidence_request",
             "decline": "respond_evidence_request", "fulfil": "respond_evidence_request"}
NEXT = {("request", None): "REQUESTED", ("accept", "REQUESTED"): "ACCEPTED",
        ("decline", "REQUESTED"): "DECLINED", ("decline", "ACCEPTED"): "DECLINED",
        ("cancel", "REQUESTED"): "CANCELLED", ("cancel", "ACCEPTED"): "CANCELLED",
        ("fulfil", "ACCEPTED"): "FULFILLED"}
# Labels that can never fulfil a request: derived reasoning, or the request machinery itself.
NOT_EVIDENCE = ("Hypothesis", "EvidenceRecommendation", "EvidenceRequest", "EvidenceRequestEvent", "DecisionVersion",
                "CareCase", "Notification", "ConsentGrant", "MonitorRequest")
U = "_utc"


def judge(ev: dict, prev: dict | None, grants: list[dict], *, recommendation: dict | None,
          evidence: dict[str, dict]) -> tuple[str | None, str | None]:
    """(next state, None) or (None, refusal code) for one event against the request's latest version.
    `recommendation`: the named recommendation version (for `request`); `evidence`: the named
    evidence versions as stored (for `fulfil`; missing ones absent)."""
    state = prev["state"] if prev else None
    if ev["event"] == "request" and prev is not None:
        return None, "request_already_exists"
    nxt = NEXT.get((ev["event"], state))
    if nxt is None:
        return None, "no_request" if prev is None else f"transition_not_allowed:{state}->{ev['event']}"
    g, why = A.authorise(grants, actor_id=ev["actor_id"], operation=OPERATION[ev["event"]], scope_id=ev["scope_id"],
                         at=ev["occurred_at" + U], known_at=ev["available_at" + U])
    if g is None:
        return None, f"actor_not_authorised:{why}"
    if ev["event"] == "request":
        if recommendation is None:
            return None, "recommendation_not_found"
        if recommendation["scope_id"] != ev["scope_id"]:
            return None, "recommendation_other_household"
        if recommendation["change_key"] != ev["change_key"]:
            return None, "recommendation_not_for_change"
        if recommendation["cutoff" + U] > ev["available_at" + U]:
            return None, "recommendation_not_known_when_requested"
        cands = recommendation.get("candidates") or []
        if not any(c["kind"] == ev["candidate_kind"] and c.get("eligibility") == "executable_now" for c in cands):
            return None, "candidate_not_executable_in_recommendation"
    if ev["event"] == "fulfil":
        for i in ev["evidence_ids"]:
            n = evidence.get(i)
            if n is None:
                return None, "evidence_not_found"
            if n.get("scope_id") != ev["scope_id"]:
                return None, "evidence_other_household"
            if n["label"] in NOT_EVIDENCE:
                return None, "not_acquired_evidence"
            known = n.get("available_at" + U) or n.get("recorded_at_utc")
            if known is None or known > ev["available_at" + U]:
                return None, "evidence_not_available_when_fulfilled"
    return nxt, None
