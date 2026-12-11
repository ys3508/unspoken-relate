"""The Store: the one object through which a store is read or written.

A Store owns a backend (Relate or SQLite), holds an exclusive lock for its lifetime, checks a
gateway grant on every call and passes every write through the write layer. Backends are
dumb: they persist and fetch what they are given and hold no rules.

Roles. The Relate store is the authoritative product store. The SQLite store is an
engineering control: it is built only by replaying the journal of an authoritative store and
never accepts ingest, so there is one source of truth and a second engine to compare it with.
"""
from __future__ import annotations

import json

import fcntl
import os
from pathlib import Path
from typing import Any, Iterable

from .. import SCHEMA_VERSION
from ..contracts import enums as E
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import AccessDenied, Gateway, Grant
from ..governance.modes import require_enabled
from . import schema as S
from .ops import Batch
from .writer import SchemaViolation, check_value, validate_batch

MAX_ATTEMPTS = 3
ROLE_OF_KIND = {"relate": "authoritative", "sqlite": "engineering_control"}
WHERE_OPS = ("=", "<=", "<", ">=", ">", "in")
# Labels whose nodes describe no data subject: they may be returned to a reader limited to named subjects.
NON_SUBJECT_LABELS = ("DatasetRelease", "SourceRecord", "Tombstone", "LabelProcess")


class StoreError(RuntimeError):
    pass


