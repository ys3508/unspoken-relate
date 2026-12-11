"""Synthetic authority and placement-verification provenance. Pure: no store, no clock.

Authority (owner ruling): an actor may perform an operation for a household only under a grant
(`ConsentGrant`) that names the actor, the household, the operation and an effective period, and
that was known, and not yet revoked as known, when the act was reported. Every grant is
`synthetic_unauthenticated`: it is a meaningful, testable authorisation contract, never a claim
that a real person was authenticated.

- The system cannot authorise itself: reserved actor ids are refused whatever a grant says.
- A revocation takes effect from its own `available_at`: acts reported before it stay authorised
  as they were known; acts reported after it are refused, even if they happened earlier.

Placement provenance: a placement counts as independently verified for care only through a
`PlacementVerification` that names it, matches its channel and room, covers the time asked
about, was known by then, is not revoked as known, uses a real verification method, and whose
verifier held `verify_placement` for the household when the verification was reported. A
`synthetic_fixture_assumption` is reported as such and is never independently verified.
A placement's own `verification_state` or `source_role` alone establishes nothing.
"""
from __future__ import annotations

import datetime as dt

U = "_utc"
RESERVED_ACTORS = ("system", "unspoken", "unspoken-engine", "engine")


def _known(rows: list[dict], known_at: dt.datetime) -> dict[str, dict]:
    """The latest version of each record, as known at `known_at`."""
    out: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: (r["logical_id"], r["version"])):
        if r["available_at" + U] <= known_at:
            out[r["logical_id"]] = r
    return out


def authorise(grants: list[dict], *, actor_id: str, operation: str, scope_id: str, at: dt.datetime,
              known_at: dt.datetime) -> tuple[dict | None, str | None]:
    """(grant version, None) if authorised, else (None, refusal code)."""
    if actor_id in RESERVED_ACTORS:
        return None, "system_cannot_authorise_itself"
    named = [g for g in _known(grants, known_at).values() if g["actor_id"] == actor_id]
    if not named:
        return None, "no_grant_for_actor"
    named = [g for g in named if g["scope_id"] == scope_id]
    if not named:
        return None, "grant_scope_mismatch"
    live = [g for g in named if g["state"] == "active"]
    if not live:
        return None, "grant_revoked"
    live = [g for g in live if operation in g["operations"]]
    if not live:
        return None, "operation_not_granted"
    live = [g for g in live if g["effective_from" + U] <= at and (g.get("effective_to" + U) is None
                                                                  or at < g["effective_to" + U])]
    if not live:
        return None, "grant_not_effective"
    return sorted(live, key=lambda g: g["id"])[0], None


def placement_status(placement: dict, verifications: list[dict], grants: list[dict], *, at: dt.datetime,
                     known_at: dt.datetime) -> tuple[str, str | None, str]:
    """(status, verification id, reason) for one placement version at time `at`, as known at
    `known_at`. Status: independently_verified | fixture_assumption | unverified."""
    plid = placement["logical_id"]
    cands = [v for v in _known(verifications, known_at).values()
             if v["placement_id"] == plid and v["state"] == "active"]
    if not cands:
        return "unverified", None, "no_verification_record"
    reasons = []
    found_fixture = None
    for v in sorted(cands, key=lambda v: v["id"]):
        if v["channel_id"] != placement["channel_id"] or v["spatial_scope"] != placement["spatial_scope"]:
            reasons.append("verification_does_not_match_placement")
            continue
        if not (v["valid_from" + U] <= at and (v.get("valid_to" + U) is None or at < v["valid_to" + U])):
            reasons.append("verification_not_valid_at_time")
            continue
        if v["method"] == "synthetic_fixture_assumption":
            found_fixture = found_fixture or v
            continue
        g, why = authorise(grants, actor_id=v["verifier_id"], operation="verify_placement",
                           scope_id=v["scope_id"], at=v["available_at" + U], known_at=v["available_at" + U])
        if g is None:
            reasons.append(f"verifier_not_authorised:{why}")
            continue
        return "independently_verified", v["id"], "verified"
    if found_fixture is not None:
        return "fixture_assumption", found_fixture["id"], "synthetic_fixture_assumption"
    return "unverified", None, sorted(set(reasons))[0] if reasons else "no_verification_record"


