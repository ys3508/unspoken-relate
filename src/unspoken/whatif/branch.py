"""What-if branches (Phase 7D): authorised reconstruction plus one declared operation.

A branch is an in-memory Relate store in mode WHAT_IF with its own temporary journal. Its records
are the actual journal's records that the requester may see, re-offered with origin WHAT_IF
through the real ingestor and revised by the real engines (`runtime.Runtime`):
- only the requested household (plus the release and platform registry it rests on);
- applied entries only: rejected offers are excluded, and erased entries are absent because
  they are stubs;
- nothing for a withdrawn scope (refused);
- no outcome labels: they are partitioned from the engines in the actual store too;
- at or before a journal horizon when one is given (historical replay).

Each operation then changes that record list and says exactly what it changed. Every record
is marked actual or hypothetical in the branch manifest (`whatif_basis`). Nothing is written to
the actual store, journal, queue or notifications. An actual store refuses a WHAT_IF record
because its origin differs from the store's mode.
"""
from __future__ import annotations

import copy
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from ..contracts import ids, records
from ..governance.gateway import Gateway
from ..journal.journal import Journal
from ..store.base import Store
from .runtime import Runtime

GLOBAL_REGISTRY = ("release", "platform")
KINDS = ("baseline", "additive", "scoped_removal", "substitution", "source_ablation", "modality_ablation",
         "horizon_replay", "coverage_variation", "context_variation", "request_outcome", "capability")


