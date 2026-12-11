"""Ingest: the only way a fact enters a store.

Every offered record ends in exactly one journal entry with one of five outcomes. The journal
entry is durable before the store is touched; if the process dies in between, `catch_up`
replays the tail. Offering the same record again is a `duplicate` and changes nothing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..contracts import ids, records, timebase
from ..contracts.errors import ContractError
from ..contracts.jsonio import content_hash
from ..governance.gateway import AccessDenied, Gateway, Grant
from ..governance.modes import check_namespace
from ..journal.journal import Entry, Journal
from . import mapping
from .base import Store, StoreError
from .writer import SchemaViolation

QUARANTINE = ("cutoff_after_registration", "ambiguous_time", "value_conflict", "impossible_unit", "value_out_of_range", "conflicting_mapping",
              "available_before_event", "conflicting_duplicate", "stale_correction", "supersedes_unknown_version",
              "registry_conflict", "correction_known_before_original", "request_change_not_retirement")
BASIS_FOR_MODE = {"SYNTHETIC_LAB": "fixture", "RESEARCH_REPLAY": "replay_assumption", "WHAT_IF": "fixture"}


@dataclass(frozen=True)
class Outcome:
    outcome: str
    reason: str
    seq: int
    logical_id: str | None = None
    version: int | None = None

    @property
    def node_id(self) -> str | None:
        return ids.node_id(self.logical_id, self.version) if self.logical_id and self.version else self.logical_id


class _Refuse(Exception):
    def __init__(self, code: str) -> None:
        self.code = code


def _basis_lookup(journal: Journal):
    def lookup(dataset_id: str, release: str) -> str | None:
        body = journal.registered(ids.make(dataset_id, release, "release", release))
        return body["time_basis"] if body else None
    return lookup


def _lookup(store: Store):
    return lambda node_id: store._b.get_nodes([node_id]).get(node_id)


def catch_up(store: Store, journal: Journal, grant: Grant) -> int:
    """Apply every journal entry the store has not seen. Returns how many were applied.

    Before anything else it finishes an interrupted erasure, from the journal if the store
    never saw it (for example a store rebuilt from the journal after a crash): the entries the
    erasure names are skipped, never re-applied. It refuses a store that does not belong to
    this journal: one that has applied more entries than the journal has, or one built before
    the journal was rewritten by an erasure (it would still hold the erased records)."""
    from ..governance.privacy import forget_in_store, resume_erasure
    if store.applied_seq > len(journal):
        raise StoreError(f"the store has applied {store.applied_seq} entries but this journal has {len(journal)}: "
                         "they do not belong together")
    intent = journal.pending_erasure()
    n = 0
    if store.role == "engineering_control":
        if intent is not None:
            raise StoreError("an erasure is unfinished in the journal; finish it on the authoritative store first")
    elif intent is not None or store._b.meta().get("erasure_pending"):
        if intent is not None and store.applied_seq < intent.seq:
            n += _replay(store, journal, grant, until=intent.seq, skip=set(intent.notes["seqs"]))
            forget_in_store(store, intent)
        resume_erasure(store, journal)
    meta = store._b.meta()
    seen = meta.get("journal_head_seq")
    if seen and (seen > len(journal) or journal.entry(seen).hash != meta.get("journal_head")):
        raise StoreError("the journal was rewritten after this store last caught up with it (an erasure?): "
                         "the store may still hold erased records. Discard it and rebuild from the journal")
    n += _replay(store, journal, grant)
    if store.applied_seq:
        store._b.write(meta_set={"journal_head": journal.entry(store.applied_seq).hash,
                                 "journal_head_seq": store.applied_seq})
    return n


def _replay(store: Store, journal: Journal, grant: Grant, *, until: int | None = None, skip=frozenset()) -> int:
    from ..governance.privacy import apply_withdrawal
    n = 0
    lookup = _basis_lookup(journal)
    for e in journal.entries(after_seq=store.applied_seq):
        if until is not None and e.seq >= until:
            break
        if e.seq in skip:
            store.skip(e.seq)
        elif e.applies:
            rec = records.validate(e.body, lookup)
            if rec.payload_hash != e.payload_hash:
                raise StoreError(f"journal entry {e.seq} no longer validates to the same record")
            store.apply(grant, mapping.build(rec, seq=e.seq, version=e.version or 1, recorded_at=e.recorded_at,
                                             notes=e.notes, lookup=_lookup(store)), replay=True)
            n += 1
        elif e.outcome == "erasure":
            # The tombstone records when the erasure was decided: its intent's time (the intent is
            # redacted to a stub that keeps it). The marker itself is written strictly later.
            when = journal.entry(e.notes["intent_seq"]).recorded_at if e.notes.get("intent_seq") else e.recorded_at
            store.apply(grant, mapping.tombstone(seq=e.seq, notes=e.notes, origin=store.mode,
                                                 recorded_at=when), replay=True)
            n += 1
        elif e.outcome == "withdrawal":
            apply_withdrawal(store, e)
            n += 1
        else:
            store.skip(e.seq)
    return n


class Ingestor:
    def __init__(self, store: Store, journal: Journal, gateway: Gateway, grant: Grant) -> None:
        if store.role != "authoritative":
            raise StoreError("ingest is accepted only by the authoritative store; a control store is built by replay")
        self.store, self.journal, self._gw, self._grant = store, journal, gateway, grant
        self._lookup = _basis_lookup(journal)
        self.replayed = catch_up(store, journal, grant)

    # ------------------------------------------------------------------ public
    def offer(self, obj: Any) -> Outcome:
        try:
            rec = records.validate(obj, self._lookup)
            self._check(rec)
            version, outcome = self._version(rec)
            if outcome == "corrected":
                self._check_correction(rec, version)
        except (ContractError, _Refuse) as e:
            return self._refuse(obj, e.code)
        if outcome == "duplicate":
            e = self.journal.append(outcome="duplicate", logical_id=rec.logical_id, version=version,
                                    payload_hash=rec.payload_hash)
            self.store.skip(e.seq)
            return Outcome("duplicate", "", e.seq, rec.logical_id, version if rec.versioned else None)
        now = self.journal.now()
        batch = mapping.build(rec, seq=len(self.journal) + 1, version=version, recorded_at=now, notes=rec.notes,
                              lookup=_lookup(self.store))
        try:
            self.store.check(self._grant, batch)
        except SchemaViolation as e:
            return self._refuse(obj, "schema:" + e.code)
        except AccessDenied as e:
            return self._refuse(obj, "access:" + e.code)
        e = self.journal.append(outcome=outcome, logical_id=rec.logical_id, version=version,
                                payload_hash=rec.payload_hash, body=rec.payload, notes=rec.notes, recorded_at=now)
        self.store.apply(self._grant, batch)
        return Outcome(outcome, "", e.seq, rec.logical_id, version if rec.versioned else None)

    def correct(self, obj: Any) -> Outcome:
        """Correct Record: a new version that names the version it replaces. Both are kept."""
        if not isinstance(obj, dict) or "supersedes_version" not in obj:
            return self._refuse(obj, "missing_key:supersedes_version")
        return self.offer(obj)

    # ------------------------------------------------------------------ checks
    EVIDENCE = ("observation", "coverage", "device_status", "placement", "context_fact", "label")

    def _has_evidence(self, ns: str, rel: str) -> bool:
        """Has the journal accepted any evidence record for this release (the end of its initial
        registry)? Rejected and quarantined offers do not count."""
        return any(e.applies and isinstance(e.body, dict) and e.body.get("entity_type") in self.EVIDENCE
                   and (e.body.get("dataset_id"), e.body.get("release")) == (ns, rel)
                   for e in self.journal.entries())

    def _check(self, rec: records.IngestRecord) -> None:
        p, mode = rec.payload, self.store.mode
        try:
            check_namespace(mode, rec.dataset_id)
        except ContractError:
            raise _Refuse("mode_mismatch") from None
        if rec.origin != mode:
            raise _Refuse("mode_mismatch")
        if "availability_basis" in p and p["availability_basis"] != BASIS_FOR_MODE[mode]:
            # A replay never knows when a fact really arrived; it must say so.
            raise _Refuse("availability_basis_not_permitted")
        ns, rel = rec.dataset_id, rec.release
        scope = None
        if "subject_scope" in p:
            scope = records.scope_id(ns, rel, p["subject_scope"])
            if self.journal.registered(scope) is None:
                raise _Refuse("unknown_reference:subject_scope")
            if self._gw.is_withdrawn(scope):
                raise _Refuse("consent_withdrawn")
        if "platform_key" in p and self.journal.registered(ids.make(ns, rel, "platform", p["platform_key"])) is None:
            raise _Refuse("unknown_reference:platform")
        channel = None
        if "channel_key" in p:
            channel = self.journal.registered(ids.make(ns, rel, "channel", p["channel_key"]))
            if channel is None:
                raise _Refuse("unknown_reference:channel")
            channel_scope = records.scope_id(ns, rel, channel["subject_scope"])
            if self._gw.is_withdrawn(channel_scope):
                raise _Refuse("consent_withdrawn")
            if scope is not None and scope != channel_scope:
                raise _Refuse("conflicting_mapping")
        if rec.entity_type == "channel" and "available_at" not in rec.times \
                and self.journal.registered(rec.logical_id) is None and self._has_evidence(ns, rel):
            # Owner ruling (gate 1): a channel without a known-at time counts as known at every
            # cut-off only inside the release's initial registry, which ends with the first
            # evidence record of the release. A later registration must say when it became known.
            # (Offering an already registered channel again stays a duplicate or a conflict.)
            raise _Refuse("registry_known_at_required")
        t = rec.times
        for a, b in (("event_start", "event_end"), ("valid_from", "valid_to")):
            if a in t and b in t and t[b] < t[a]:
                raise _Refuse("ambiguous_time:" + b)
        if rec.entity_type == "observation":
            if t["available_at"] < t["event_end"]:
                raise _Refuse("available_before_event")
            has_value = "value_num" in p or "value_text" in p
            if p["result"] in ("no_record", "invalid") and has_value:
                raise _Refuse("value_conflict")
            if "value_num" in p:
                if p.get("unit") != channel.get("unit"):
                    raise _Refuse("impossible_unit")
                lo, hi = channel.get("value_min"), channel.get("value_max")
                if (lo is not None and p["value_num"] < lo) or (hi is not None and p["value_num"] > hi):
                    raise _Refuse("value_out_of_range")
        if rec.entity_type == "coverage" and p["status"] in ("verified_available", "partial") \
                and t["available_at"] < t["event_end"]:
            raise _Refuse("available_before_event")      # observed coverage cannot be known in advance
        if rec.entity_type == "device_status" and p["state"] == "ok" and t["available_at"] < t["event_end"]:
            raise _Refuse("available_before_event")      # a link or a complete record set is observed, not planned
        if rec.entity_type == "placement" and t["available_at"] < t["valid_from"] \
                and p["verification_state"] != "unverified":
            raise _Refuse("available_before_event")      # a placement can be planned, but not verified in advance
        if rec.entity_type == "request":
            if "window_start" in t and not t["window_start"] < t["window_end"]:
                raise _Refuse("ambiguous_time:window_end")
            if "monitor_start" in t and not t["window_end"] <= t["monitor_start"] < t["monitor_end"]:
                raise _Refuse("ambiguous_time:monitor_start")
            if "first_cutoff" in t and t["first_cutoff"] > t["available_at"]:
                # A request may ask about the past, never about knowledge it could not yet have:
                # otherwise a rebuild would see facts the original run had not received.
                raise _Refuse("cutoff_after_registration")
        if rec.entity_type == "care_event" and t["available_at"] < t["occurred_at"]:
            raise _Refuse("available_before_event")      # an action is reported after it happened
        if rec.entity_type in ("coverage_verification", "independence_verification") and \
                t["available_at"] < t["valid_from"]:
            raise _Refuse("available_before_event")      # a verification reports what was found, not a plan
        if rec.entity_type == "coverage_verification" and not t["valid_from"] < t["valid_to"]:
            raise _Refuse("ambiguous_time:valid_to")
        if rec.entity_type == "evidence_request" and t["available_at"] < t["occurred_at"]:
            raise _Refuse("available_before_event")
        if rec.entity_type in ("authority_grant", "placement_verification", "coverage_verification",
                               "independence_verification") and p["state"] != "active" \
                and rec.supersedes_version is None:
            raise _Refuse("revocation_without_grant")    # a revocation corrects an existing record
        if rec.entity_type == "label" and p["outcome_eligible"] and p["independence"] != "independent":
            raise _Refuse("label_not_independent")

    def _check_correction(self, rec: records.IngestRecord, version: int) -> None:
        """A correction cannot have become known before the record it corrects: that would change
        what an earlier as-of read returns, and so the receipts already built on it."""
        if "available_at" not in rec.times:
            return
        prev_id = ids.node_id(rec.logical_id, version - 1)
        prev = self.store._b.get_nodes([prev_id]).get(prev_id)
        if rec.entity_type == "request":
            # The only change a request admits is its retirement: the question itself is fixed.
            sfx = timebase.suffix(rec.basis)
            same = prev is not None and all(prev.get(k) == rec.payload.get(k) for k in mapping._COPY["request"]
                       if k not in ("state", "reason", "availability_basis")) and \
                all(prev.get(b + sfx) == rec.times.get(b) for b in ("window_start", "window_end", "first_cutoff", "monitor_start", "monitor_end"))
            if not prev or prev.get("state") != "active" or rec.payload["state"] != "retired" or not same:
                raise _Refuse("request_change_not_retirement")
        if rec.entity_type in ("care_event", "evidence_request"):
            raise _Refuse("care_event_not_correctable")  # what was done stays recorded; a new event follows
        if rec.entity_type in ("authority_grant", "placement_verification", "coverage_verification",
                               "independence_verification"):
            # The only change a grant or a verification admits is its revocation, from its own
            # available_at on: what it authorised before stays authorised (as known then).
            sfx = timebase.suffix(rec.basis)
            fixed = [k for k in mapping._COPY[rec.entity_type] if k not in ("state", "reason", "availability_basis")]
            same = prev is not None and all(prev.get(k) == rec.payload.get(k) for k in fixed)
            if not same or prev.get("state") != "active" or rec.payload["state"] != "revoked":
                raise _Refuse("change_not_revocation")
        known = prev and prev.get("available_at" + timebase.suffix(rec.basis))
        if known is not None and rec.times["available_at"] < known:
            raise _Refuse("correction_known_before_original")

    def _version(self, rec: records.IngestRecord) -> tuple[int, str]:
        known = self.journal.versions(rec.logical_id)
        if rec.payload_hash in known:
            return known[rec.payload_hash], "duplicate"
        latest = self.journal.latest(rec.logical_id)
        if latest is None:
            if rec.supersedes_version is not None:
                raise _Refuse("supersedes_unknown_version")
            return 1, "accepted"
        if not rec.versioned:
            raise _Refuse("registry_conflict")
        if rec.supersedes_version is None:
            raise _Refuse("conflicting_duplicate")       # same key, different content, no stated correction
        if rec.supersedes_version != latest[0]:
            raise _Refuse("stale_correction")
        return latest[0] + 1, "corrected"

    def _refuse(self, obj: Any, code: str) -> Outcome:
        quarantine = code.split(":")[0] in QUARANTINE
        body = payload_hash = None
        if quarantine and code != "consent_withdrawn":
            try:
                payload_hash, body = content_hash(obj), obj     # kept for review, under the store's rules
            except (ContractError, TypeError, ValueError):
                quarantine = False
        e = self.journal.append(outcome="quarantined" if quarantine else "rejected", reason=code,
                                payload_hash=payload_hash, body=body)
        self.store.skip(e.seq)
        return Outcome(e.outcome, code, e.seq)
