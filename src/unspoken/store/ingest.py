"""Ingest: the only way a fact enters a store.

Every offered record ends in exactly one journal entry with one of five outcomes. The journal
entry is durable before the store is touched; if the process dies in between, `catch_up`
replays the tail. Offering the same record again is a `duplicate` and changes nothing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..contracts import ids, records
from ..contracts.errors import ContractError
from ..contracts.jsonio import content_hash
from ..governance.gateway import AccessDenied, Gateway, Grant
from ..governance.modes import check_namespace
from ..journal.journal import Entry, Journal
from . import mapping
from .base import Store, StoreError
from .writer import SchemaViolation

QUARANTINE = ("ambiguous_time", "value_conflict", "impossible_unit", "value_out_of_range", "conflicting_mapping",
              "available_before_event", "conflicting_duplicate", "stale_correction", "supersedes_unknown_version",
              "registry_conflict")
BASIS_FOR_MODE = {"SYNTHETIC_LAB": "fixture", "RESEARCH_REPLAY": "replay_assumption"}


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
    """Apply every journal entry the store has not seen. Returns how many were applied."""
    from ..governance.privacy import resume_erasure
    resume_erasure(store, journal)               # finish an interrupted erasure before anything else
    n = 0
    lookup = _basis_lookup(journal)
    for e in journal.entries(after_seq=store.applied_seq):
        if e.applies:
            rec = records.validate(e.body, lookup)
            if rec.payload_hash != e.payload_hash:
                raise StoreError(f"journal entry {e.seq} no longer validates to the same record")
            store.apply(grant, mapping.build(rec, seq=e.seq, version=e.version or 1, recorded_at=e.recorded_at,
                                             notes=e.notes, lookup=_lookup(store)))
            n += 1
        elif e.outcome == "erasure":
            store.apply(grant, mapping.tombstone(seq=e.seq, notes=e.notes, origin=store.mode,
                                                 recorded_at=e.recorded_at))
            n += 1
        else:
            store.skip(e.seq)
    if store.role == "engineering_control":
        store._b.set_meta("journal_head", journal.head)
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
        if rec.entity_type == "label" and p["outcome_eligible"] and p["independence"] != "independent":
            raise _Refuse("label_not_independent")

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
