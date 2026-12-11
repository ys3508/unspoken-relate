"""Durable monitoring requests (Phase 2 closure A1).

Two kinds of question are kept apart:

- a **one-off historical query** (`Engine.evaluate`, `Engine.stored(..., as_of=...)`) reads and
  writes nothing durable; it leaves no obligation behind;
- a **monitoring request** is an ingest record (`entity_type = "request"`), journalled like any
  fact. It names the subject scope, property, space, predicate, window, the knowledge cut-off of
  its first answer and the rule version. Registering it (`available_at` = activation) queues a
  `request` change; the revision worker answers it and then keeps the answer current as new
  facts arrive. Retiring it is a correction with `state = "retired"`; its answers keep their
  versions and are no longer revised.

Because the request and every fact are in the journal, and every computation reads only what
had been recorded when its change arrived, a store rebuilt from the journal and drained by the
worker reconstructs the same answers and the same obligations, with no caller repeating its
questions. What an erasure removed from the journal (the request included, if it concerned the
erased subject) is not replayed, so it is not restored.

The evaluation schedule is not stored separately: it is the journal order of the request and
of the changes that match it, which is what makes it reproducible.
"""
from __future__ import annotations

from typing import Any

from ..contracts.jsonio import canon_value
from ..governance.gateway import Grant
from ..store.base import Store
from .engine import WindowRequest
from .watch import latest

U = "_utc"


def record(*, dataset_id: str, release: str, origin: str, key: str, household: str, property: str,
           spatial_scope: str, window: tuple[str, str], first_cutoff: str, registered_at: str,
           predicate: str = "detected_in_scope", combine: str = "union", rule_version: str = "obs/0.1",
           availability_basis: str = "fixture") -> dict:
    """The ingest record that registers a monitoring request."""
    return {"contract": "unspoken.ingest/1", "origin": origin, "dataset_id": dataset_id, "release": release,
            "entity_type": "request", "source_key": key, "subject_scope": {"kind": "household", "key": household},
            "request_kind": "observation_assessment", "state": "active", "rule_version": rule_version,
            "property": property, "spatial_scope": spatial_scope, "predicate": predicate, "combine": combine,
            "window_start": window[0], "window_end": window[1], "first_cutoff": first_cutoff,
            "available_at": registered_at, "availability_basis": availability_basis}


def retirement(registration: dict, *, retired_at: str, reason: str = "no longer needed") -> dict:
    """The correction that retires a request: same question, `state = retired`."""
    return {**registration, "state": "retired", "available_at": retired_at, "reason": reason,
            "supersedes_version": 1}


def window_request(node: dict, knowledge_seq: int | None = None) -> WindowRequest:
    """The question a stored request asks, pinned to what had been recorded when it was registered."""
    return WindowRequest(node["scope_id"], node["property"], node["spatial_scope"],
                         canon_value(node["window_start" + U]), canon_value(node["window_end" + U]),
                         canon_value(node["first_cutoff" + U]), node["predicate"], node["combine"],
                         node["rule_version"], canon_value(node["recorded_at_utc"]), knowledge_seq)


def requests(store: Store, grant: Grant, scope_id: str, *, state: str | None = None) -> list[dict]:
    """The latest version of each request of a household, read with the caller's grant."""
    rows = latest(store.select(grant, "MonitorRequest", [("scope_id", "=", scope_id)], scope_ids=[scope_id]))
    out = []
    for r in rows:
        if r.get("request_kind", "observation_assessment") != "observation_assessment":
            continue                       # memory and care requests are read by their own engines
        if state is None or r["state"] == state:
            q = window_request(r)
            out.append({"id": r["id"], "logical_id": r["logical_id"], "scope_id": r["scope_id"], "state": r["state"],
                        "request_key": q.key,
                        "property": r["property"], "spatial_scope": r["spatial_scope"], "predicate": r["predicate"],
                        "window": [q.start, q.end], "first_cutoff": q.cutoff, "rule_version": r["rule_version"],
                        "registered_at": canon_value(r["available_at" + U])})
    return out


def answers(store: Store, grant: Grant, request: dict[str, Any]) -> list[dict]:
    """Every stored version answering a request, oldest first."""
    rows = store.select(grant, "ObservationAssessment", [("request_key", "=", request["request_key"])],
                        scope_ids=[request["scope_id"]])
    return sorted(rows, key=lambda r: r["version"])
