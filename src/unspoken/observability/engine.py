"""The observability engine: authorised reads in, versioned assessments out.

Every read goes through a `View` built on the caller's grant, so authorisation is checked at
query time, historical reads included, and a refusal surfaces as `AccessDenied`, never as an
empty window. Assessments are written as `ObservationAssessment` nodes with `DEPENDS_ON` edges
to every evidence item used, through `Store.apply`: the write layer then refuses any
dependency known only after the assessment's cut-off.

Only releases with a `utc` time basis are assessed in this phase. Local wall-clock, relative
and day-level releases are refused with `unsupported_time_basis` rather than given invented
precision.
"""
from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from typing import Any

from ..contracts import enums as E
from ..contracts import ids, timebase
from ..contracts.errors import ContractError
from ..contracts.jsonio import canon_value, content_hash
from ..governance.gateway import Grant
from ..store.base import Store
from ..store.ops import Batch, EdgeOp, NodeOp
from ..store.view import View
from . import logic as L

U = "_utc"
# Fields that make two versions of one assessment the same answer. The cut-off and the trigger
# are not among them: re-evaluating later with the same evidence is not a new answer.
SEMANTIC = ("result", "capability", "communication_status", "aggregate_completeness", "status",
            "uncertainty_reasons", "missing_requirements", "supporting_ids", "contradicting_ids",
            "coverage_basis_ids", "context_ids", "registry_ids", "segments", "counts")
# Evidence role -> typed lineage edge (I-06).
ROLE_EDGES = {"supporting_ids": "SUPPORTED_BY", "contradicting_ids": "CONTRADICTED_BY",
              "coverage_basis_ids": "COVERAGE_BASIS", "context_ids": "CONTEXT_FOR"}


@dataclass(frozen=True)
class WindowRequest:
    """A scoped question: what does the evidence known by `cutoff` say about `property` in
    `spatial_scope` of household `scope_id` over [start, end)?"""
    scope_id: str
    property: str
    spatial_scope: str
    start: str
    end: str
    cutoff: str
    predicate: str = "detected_in_scope"
    combine: str = "union"
    rule_version: str = L.RULE_VERSION
    # The second knowledge axis (UTC): only facts the system had recorded by then are read.
    # None reads everything recorded so far (an ad hoc question). Not part of the identity.
    known_by: str | None = None
    # The knowledge horizon (OBS-R14, I-03): the journal sequence the answer read up to. A
    # revision reads up to the change it processes; None (ad hoc) means the store's applied
    # head when the question is evaluated. Not part of the identity.
    knowledge_seq: int | None = None

    def times(self) -> tuple[dt.datetime, dt.datetime, dt.datetime]:
        s = timebase.parse("utc", self.start, "start")
        e = timebase.parse("utc", self.end, "end")
        c = timebase.parse("utc", self.cutoff, "cutoff")
        if not s < e:
            raise ContractError("bad_window", "a window is [start, end) with start < end")
        return s, e, c

    def check(self) -> None:
        if ids.parse(self.scope_id).type != "household":
            raise ContractError("bad_scope", "assessments are made for a household scope in this phase")
        if self.predicate not in L.PREDICATES:
            raise ContractError("bad_enum:predicate", self.predicate)
        if self.combine not in E.COMBINE_MODES:
            raise ContractError("bad_enum:combine", self.combine)
        if self.rule_version != L.RULE_VERSION:
            raise ContractError("unknown_rule_version", self.rule_version)
        self.times()

    @property
    def key(self) -> str:
        """Identity of the question, without the cut-off: versions of one assessment share it."""
        s, e, _ = self.times()
        return content_hash({"scope": self.scope_id, "property": self.property, "space": self.spatial_scope,
                             "predicate": self.predicate, "combine": self.combine, "start": canon_value(s),
                             "end": canon_value(e), "rule": self.rule_version})

    @property
    def logical_id(self) -> str:
        ns, rel = ids.release_of(self.scope_id)
        return ids.make(ns, rel, "obs_assessment", self.key[:32])

    def at(self, cutoff: Any, known_by: Any = None, knowledge_seq: int | None = None) -> "WindowRequest":
        c = lambda v: canon_value(v) if isinstance(v, dt.datetime) else v
        return WindowRequest(self.scope_id, self.property, self.spatial_scope, self.start, self.end, c(cutoff),
                             self.predicate, self.combine, self.rule_version, c(known_by), knowledge_seq)

    @classmethod
    def of(cls, node: dict) -> "WindowRequest":
        """The question a stored assessment answered (its cut-off included)."""
        return cls(node["scope_id"], node["property"], node["spatial_scope"], canon_value(node["event_start" + U]),
                   canon_value(node["event_end" + U]), canon_value(node["cutoff" + U]), node["predicate"],
                   node["combine"], node["rule_version"],
                   canon_value(node["known_by_utc"]) if node.get("known_by_utc") else None,
                   node.get("knowledge_seq"))


