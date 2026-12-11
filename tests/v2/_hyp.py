"""Synthetic Phase 6 scenarios. Everything is invented and labelled synthetic.

Built on the care world (`_care`): home-a (single occupant) shows a sustained kitchen drop on
D12-D16 (memory request `kc`), so there is an observed change to explain. Adds context facts
(who reported what), the Phase 6 grants (report_context, record_functional_observation,
verify_coverage) and a hypothesis-enabled world. No probabilities, no clinical claims.
"""
from __future__ import annotations

import _care as C
import _mem as M

A, B, ID = M.A, M.B, M.ID
KC = ID + "request:kc"

HYP_ACTORS = [M.grant("carer-1", ("acknowledge", "verify", "record_outcome", "report_context"), role="caregiver"),
              M.grant("carer-2", ("report_context",), role="caregiver", key="grant-carer-2-home-a"),
              M.grant("clin-1", ("approve_baseline", "acknowledge", "verify", "record_outcome", "cancel_by_policy",
                                 "record_functional_observation")),
              M.grant("inst-1", ("verify_placement", "verify_coverage"), role="installer"),
              M.grant("sandbox", ("record_notification",), role="operator")]


def fact(key, predicate, value="present", *, by="carer-1", role="caregiver", state="source_reported", frm=11,
         to=None, at=17, hhmm="12:00", home="home-a", **kw) -> dict:
    extra = {"valid_to": M.ts(to)} if to is not None else {}
    if by is not None:
        extra["reported_by"] = by
    return M.r("context_fact", key, subject_scope={"kind": "household", "key": home}, predicate=predicate,
               value_text=value, valid_from=M.ts(frm), available_at=M.ts(at, hhmm), availability_basis="fixture",
               verification_state=state, source_role=role, **extra, **kw)


def coverage_ver(key, finding="coverage_confirmed", *, verifier="inst-1", method="on_site_walk_test", frm=11, to=17,
                 at=17, hhmm="06:00", home="home-a", ch="kitchen-pir", space="kitchen") -> dict:
    return M.r("coverage_verification", key, subject_scope={"kind": "household", "key": home}, channel_key=ch,
               spatial_scope=space, finding=finding, method=method, verifier_id=verifier, valid_from=M.ts(frm),
               valid_to=M.ts(to), available_at=M.ts(at, hhmm), availability_basis="fixture", state="active")


def independence_ver(key, a="carer-1", b="carer-2", *, verifier="audit-1", method="documented_separate_provenance",
                     at=17, hhmm="06:00", home="home-a") -> dict:
    return M.r("independence_verification", key, subject_scope={"kind": "household", "key": home},
               source_kind="reporter", source_a=a, source_b=b, method=method, verifier_id=verifier,
               valid_from=M.ts(1), available_at=M.ts(at, hhmm), availability_basis="fixture", state="active")


def evreq(key, request_key, event, actor, *, at="18:00", day=17, home="home-a", **kw) -> dict:
    return M.r("evidence_request", key, subject_scope={"kind": "household", "key": home}, request_key=request_key,
               event=event, actor_id=actor, occurred_at=M.ts(day, at), available_at=M.ts(day, at),
               availability_basis="fixture", **kw)


PHASE6_GRANTS = [M.grant("audit-1", ("verify_independence",), role="operator", key="grant-audit-1-home-a"),
                 M.grant("carer-3", ("request_evidence",), role="caregiver", key="grant-carer-3-home-a"),
                 M.grant("inst-2", ("respond_evidence_request", "verify_coverage"), role="installer",
                         key="grant-inst-2-home-a")]


def records(extra=(), *, signal=False, actors=True, policy=("synthetic-care", "0.1")) -> list[dict]:
    """The ingest records of the Phase 6 world, in offer order (Phase 8 exports them as the
    session fixture journal)."""
    recs = M.base(kitchen={n: 2 for n in range(12, 17)})
    recs += C.help_channel() + ([C.help_signal()] if signal else [])
    recs += [C.obs_request("help-bath", "synthetic_help_signal", "bathroom"), M.memory_request("kc")]
    recs += (HYP_ACTORS if actors else []) + list(extra)
    recs += [C.care_request(policy=policy)]
    return recs


def world(extra=(), *, signal=False, actors=True, policy=("synthetic-care", "0.1"), **kw) -> M.World:
    return M.World(records(extra, signal=signal, actors=actors, policy=policy), care=True, hypothesis=True, **kw)


def view(w, grant=None, scope=A, as_of=None) -> dict:
    keys = sorted({n["change_key"] for n in w.nodes("Hypothesis") if n["scope_id"] == scope})
    assert len(keys) == 1, keys
    return w.hyp.read(grant or w.read, keys[0], scope, as_of=as_of)


def fam(v, f) -> dict:
    return next(h for h in v["hypotheses"] if h["family"] == f)
