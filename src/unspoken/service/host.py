"""One household store, owned by one thread (Phase 8, R36 / R39 / ADR-04 / ADR-05).

Relate connections are thread-affine, so every operation on a store (build, ingest, revision,
read, What-if, privacy operations) runs on the host's own thread, in submission order. Other
threads submit work and wait on a Future. There is never a second writer: one host per store
file, and a persistent store file is locked by its owner process (the journal lock).

A host has its own lifecycle, separate from sessions: an ephemeral host lives as long as its
session lease; a persistent host outlives sessions and reopens from its journal.

Revision (R35 / ADR-03): the durable queue in the store is authoritative and the existing
`Reviser` drains it. After each command the host schedules one drain on its own thread; there
is no second execution path. A bounded wait only observes that drain.
"""
from __future__ import annotations

import datetime as dt
import queue
import shutil
import tempfile
import threading
import time
from concurrent.futures import Future
from pathlib import Path
from typing import Any, Callable

from ..contracts import ids
from ..governance.gateway import Actor as GwActor
from ..governance.gateway import ConsentGrant, Gateway, Resource
from ..journal.journal import Journal
from ..store.base import Store
from ..store.ingest import catch_up
from ..whatif.runtime import ALL_KINDS, ONLINE_KINDS, Runtime
from .bundle import Actor, Bundle

MODE = "SYNTHETIC_LAB"
QUEUE_STATES = ("pending", "in_flight", "done", "failed")


class StepClock:
    """The synthetic lab journal clock: one second per journal entry after the bundle's start, so
    a rebuilt or reopened store stamps the same times (the test harness's JournalClock)."""

    def __init__(self, start: dt.datetime, n: int) -> None:
        self.start, self.n = start, n

    def __call__(self) -> dt.datetime:
        self.n += 1
        return self.start + dt.timedelta(seconds=self.n)


class HostClosed(RuntimeError):
    pass


