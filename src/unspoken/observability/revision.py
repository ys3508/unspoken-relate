"""Revision of observability assessments from the durable change queue.

A change names one new fact. The assessments it can affect are found two ways:
- by dependency: assessments with a `DEPENDS_ON` path to the fact, or to the version a
  correction replaces (the store has already marked those stale);
- by scoped watch: the latest version of every assessment of the same household whose window
  overlaps the fact's interval, for the property of the fact's channel and, where the channel's
  placement is known, the same space. This is how a fact with no existing edge (a newly
  reported outage, a late detection) reaches the assessments it concerns.

Only those are recomputed, at a cut-off equal to the later of their own cut-off and the time
the new fact became known. A recomputation that changes nothing writes nothing. The new
versions and the completion of the change are one store transaction; a failure gives the
change back to the queue and marks the affected assessments stale, so their stored answer is
never served as current.
"""
from __future__ import annotations

import datetime as _dt

from ..contracts.jsonio import canon_value
from ..governance.gateway import Grant
from ..store.base import Store
from ..store.ops import Batch
from . import logic as L
from .engine import Engine, WindowRequest

U = "_utc"
_TICK = _dt.timedelta(microseconds=1)
_FAR = _dt.datetime.max.replace(tzinfo=_dt.timezone.utc)
_INTERVAL = {"Observation": ("event_start", "event_end"), "CoverageWindow": ("event_start", "event_end"),
             "DeviceStatus": ("event_start", "event_end"), "Placement": ("valid_from", "valid_to"),
             "ContextFact": ("valid_from", "valid_from")}


class Reviser:
    def __init__(self, store: Store, engine: Engine, read_grant: Grant, write_grant: Grant, *,
                 worker: str = "obs-reviser") -> None:
        self.store, self.engine, self._r, self._w, self.worker = store, engine, read_grant, write_grant, worker
        self.log: list[dict] = []

    # ------------------------------------------------------------------ matching
    def affected(self, subject_id: str) -> list[dict]:
        """Latest versions of the assessments this fact can change. Deterministic order."""
        node = self.store.get(self._r, [subject_id], scope_ids=None).get(subject_id)
        if node is None or node["label"] not in _INTERVAL:
            return []
        roots = [subject_id]
        if node.get("version", 1) > 1:
            roots.append(f"{node['logical_id']}@{node['version'] - 1}")
        direct = set(self.store.dependents(roots))
        channel = None
        if node.get("channel_id"):
            channel = self.store.get(self._r, [node["channel_id"]], scope_ids=None)[node["channel_id"]]
        scope = node.get("scope_id") or (channel or {}).get("scope_id")
        if scope is None:
            return []
        a0, a1 = (node.get(b + U) for b in _INTERVAL[node["label"]])
        if a0 is None:
            return []
        spaces = None
        if channel is not None and node["label"] != "Placement":   # a placement can move a channel between spaces
            spaces = self._spaces(channel["id"], scope, a0, a1)
        rows = self.store.select(self._r, "ObservationAssessment", [("scope_id", "=", scope)], scope_ids=[scope])
        latest: dict[str, dict] = {}
        for r in rows:
            if r["logical_id"] not in latest or r["version"] > latest[r["logical_id"]]["version"]:
                latest[r["logical_id"]] = r
        hit = []
        for r in latest.values():
            if r["id"] in direct or any(d.startswith(r["logical_id"] + "@") for d in direct):
                hit.append(r)
                continue
            if not L._overlap(a0, a1, r["event_start" + U], r["event_end" + U]):
                continue
            if channel is not None and channel["detectable_property"] != r["property"]:
                continue
            if spaces is not None and r["spatial_scope"] not in spaces:
                continue
            hit.append(r)
        return sorted(hit, key=lambda r: r["logical_id"])

    def _spaces(self, channel_id: str, scope: str, a0, a1) -> set[str] | None:
        """Spaces the channel was placed in during [a0, a1), as known now; None when part of the
        interval has no known placement (then every space must be considered)."""
        rows = self.store.select(self._r, "Placement", [("channel_id", "=", channel_id)], scope_ids=[scope])
        latest: dict[str, dict] = {}
        for r in rows:
            if r["logical_id"] not in latest or r["version"] > latest[r["logical_id"]]["version"]:
                latest[r["logical_id"]] = r
        lo, hi = a0, (a1 if a1 is not None and a1 > a0 else a0 + _TICK)
        hits = sorted((p for p in latest.values() if L._overlap(p["valid_from" + U], p.get("valid_to" + U), lo, hi)),
                      key=lambda p: p["valid_from" + U])
        reach = lo
        for p in hits:
            if p["valid_from" + U] > reach:
                return None
            reach = max(reach, p.get("valid_to" + U) or _FAR)
        if reach < hi:
            return None
        return {p["spatial_scope"] for p in hits}

    # ------------------------------------------------------------------ the worker
    def run(self, limit: int = 100) -> int:
        """Process up to `limit` pending changes. Returns how many were handled."""
        n = 0
        while n < limit:
            claimed = self.store.queue_claim(self._w, self.worker, 1)
            if not claimed:
                break
            self.handle(claimed[0])
            n += 1
        return n

    def handle(self, change: dict) -> None:
        cid, subject = change["id"], change["subject_id"]
        if not any(c["id"] == cid for c in self.store.queue(self._r, "in_flight")):
            # Delivered again after it was completed (or never claimed): nothing to do, and
            # nothing may be written twice.
            self.log.append({"change": cid, "subject": subject, "skipped": "not_in_flight"})
            return
        targets: list[dict] = []
        try:
            targets = self.affected(subject)
            node = self.store.get(self._r, [subject], scope_ids=None).get(subject) or {}
            known = node.get("available_at" + U)
            nodes, edges, written = [], [], []
            for t in targets:
                cutoff = max(t["cutoff" + U], known) if known is not None else t["cutoff" + U]
                req = WindowRequest.of(t).at(canon_value(cutoff))
                a = self.engine.evaluate(req, self._r)
                batch, props = self.engine.batch_for(a, trigger=f"change:{change['kind']}:{subject}")
                if batch is not None:
                    nodes += batch.nodes
                    edges += batch.edges
                    written.append(props["id"])
            if nodes:
                self.store.apply(self._w, Batch(seq=0, nodes=tuple(nodes), edges=tuple(edges)), done_change=cid)
            else:
                self.store.queue_complete(self._w, cid)
            self.log.append({"change": cid, "subject": subject, "affected": [t["id"] for t in targets],
                             "written": written})
        except Exception as e:                           # noqa: BLE001 - every failure must surface as stale
            status = self.store.queue_fail(self._w, cid, type(e).__name__)
            if targets:
                self.store.mark_stale_ids(self._w, [t["id"] for t in targets], f"revision_failed:{cid}")
            self.log.append({"change": cid, "subject": subject, "failed": type(e).__name__, "queue": status,
                             "stale": [t["id"] for t in targets]})

