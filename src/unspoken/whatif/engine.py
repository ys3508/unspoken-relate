"""General What-if (Phase 7D, C09).

    report = what_if(store, journal, gateway, requester_grant, scope_id, Operation(kind, params))

1. Authorise. The requester's own grant must cover the household for reading, checked by the real
   gateway, so consent, withdrawal and revocation all apply. Only a synthetic store is branched
   in Phase 7.
2. Fingerprint the actual store, journal, queue, notifications and (if given) the scientific
   registry.
3. Baseline parity. A branch rebuilt from the authorised records with no operation must reach
   the same conclusions as the actual store. Otherwise no counterfactual is reported: the
   differences are.
4. Build the hypothetical branch (the operation, or a replay cut at a journal horizon) with the
   same engines, and compare it with the baseline. If the branch's ingestor refuses any record,
   the branch is not the requested operation: the report is refused and carries no comparison.
5. Fingerprint again. Any change to the actual side fails the report, so isolation is checked,
   never assumed.

The result is labelled hypothetical. It is not an observation, not evidence and not a
prediction, and nothing in it is written anywhere. A historical replay is a reconstruction of
what was legitimately knowable at that journal position (`reconstructed_replay`), never the
assessment that was actually made then.
"""
from __future__ import annotations

import hashlib
import json

from ..governance.gateway import AccessDenied, Actor, Resource
from . import branch as B
from . import compare as C
from .runtime import ONLINE_KINDS

RULE = "whatif/0.1-synthetic"
LABEL = "hypothetical: produced by the same engines on a reconstructed branch; not an observation, not evidence, " \
        "not a prediction"


def _engine_grant(store, gateway, action="read"):
    r = Resource(store.store_id, store.mode, store.role, record_kinds=ONLINE_KINDS)
    return gateway.authorise(Actor("system_engine", "system_engine"), action, r)


def fingerprint(store, journal, gateway, registry=None) -> dict:
    g = _engine_grant(store, gateway)
    entries = list(journal.entries())
    q = sorted((c["id"], c["status"]) for c in store.queue(g))
    notes = len(store.select(g, "Notification", [], scope_ids=None))
    out = {"store": store.content_hash(g, include_labels=False),
           "journal": {"entries": len(entries), "head": entries[-1].hash if entries else None},
           "queue": hashlib.sha256(json.dumps(q).encode()).hexdigest(), "notifications": notes}
    if registry is not None:
        out["registry"] = registry.content_hash()
    return out


def _channel_modality(recs) -> dict[str, str]:
    return {r["source_key"]: r.get("modality") for _, _, r in recs if r["entity_type"] == "channel"}


def _timed(recs: list[tuple], new_records: list[dict], after_seq: int | None) -> list[tuple]:
    """Actual records with their journal time; hypothetical ones after `after_seq` (or at the end)."""
    out = []
    placed = after_seq is None
    for seq, t, r in recs:
        out.append((t, r))
        if not placed and seq >= after_seq:
            out += [(None, x) for x in new_records]
            placed = True
    if not placed or after_seq is None:
        out += [(None, x) for x in new_records]
    return out