def _verifier_ok(v: dict, grants: list[dict], operation: str) -> tuple[bool, str | None]:
    if v["method"] == "synthetic_fixture_assumption":
        return False, "synthetic_fixture_assumption"
    g, why = authorise(grants, actor_id=v["verifier_id"], operation=operation, scope_id=v["scope_id"],
                       at=v["available_at" + U], known_at=v["available_at" + U])
    return g is not None, (None if g is not None else f"verifier_not_authorised:{why}")


def coverage_status(channel_id: str, space: str, start: dt.datetime, end: dt.datetime, verifications: list[dict],
                    grants: list[dict], *, known_at: dt.datetime) -> tuple[str, list[str], str]:
    """(status, verification ids, reason) for one channel's sensing in one space over [start, end),
    as known at `known_at`. Status:

      impaired     an authorised verification found the sensing impaired during part of the interval
      confirmed    authorised verifications found it working over the whole interval (and none impaired)
      fixture_assumption   only labelled fixture assumptions cover it (never verified)
      unverified   nothing qualifying

    A heartbeat, a placement verification or a coverage record is not a coverage verification.
    An impairment anywhere in the interval outranks confirmations (fail closed)."""
    cands = [v for v in _known(verifications, known_at).values()
             if v["state"] == "active" and v["channel_id"] == channel_id and v["spatial_scope"] == space
             and v["valid_from" + U] < end and start < v["valid_to" + U]]
    if not cands:
        return "unverified", [], "no_coverage_verification"
    impaired, confirmed, fixture, reasons = [], [], [], []
    for v in sorted(cands, key=lambda v: v["id"]):
        ok, why = _verifier_ok(v, grants, "verify_coverage")
        if why == "synthetic_fixture_assumption":
            fixture.append(v["id"])
            continue
        if not ok:
            reasons.append(why)
            continue
        if v["finding"] == "coverage_inconclusive":
            reasons.append("coverage_inconclusive")   # neither confirms nor impairs (Phase 7G)
            continue
        (impaired if v["finding"] == "coverage_impaired" else confirmed).append(v)
    if impaired:
        return "impaired", sorted(v["id"] for v in impaired), "coverage_impaired"
    # Confirmations must together cover the whole interval, without a gap.
    t = start
    for v in sorted(confirmed, key=lambda v: v["valid_from" + U]):
        if v["valid_from" + U] > t:
            break
        t = max(t, v["valid_to" + U])
    if confirmed and t >= end:
        return "confirmed", sorted(v["id"] for v in confirmed), "coverage_confirmed"
    if confirmed:
        return "unverified", [], "confirmation_does_not_cover_interval"
    if fixture:
        return "fixture_assumption", sorted(fixture), "synthetic_fixture_assumption"
    return "unverified", [], sorted(set(reasons))[0]


def independence_verification(kind: str, a: str, b: str, at: dt.datetime, verifications: list[dict],
                              grants: list[dict], *, scope_id: str, known_at: dt.datetime) -> str | None:
    """The id of an authorised verification that sources `a` and `b` (of `kind`: reporter or
    channel) are independent for this household at `at`, as known at `known_at`; else None.
    Graph separation is never a substitute; a fixture assumption never verifies."""
    for v in sorted(_known(verifications, known_at).values(), key=lambda v: v["id"]):
        if v["state"] != "active" or v["scope_id"] != scope_id or v["source_kind"] != kind \
                or {v["source_a"], v["source_b"]} != {a, b}:
            continue
        if not (v["valid_from" + U] <= at and (v.get("valid_to" + U) is None or at < v["valid_to" + U])):
            continue
        ok, _ = _verifier_ok(v, grants, "verify_independence")
        if ok:
            return v["id"]
    return None
