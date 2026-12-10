"""Privacy operations. Four different things, kept apart (owner decision 2, 2026-12-09):

Revoke Access     one actor or role loses permission to read a subject's records. Nothing is
                  deleted and processing continues. -> Gateway.revoke_access (in memory only)
Withdraw Consent  all further reading and processing for the subject stops, in this run, after
                  a restart and in any store rebuilt from the journal, because the withdrawal is
                  a journal entry. What is stored stays until an erasure. -> withdraw_consent
Erasure           the subject's records are removed from the store and from the journal. What
                  remains is a tombstone with two counts and a time. -> erase_scope
Correct Record    a wrong record is replaced by a new version; both are kept, and anything
                  derived from the old one is marked stale. -> Ingestor.correct

Erasure is implemented for synthetic stores only. For real data it is refused with
`pending_governance_review`: deletion from backups, from Relate's own log files and from store
compaction has not been verified, and that needs a separate review.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..contracts import ids
from ..store import schema as S
from ..journal.journal import Entry, Journal
from ..store.base import Store, StoreError
from ..store.mapping import tombstone
from .gateway import AccessDenied, Gateway, Grant


def _require_level(store: Store, journal: Journal) -> None:
    """A privacy operation runs only on a store that has applied its whole journal. Otherwise
    the operation could skip entries it never saw, or miss records still waiting in the tail."""
    if store.role != "authoritative":
        raise StoreError("privacy operations run on the authoritative store; then discard and rebuild any control store")
    if journal.pending_erasure() is not None or store._b.meta().get("erasure_pending"):
        raise StoreError("an erasure is unfinished; open the store through an Ingestor (catch_up) first")
    if store.applied_seq != len(journal):
        raise StoreError(f"the store has applied {store.applied_seq} of {len(journal)} journal entries; catch up first")


def _same_gateway(store: Store, gateway: Gateway) -> None:
    if gateway is not store._gw:
        raise AccessDenied("no_valid_grant", "a privacy operation must use the gateway of the store")


def withdraw_consent(store: Store, journal: Journal, gateway: Gateway, grant: Grant, scope_id: str) -> None:
    gateway.verify(grant, "admin", store_id=store.store_id, mode=store.mode)
    _same_gateway(store, gateway)
    ids.parse(scope_id)
    _require_level(store, journal)
    if any(m["scope_id"] == scope_id for m in store._b.privacy_marks()):
        return                                    # already withdrawn: nothing new to record
    apply_withdrawal(store, journal.append(outcome="withdrawal", reason="withdraw_consent", logical_id=scope_id))


def apply_withdrawal(store: Store, e: Entry) -> None:
    """Write a journal `withdrawal` entry to a store (also used by replay)."""
    if store.applied_seq != e.seq - 1:
        raise StoreError(f"journal entry {e.seq} offered after {store.applied_seq}")
    store._b.write(marks=[{"scope_id": e.logical_id, "action": "withdraw_consent", "at_utc": e.recorded_at}],
                   applied_seq=e.seq)
    store._gw.load_withdrawn(e.logical_id, e.recorded_at)


def _subject_nodes(store: Store, scope_id: str) -> list[str]:
    b = store._b
    found = {scope_id} if scope_id in b.get_nodes([scope_id]) else set()
    channels = [n["id"] for n in b.select("Channel", [("scope_id", "=", scope_id)])]
    found.update(channels)
    # Every active label that names a subject or a channel, so a label added later (a derived
    # record of Phase 3 onwards) is erased without editing this list.
    for label, spec in S.LABELS.items():
        if spec.status != "active" or label == "Channel":
            continue
        props = spec.properties()
        if "scope_id" in props:
            found.update(n["id"] for n in b.select(label, [("scope_id", "=", scope_id)]))
        elif "channel_id" in props and channels:
            found.update(n["id"] for n in b.select(label, [("channel_id", "in", channels)]))
    # A source or label-process node that only this subject's records point to goes with them.
    aux = {d for _, d in b.out_edges(sorted(found), ("FROM_SOURCE", "GENERATED_BY"))}
    for node_id in sorted(aux):
        if all(s in found for s, _ in b.in_edges([node_id], ("FROM_SOURCE", "GENERATED_BY"))):
            found.add(node_id)
    return sorted(found)


def _journal_seqs(journal: Journal, scope_id: str, node_ids: list[str]) -> list[int]:
    """Every entry that names the subject: kept records, duplicates, withdrawals, and quarantined
    bodies, which are raw input and are matched by their fields, not by an identifier."""
    logical = {ids.split_node_id(n)[0] for n in node_ids} | {scope_id}
    scope = ids.parse(scope_id)
    channel_keys = {ids.parse(x).key for x in logical if ids.parse(x).type == "channel"}
    seqs = []
    for e in journal.entries():
        body = e.body if isinstance(e.body, dict) else {}
        same_release = (body.get("dataset_id"), body.get("release")) == (scope.namespace, scope.release)
        kind, key = body.get("entity_type"), body.get("source_key")
        named = (body.get("subject_scope") == {"kind": scope.type, "key": scope.key}
                 or body.get("channel_key") in channel_keys
                 or (kind == scope.type and key == scope.key) or (kind == "channel" and key in channel_keys))
        if e.logical_id in logical or (same_release and named):
            seqs.append(e.seq)
    return seqs


def erase_scope(store: Store, journal: Journal, gateway: Gateway, grant: Grant, scope_id: str, *,
                extra_paths=()) -> dict:
    """Remove a subject's records. Returns the counts written to the tombstone.

    Order, chosen so that every crash point can be finished from what is on disk, and no
    rebuild from the journal can bring an erased record back:
      1. journal: an `erasure_intent` entry naming the subject and the entries to remove
      2. store:   one transaction deletes the subject and records that an erasure is pending
      3. journal: the `erasure` marker, then the named entries and the intent become stubs
      4. store:   level with the journal, rewritten into a fresh file, pending flag cleared
    `catch_up` finishes any of these steps after a crash, before it replays anything else.
    `extra_paths` are further files (read logs, exports) to include in the residue check."""
    gateway.verify(grant, "admin", store_id=store.store_id, mode=store.mode)
    _same_gateway(store, gateway)
    if store.mode != "SYNTHETIC_LAB":
        raise AccessDenied("pending_governance_review", "erasure of non-synthetic data is not enabled")
    if store._path is not None and store._path.is_dir():
        # Compaction replaces a single file. For a directory store it would fail after the journal
        # was already redacted, and every restart would fail again. Not validated, so refused first.
        raise StoreError("erasure is implemented for single-file and in-memory stores only")
    _require_level(store, journal)
    b = store._b
    gone = _subject_nodes(store, scope_id)
    seqs = _journal_seqs(journal, scope_id, gone)
    if not gone and not seqs:
        return {"n_nodes": 0, "n_edges": 0}
    scope = ids.parse(scope_id)
    logical = sorted({ids.split_node_id(n)[0] for n in gone})
    intent_seq = len(journal) + 1
    notes = {"scope_id": scope_id, "seqs": seqs,
             "tombstone_id": ids.make(scope.namespace, scope.release, "tombstone", f"e{intent_seq}"),
             "n_nodes": len(gone), "n_edges": sum(1 for _, s, d in b.all_edges() if s in gone or d in gone),
             "channel_keys": sorted(ids.parse(x).key for x in logical if ids.parse(x).type == "channel")}
    intent = journal.append(outcome="erasure_intent", reason="erasure", logical_id=scope_id, notes=notes)
    n_dependents = forget_in_store(store, intent)
    resume_erasure(store, journal)
    if store._path is not None:
        left = residue([store._path, journal.path, *journal.torn_files(), *map(Path, extra_paths)], logical)
        if left:
            raise ErasureIncomplete(f"erased identifiers are still present in {sorted(left)}")
    return {"n_nodes": notes["n_nodes"], "n_edges": notes["n_edges"], "tombstone_id": notes["tombstone_id"],
            "journal_entries_removed": len(seqs) + 1, "dependents_marked_stale": n_dependents}


def forget_in_store(store: Store, intent: Entry) -> int:
    """Step 2: one transaction, so a crash cannot leave the store half erased. Queue rows that
    name an erased record go too. Returns the number of dependents marked stale."""
    n, b = intent.notes, store._b
    if store.applied_seq != intent.seq - 1:
        raise StoreError(f"erasure intent {intent.seq} offered after {store.applied_seq}")
    gone = _subject_nodes(store, n["scope_id"])
    dependents = [d for d in store.dependents(gone) if d not in gone]
    ts = tombstone(seq=0, notes=n, origin=store.mode, recorded_at=intent.recorded_at).nodes[0]
    b.write(delete_ids=gone, drop_changes_for=gone, nodes=[(S.labels_of("Tombstone"), ts.props)],
            edges=[("DEPENDS_ON", d, ts.id) for d in dependents],
            stale=[(d, "evidence_erased") for d in dependents], unmark=[n["scope_id"]], applied_seq=intent.seq,
            meta_set={"erasure_pending": json.dumps({"intent_seq": intent.seq})})
    store._gw.withdraw_consent(n["scope_id"])     # in memory: the journal entry that names it is erased
    return len(dependents)


def resume_erasure(store: Store, journal: Journal) -> bool:
    """Steps 3 and 4: finish an erasure whose store transaction (step 2) has committed."""
    intent = journal.pending_erasure()
    raw = store._b.meta().get("erasure_pending")
    if intent is None and not raw:
        return False
    if intent is not None:
        if store.applied_seq < intent.seq:
            raise StoreError("the store has not applied the erasure yet; run catch_up")
        n = intent.notes
        if journal.erasure_marker(intent.seq) is None:
            journal.append(outcome="erasure", reason="erasure", recorded_at=intent.recorded_at,
                           notes={"tombstone_id": n["tombstone_id"], "n_nodes": n["n_nodes"], "n_edges": n["n_edges"],
                                  "intent_seq": intent.seq, "head_before": intent.prev,
                                  "entries_removed": len(n["seqs"]) + 1})
        _scrub_torn(journal, n)
        journal.redact(set(n["seqs"]) | {intent.seq})
    if raw:
        marker = journal.erasure_marker(json.loads(raw)["intent_seq"])
        if marker is None:
            raise StoreError("erasure marker missing from the journal")
        for e in journal.entries(after_seq=store.applied_seq):
            if e.seq < marker.seq:
                store.skip(e.seq)
        store._b.write(applied_seq=marker.seq, meta_set={"journal_head": marker.hash, "journal_head_seq": marker.seq})
        # A delete leaves the deleted values readable in the store file, so the file is rewritten.
        # The pending flag is cleared only afterwards: a crash here repeats the rewrite.
        store.compact()
        store._b.set_meta("erasure_pending", None)
        store.checkpoint()
    return True


def _scrub_torn(journal: Journal, notes: dict) -> None:
    """A torn tail holds raw bytes of a record that was never committed. One that names the
    erased subject is removed with it."""
    scope = ids.parse(notes["scope_id"])
    needles = [notes["scope_id"]] + [json.dumps(k) for k in [scope.key, *notes["channel_keys"]]]
    for path in journal.torn_files():
        data = path.read_bytes()
        if any(x.encode("utf-8") in data for x in needles):
            path.unlink()


class ErasureIncomplete(RuntimeError):
    pass


def residue(paths, needles: list[str]) -> dict[str, int]:
    """Count plain-byte occurrences of erased identifiers in files. A zero is necessary, not
    sufficient: it cannot see values an engine stores compressed or split, and it says nothing
    about copies elsewhere (backups, file-system snapshots, freed disk blocks)."""
    found = {}
    for path in paths:
        if not Path(path).exists():
            continue
        data = Path(path).read_bytes()
        n = sum(data.count(x.encode("utf-8")) for x in needles)
        if n:
            found[Path(path).name] = n
    return found
