"""Revision of observability assessments from the durable change queue.

A change names one new fact. The assessments it can affect are found by `watch.Match`:
- by dependency: assessments with a `DEPENDS_ON` path to the fact, or to the version a
  correction replaces (the store has already marked those stale);
- by scoped watch: the latest version of every assessment of the same household whose window
  overlaps the fact's interval, for the property of the fact's channel and, where the channel's
  placement is known, the same space.

Only those are recomputed, at a cut-off equal to the later of their own cut-off and the time
the new fact became known, and reading only what the system had recorded when the change
arrived (`known_by`). The result therefore depends on the journal alone, not on when the
worker happens to run: a store rebuilt from the journal and drained by this worker reaches
the same versions (closure A1). A recomputation that changes nothing writes nothing. The new
versions and the completion of the change are one store transaction; a failure gives the
change back to the queue and marks the affected assessments stale.

A change whose subject is a durable request (`MonitorRequest`) creates the request's first
answer, or, for a retirement, stops it being kept current. Assessments of a retired request
keep their versions but are no longer revised.
"""
from __future__ import annotations

from ..contracts.jsonio import canon_value
from ..governance.gateway import Grant
from ..store.base import Store
from ..store.ops import Batch
from .engine import Engine, WindowRequest
from .watch import Match, change_seq, latest

U = "_utc"



class HandlerUnavailable(LookupError):
    """No extension in this worker handles the change. Retryable once a worker with the handler
    runs: the change is parked (never completed) and can be requeued by an authorised operator
    (`observability.recovery`)."""