class Store:
    def __init__(self, backend, gateway: Gateway, *, store_id: str, mode: str, lock_fh=None, path=None) -> None:
        self._b, self._gw, self._lock_fh, self._path = backend, gateway, lock_fh, path
        self.store_id, self.mode, self.kind = store_id, mode, backend.kind
        self.role = ROLE_OF_KIND[backend.kind]
        self.recovered_changes = 0

    # ------------------------------------------------------------------ opening
    @classmethod
    def open(cls, kind: str, path: str | Path | None, *, gateway: Gateway, mode: str, store_id: str) -> "Store":
        """`path=None` gives an in-memory store. A file store is locked for one owner."""
        require_enabled(mode)
        if mode == "WHAT_IF" and (path is not None or kind != "relate"):
            # A What-if branch never persists: it is rebuilt from the journal and discarded.
            raise StoreError("a WHAT_IF store is in-memory Relate only")
        if kind not in ROLE_OF_KIND:
            raise StoreError(f"unknown store kind {kind!r}")
        lock_fh = None
        if path is not None:
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            lock_fh = open(path.with_name(path.name + ".lock"), "a+b")
            try:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                lock_fh.close()
                raise StoreError("store is owned by another process or connection") from None
        try:
            if kind == "relate":
                from .relate_store import RelateBackend as B
            else:
                from .sql_store import SqliteBackend as B
            backend = B(path)
            want = {"schema": S.SCHEMA_ID, "schema_version": SCHEMA_VERSION, "mode": mode, "store_id": store_id,
                    "role": ROLE_OF_KIND[kind]}
            have = backend.setup(want)
            for k, v in want.items():
                if have.get(k) != v:
                    backend.close()
                    raise StoreError(f"store was created with {k}={have.get(k)!r}, not {v!r}")
        except BaseException:
            if lock_fh:
                lock_fh.close()
            raise
        store = cls(backend, gateway, store_id=store_id, mode=mode, lock_fh=lock_fh, path=path)
        for mark in backend.privacy_marks():
            gateway.load_withdrawn(mark["scope_id"], mark["at_utc"])
        store.recovered_changes = backend.requeue_in_flight()      # a worker died holding these
        return store

    def close(self) -> None:
        self._b.close()
        if self._lock_fh and not self._lock_fh.closed:
            fcntl.flock(self._lock_fh.fileno(), fcntl.LOCK_UN)
            self._lock_fh.close()

    def checkpoint(self) -> None:
        self._b.checkpoint()

    def compact(self) -> bool:
        """Rewrite the store into a fresh file that holds only what the store now says.

        Deleting a node does not remove its bytes from a Relate file: after a delete, a
        checkpoint and a reopen, the deleted values were still readable in the file (measured
        on the development fixture), and the Python client offers no compaction. So an erasure
        ends here: every remaining node, edge, queue row and mark is copied into a new file,
        which then replaces the old one. Returns False for an in-memory store.
        """
        if self._path is None:
            return False
        old, before = self._b, self._dump(True, hide_withdrawn=False)
        # Relate decides between a single-file and a directory store by the suffix; keep it.
        tmp = self._path.with_name(self._path.stem + ".compact" + self._path.suffix)
        if tmp.exists():
            tmp.unlink()
        meta = old.meta()
        new = type(old)(tmp)
        try:
            new.setup({k: meta[k] for k in ("schema", "schema_version", "mode", "store_id", "role")})
            nodes, stale = [], []
            for n in old.all_nodes():
                props = {k: v for k, v in n.items() if k not in ("label", "labels") + S.OPERATIONAL_PROPS}
                nodes.append((tuple(n["labels"]) if self.kind == "relate" else S.labels_of(n["label"]), props))
                if n.get("stale"):
                    stale.append((n["id"], n.get("stale_reason")))
            for i in range(0, len(nodes), 5000):
                new.write(nodes=nodes[i:i + 5000])
            edges = old.all_edges()
            for i in range(0, len(edges), 5000):
                new.write(edges=edges[i:i + 5000])
            extra = {k: v for k, v in meta.items() if k not in ("id", "schema", "schema_version", "mode", "store_id", "role")}
            new.write(changes=old.changes(), stale=stale, marks=old.privacy_marks(), meta_set=extra)
            new.checkpoint()
            new.close()
        except BaseException:
            new.close()
            raise
        old.close()
        os.replace(tmp, self._path)
        self._b = type(old)(self._path)
        self._b.setup({})
        if self._dump(True, hide_withdrawn=False) != before:
            raise StoreError("compaction changed the store's content")
        return True

    # ------------------------------------------------------------------ authorisation
    def _auth(self, grant: Grant, action: str, kinds: Iterable[str] = (), scopes: Iterable[str] | None = None) -> None:
        self._gw.verify(grant, action, store_id=self.store_id, mode=self.mode, record_kinds=frozenset(kinds),
                        scope_ids=None if scopes is None else frozenset(scopes))

    # ------------------------------------------------------------------ writing
    @property
    def applied_seq(self) -> int:
        return int(self._b.meta().get("applied_seq", 0))

    def _validate(self, batch: Batch) -> None:
        validate_batch(batch, mode=self.mode, node_info=self._b.get_nodes, out_edges=self._b.out_edges)
        self._check_subjects(batch)

    def _check_subjects(self, batch: Batch) -> None:
        """No relationship joins the records of two data subjects (households). Writer validation
        keeps edges inside one namespace (release); this keeps them inside one subject, so another
        household's records can never appear in a household's lineage, not even as a count.
        Records that name no subject (NON_SUBJECT_LABELS, registry rows) may be shared. An edge to a
        subject node itself (a Scope: household, resident, platform) is structure, not data, and is
        governed by the scope rules, not here. (Gate 3, G3-08.)"""
        if not batch.edges:
            return
        rows = {n.id: {**n.props, "id": n.id, "label": n.label} for n in batch.nodes}
        ends = sorted({x for e in batch.edges for x in (e.src, e.dst)} - set(rows))
        rows.update(self._b.get_nodes(ends))
        chans = sorted({r["channel_id"] for r in rows.values() if not r.get("scope_id") and r.get("channel_id")}
                       - set(rows))
        known = {**rows, **self._b.get_nodes(chans)}

        def owner(i: str) -> str | None:
            r = known.get(i)
            if r is None:
                return None
            if r.get("scope_id"):
                return r["scope_id"]
            if r["label"] in S.LABELS and "Scope" in S.LABELS[r["label"]].supers:
                return None                                    # a subject node: structure, not data
            ch = known.get(r.get("channel_id")) if r.get("channel_id") else None
            return ch.get("scope_id") if ch else None
        for e in batch.edges:
            a, b = owner(e.src), owner(e.dst)
            if a and b and a != b:
                raise SchemaViolation("cross_subject_edge", f"{e.type} would join two data subjects")

    def check(self, grant: Grant, batch: Batch) -> None:
        """Validate without writing. Raises SchemaViolation or AccessDenied."""
        self._auth_batch(grant, batch)
        self._validate(batch)

    def _auth_batch(self, grant: Grant, batch: Batch, *, replay: bool = False) -> None:
        kinds = {S.record_kind(n.label) for n in batch.nodes if n.label in S.LABELS}
        scopes = {n.props["scope_id"] for n in batch.nodes if n.props.get("scope_id")}
        scopes |= {n.id for n in batch.nodes if n.label in S.LABELS and "Scope" in S.LABELS[n.label].supers}
        # A replay re-materialises entries the journal already admitted, so it is not checked
        # per subject: a later withdrawal must not make the existing history unrebuildable.
        self._auth(grant, "write", kinds, None if replay else (scopes or None))

    def apply(self, grant: Grant, batch: Batch, *, done_change: str | None = None, replay: bool = False) -> None:
        """Write one batch atomically. `batch.seq > 0` ties it to a journal entry; a batch from
        a revision worker has seq 0 and names the change it completes. `replay=True` is for
        journal replay only (`ingest.catch_up`) and needs a journal sequence number."""
        if replay and not batch.seq:
            raise StoreError("only a journal entry can be replayed")
        self._auth_batch(grant, batch, replay=replay)
        if batch.seq:
            if batch.seq <= self.applied_seq:
                return                                   # already applied: replay is idempotent
            if batch.seq != self.applied_seq + 1:
                raise StoreError(f"journal entry {batch.seq} offered after {self.applied_seq}")
        elif any(not S.has_label(n.label, "Derived") for n in batch.nodes if n.label in S.LABELS):
            raise SchemaViolation("fact_without_journal", "only derived nodes may be written without a journal entry")
        self._validate(batch)
        prefix = f"chg:{batch.seq:010d}" if batch.seq else f"{done_change or 'chg:adhoc'}/d"
        changes = [{"id": f"{prefix}:{i}", "kind": c.kind, "subject_id": c.subject_id, "status": "pending",
                    "attempts": 0} for i, c in enumerate(batch.changes)]
        for c in changes:
            if c["kind"] not in E.CHANGE_KINDS:
                raise SchemaViolation("enum_value", f"change kind {c['kind']!r}")
        stale = []
        for e in batch.edges:
            if e.type == "SUPERSEDES":
                stale += [(d, f"superseded_by:{e.src}") for d in self.dependents([e.dst])]
        self._b.write(nodes=[(S.labels_of(n.label), n.props) for n in batch.nodes],
                      edges=[(e.type, e.src, e.dst) for e in batch.edges], changes=changes, stale=stale,
                      done_change=done_change, applied_seq=batch.seq or None)

    def skip(self, seq: int) -> None:
        """Record that a journal entry which writes nothing has been seen."""
        if seq == self.applied_seq + 1:
            self._b.write(applied_seq=seq)

    def dependents(self, of_ids: list[str]) -> list[str]:
        """Every derived node that rests, directly or not, on any of these nodes."""
        seen: set[str] = set()
        frontier = list(of_ids)
        while frontier:
            nxt = {s for s, _ in self._b.in_edges(frontier, S.FAMILIES["dependency"])} - seen
            seen |= nxt
            frontier = sorted(nxt)
        return sorted(seen)

    def mark_stale(self, grant: Grant, of_ids: list[str], reason: str) -> list[str]:
        self._auth(grant, "write", {"derived"})
        hit = self.dependents(of_ids)
        self._b.write(stale=[(i, reason) for i in hit])
        return hit

    # ------------------------------------------------------------------ revision queue
    def queue(self, grant: Grant, status: str | None = None) -> list[dict]:
        self._auth(grant, "read", {"queue"})
        return self._b.changes(status)

    def queue_claim(self, grant: Grant, worker: str, limit: int = 1) -> list[dict]:
        self._auth(grant, "write", {"queue"})
        return self._b.claim(worker, limit)

    def queue_complete(self, grant: Grant, change_id: str) -> None:
        self._auth(grant, "write", {"queue"})
        self._b.write(done_change=change_id)

    def queue_fail(self, grant: Grant, change_id: str, code: str) -> str:
        """Give a change back after a failed attempt. After MAX_ATTEMPTS it is parked as failed."""
        self._auth(grant, "write", {"queue"})
        row = next((c for c in self._b.changes("in_flight") if c["id"] == change_id), None)
        if row is None:
            raise StoreError(f"{change_id} is not in flight")
        status = "failed" if row["attempts"] >= MAX_ATTEMPTS else "pending"
        self._b.update_change(change_id, status=status, last_error=str(code)[:80])
        return status

    def queue_requeue(self, grant: Grant, change_id: str, entry: dict) -> bool:
        """Put one parked (failed) change back to pending, with its identity unchanged, and append
        `entry` to its requeue log. Returns False (and changes nothing) unless it is parked. Only
        `observability.recovery.requeue` calls this, after its own checks."""
        self._auth(grant, "write", {"queue"})
        row = next((c for c in self._b.changes("failed") if c["id"] == change_id), None)
        if row is None:
            return False
        log = json.loads(row.get("requeue_log") or "[]") + [entry]
        self._b.update_change(change_id, status="pending", attempts=0, requeue_log=json.dumps(log, sort_keys=True))
        return True

    def queue_note(self, grant: Grant, change_id: str, entry: dict) -> None:
        """Append a refused requeue attempt to the change's log (audit only)."""
        self._auth(grant, "write", {"queue"})
        row = next((c for c in self._b.changes() if c["id"] == change_id), None)
        if row is not None:
            log = json.loads(row.get("requeue_log") or "[]") + [entry]
            self._b.update_change(change_id, requeue_log=json.dumps(log, sort_keys=True))

    # ------------------------------------------------------------------ reading
    def select(self, grant: Grant, label: str, where: list[tuple[str, str, Any]], *,
               scope_ids: Iterable[str] | None) -> list[dict]:
        if label not in S.LABELS:
            raise SchemaViolation("unknown_label", label)
        allowed = S.LABELS[label].properties()
        for prop, op, value in where:
            if prop not in allowed or op not in WHERE_OPS:
                raise SchemaViolation("unknown_property", f"{label}.{prop} {op}")
            values = value if op == "in" else [value]
            if op == "in" and not isinstance(value, (list, tuple)):
                raise SchemaViolation("property_type", f"{label}.{prop} in: expected a list")
            for v in values:                     # a mistyped value would silently match nothing in Relate
                check_value(allowed[prop][0], f"{label}.{prop}", v)
        self._auth(grant, "read", {S.record_kind(label)}, scope_ids)
        return self._released(grant, self._b.select(label, where), scope_ids)

    def get(self, grant: Grant, ids: list[str], *, scope_ids: Iterable[str] | None) -> dict[str, dict]:
        found = self._b.get_nodes(ids)
        self._auth(grant, "read", {S.record_kind(n["label"]) for n in found.values()}, scope_ids)
        return {n["id"]: n for n in self._released(grant, list(found.values()), scope_ids)}

    def get_in_scope(self, grant: Grant, ids: list[str], scope_id: str) -> dict[str, dict]:
        """The named records that belong to `scope_id`. A record of another data subject, or one
        whose subject cannot be established, is answered exactly like an id that does not exist:
        left out, with no refusal and no count. The grant and the household are still checked first
        (a caller without access to `scope_id` gets AccessDenied, whatever the ids). For reads
        addressed by id, where a refusal would confirm that a foreign id exists. (Gate 3, G3-08.)"""
        self._auth(grant, "read", (), [scope_id])
        found = list(self._b.get_nodes(ids).values())
        owner = self._row_scopes(found)
        own = [r for r in found if owner[r["id"]] == scope_id
               or (owner[r["id"]] is None and r["label"] in NON_SUBJECT_LABELS)]
        self._auth(grant, "read", {S.record_kind(r["label"]) for r in own}, [scope_id])
        return {r["id"]: r for r in own}

    def edges_from(self, grant: Grant, ids: list[str], types: tuple[str, ...], *,
                   scope_ids: Iterable[str] | None) -> list[tuple[str, str]]:
        """Outgoing edges of the given nodes, for lineage. The source nodes are read under the
        same checks as `get`, so a caller sees the edges of nodes it may read and no others."""
        found = self.get(grant, ids, scope_ids=scope_ids)
        return self._b.out_edges(sorted(found), tuple(types))

    def edges_to(self, grant: Grant, ids: list[str], types: tuple[str, ...], *,
                 scope_ids: Iterable[str] | None) -> list[tuple[str, str]]:
        """Incoming edges of the given nodes (Phase 8 typed graph queries: dependants). The targets
        are read under the same checks as `get`. The sources are not read here: the caller reads
        them under its own grant and counts any it may not read as withheld, never naming them."""
        found = self.get(grant, ids, scope_ids=scope_ids)
        return self._b.in_edges(sorted(found), tuple(types))

    def mark_stale_ids(self, grant: Grant, node_ids: list[str], reason: str) -> list[str]:
        """Mark these derived nodes (not their dependents) stale: a revision that should have
        recomputed them failed, so their stored answer must not be served as current."""
        self._auth(grant, "write", {"derived"})
        found = [i for i, n in self._b.get_nodes(node_ids).items() if S.has_label(n["label"], "Derived")]
        self._b.write(stale=[(i, reason) for i in sorted(found)])
        return sorted(found)

    def _row_scopes(self, rows: list[dict]) -> dict[str, str | None]:
        """node id -> the data subject it belongs to, or None when it names none or is unknown."""
        channels = sorted({r["channel_id"] for r in rows if "scope_id" not in r and r.get("channel_id")})
        channel_scope = {c: n.get("scope_id") for c, n in self._b.get_nodes(channels).items()}
        out = {}
        for r in rows:
            if r.get("scope_id"):
                out[r["id"]] = r["scope_id"]
            elif "Scope" in S.LABELS[r["label"]].supers:
                out[r["id"]] = r["id"]
            else:
                out[r["id"]] = channel_scope.get(r.get("channel_id"))
        return out

    def _released(self, grant: Grant, rows: list[dict], scope_ids: Iterable[str] | None) -> list[dict]:
        """Check what a read actually found, not only what the caller said it asked for.

        A read limited to named subjects fails if it found a record of any other subject, or a
        record whose subject cannot be established. An unlimited read silently leaves out the
        records of subjects whose consent is withdrawn."""
        owner = self._row_scopes(rows)
        if scope_ids is not None:
            wanted = frozenset(scope_ids)
            outside = [r["id"] for r in rows if owner[r["id"]] not in wanted
                       and not (owner[r["id"]] is None and r["label"] in NON_SUBJECT_LABELS)]
            if outside:
                raise AccessDenied("scope_not_granted", f"{len(outside)} records found outside the named subjects")
            return rows
        return [r for r in rows if owner[r["id"]] is None or not self._gw.is_withdrawn(owner[r["id"]])]

    def raw_query(self, grant: Grant, text: str, params: dict | None = None) -> list[dict]:
        """Arbitrary read-only Cypher. Offered only on a synthetic Relate store; the gateway
        refuses the rest. It bypasses the label partition, the subject checks and withdrawal,
        so it is an engineering tool and never a path for reasoning code. A statement the
        engine classifies as anything but a read is refused, and every statement runs in a
        transaction that is rolled back, so nothing can reach the store without the journal."""
        self._auth(grant, "raw_query")
        if self.mode not in E.SYNTHETIC_MODES or self.kind != "relate":
            raise AccessDenied("raw_query_blocked", "no arbitrary query interface on this store")
        if not self._b.is_read_only(text, params or {}):
            raise AccessDenied("raw_query_read_only", "only read statements are accepted")
        return self._b.raw(text, params or {})

    # ------------------------------------------------------------------ whole-store content
    def dump_for_export(self, grant: Grant) -> dict:
        self._auth(grant, "export")
        return self._dump(False)

    def dump(self, grant: Grant, *, include_labels: bool) -> dict:
        """All facts in canonical form. `include_labels=False` leaves the label partition out.
        Records of a subject whose consent is withdrawn are left out, as from every other read."""
        kinds = {"registry", "observation", "coverage", "context_fact", "derived"} | ({"label"} if include_labels else set())
        self._auth(grant, "read", kinds)
        return self._dump(include_labels)

    def _dump(self, include_labels: bool, *, hide_withdrawn: bool = True) -> dict:
        nodes, kept = [], set()
        all_nodes = self._b.all_nodes()
        owner = self._row_scopes(all_nodes) if hide_withdrawn else {}
        for n in all_nodes:
            if not include_labels and S.record_kind(n["label"]) == "label":
                continue
            if owner.get(n["id"]) is not None and self._gw.is_withdrawn(owner[n["id"]]):
                continue                                 # Withdraw Consent: no further reading
            kept.add(n["id"])
            runtime = S.RUNTIME_PROPS if S.has_label(n["label"], "Derived") else ()
            props = {k: canon_value(v) for k, v in n.items()
                     if k not in ("label", "labels") and k not in S.OPERATIONAL_PROPS and k not in runtime
                     and v is not None}
            nodes.append({"labels": sorted(n["labels"]), "props": props})
        edges = [list(e) for e in self._b.all_edges() if e[1] in kept and e[2] in kept]
        return {"schema": S.SCHEMA_ID, "nodes": nodes, "edges": edges}

    def content_hash(self, grant: Grant, *, include_labels: bool = True) -> str:
        """A hash of what the store says, independent of how its files are laid out."""
        return content_hash(self.dump(grant, include_labels=include_labels))