class StoreHost:
    def __init__(self, bundle: Bundle, *, name: str, directory: Path | None = None, provenance=None,
                 build_timeout: float = 300.0, drain_on_open: bool = True, scenario: str | None = None) -> None:
        """`directory`: persistent mode (file Relate + journal there, reopened if present).
        None: ephemeral (in-memory Relate, journal in a private temporary directory).
        `drain_on_open=False` leaves recovered work queued (for inspection and recovery drills);
        the service always drains."""
        self.bundle, self.name = bundle, name
        self.scenario = bundle.scenario(scenario)["key"]     # the household journal this host is built from
        self.drain_on_open = drain_on_open
        self.persistent = directory is not None
        self.dir = Path(directory) if directory else Path(tempfile.mkdtemp(prefix="unspoken-session-"))
        self._q: queue.Queue = queue.Queue()
        self._closed = False
        self._provenance = provenance
        self.built_at = None
        self.build_seconds = None
        self.last_drain: dict | None = None
        self._thread = threading.Thread(target=self._loop, name=f"store-{name}", daemon=True)
        self._thread.start()
        try:
            self.call(self._build, timeout=build_timeout)
        except BaseException:
            self._closed = True
            self._q.put(None)
            if not self.persistent:
                shutil.rmtree(self.dir, ignore_errors=True)
            raise

    # ---------------------------------------------------------------- owner thread
    def _loop(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                return
            fn, fut = item
            if not fut.set_running_or_notify_cancel():
                continue
            try:
                fut.set_result(fn())
            except BaseException as e:            # delivered to the caller, never swallowed
                fut.set_exception(e)

    def submit(self, fn: Callable[[], Any]) -> Future:
        if self._closed:
            raise HostClosed(self.name)
        fut: Future = Future()
        self._q.put((fn, fut))
        return fut

    def call(self, fn: Callable[[], Any], timeout: float | None = 120.0) -> Any:
        return self.submit(fn).result(timeout=timeout)

    def queue_length(self) -> int:
        return self._q.qsize()

    # ---------------------------------------------------------------- build (runs on the owner thread)
    def _consents(self) -> list[ConsentGrant]:
        """Synthetic consents for the bundle's caregivers and residents, as the test harness adds
        them: in the gateway, for their own scopes and purpose. Not a consent record of a person."""
        since = self.bundle.gateway_time.replace(year=2020)
        return [ConsentGrant(scope, a.purpose, frozenset(ONLINE_KINDS), since, actor_id=a.actor_id)
                for a in self.bundle.actors.values() if a.gateway_role in ("caregiver", "resident")
                for scope in a.scopes]

    def _build(self) -> None:
        t0 = time.perf_counter()
        b = self.bundle
        self.gw = Gateway(clock=lambda: b.gateway_time, consents=self._consents())
        path = self.dir / "household.rl" if self.persistent else None
        jpath = self.dir / "household.journal"
        existing = jpath.exists() and jpath.stat().st_size > 0
        n = len(jpath.read_bytes().splitlines()) if existing else 0
        self.store = Store.open("relate", path, gateway=self.gw, mode=MODE, store_id=self.name)
        self.journal = Journal(jpath, clock=StepClock(b.clock_start, n))
        self.registry = None
        science = None
        reg_paths = b.registry_paths(self.scenario)
        if reg_paths is not None:
            from ..science.store import RegistryStore
            self.registry = RegistryStore.open_release(*reg_paths)
            science = {self.registry.content_hash(): self.registry}
        self.rt = Runtime(self.store, self.journal, self.gw, science=science)
        replayed = 0
        if existing:
            # Crash recovery from the engine's own durable state: entries journalled but not applied
            # are applied (catch_up; the Ingestor also ran it), changes a dead worker held were put
            # back to pending when the store opened (Store.open), and the drain below completes them.
            replayed = self.rt.ingestor.replayed + catch_up(self.store, self.journal,
                                                            self.rt.grant("system_ingest", "write", kinds=ALL_KINDS))
            self.reopened = True
        else:
            out = self.rt.offer(*b.records(self.scenario))
            bad = [(o.outcome, o.reason) for o in out if o.outcome not in ("accepted", "corrected")]
            if bad:
                raise RuntimeError(f"bundle fixture not accepted: {bad[:3]}")
            self.reopened = False
        drained = self.rt.run() if (self.drain_on_open or not self.reopened) else 0
        self.recovery = {"reopened": self.reopened, "journal_entries_replayed": replayed,
                         "in_flight_changes_requeued": self.store.recovered_changes,
                         "changes_drained_on_open": drained if self.reopened else 0}
        from ..product.api import ProductAPI
        self.product = ProductAPI(self.rt, registry=self.registry, registry_release=b.science_release(self.scenario),
                                  provenance=self._provenance)
        self.build_seconds = round(time.perf_counter() - t0, 3)
        self.built_at = time.time()

    # ---------------------------------------------------------------- grants (owner thread)
    def read_grant(self, actor: Actor, scope_id: str, *, labels: bool = False):
        """The gateway grant for one read by one session actor, for one household. Issued here,
        never supplied by a client. The offline scorer's grant covers the label partition only."""
        kinds = frozenset({"label", "registry"}) if labels else frozenset(ONLINE_KINDS)
        res = Resource(self.store.store_id, self.store.mode, self.store.role, record_kinds=kinds,
                       scope_ids=frozenset({scope_id}), purpose=actor.purpose)
        return self.gw.authorise(GwActor(actor.actor_id, actor.gateway_role), "read", res)

    def engine_grant(self, action: str = "read", kinds=ONLINE_KINDS):
        return self.rt.grant("system_engine", action, kinds=kinds)

    # ---------------------------------------------------------------- revision state (owner thread)
    def drain(self, limit: int = 100_000) -> dict:
        t0 = time.perf_counter()
        n = self.rt.run(limit=limit)
        self.last_drain = {"processed": n, "seconds": round(time.perf_counter() - t0, 3), "at": time.time()}
        return self.last_drain

    def revision_of(self, seq: int) -> dict:
        """R35 state of the revision work one accepted journal entry caused, from the engine's own
        state only (journal, store and revision queue; nothing is kept by the service):

          accepted   journalled but not yet applied to the store (for example after a crash between
                     the journal append and the store write; `catch_up` applies it on reopen)
          failed     one of its changes is parked after MAX_ATTEMPTS
          retryable  one of its changes failed and waits for another attempt
          pending    its changes are queued or in flight
          superseded applied, and a later accepted version of the same logical record exists
                     (the engine's correction rule); its own revision work is done
          completed  applied and every change it caused is done (or it caused none)

        Precedence is the order above. Changes are its own queue entries and every follow-on
        (their ids share the entry's prefix)."""
        e = self.journal.entry(seq)
        base = {"journal_seq": seq, "logical_id": e.logical_id, "version": e.version}
        if seq > self.store.applied_seq:
            return {**base, "state": "accepted", "changes": 0, "by_status": {s: 0 for s in QUEUE_STATES},
                    "parked": [], "note": "journalled_not_yet_applied"}
        prefix = f"chg:{seq:010d}:"
        rows = [r for r in self.store.queue(self.engine_grant()) if str(r["id"]).startswith(prefix)]
        counts = {s: sum(1 for r in rows if r["status"] == s) for s in QUEUE_STATES}
        retrying = [r for r in rows if r["status"] in ("pending", "in_flight") and (r.get("attempts") or 0) > 0
                    and r.get("last_error")]
        latest = self.journal.latest(e.logical_id) if e.logical_id else None
        later = latest is not None and e.version is not None and latest[0] > e.version
        note = None
        if counts["failed"]:
            state = "failed"
        elif retrying:
            state = "retryable"
        elif counts["pending"] or counts["in_flight"]:
            state = "pending"
        elif later:
            state, note = "superseded", f"superseded_by_version:{latest[0]}"
        else:
            state = "completed"
            note = None if rows else "no_revision_required"
        out = {**base, "state": state, "changes": len(rows), "by_status": counts,
               "parked": sorted(r["id"] for r in rows if r["status"] == "failed"), "note": note}
        if state in ("completed", "superseded") and e.logical_id and e.version:
            effect = self._request_effect(ids.node_id(e.logical_id, e.version), prefix)
            if effect is not None:
                out["request_effect"] = effect
                if not effect["applied"] and effect["request_version"] is None:
                    out["note"] = "request_not_opened"
        return out

    def _request_effect(self, event_id: str, prefix: str) -> dict | None:
        """What the engine did with one evidence request event (Phase 8 D-03), from the store: the
        EvidenceRequest version that applied or refused it. The engine writes nothing for a refused
        first `request` (there is no request to version), so then `request_version` is None and
        the refusal code is known only from this process's revision log: reported with that source,
        or as not recorded after a restart. Nothing is inferred."""
        g = self.engine_grant()
        ev = self.store.get(g, [event_id], scope_ids=None).get(event_id)
        if ev is None or ev.get("label") != "EvidenceRequestEvent":
            return None
        rows = self.store.select(g, "EvidenceRequest", [("event_id", "=", event_id)], scope_ids=[ev["scope_id"]])
        if rows:
            v = max(rows, key=lambda r: r["version"])
            return {"event": ev.get("event"), "applied": bool(v.get("applied")), "request_version": v["id"],
                    "state": v.get("state"), "refusal": v.get("refusal"), "refusal_source": "store"
                    if v.get("refusal") else None}
        logged = [x.get("refused") for x in getattr(self.rt.reviser, "log", [])
                  if str(x.get("change", "")).startswith(prefix) and x.get("refused")]
        return {"event": ev.get("event"), "applied": False, "request_version": None, "state": None,
                "refusal": logged[-1] if logged else None,
                "refusal_source": "revision_log_this_process" if logged else "not_recorded"}

    def command_effect(self, kind: str, seq: int) -> dict:
        """F4-02/F4-03: what one accepted command actually did in the domain, from the engine's own
        state (owner thread). `status`:

          pending   its revision work has not finished
          failed    its revision work is parked
          applied   the engine applied it (for an evidence request: the request is open; for a
                    baseline approval: the approved baseline exists; for a science adoption: the
                    engine's adoption rule admits it; otherwise: processed with no refusal)
          refused   the engine processed it and refused it; `reason` is the engine's code
          unknown   processed, not applied, and the refusal code is not recorded (after a restart)

        `source` says where the answer comes from: `store` (durable), `engine_rule` (the engine's
        rule over durable records), `revision_log_this_process` (lost on restart) or `not_recorded`."""
        e = self.journal.entry(seq)
        if seq > self.store.applied_seq:
            return {"status": "pending", "reason": "journalled_not_yet_applied", "source": "journal"}
        prefix = f"chg:{seq:010d}:"
        g = self.engine_grant()
        rows = [r for r in self.store.queue(g) if str(r["id"]).startswith(prefix)]
        if any(r["status"] == "failed" for r in rows):
            return {"status": "failed", "reason": "revision_parked", "source": "store"}
        if any(r["status"] in ("pending", "in_flight") for r in rows):
            return {"status": "pending", "reason": None, "source": "store"}
        if not (e.logical_id and e.version):
            return {"status": "applied", "reason": None, "source": "store"}
        nid = ids.node_id(e.logical_id, e.version)
        node = self.store.get(g, [nid], scope_ids=None).get(nid)
        if node is None:
            return {"status": "unknown", "reason": "record_not_found", "source": "store"}
        logged = [x.get("refused") for x in getattr(self.rt.reviser, "log", [])
                  if str(x.get("change", "")).startswith(prefix) and x.get("refused")]
        if kind == "evidence_request_command":
            eff = self._request_effect(nid, prefix)
            if eff is not None:
                if eff["applied"]:
                    return {"status": "applied", "reason": None, "source": "store", "request_version": eff["request_version"]}
                if eff["refusal"]:
                    return {"status": "refused", "reason": eff["refusal"], "source": eff["refusal_source"] or "store"}
                return {"status": "unknown", "reason": None, "source": "not_recorded"}
        if kind == "baseline_approval":
            got = self.store.select(g, "RoutineVersion", [("approval_id", "=", nid)], scope_ids=[node["scope_id"]])
            if got:
                return {"status": "applied", "reason": None, "source": "store", "approved_baseline": got[0]["id"]}
            if logged:
                return {"status": "refused", "reason": logged[-1], "source": "revision_log_this_process"}
            return {"status": "unknown", "reason": None, "source": "not_recorded"}
        if kind == "science_adoption":
            hyp = getattr(self.rt, "hyp", None)
            if hyp is None:
                return {"status": "unknown", "reason": "no_hypothesis_engine", "source": "not_recorded"}
            scope = node["scope_id"]
            grants = [x for x in self.store.select(g, "ConsentGrant", [("scope_id", "=", scope)], scope_ids=[scope])
                      if x["recorded_at_utc"] <= node["recorded_at_utc"]]
            why = hyp.adoption_refusal(node, grants, scope)
            return {"status": "refused", "reason": why, "source": "engine_rule"} if why else \
                {"status": "applied", "reason": None, "source": "engine_rule"}
        if logged:
            return {"status": "refused", "reason": logged[-1], "source": "revision_log_this_process"}
        return {"status": "applied", "reason": None, "source": "store"}

    def queue_metrics(self) -> dict:
        rows = self.store.queue(self.engine_grant())
        return {"by_status": {s: sum(1 for r in rows if r["status"] == s) for s in QUEUE_STATES},
                "applied_seq": self.store.applied_seq, "journal_entries": len(self.journal)}

    # ---------------------------------------------------------------- lifecycle
    def close(self, *, remove: bool | None = None) -> None:
        if self._closed:
            return

        def shut():
            for x in (getattr(self, "registry", None), getattr(self, "store", None)):
                try:
                    x.close() if x is not None else None
                except Exception:                 # closing must not raise past the lease end
                    pass
            try:
                self.journal.close()
            except Exception:
                pass
        try:
            self.call(shut, timeout=60)
        finally:
            self._closed = True
            self._q.put(None)
            self._thread.join(timeout=60)
            if remove if remove is not None else not self.persistent:
                shutil.rmtree(self.dir, ignore_errors=True)