def what_if(store, journal, gateway, requester_grant, scope_id: str, op: B.Operation, *, registry=None,
            science=None) -> dict:
    try:
        gateway.verify(requester_grant, "read", store_id=store.store_id, mode=store.mode,
                       record_kinds=frozenset({"observation", "derived"}), scope_ids=frozenset({scope_id}))
    except AccessDenied as e:
        return {"rule": RULE, "status": "refused", "reason": f"not_authorised:{e.code}"}
    if store.mode != "SYNTHETIC_LAB":
        return {"rule": RULE, "status": "refused", "reason": "whatif_only_for_synthetic_stores_in_phase_7"}
    if op.kind not in B.KINDS:
        return {"rule": RULE, "status": "refused", "reason": "unknown_operation"}
    before = fingerprint(store, journal, gateway, registry)
    consents = list(getattr(gateway, "_consents", []))
    clock = getattr(gateway, "_clock")
    try:
        recs = [(s, journal.entry(s).recorded_at, r) for s, r in B.actual_records(journal, gateway, scope_id)]
    except B.WhatIfRefused as e:
        return {"rule": RULE, "status": "refused", "reason": e.code}
    actual = C.projection(store, _engine_grant(store, gateway), scope_id)
    base = B.Branch([(t, r) for _, t, r in recs], {}, gateway_clock=clock, consents=consents, science=science,
                    name="whatif-baseline")
    try:
        base_proj = C.projection(base.store, base.rt.read, scope_id)
        parity = C.diff(actual, base_proj)
        report = {"rule": RULE, "label": LABEL, "scope_id": scope_id, "operation": {"kind": op.kind, "params": op.params},
                  "actual_records": len(recs), "baseline_rejected": base.rejected(),
                  "parity": {"identical": parity["identical"], "by_label": parity["by_label"]}}
        if not parity["identical"] or base.rejected():
            report.update(status="parity_failed", differences=parity)
            return _finish(report, before, store, journal, gateway, registry)
        if op.kind == "baseline":
            report.update(status="reported", result_kind="baseline", comparison=C.diff(base_proj, base_proj))
            return _finish(report, before, store, journal, gateway, registry)
        if op.kind == "horizon_replay":
            seq = int(op.params["seq"])
            cut = [(s, t, r) for s, t, r in recs if s <= seq]
            timed, changes, kind = [(t, r) for _, t, r in cut], {"horizon_seq": seq}, "reconstructed_replay"
            basis = {}
        else:
            try:
                new_list, changes = B.apply(op, [r for _, _, r in recs], _channel_modality(recs))
            except B.WhatIfRefused as e:
                report.update(status="refused", reason=e.code)
                return _finish(report, before, store, journal, gateway, registry)
            kept = {id(r) for r in new_list}
            added = [r for r in new_list if id(r) not in {id(x) for _, _, x in recs}]
            sub = {B._key(r): r for r in new_list}
            timed = _timed([(s, t, sub.get(B._key(r), r)) for s, t, r in recs if id(r) in kept
                            or B._key(r) in {tuple(k) for k in changes["substituted"]}],
                           added, op.params.get("after_seq"))
            basis = {B._key(r): "hypothetical" for r in added}
            basis.update({tuple(k): "hypothetical_substitution" for k in changes["substituted"]})
            kind = "counterfactual"
        hyp = B.Branch(timed, basis, gateway_clock=clock, consents=consents, science=science, name="whatif-branch")
        try:
            report.update(result_kind=kind, changes=changes,
                          hypothetical_records=[o for o in hyp.outcomes if o["whatif_basis"] != "actual"],
                          # A duplicate is neither a rejection nor an effect: the branch already
                          # held that record, so the requested addition changed nothing.
                          hypothetical_duplicates=[o for o in hyp.outcomes if o["whatif_basis"] != "actual"
                                                   and o["outcome"] == "duplicate"],
                          branch_rejected=hyp.rejected())
            if hyp.rejected():
                # A record the branch's own ingestor refused is not in the branch, so the branch
                # would not be the operation the requester asked for (a rejected substitution
                # silently becomes a removal). No comparison is reported.
                # Partial execution is never reported: one refused record refuses the whole report.
                # The reason names whose record it was (hypothetical or actual), the outcome
                # (rejected or quarantined) and the ingestor's code; `branch_rejected` lists them all.
                bad = hyp.rejected()[0]
                report.update(status="refused", reason=f"branch_record_not_accepted:{bad['whatif_basis']}:"
                                                       f"{bad['outcome']}:{bad['reason']}",
                              refused_records=len(hyp.rejected()))
            else:
                hyp_proj = C.projection(hyp.store, hyp.rt.read, scope_id)
                report.update(status="reported", comparison=C.diff(base_proj, hyp_proj))
        finally:
            hyp.close()
        return _finish(report, before, store, journal, gateway, registry)
    finally:
        base.close()


def _finish(report, before, store, journal, gateway, registry) -> dict:
    after = fingerprint(store, journal, gateway, registry)
    report["isolation"] = {k: before[k] == after[k] for k in before}
    if not all(report["isolation"].values()):
        report["status"] = "isolation_violated"
    return report