def _wall() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Engine:
    def __init__(self, store: Store, read_grant: Grant, write_grant: Grant, *, clock=_wall) -> None:
        """`read_grant` and `write_grant` are the engine's own (role `system_engine`); callers'
        questions are read with the caller's grant. `clock` gives the actual processing time,
        recorded on each written version and never used to decide what it says."""
        self.store, self._r, self._w, self._clock = store, read_grant, write_grant, clock

    # ------------------------------------------------------------------ evaluation
    def _require_utc(self, view: View, scope_id: str) -> None:
        if view._basis(scope_id) != "utc":
            raise ContractError("unsupported_time_basis", "this phase assesses utc releases only")

    def gather(self, req: WindowRequest, grant: Grant) -> tuple[View, dict]:
        """Read every eligible input for the request through one View (and so one read log)."""
        req.check()
        kb = timebase.parse("utc", req.known_by, "known_by") if req.known_by else None
        view = View(self.store, grant, known_by=kb)
        self._require_utc(view, req.scope_id)
        _, _, _ = req.times()
        window = dict(event_from=req.start, event_to=req.end)
        channels = view.channels(req.scope_id, as_of=req.cutoff)
        rel = [c for c in channels if c["detectable_property"] == req.property]
        data = {"channels": channels, "placements": {}, "coverages": {}, "statuses": {}}
        for c in rel:
            data["placements"][c["id"]] = view.placements(c["id"], as_of=req.cutoff, **window)
            data["coverages"][c["id"]] = view.coverage(c["id"], as_of=req.cutoff, **window)
            data["statuses"][c["id"]] = view.device_status(c["id"], as_of=req.cutoff, **window)
        data["observations"] = [o for o in view.observations(req.scope_id, as_of=req.cutoff, **window)
                                if o["channel_id"] in {c["id"] for c in rel}]
        data["context"] = view.context(req.scope_id, as_of=req.cutoff)
        return view, data

    def evaluate(self, req: WindowRequest, grant: Grant) -> dict:
        """The assessment for this request, computed now from what was known by its cut-off.
        Nothing is written: this is also the historical as-known-at answer."""
        # Read before gathering: a fact applied meanwhile is then counted as unread by the
        # pending rule (fail closed), never the reverse.
        seq = req.knowledge_seq if req.knowledge_seq is not None else self.store.applied_seq
        view, d = self.gather(req, grant)
        start, end, cutoff = req.times()
        cov = L.resolve_coverage(channels=d["channels"], prop=req.property, scope=req.spatial_scope, start=start,
                                 end=end, placements=d["placements"], coverages=d["coverages"],
                                 statuses=d["statuses"], mode=req.combine)
        red = L.reduce_observations(d["observations"], cov, start, end)
        context = [c for c in d["context"] if c["valid_from" + U] >= start and c["valid_from" + U] < end]
        prop = L.evaluate(req.predicate, cov, red, context, req.spatial_scope, req.property)
        return {
            "logical_id": req.logical_id, "request_key": req.key, "scope_id": req.scope_id,
            "property": req.property, "spatial_scope": req.spatial_scope, "predicate": req.predicate,
            "combine": req.combine, "window": [canon_value(start), canon_value(end)], "cutoff": canon_value(cutoff),
            "result": red["result"], "capability": cov["capability"],
            "communication_status": cov["communication_status"],
            "aggregate_completeness": cov["aggregate_completeness"], "status": prop["status"],
            "uncertainty_reasons": prop["uncertainty_reasons"], "missing_requirements": prop["missing_requirements"],
            "supporting_ids": prop["supporting_ids"], "contradicting_ids": prop["contradicting_ids"],
            "coverage_basis_ids": cov["basis_ids"], "context_ids": prop["context_ids"],
            # The registry entries (channels for this property, known by the cut-off) that
            # decided applicability and coverage (I-06, OBS-R09).
            "registry_ids": sorted(c["id"] for c in d["channels"] if c["detectable_property"] == req.property),
            "segments": [{**s, "start": canon_value(s["start"]), "end": canon_value(s["end"])} for s in cov["segments"]],
            "counts": {**red["counts"], "durations_s": cov["durations_s"],
                       "verified_subwindows": [[canon_value(a), canon_value(b)] for a, b in red["verified_subwindows"]],
                       "conflicts": red["conflicts"]},
            "rule_version": req.rule_version, "known_by": req.known_by, "knowledge_seq": seq,
            "read_basis": view.receipt_basis(),
        }

    # ------------------------------------------------------------------ persistence
    def latest(self, logical_id: str, scope_id: str) -> dict | None:
        rows = self.store.select(self._r, "ObservationAssessment", [("logical_id", "=", logical_id)],
                                 scope_ids=[scope_id])
        return max(rows, key=lambda r: r["version"]) if rows else None

    def assess(self, req: WindowRequest, grant: Grant, *, trigger: str = "adhoc",
               done_change: str | None = None, request_id: str | None = None) -> dict:
        """Evaluate and persist. A new version is written only when the answer differs from the
        latest stored one, or when that one is stale. Without `request_id` the stored answer is
        ad hoc: it is revised like any other, but a rebuild does not restore it; a durable
        request (`observability.requests`) is what a rebuild restores."""
        a = self.evaluate(req, grant)
        batch, node = self.batch_for(a, trigger=trigger, request_id=request_id)
        if batch is not None:
            self.store.apply(self._w, batch, done_change=done_change)
        elif done_change:
            self.store.queue_complete(self._w, done_change)
        return {**a, "version": node["version"], "id": node["id"], "written": batch is not None}

    def batch_for(self, a: dict, *, trigger: str, request_id: str | None = None) -> tuple[Batch | None, dict]:
        prev = self.latest(a["logical_id"], a["scope_id"])
        if prev is not None and request_id is None:
            request_id = prev.get("request_id")
        stored = self._props(a, trigger, request_id)
        if prev is not None:
            if canon_value(prev["cutoff" + U]) > a["cutoff"]:
                raise ContractError("older_cutoff", "a later version cannot know less than an earlier one")
            if prev.get("known_by_utc") and stored.get("known_by_utc") and prev["known_by_utc"] > stored["known_by_utc"]:
                raise ContractError("older_cutoff", "a later version cannot have recorded less than an earlier one")
            if all(canon_value(prev[k]) == canon_value(stored[k]) for k in SEMANTIC) and not prev.get("stale") \
                    and prev.get("request_id") == stored.get("request_id"):
                return None, prev
        version = 1 if prev is None else prev["version"] + 1
        nid = ids.node_id(a["logical_id"], version)
        props = {"id": nid, "logical_id": a["logical_id"], "version": version, **stored}
        deps = sorted(set(a["supporting_ids"] + a["contradicting_ids"] + a["coverage_basis_ids"] + a["context_ids"]))
        edges = [EdgeOp("DEPENDS_ON", nid, d) for d in deps] + [EdgeOp("ASSESSES", nid, a["scope_id"])]
        edges += [EdgeOp(t, nid, d) for k, t in ROLE_EDGES.items() for d in sorted(set(a[k]))]
        edges += [EdgeOp("READ_REGISTRY", nid, c) for c in a["registry_ids"]]
        if prev is not None:
            edges.append(EdgeOp("SUPERSEDES", nid, prev["id"]))
        if request_id:
            edges.append(EdgeOp("ANSWERS", nid, request_id))
        return Batch(seq=0, nodes=(NodeOp("ObservationAssessment", nid, props),), edges=tuple(edges)), props

    def _props(self, a: dict, trigger: str, request_id: str | None = None) -> dict:
        ns, rel = ids.release_of(a["scope_id"])
        cutoff = timebase.parse("utc", a["cutoff"], "cutoff")
        now = self._clock()
        out = {"known_by_utc": timebase.parse("utc", a["known_by"], "known_by")} if a.get("known_by") else {}
        if request_id:
            out["request_id"] = request_id
        out["knowledge_seq"] = a["knowledge_seq"]
        return {**out, "origin": self.store.mode, "dataset_id": ns, "release": rel,
                # Two different times (closure A4). `cutoff` and `known_by` say what the answer
                # could know: they are part of it. `recorded_at`/`computed_at` say when this
                # process actually computed and wrote it: a replay or a rebuild today is stamped
                # today, never as if it had run in the past. They are runtime metadata, left out
                # of the content hash and of the equivalence of two runs (schema.RUNTIME_PROPS).
                "recorded_at_utc": now, "computed_at_utc": now,
                "scope_id": a["scope_id"], "scope_kind": "household",
                "request_key": a["request_key"], "property": a["property"], "spatial_scope": a["spatial_scope"],
                "combine": a["combine"], "predicate": a["predicate"], "result": a["result"],
                "capability": a["capability"], "communication_status": a["communication_status"],
                "aggregate_completeness": a["aggregate_completeness"], "status": a["status"],
                "uncertainty_reasons": list(a["uncertainty_reasons"]),
                "missing_requirements": list(a["missing_requirements"]),
                "supporting_ids": list(a["supporting_ids"]), "contradicting_ids": list(a["contradicting_ids"]),
                "coverage_basis_ids": list(a["coverage_basis_ids"]), "context_ids": list(a["context_ids"]),
                "registry_ids": list(a["registry_ids"]),
                "segments": json.dumps(a["segments"], sort_keys=True),
                "counts": json.dumps(a["counts"], sort_keys=True), "rule_version": a["rule_version"],
                "trigger": trigger,
                "event_start_utc": timebase.parse("utc", a["window"][0], "start"),
                "event_end_utc": timebase.parse("utc", a["window"][1], "end"), "cutoff_utc": cutoff}

    # ------------------------------------------------------------------ reading stored answers
    def _pending(self, rows: list[dict]) -> dict[str, str]:
        """logical_id -> the open change that can still alter it (closure A2).

        Between "new evidence committed" and "revised answer committed" the change waits in
        the durable queue. A stored answer that such a change matches is not served as current:
        the read fails closed instead. Nothing is recomputed here, and because the queue is
        durable the rule still holds after the process is killed and restarted."""
        from .watch import Match, change_seq, open_changes
        out: dict[str, str] = {}
        from ..governance.gateway import AccessDenied
        for c in open_changes(self.store, self._r):
            try:
                m = Match(self.store, self._r, c["subject_id"])
            except AccessDenied:
                continue        # a withdrawn subject's change: its own answers are unreadable anyway
            known = m.node.get("available_at" + U)
            for r in rows:
                if r["logical_id"] in out or not m.hits(r):
                    continue
                # A version that already read this fact (journalled within its knowledge
                # horizon, available by its cut-off) is exactly what the worker would recompute:
                # not pending. Positions are compared, not clocks (OBS-R14).
                seq = change_seq(c["id"])
                if seq is not None and r.get("knowledge_seq") is not None and seq <= r["knowledge_seq"] \
                        and (known is None or known <= r["cutoff" + U]):
                    continue
                out[r["logical_id"]] = c["id"]
        return out

    def stored(self, req: WindowRequest, grant: Grant, *, as_of: str | None = None) -> dict | None:
        """The stored answer to `req`.

        Current read (no `as_of`): the newest version, served as current only when it is not
        stale and no open change can alter it; otherwise its values are withheld from the top
        level (`freshness` = `stale` or `pending_revision`).

        Historical read (`as_of`): the version that was the answer for knowledge cut-offs up to
        `as_of`, with what it said then. Later invalidation does not rewrite it; how that
        version stands today is reported separately as `current_freshness`. Only the versions
        themselves are kept: when a stale mark was set is not, so the past freshness of a
        version is not claimed. Current authorisation, withdrawal and erasure apply, because
        the rows are read with the caller's grant today."""
        rows = self.store.select(grant, "ObservationAssessment", [("request_key", "=", req.key)],
                                 scope_ids=[req.scope_id])
        if not rows:
            return None
        newest = max(rows, key=lambda r: r["version"])
        pending = self._pending([newest])
        if as_of is None:
            return self._present(newest, newest=newest["version"], pending=pending.get(newest["logical_id"]))
        t = timebase.parse("utc", as_of, "as_of")
        then = [r for r in rows if r["cutoff" + U] <= t]
        if not then:
            return None
        r = max(then, key=lambda r: r["version"])
        values = {k: (json.loads(r[k]) if k in ("segments", "counts") else r[k]) for k in SEMANTIC}
        today = self._present(r, newest=newest["version"], pending=pending.get(r["logical_id"]))["freshness"]
        return {**self._head(r), "historical": True, "as_of": canon_value(t), **values, "current_freshness": today}

    def history(self, req: WindowRequest, grant: Grant) -> list[dict]:
        rows = sorted(self.store.select(grant, "ObservationAssessment", [("request_key", "=", req.key)],
                                        scope_ids=[req.scope_id]), key=lambda r: r["version"])
        pending = self._pending(rows[-1:]) if rows else {}
        return [self._present(r, newest=rows[-1]["version"], pending=pending.get(r["logical_id"])) for r in rows]

    @staticmethod
    def _head(r: dict) -> dict:
        return {"id": r["id"], "logical_id": r["logical_id"], "version": r["version"],
                "cutoff": canon_value(r["cutoff" + U]),
                "known_by": canon_value(r["known_by_utc"]) if r.get("known_by_utc") else None,
                "knowledge_seq": r.get("knowledge_seq"),
                "window": [canon_value(r["event_start" + U]), canon_value(r["event_end" + U])],
                "predicate": r["predicate"], "spatial_scope": r["spatial_scope"], "property": r["property"],
                "rule_version": r["rule_version"], "trigger": r["trigger"], "request_id": r.get("request_id"),
                "computed_at": canon_value(r["computed_at_utc"])}

    @classmethod
    def _present(cls, r: dict, *, newest: int, pending: str | None = None) -> dict:
        out = cls._head(r)
        values = {k: (json.loads(r[k]) if k in ("segments", "counts") else r[k]) for k in SEMANTIC}
        if r["version"] < newest:
            return {**out, "freshness": "superseded", **values, "status": "superseded",
                    "original_status": r["status"]}
        if r.get("stale") or pending:
            why = {"stale_reason": r.get("stale_reason")} if r.get("stale") else {"pending_change": pending}
            return {**out, "freshness": "stale" if r.get("stale") else "pending_revision", **why,
                    "withheld_values": values, **{k: None for k in ("result", "capability", "status")}}
        return {**out, "freshness": "current", **values}

    def explain(self, version_id: str, grant: Grant, scope_id: str) -> dict:
        """The exact evidence an assessment version used, by role, and nothing else."""
        # another household's id is answered exactly like a nonexistent one (Gate 3, G3-08)
        node = self.store.get_in_scope(grant, [version_id], scope_id).get(version_id)
        if node is None or node["label"] != "ObservationAssessment":
            raise ContractError("unknown_reference:assessment", version_id)
        deps = sorted(d for _, d in self.store.edges_from(grant, [version_id], ("DEPENDS_ON",), scope_ids=[scope_id]))
        used = self.store.get(grant, deps, scope_ids=[scope_id])
        roles = {k: node[k] for k in ("supporting_ids", "contradicting_ids", "coverage_basis_ids", "context_ids")}
        # The explanation of a version says whether it is still the current answer: a stale
        # version is never shown with a status, and a replaced one names its successor.
        versions = self.store.select(grant, "ObservationAssessment", [("logical_id", "=", node["logical_id"])],
                                     scope_ids=[scope_id])
        newer = sorted(v["id"] for v in versions if v["version"] > node["version"])
        status = {"freshness": "stale", "stale_reason": node.get("stale_reason"), "status": None,
                  "stale_status": node["status"]} if node.get("stale") else {"freshness": "current",
                                                                               "status": node["status"]}
        if newer:
            status |= {"superseded_by": newer[0], "original_status": node["status"]}
            if not node.get("stale"):
                status["status"] = "superseded"
        elif not node.get("stale"):
            # Integration (OBS-R04 with closure A2): an open durable change that matches this
            # version means it is not the current answer either, until the worker has run.
            pending = self._pending([node]).get(node["logical_id"])
            if pending:
                status = {"freshness": "pending_revision", "pending_change": pending, "status": None,
                          "pending_status": node["status"]}
        return {"id": version_id, "rule_version": node["rule_version"], "cutoff": canon_value(node["cutoff" + U]),
                "predicate": node["predicate"], **status, "roles": roles,
                "evidence": {i: {"label": used[i]["label"], "available_at": canon_value(used[i].get("available_at" + U))}
                             for i in sorted(used)},
                "limitations": json.loads(node["counts"]) | {"uncertainty_reasons": node["uncertainty_reasons"],
                                                            "missing_requirements": node["missing_requirements"]}}

    # ------------------------------------------------------------------ technical views
    def coverage(self, req: WindowRequest, grant: Grant) -> dict:
        a = self.evaluate(req, grant)
        return {k: a[k] for k in ("capability", "communication_status", "aggregate_completeness", "segments",
                                  "coverage_basis_ids")} | {"durations_s": a["counts"]["durations_s"],
                                                             "note": "technical coverage only; says nothing about a resident's safety"}

    def monitoring_summary(self, scope_id: str, start: str, end: str, cutoff: str, grant: Grant) -> list[dict]:
        """Per channel and property: what the system could observe, wherever the channel was.
        A technical self-audit (C10); it never states resident risk."""
        view = View(self.store, grant)
        self._require_utc(view, scope_id)
        out = []
        for c in view.channels(scope_id, as_of=cutoff):
            places = sorted({p["spatial_scope"] for p in view.placements(c["id"], as_of=cutoff, event_from=start,
                                                                         event_to=end)}) or ["unplaced"]
            for space in places:
                req = WindowRequest(scope_id, c["detectable_property"], space, start, end, cutoff)
                cov = self.coverage(req, grant)
                ch = [{"capability": seg_c["capability"], "start": s["start"], "end": s["end"]}
                      for s in cov["segments"] for seg_c in s["channels"] if seg_c["channel_id"] == c["id"]]
                out.append({"channel_id": c["id"], "property": c["detectable_property"], "spatial_scope": space,
                            "segments": ch, "communication_status": cov["communication_status"],
                            "aggregate_completeness": cov["aggregate_completeness"]})
        return out
