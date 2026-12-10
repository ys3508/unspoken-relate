"""Controlled recovery of parked revision work (Gate 2 owner direction, 2026-12-10).

A change is parked (`failed`) after MAX_ATTEMPTS failures. Parked work stays visible and keeps
what it can change withheld (fail-closed reads). It is never requeued blindly on restart: an
operator requeues one change at a time, and only when

- the failure is retryable: a missing handler (`HandlerUnavailable`, e.g. a worker started
  without the care extension) or a temporary execution failure. An invalid input, a contract or
  schema violation, or an authorisation failure is not retried: requeueing would only repeat it;
- the operator holds the synthetic grant operation `requeue_change` for the change's household,
  effective and known now (`care.authority.authorise`; synthetic, not authentication);
- the change is still parked. Requeueing a change that is pending, in flight or done changes
  nothing (idempotent).

The change keeps its id, kind, subject and journal position; only its status and attempt count
are reset. Every attempt, granted or refused, is appended to the change's `requeue_log` with the
operator, reason, time, the error being retried and the outcome. The log lives with the queue row
in the store (operational state, not a journal record): a journal rebuild recomputes everything
and has no parked work to recover.
"""
from __future__ import annotations

import datetime as dt

from ..governance.gateway import AccessDenied, Grant
from ..store.base import Store

# error code (the exception class name stored by the worker) -> retry class
RETRYABLE = {"HandlerUnavailable": "handler_unavailable", "TimeoutError": "temporary_failure",
             "ConnectionError": "temporary_failure", "BrokenPipeError": "temporary_failure",
             "InterruptedError": "temporary_failure"}


def retry_class(code: str | None) -> str:
    """handler_unavailable | temporary_failure | not_retryable."""
    return RETRYABLE.get(code or "", "not_retryable")


def parked(store: Store, grant: Grant) -> list[dict]:
    """Parked changes with their retry class."""
    return [{**c, "retry_class": retry_class(c.get("last_error"))} for c in store.queue(grant, "failed")]


def requeue(store: Store, read_grant: Grant, write_grant: Grant, change_id: str, *, operator_id: str,
            reason: str, now: dt.datetime) -> dict:
    """Requeue one parked change. Returns {"requeued": bool, "reason": code}."""
    from ..care import authority as A
    row = next((c for c in store.queue(read_grant) if c["id"] == change_id), None)
    if row is None:
        return {"requeued": False, "reason": "unknown_change"}
    if row["status"] != "failed":
        return {"requeued": False, "reason": "not_parked:" + row["status"]}      # idempotent: nothing to do
    entry = {"operator_id": operator_id, "reason": reason, "at": now.isoformat(), "error": row.get("last_error"),
             "attempts_before": row.get("attempts")}

    def refuse(code: str) -> dict:
        store.queue_note(write_grant, change_id, {**entry, "outcome": "refused:" + code})
        return {"requeued": False, "reason": code}

    cls = retry_class(row.get("last_error"))
    if cls == "not_retryable":
        return refuse("not_retryable:" + str(row.get("last_error")))
    if not reason:
        return refuse("reason_required")
    try:
        subject = store.get(read_grant, [row["subject_id"]], scope_ids=None).get(row["subject_id"])
    except AccessDenied:
        subject = None
    scope = subject.get("scope_id") if subject else None
    if scope is None:
        return refuse("subject_not_available")
    grants = store.select(read_grant, "ConsentGrant", [], scope_ids=[scope])
    grant, why = A.authorise(grants, actor_id=operator_id, operation="requeue_change", scope_id=scope,
                             at=now, known_at=now)
    if grant is None:
        return refuse("not_authorised:" + why)
    store.queue_requeue(write_grant, change_id, {**entry, "outcome": "requeued:" + cls, "grant_id": grant["id"]})
    return {"requeued": True, "reason": cls}