class WhatIfRefused(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass
class Operation:
    kind: str
    params: dict = field(default_factory=dict)


def record_scope(rec: dict, channel_scope: dict[str, str] | None = None) -> str | None:
    """The household (or other scope) a journal record belongs to; None for global registry.
    A record without its own subject scope belongs to the scope of its channel."""
    et, ns, rel = rec.get("entity_type"), rec.get("dataset_id"), rec.get("release")
    if et in GLOBAL_REGISTRY:
        return None
    if et in ("household", "participant"):
        return ids.make(ns, rel, et, rec["source_key"])
    if "subject_scope" in rec:
        return records.scope_id(ns, rel, rec["subject_scope"])
    if "channel_key" in rec and channel_scope is not None:
        return channel_scope.get(ids.make(ns, rel, "channel", rec["channel_key"]), "unscoped")
    return "unscoped"


def actual_records(journal: Journal, gateway: Gateway, scope_id: str, *, horizon_seq: int | None = None
                   ) -> list[tuple[int, dict]]:
    if gateway.is_withdrawn(scope_id):
        raise WhatIfRefused("consent_withdrawn")
    out, channel_scope = [], {}
    for e in journal.entries():
        if horizon_seq is not None and e.seq > horizon_seq:
            break
        if not e.applies or e.body is None or not isinstance(e.body, dict) or "entity_type" not in e.body:
            continue
        if e.body["entity_type"] == "label":          # outcome labels stay partitioned from the engines
            continue
        sc = record_scope(e.body, channel_scope)
        if e.body["entity_type"] == "channel":
            b = e.body
            channel_scope[ids.make(b["dataset_id"], b["release"], "channel", b["source_key"])] = sc
        if sc is None or sc == scope_id:
            out.append((e.seq, e.body))
    return out


def _key(rec: dict) -> tuple:
    return rec["entity_type"], rec["source_key"], rec.get("supersedes_version")


def apply(op: Operation, recs: list[dict], channel_modality: dict[str, str]) -> tuple[list[dict], dict]:
    """(new record list, changes). `changes`: removed / added / substituted record keys."""
    p, kind = op.params, op.kind
    removed, added, substituted = [], [], []
    out = list(recs)

    def drop(pred):
        nonlocal out
        keep = []
        for r in out:
            (removed.append(_key(r)) if pred(r) else keep.append(r))
        out = keep

    if kind not in KINDS:
        raise WhatIfRefused("unknown_operation")
    if kind in ("baseline", "horizon_replay"):
        pass
    elif kind in ("additive", "context_variation", "coverage_variation", "capability", "request_outcome"):
        if kind == "context_variation" and p.get("remove"):
            rm = set(map(tuple, p["remove"]))
            drop(lambda r: r["entity_type"] == "context_fact" and (r["entity_type"], r["source_key"]) in rm)
        new = [copy.deepcopy(r) for r in p.get("records", [])]
        allowed = {"additive": None, "context_variation": ("context_fact",),
                   "coverage_variation": ("coverage_verification", "coverage", "device_status", "placement_verification"),
                   "capability": ("platform", "channel", "placement", "coverage", "placement_verification",
                                  "coverage_verification"),
                   "request_outcome": ("evidence_request", "coverage_verification", "placement_verification",
                                       "context_fact", "care_event")}[kind]
        for r in new:
            if allowed is not None and r["entity_type"] not in allowed:
                raise WhatIfRefused(f"{kind}_cannot_add:{r['entity_type']}")
            added.append(_key(r))
        out += new
    elif kind == "scoped_removal":
        keys = {tuple(k) for k in p["keys"]}             # (entity_type, source_key)
        drop(lambda r: (r["entity_type"], r["source_key"]) in keys)
    elif kind == "substitution":
        k = tuple(p["key"])
        hit = False
        for i, r in enumerate(out):
            if (r["entity_type"], r["source_key"]) == k and r.get("supersedes_version") is None:
                fixed = {"entity_type", "source_key", "dataset_id", "release", "contract", "origin"}
                if set(p["fields"]) & fixed:
                    raise WhatIfRefused("substitution_cannot_change_identity")
                out[i] = {**r, **p["fields"]}
                substituted.append(_key(r))
                hit = True
        if not hit:
            raise WhatIfRefused("substitution_target_not_found")
    elif kind == "source_ablation":
        who, chan = p.get("reporter"), p.get("channel_key")
        drop(lambda r: (who is not None and r.get("reported_by") == who)
             or (chan is not None and (r.get("channel_key") == chan or
                                       (r["entity_type"] == "channel" and r["source_key"] == chan))))
    elif kind == "modality_ablation":
        mod = p["modality"]
        chans = {c for c, m in channel_modality.items() if m == mod}
        if not chans:
            raise WhatIfRefused("no_channel_of_modality")
        drop(lambda r: (r["entity_type"] == "channel" and r["source_key"] in chans)
             or r.get("channel_key") in chans)
    # A record whose channel or placement is gone would be rejected by the ingestor: drop it and
    # say so, rather than letting it disappear as a rejection.
    return out, {"removed": sorted(map(list, removed)), "added": sorted(map(list, added)),
                 "substituted": sorted(map(list, substituted))}


class ReplayClock:
    """Journal clock for a branch: each re-offered record is stamped with its actual journal
    time; a hypothetical record just after the record it follows. Strictly increasing."""

    def __init__(self) -> None:
        self.next = None
        self.last = None

    def __call__(self):
        import datetime as dt
        t = self.next if self.next is not None else (self.last + dt.timedelta(microseconds=1))
        if self.last is not None and t <= self.last:
            t = self.last + dt.timedelta(microseconds=1)
        self.last, self.next = t, None
        return t


class Branch:
    """One built branch. Close it to release the in-memory store and the temporary journal."""

    def __init__(self, timed: list[tuple], basis: dict[tuple, str], *, gateway_clock, consents, science=None,
                 name: str = "whatif") -> None:
        """`timed`: (journal time or None, record) in offer order; None follows the previous."""
        self.tmp = Path(tempfile.mkdtemp(prefix="unspoken-whatif-"))
        self.gw = Gateway(clock=gateway_clock, consents=list(consents))
        self.store = Store.open("relate", None, gateway=self.gw, mode="WHAT_IF", store_id=name)
        self.clock = ReplayClock()
        self.journal = Journal(self.tmp / "branch.journal", clock=self.clock)
        self.rt = Runtime(self.store, self.journal, self.gw, science=science)
        self.outcomes = []
        for t, r in timed:
            self.clock.next = t
            rec = {**r, "origin": "WHAT_IF"}
            o = self.rt.ingestor.offer(rec)
            self.outcomes.append({"key": list(_key(r)), "whatif_basis": basis.get(_key(r), "actual"),
                                  "outcome": o.outcome, "reason": o.reason})
        self.rt.run()

    def rejected(self) -> list[dict]:
        return [o for o in self.outcomes if o["outcome"] not in ("accepted", "corrected", "duplicate")]

    def close(self) -> None:
        self.store.close()
        self.journal.close()
        shutil.rmtree(self.tmp, ignore_errors=True)