class Reviser:
    def __init__(self, store: Store, engine: Engine, read_grant: Grant, write_grant: Grant, *,
                 worker: str = "obs-reviser", extensions: tuple | list = ()) -> None:
        """`extensions` revise further derived state (temporal memory) in the same transaction
        that completes the change: each has `owns(assessment, requests)`, `revise(change,
        match)` and `request(change, node)` (see `memory.revision.MemoryHandler`). An extension that
        rests on what the others produce (care decisions) also has `after(change, scope, nodes)`:
        it is called last, with the versions written so far in this pass, so a decision and the
        inputs it was revised from commit in one transaction."""
        self.store, self.engine, self._r, self._w, self.worker = store, engine, read_grant, write_grant, worker
        self.extensions = list(extensions)
        self.log: list[dict] = []

    # ------------------------------------------------------------------ matching
    def _retired(self, scope: str, known_by) -> set[str]:
        where = [("scope_id", "=", scope)] + ([("recorded_at_utc", "<=", known_by)] if known_by else [])
        rows = latest(self.store.select(self._r, "MonitorRequest", where, scope_ids=[scope]))
        return {r["logical_id"] for r in rows if r["state"] == "retired"}

    def affected(self, subject_id: str, match: Match | None = None) -> list[dict]:
        """Latest versions of the assessments this fact can change. Deterministic order."""
        m = match or Match(self.store, self._r, subject_id)
        if m.scope is None:
            return []
        rows = latest(self.store.select(self._r, "ObservationAssessment", [("scope_id", "=", m.scope)],
                                        scope_ids=[m.scope]))
        retired = self._retired(m.scope, m.known_by)
        owned = self._owned(m.scope, m.known_by, rows)
        return [r for r in rows if m.hits(r) and (r.get("request_id") or "").split("@")[0] not in retired
                and r["logical_id"] not in owned]

    def _owned(self, scope: str, known_by, rows: list[dict]) -> set[str]:
        """Assessments an extension revises itself (with the memory object resting on them)."""
        if not self.extensions:
            return set()
        where = [("scope_id", "=", scope)] + ([("recorded_at_utc", "<=", known_by)] if known_by else [])
        reqs = {r["logical_id"]: r for r in latest(self.store.select(self._r, "MonitorRequest", where,
                                                                      scope_ids=[scope]))}
        return {r["logical_id"] for r in rows for x in self.extensions if x.owns(r, reqs)}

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
        if change["kind"] == "request":
            return self._request(change)
        targets: list[dict] = []
        try:
            m = Match(self.store, self._r, subject)
            targets = self.affected(subject, m)
            known = m.node.get("available_at" + U)
            nodes, edges, written = [], [], []
            for t in targets:
                cutoff = max(t["cutoff" + U], known) if known is not None else t["cutoff" + U]
                kb = max(x for x in (t.get("known_by_utc"), m.known_by) if x is not None) \
                    if (t.get("known_by_utc") or m.known_by) else None
                seq = max(x for x in (t.get("knowledge_seq"), change_seq(cid)) if x is not None) \
                    if (t.get("knowledge_seq") is not None or change_seq(cid) is not None) else None
                req = WindowRequest.of(t).at(canon_value(cutoff), kb, seq)
                a = self.engine.evaluate(req, self._r)
                batch, props = self.engine.batch_for(a, trigger=f"change:{change['kind']}:{subject}")
                if batch is not None:
                    nodes += batch.nodes
                    edges += batch.edges
                    written.append(props["id"])
            extra = {}
            for x in self.extensions:
                n, e, acc = x.revise(change, m)
                nodes += n
                edges += e
                extra.update(acc)
                written += [op.id for op in n]
            n, e, acc = self._after(change, m.scope, nodes)
            nodes += n
            edges += e
            extra.update(acc)
            written += [op.id for op in n]
            if nodes:
                self.store.apply(self._w, Batch(seq=0, nodes=tuple(nodes), edges=tuple(edges)), done_change=cid)
            else:
                self.store.queue_complete(self._w, cid)
            self.log.append({"change": cid, "subject": subject, "affected": [t["id"] for t in targets],
                             "written": written, **({"memory": extra} if extra else {})})
        except Exception as e:                           # noqa: BLE001 - every failure must surface as stale
            status = self.store.queue_fail(self._w, cid, type(e).__name__)
            if targets:
                self.store.mark_stale_ids(self._w, [t["id"] for t in targets], f"revision_failed:{cid}")
            self.log.append({"change": cid, "subject": subject, "failed": type(e).__name__, "queue": status,
                             "stale": [t["id"] for t in targets]})

    def _after(self, change: dict, scope: str | None, nodes: list) -> tuple[list, list, dict]:
        out_n, out_e, acc = [], [], {}
        if scope is None:
            return out_n, out_e, acc
        for x in self.extensions:
            if hasattr(x, "after"):
                n, e, a = x.after(change, scope, list(nodes) + out_n)
                out_n += n
                out_e += e
                acc.update(a)
        return out_n, out_e, acc

    def _request(self, change: dict) -> None:
        from .requests import window_request
        cid, subject = change["id"], change["subject_id"]
        try:
            node = self.store.get(self._r, [subject], scope_ids=None).get(subject)
            for x in self.extensions:
                got = x.request(change, node) if node is not None else None
                if got is not None:
                    n, e, acc = got
                    n2, e2, acc2 = self._after(change, node.get("scope_id"), n)
                    n, e, acc = n + n2, e + e2, {**acc, **acc2}
                    if n:
                        self.store.apply(self._w, Batch(seq=0, nodes=tuple(n), edges=tuple(e)), done_change=cid)
                    else:
                        self.store.queue_complete(self._w, cid)
                    self.log.append({"change": cid, "subject": subject, **acc})
                    return
            if node is not None and node["label"] == "ConsentGrant":
                # A grant derives nothing by itself: it is read when an act is judged.
                self.store.queue_complete(self._w, cid)
                self.log.append({"change": cid, "subject": subject, "request": "grant_recorded"})
                return
            if node is not None and node.get("request_kind") != "observation_assessment":
                # A memory or care request, a care event or a placement verification that no
                # extension took: its handler is missing. It must not be completed (that would
                # lose it for good); it fails, stays open in the queue, and keeps what it can
                # change withheld until a worker with the handler processes it (Gate 2, G2-C15).
                raise HandlerUnavailable(f"no handler for {node['label']}")
            if node is None or node["state"] != "active" or node["version"] != 1:
                # Retired (or erased since): nothing new to compute; its answers stop being revised.
                self.store.queue_complete(self._w, cid)
                self.log.append({"change": cid, "subject": subject, "request": "retired" if node else "gone"})
                return
            req = window_request(node, knowledge_seq=change_seq(cid))
            a = self.engine.evaluate(req, self._r)
            batch, props = self.engine.batch_for(a, trigger=f"change:request:{subject}", request_id=subject)
            n = list(batch.nodes) if batch is not None else []
            e = list(batch.edges) if batch is not None else []
            n2, e2, acc2 = self._after(change, node.get("scope_id"), n)
            if n or n2:
                self.store.apply(self._w, Batch(seq=0, nodes=tuple(n + n2), edges=tuple(e + e2)), done_change=cid)
            else:
                self.store.queue_complete(self._w, cid)
            self.log.append({"change": cid, "subject": subject, "request": "answered",
                             "written": [props["id"]] if batch is not None else [], **acc2})
        except Exception as e:                           # noqa: BLE001
            status = self.store.queue_fail(self._w, cid, type(e).__name__)
            self.log.append({"change": cid, "subject": subject, "failed": type(e).__name__, "queue": status})
