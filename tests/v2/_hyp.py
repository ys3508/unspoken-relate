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


def world(extra=(), *, signal=False, actors=True, **kw) -> M.World:
    recs = M.base(kitchen={n: 2 for n in range(12, 17)})
    recs += C.help_channel() + ([C.help_signal()] if signal else [])
    recs += [C.obs_request("help-bath", "synthetic_help_signal", "bathroom"), M.memory_request("kc")]
    recs += (HYP_ACTORS if actors else []) + list(extra)
    recs += [C.care_request()]
    return M.World(recs, care=True, hypothesis=True, **kw)


def view(w, grant=None, scope=A, as_of=None) -> dict:
    keys = sorted({n["change_key"] for n in w.nodes("Hypothesis") if n["scope_id"] == scope})
    assert len(keys) == 1, keys
    return w.hyp.read(grant or w.read, keys[0], scope, as_of=as_of)


def fam(v, f) -> dict:
    return next(h for h in v["hypotheses"] if h["family"] == f)
