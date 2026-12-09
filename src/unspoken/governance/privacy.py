"""Privacy operations. Four different things, kept apart (owner decision 2, 2026-12-09):

Revoke Access     one actor or role loses permission to read a subject's records. Nothing is
                  deleted and processing continues. -> Gateway.revoke_access
Withdraw Consent  all further reading and processing for the subject stops, in this run and
                  after a restart. What is stored stays until an erasure. -> withdraw_consent
Erasure           the subject's records are removed from the store and from the journal. What
                  remains is a tombstone with two counts and a time. -> erase_scope
Correct Record    a wrong record is replaced by a new version; both are kept, and anything
                  derived from the old one is marked stale. -> Ingestor.correct

Erasure is implemented for synthetic stores only. For real data it is refused with
`pending_governance_review`: deletion from backups, from Relate's own log files and from store
compaction has not been verified, and that needs a separate review.
"""
from __future__ import annotations

import datetime as dt
import json

from ..contracts import ids
from ..store import schema as S
from ..store.base import Store, StoreError
from ..store.mapping import tombstone
from .gateway import AccessDenied, Gateway, Grant


def withdraw_consent(store: Store, gateway: Gateway, grant: Grant, scope_id: str) -> None:
    gateway.verify(grant, "admin", store_id=store.store_id, mode=store.mode)
    gateway.withdraw_consent(scope_id)
    store._b.write(marks=[{"scope_id": scope_id, "action": "withdraw_consent", "at_utc": gateway._withdrawn[scope_id]}])


def _subject_nodes(store: Store, scope_id: str) -> list[str]:
    b = store._b
    found = {scope_id} if scope_id in b.get_nodes([scope_id]) else set()
    channels = [n["id"] for n in b.select("Channel", [("scope_id", "=", scope_id)])]
    found.update(channels)
    for label in ("Observation", "ContextFact", "LabelRecord"):
        found.update(n["id"] for n in b.select(label, [("scope_id", "=", scope_id)]))
    if channels:
        found.update(n["id"] for n in b.select("CoverageWindow", [("channel_id", "in", channels)]))
    # A source or label-process node that only this subject's records point to goes with them.
    aux = {d for _, d in b.out_edges(sorted(found), ("FROM_SOURCE", "GENERATED_BY"))}
    for node_id in sorted(aux):
        if all(s in found for s, _ in b.in_edges([node_id], ("FROM_SOURCE", "GENERATED_BY"))):
            found.add(node_id)
    return sorted(found)


def _journal_seqs(journal, scope_id: str, node_ids: list[str]) -> list[int]:
    logical = {ids.split_node_id(n)[0] for n in node_ids}
    scope = ids.parse(scope_id)
    channel_keys = {ids.parse(x).key for x in logical if ids.parse(x).type == "channel"}
    seqs = []
    for e in journal.entries():
        body = e.body if isinstance(e.body, dict) else {}
        same_release = (body.get("dataset_id"), body.get("release")) == (scope.namespace, scope.release)
        named = body.get("subject_scope") == {"kind": scope.type, "key": scope.key} or body.get("channel_key") in channel_keys
        if e.logical_id in logical or (same_release and named):
            seqs.append(e.seq)
    return seqs


def erase_scope(store: Store, journal, gateway: Gateway, grant: Grant, scope_id: str) -> dict:
    """Remove a subject's records. Returns the counts written to the tombstone."""
    gateway.verify(grant, "admin", store_id=store.store_id, mode=store.mode)
    if store.mode != "SYNTHETIC_LAB":
        raise AccessDenied("pending_governance_review", "erasure of non-synthetic data is not enabled")
    if store.role != "authoritative":
        raise StoreError("erase in the authoritative store; then discard and rebuild any control store")
    if store._b.meta().get("erasure_pending"):
        resume_erasure(store, journal)
    b = store._b
    gone = _subject_nodes(store, scope_id)
    if not gone:
        return {"n_nodes": 0, "n_edges": 0}
    n_edges = sum(1 for _, s, d in b.all_edges() if s in gone or d in gone)
    dependents = [d for d in store.dependents(gone) if d not in gone]
    scope = ids.parse(scope_id)
    marker_seq = len(journal) + 1
    notes = {"tombstone_id": ids.make(scope.namespace, scope.release, "tombstone", f"e{marker_seq}"),
             "n_nodes": len(gone), "n_edges": n_edges}
    now = journal.now()
    pending = {"seqs": _journal_seqs(journal, scope_id, gone), "notes": notes, "head_before": journal.head,
               "at": now.isoformat()}
    ts = tombstone(seq=0, notes=notes, origin=store.mode, recorded_at=now).nodes[0]
    # 1. The store forgets, and remembers only that an erasure is under way.
    #    One transaction: a crash cannot leave the store erased and the journal untouched.
    #    Queue rows that name an erased record go too; the residue check caught them once.
    b.write(delete_ids=gone, drop_changes_for=gone, nodes=[(S.labels_of("Tombstone"), ts.props)],
            edges=[("DEPENDS_ON", d, ts.id) for d in dependents],
            stale=[(d, "evidence_erased") for d in dependents], unmark=[scope_id],
            meta_set={"erasure_pending": json.dumps(pending, sort_keys=True)})
    gateway.withdraw_consent(scope_id)        # in memory only: the mark itself would name the subject
    # 2-3. The journal forgets, and the store notes that it is level with the journal again.
    resume_erasure(store, journal)
    if store._path is not None:
        needles = sorted({ids.split_node_id(n)[0] for n in gone})
        left = residue([store._path, journal.path], needles)
        if left:
            raise ErasureIncomplete(f"erased identifiers are still present in {sorted(left)}")
    return {"n_nodes": notes["n_nodes"], "n_edges": notes["n_edges"], "tombstone_id": notes["tombstone_id"],
            "journal_entries_removed": len(pending["seqs"]), "dependents_marked_stale": len(dependents)}


def resume_erasure(store: Store, journal) -> bool:
    """Finish an erasure that was interrupted after the store had already forgotten."""
    raw = store._b.meta().get("erasure_pending")
    if not raw:
        return False
    pending = json.loads(raw)
    journal.redact(set(pending["seqs"]))
    marker = next((e for e in journal.entries() if e.outcome == "erasure"
                   and e.notes.get("tombstone_id") == pending["notes"]["tombstone_id"]), None)
    if marker is None:
        marker = journal.append(outcome="erasure", reason="erasure",
                                recorded_at=dt.datetime.fromisoformat(pending["at"]),
                                notes={**pending["notes"], "head_before": pending["head_before"],
                                       "entries_removed": len(pending["seqs"])})
    for e in journal.entries(after_seq=store.applied_seq):
        if e.seq < marker.seq:
            store.skip(e.seq)
    store._b.write(applied_seq=marker.seq)
    # A delete leaves the deleted values readable in the store file, so the file is rewritten.
    # The pending flag is cleared only afterwards: a crash here repeats the rewrite.
    store.compact()
    store._b.set_meta("erasure_pending", None)
    store.checkpoint()
    return True


class ErasureIncomplete(RuntimeError):
    pass


def residue(paths, needles: list[str]) -> dict[str, int]:
    """Count plain-byte occurrences of erased identifiers in files. A zero is necessary, not
    sufficient: it cannot see values an engine stores compressed or split."""
    found = {}
    for path in paths:
        data = path.read_bytes()
        n = sum(data.count(x.encode("utf-8")) for x in needles)
        if n:
            found[path.name] = n
    return found
